"""Painted story stills for Elemental Legends (prologue, boss cards, ending, region cards), 320x240.

python paintings.py gen <key>[,<key>...] <pro|pix> [count]  -> generated/paint_<key>/<method><n>.png
python paintings.py build      -> sheets/paintings/<key>.png + sheets/paintings/paintings.json (from generated/paint_picks.json)
python paintings.py preview    -> generated/preview_paintings.png (every take, picks outlined)
python paintings.py spent      -> generations used by this batch + live balance

Every charged call goes through frost_api (balance check before each charge, stop below 300,
stop on HTTP 402, 429 backoff, job file written before polling so a re-run resumes the job).
This batch runs ONE job at a time (many sessions share the account's job slots).
The API key is handled by pixellab.py and never printed.
"""
import json
import sys
import threading
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frost_api  # noqa: E402
from pixellab import GEN, find_b64, save_b64  # noqa: E402

frost_api.LOG = GEN / "paint_usage.log"
frost_api.SLOTS = threading.Semaphore(1)

ART = GEN.parent
OUT = ART / "sheets" / "paintings"
PICKS = GEN / "paint_picks.json"
W, H = 320, 240

STYLE = ("16-bit SNES pixel art illustration in the style of the Zelda A Link to the Past intro story scenes, "
         "storybook painting, dramatic lighting, rich limited palette, crisp pixels, full scene filling the frame, no text, no border")
MAGE = "a young mage in a blue robe and a pointed blue wizard hat"
MONO = "a tall ancient grey stone monolith obelisk carved with runes"
RUNES = "five glowing runes (red fire, pale blue ice, yellow lightning, green earth and white light)"

SPEC = {
    # prologue (before the monolith awakening)
    "prologue1": f"a peaceful green fantasy kingdom at golden dawn seen from a hill: in the centre {MONO}, its {RUNES} shining, "
                 "soft rays of light spreading from it over forests, rivers and a small village with red roofs",
    "prologue2": "an evil dark sorcerer in black and purple robes with a horned crown stands on top of a tall black spiked tower "
                 "under a stormy purple night sky, he raises his staff and pulls streams of golden light out of the land into the tower, lightning",
    "prologue3": f"{RUNES} flying apart across a dark night sky over a fantasy kingdom, each one falling toward a different distant dungeon lair: "
                 "a vine covered jungle shrine, a crypt, a ruined castle, a volcano fortress, a marble sanctuary; a black tower in the middle",
    "prologue4": f"{MAGE} asleep in the grass at the foot of {MONO} with faintly glowing blue runes, a forest clearing at night, "
                 "a ring of small mossy standing stones, moonlight, fireflies",
    # boss cards (lair 1-5 and the Dark Tower)
    "boss1": "boss portrait: an enormous ancient evil treant monster with glowing yellow eyes, an angry face in its bark and long root claws, "
             "rising inside an overgrown ruined jungle shrine with vines and mossy stone pillars, green light",
    "boss2": "boss portrait: an undead guardian, a towering skeleton knight in old bone armour with a great sword and a tattered cape, "
             "purple ghost fire in its eye sockets, in a dark underground crypt with stone tombs and candles",
    "boss3": "boss portrait: a giant stone golem made of cracked grey boulders with a glowing orange core in its chest, "
             "standing in the courtyard of a ruined castle with crumbling walls and torn banners, dust in the air",
    "boss4": "boss portrait: a huge crimson red dragon with spread wings breathing fire, inside a volcanic dragon fortress, lava rivers and smoke",
    "boss5": "boss portrait: an arcane sorcerer in deep blue and gold robes with a glowing staff, floating inside a forgotten white marble sanctuary, "
             "magic circles and floating crystals, crackling yellow lightning",
    "boss6": "boss portrait: an evil dark sorcerer in black and purple robes with a horned crown and glowing red eyes, red fire magic in his hands, "
             "in the throne room at the top of a black spiked tower, stormy sky through broken arched windows",
    # ending (after the Dark Sorcerer falls, before the victory screen)
    "ending1": "a tall black spiked tower crumbling and collapsing under a dawn sky, beams of golden light bursting out of its cracks, "
               "dark storm clouds breaking apart",
    "ending2": f"{MONO} blazing with {RUNES}, a pillar of golden light rising into the sky, warm sunrise light washing over "
               "a green kingdom of forests and rivers",
    "ending3": f"{MAGE} seen from behind standing on a green hill at sunrise, looking down at a cheerful village celebrating "
               "with bunting, lanterns and cheering villagers, a fantasy kingdom in the distance",
    # region cards
    "region_frostmarch": "a frozen tundra region: snowy pine forest and icy blue mountains under a pale sky, a frozen lake, "
                         "an ice cavern entrance in a snowy cliff, a long white frost wyrm serpent coiled on a ridge in the distance, falling snow",
}


def body(key, method, n):
    desc = f"{SPEC[key]}. {STYLE}"
    if method == "pro":
        return "/generate-image-v2", {"description": desc[:2000], "image_size": {"width": W, "height": H},
                                      "no_background": False, "seed": 1000 + n}
    return "/create-image-pixflux-background", {"description": desc, "image_size": {"width": W, "height": H},
                                                "no_background": False, "text_guidance_scale": 8, "seed": 2000 + n,
                                                "detail": "highly detailed", "shading": "detailed shading", "outline": "lineless"}


def gen(keys, method, count):
    for key in keys:
        d = GEN / f"paint_{key}"
        for n in range(1, count + 1):
            out = d / f"{method}{n}.png"
            if out.exists():
                continue
            path, b = body(key, method, n)
            try:
                _, j = frost_api.submit(f"paint {key} {method}{n}", path, b, d / f"{method}{n}.job.json")
            except frost_api.JobFailed as e:
                print(e, flush=True)
                continue
            imgs = list(find_b64(j.get("last_response") or j))
            if not imgs:
                print("no image in response for", key, method, n, json.dumps(j)[:300], flush=True)
                continue
            save_b64(imgs[0][1], out)
            im = Image.open(out)
            print(f"saved {out.relative_to(ART)} {im.size}", flush=True)


def fit(im):
    im = im.convert("RGB")
    if im.size != (W, H):
        # crop to 4:3 around the centre, then nearest-neighbour scale
        w, h = im.size
        if w * H > h * W:
            nw = h * W // H
            im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
        else:
            nh = w * H // W
            im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
        im = im.resize((W, H), Image.NEAREST)
    return im


def build():
    picks = json.loads(PICKS.read_text())
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {}
    for key, take in picks.items():
        src = GEN / f"paint_{key}" / f"{take}.png"
        fit(Image.open(src)).save(OUT / f"{key}.png")
        meta[key] = {"file": f"{key}.png", "size": [W, H], "source": f"generated/paint_{key}/{take}.png"}
        print("built", key, "from", take)
    (OUT / "paintings.json").write_text(json.dumps({"paintings": meta}, indent=2) + "\n")


def preview():
    picks = json.loads(PICKS.read_text()) if PICKS.exists() else {}
    rows = []
    for key in SPEC:
        takes = sorted((GEN / f"paint_{key}").glob("*.png"))
        if takes:
            rows.append((key, takes))
    cols = max((len(t) for _, t in rows), default=1)
    sheet = Image.new("RGB", (cols * (W + 6) + 6, len(rows) * (H + 18) + 6), (24, 24, 32))
    dr = ImageDraw.Draw(sheet)
    for r, (key, takes) in enumerate(rows):
        y = 6 + r * (H + 18)
        for c, p in enumerate(takes):
            x = 6 + c * (W + 6)
            sheet.paste(fit(Image.open(p)), (x, y + 12))
            dr.text((x, y), f"{key} {p.stem}", fill=(255, 220, 120))
            if picks.get(key) == p.stem:
                dr.rectangle((x - 3, y + 9, x + W + 2, y + 12 + H + 2), outline=(80, 255, 80), width=3)
    sheet.save(GEN / "preview_paintings.png")
    print("wrote generated/preview_paintings.png")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "gen":
        keys = list(SPEC) if sys.argv[2] == "all" else sys.argv[2].split(",")
        gen(keys, sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 1)
    elif cmd == "build":
        build()
    elif cmd == "preview":
        preview()
    elif cmd == "spent":
        t, n = frost_api.spent()
        print(f"paintings batch: {t} generations over {n} logged usage entries")
        print("balance:", json.dumps(frost_api.call("GET", "/balance").get("subscription")))
    else:
        print(__doc__)
