"""Guarded PixelLab calls for the FROSTMARCH batch (frost.py + terrain_gen.py themes 12/13).

Every charged call goes through submit()/sync():
  * GET /balance first (free); if subscription.generations < MIN_GEN everything stops (never spend USD credits)
  * HTTP 402 stops everything at once
  * HTTP 429 is retried with backoff 30 s, 60 s, 120 s, ... (max 600 s)
  * at most 2 jobs in flight (SLOTS)
  * async jobs: the POST response (job id) is written to <jobfile> BEFORE waiting, so a re-run resumes
    polling the same job instead of paying again
  * every charge is logged to generated/frost_usage.log (pixellab.call also appends to generated/usage.log)
The API key is handled by pixellab.py and never printed.
"""
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixellab  # noqa: E402
from pixellab import GEN  # noqa: E402

LOG = GEN / "frost_usage.log"
SLOTS = threading.Semaphore(2)
STOP = threading.Event()
MIN_GEN = 300
_lock = threading.Lock()


class Stop(Exception):
    pass


class JobFailed(RuntimeError):
    pass


def log(tag, usage):
    with _lock, LOG.open("a") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {tag} {json.dumps(usage)}\n")


def call(method, path, body=None):
    """pixellab.call with 429 backoff; 402 sets STOP and raises Stop."""
    delay = 30
    for attempt in range(12):
        try:
            return pixellab.call(method, path, body)
        except SystemExit as e:
            msg = str(e)
            if "HTTP 402" in msg:
                STOP.set()
                log(f"STOP 402 on {path}", None)
                raise Stop("HTTP 402 - out of subscription generations, stopping") from None
            if "HTTP 429" in msg:
                print(f"429 on {path}, retry in {delay}s", flush=True)
                time.sleep(delay)
                delay = min(600, delay * 2)
                continue
            raise RuntimeError(msg[:600]) from None
    raise RuntimeError(f"still rate limited on {path}")


def balance_ok():
    if STOP.is_set():
        raise Stop("stopped earlier")
    b = call("GET", "/balance")
    g = (b.get("subscription") or {}).get("generations", 0)
    if g < MIN_GEN:
        STOP.set()
        log(f"STOP balance {g}", None)
        raise Stop(f"subscription generations {g} < {MIN_GEN}, stopping")
    return g


def poll(job_id, tag, timeout=3600):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            j = call("GET", f"/background-jobs/{job_id}")
        except (RuntimeError, OSError) as e:  # transient network trouble: keep polling the same job
            print("poll error", tag, repr(e)[:200], flush=True)
            time.sleep(15)
            continue
        st = j.get("status")
        if st in ("completed", "failed"):
            log(f"{tag} job={job_id} status={st}", j.get("usage"))
            if st == "failed":
                raise JobFailed(f"job failed {tag}: {json.dumps(j.get('last_response'))[:400]}")
            return j
        time.sleep(6)
    raise RuntimeError(f"timeout polling {tag} job {job_id} (job may still finish: re-run resumes it)")


def submit(tag, path, body, jobfile):
    """Async endpoint. Returns (post_response, finished_job). Resumes from jobfile if present."""
    jobfile = Path(jobfile)
    with SLOTS:
        if jobfile.exists():
            r = json.loads(jobfile.read_text())
            print("resume", tag, flush=True)
        else:
            g = balance_ok()
            print(f"submit {tag} (balance {g})", flush=True)
            r = call("POST", path, body)
            jobfile.parent.mkdir(parents=True, exist_ok=True)
            jobfile.write_text(json.dumps({k: v for k, v in r.items() if k != "usage"}))
            log(f"{tag} submit", r.get("usage"))
        jid = r.get("background_job_id")
        try:
            j = poll(jid, tag) if jid else r
        except JobFailed:
            # failed jobs are not charged; move the job file aside so a re-run submits a fresh job
            jobfile.replace(jobfile.with_suffix(f".failed{int(time.time())}.json"))
            raise
    return r, j


def sync(tag, path, body):
    """Synchronous charged endpoint (bitforge)."""
    with SLOTS:
        g = balance_ok()
        print(f"call {tag} (balance {g})", flush=True)
        r = call("POST", path, body)
    log(tag, r.get("usage"))
    return r


def spent():
    tot = 0.0
    n = 0
    for line in LOG.read_text().splitlines() if LOG.exists() else []:
        if "{" in line:
            try:
                u = json.loads(line[line.index("{"):])
            except ValueError:
                continue
            if u and u.get("type") == "generations":
                tot += u.get("generations", 0)
                n += 1
            elif u and u.get("type") == "usd" and u.get("usd"):
                print("WARNING usd charge:", line)
    return tot, n


if __name__ == "__main__":
    t, n = spent()
    print(f"frost batch: {t} generations over {n} charged calls")
    print("balance:", json.dumps(call("GET", "/balance").get("subscription")))
