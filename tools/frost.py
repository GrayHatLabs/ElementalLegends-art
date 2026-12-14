"""THE FROSTMARCH creature/object art (PixelLab via frost_api.py; the key is never printed).

python frost.py init                      paint the rough PIL init silhouettes -> generated/frost_<key>/init*.png
python frost.py gen <key> [<key> ...]     run generation pipeline(s) (idempotent: skips raws that exist,
                                          resumes unfinished async jobs from their .job.json)
python frost.py build [<key> ...]         pack sheets -> sheets/<name>.png + sheets/manifest_frost.json
python frost.py preview                   -> generated/preview_frost.png (sheets at 2x + tileset demos)
python frost.py spent                     generations logged in generated/frost_usage.log

Keys: wolf yeti wraith beetle wyrm cave charm
Every creature sheet faces EAST (right), one row per animation, frames left to right, feet 2 px above the
cell bottom. Raws land in generated/frost_<key>/. Only sheets/manifest_frost.json + the sheet PNGs are written.
"""
import json
import math
import sys
import threading
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frost_api  # noqa: E402
import objects  # noqa: E402
from pixellab import GEN, b64img, save_b64, find_b64, find_urls, download  # noqa: E402

ART = GEN.parent
SHEETS = ART / "sheets"
MANIFEST = SHEETS / "manifest_frost.json"
PAL = GEN / "palettes"

STYLE = "SNES Zelda A Link to the Past style game sprite, bold dark navy outline, chunky proportions, medium shading, not neon"
NEG = "background, ground, floor, snow ground, shadow, text, frame, border, blurry, multiple creatures, wings"
NAVY = (22, 26, 52, 255)

# frost family palette (white / pale blue fur and ice, navy outline) for init paintings
W0, W1, W2, W3 = (236, 242, 250), (200, 214, 234), (150, 168, 204), (104, 120, 164)
IC0, IC1, IC2 = (190, 232, 250), (120, 196, 236), (64, 136, 200)
DK = (40, 46, 72)


def d_of(key):
    d = GEN / f"frost_{key}"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------- generation primitives
def bf(key, tag, desc, w, h, init=None, strength=350, direction="east", seed=0, neg=NEG, color=None,
       view="low top-down", style=STYLE):
    out = d_of(key) / f"{tag}.png"
    if out.exists():
        return out
    body = {"description": f"{desc}, {style}", "negative_description": neg,
            "image_size": {"width": w, "height": h}, "no_background": True,
            "outline": "single color black outline", "shading": "medium shading",
            "detail": "low detail", "view": view}
    if direction:
        body["direction"] = direction
    if init:
        body["init_image"] = b64img(init)
        body["init_image_strength"] = int(strength)
    if seed:
        body["seed"] = seed
    if color:
        body["color_image"] = b64img(color)
    r = frost_api.sync(f"frost {key} bitforge {tag}", "/create-image-bitforge", body)
    save_b64(r["image"], out)
    print("saved", out.relative_to(ART), flush=True)
    return out


def mapobj(key, tag, desc, w, h, color=None, view="high top-down"):
    out = d_of(key) / f"{tag}.png"
    if out.exists():
        return out
    body = {"description": desc, "image_size": {"width": w, "height": h}, "view": view,
            "outline": "selective outline", "shading": "medium shading", "detail": "medium detail"}
    if color:
        body["color_image"] = b64img(color)
    r, j = frost_api.submit(f"frost {key} map {tag}", "/map-objects", body, d_of(key) / f"{tag}.job.json")
    lr = j.get("last_response") or {}
    imgs = list(find_b64(j))
    if isinstance(lr.get("image"), dict) and "base64" in lr["image"]:
        save_b64(lr["image"], out)
    elif imgs:
        save_b64(imgs[0][1], out)
    else:
        download(list(find_urls(j))[0][1], out)
    print("saved", out.relative_to(ART), flush=True)
    return out


def anim(key, base, prefix, action, frames=4):
    """animate-with-text-v3: <prefix>_0 is the input frame, _1.._N generated (1 generation per 4 frames)."""
    d = d_of(key)
    if (d / f"{prefix}_1.png").exists():
        return
    body = {"first_frame": b64img(d / base), "action": action, "frame_count": int(frames), "no_background": True}
    r, j = frost_api.submit(f"frost {key} animtext {prefix}", "/animate-with-text-v3", body, d / f"{prefix}.job.json")
    imgs = list(find_b64(j.get("last_response") or {}))
    for i, (_, img) in enumerate(imgs):
        save_b64(img, d / f"{prefix}_{i}.png")
    print("saved", len(imgs), "frames", key, prefix, flush=True)


def minimax(key, base, prefix, desc, subject, pose, frames=8, view="side"):
    """animate-pixminimax: <prefix>_0 is the input frame, then `frames` generated frames."""
    d = d_of(key)
    if (d / f"{prefix}_1.png").exists():
        return
    body = {"first_frame": b64img(d / base), "description": desc, "frame_count": int(frames),
            "no_background": True, "enhance_prompt": False, "subject_description": subject,
            "initial_pose": pose, "view": view, "direction": "east"}
    r, j = frost_api.submit(f"frost {key} minimax {prefix}", "/animate-pixminimax", body, d / f"{prefix}.job.json")
    imgs = (j.get("last_response") or {}).get("images") or [img for _, img in find_b64(j.get("last_response") or {})]
    for i, img in enumerate(imgs):
        save_b64(img, d / f"{prefix}_{i}.png")
    print("saved", len(imgs), "frames", key, prefix, flush=True)


# ---------------------------------------------------------------- init paintings (rough silhouettes)
def outline_img(im, col=NAVY):
    """1 px outline around opaque pixels (grows the shape by 1)."""
    out = im.copy()
    src, px = im.load(), out.load()
    for y in range(im.height):
        for x in range(im.width):
            if src[x, y][3]:
                continue
            if any(0 <= x + dx < im.width and 0 <= y + dy < im.height and src[x + dx, y + dy][3]
                   for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                px[x, y] = col
    return out


def paint_wolf():
    im = Image.new("RGBA", (32, 26))
    d = ImageDraw.Draw(im)
    d.polygon([(9, 10), (6, 8), (3, 6), (2, 8), (4, 11), (8, 13)], fill=W1)          # bushy tail
    d.ellipse((7, 8, 24, 17), fill=W0)                                             # body
    d.ellipse((8, 13, 23, 18), fill=W2)                                            # belly shade
    for x in (9, 12):                                                              # hind legs
        d.rectangle((x, 15, x + 1, 22), fill=W2 if x == 9 else W1)
    for x in (19, 22):                                                             # fore legs
        d.rectangle((x, 15, x + 1, 22), fill=W2 if x == 19 else W1)
    d.polygon([(20, 7), (24, 4), (28, 6), (31, 9), (30, 11), (25, 12), (21, 12)], fill=W0)  # head + snout
    d.polygon([(23, 5), (23, 1), (25, 4)], fill=W1)                                # ears
    d.polygon([(26, 5), (27, 1), (28, 6)], fill=W1)
    d.point((27, 7), fill=DK)                                                       # eye
    d.point((31, 9), fill=DK)                                                       # nose
    d.line((10, 9, 20, 8), fill=W1)                                                # back ridge shade
    return outline_img(im)


def paint_yeti():
    im = Image.new("RGBA", (40, 44))
    d = ImageDraw.Draw(im)
    d.rectangle((12, 32, 18, 41), fill=W2)                                          # legs
    d.rectangle((22, 32, 28, 41), fill=W1)
    d.ellipse((9, 8, 31, 36), fill=W0)                                             # shaggy body
    d.ellipse((13, 20, 29, 36), fill=W1)                                           # belly
    d.ellipse((3, 12, 11, 34), fill=W2)                                            # back arm
    d.ellipse((2, 30, 10, 37), fill=W3)                                            # back fist
    d.ellipse((27, 12, 36, 34), fill=W1)                                           # front arm
    d.ellipse((28, 30, 37, 37), fill=IC2)                                          # front blue hand
    d.ellipse((15, 2, 30, 16), fill=W0)                                            # head
    d.ellipse((22, 7, 30, 14), fill=(120, 140, 176))                               # blue-grey face (east)
    d.point((26, 9), fill=DK)
    d.point((29, 9), fill=DK)
    d.line((25, 12, 29, 12), fill=DK)
    return outline_img(im)


def paint_wraith():
    im = Image.new("RGBA", (28, 32))
    d = ImageDraw.Draw(im)
    tail = [(8, 20), (7, 25), (5, 28), (2, 30), (6, 30), (10, 27), (14, 24), (19, 21)]
    d.polygon(tail, fill=IC1)
    d.polygon([(7, 10), (20, 10), (21, 20), (14, 24), (8, 21)], fill=IC0)           # robe
    d.ellipse((7, 2, 21, 15), fill=IC0)                                            # hood
    d.ellipse((12, 5, 21, 13), fill=DK)                                            # dark face opening (east)
    d.point((16, 8), fill=(140, 250, 255))
    d.point((19, 8), fill=(140, 250, 255))
    d.polygon([(19, 13), (24, 12), (26, 10), (25, 15), (21, 17)], fill=IC1)         # icy claw arm
    d.line((25, 10, 26, 8), fill=IC0)
    d.line((26, 11, 27, 10), fill=IC0)
    return outline_img(im)


def paint_beetle():
    im = Image.new("RGBA", (28, 22))
    d = ImageDraw.Draw(im)
    for x in (6, 11, 16):                                                          # dark legs
        d.line((x, 14, x - 2, 19), fill=DK)
        d.line((x + 2, 14, x + 3, 19), fill=DK)
    d.rectangle((20, 11, 25, 16), fill=DK)                                         # head (east)
    d.point((25, 12), fill=IC1)
    d.ellipse((3, 7, 23, 17), fill=IC1)                                            # shell dome
    for cx, top in ((6, 4), (10, 2), (14, 3), (18, 5)):                            # jagged crystal spikes
        d.polygon([(cx - 2, 9), (cx, top), (cx + 2, 9)], fill=IC0)
    d.ellipse((5, 12, 21, 17), fill=IC2)                                           # shell underside
    return outline_img(im)


def paint_wyrm():
    im = Image.new("RGBA", (96, 72))
    d = ImageDraw.Draw(im)
    # coil on the ground: a thick ring, tail tip trailing to the left
    d.ellipse((10, 38, 70, 68), fill=W1)
    d.ellipse((22, 46, 58, 60), fill=(0, 0, 0, 0))
    d.ellipse((12, 40, 68, 52), outline=W0, width=3)                               # lit top of the coil
    d.polygon([(12, 56), (6, 60), (4, 66), (9, 63), (16, 60)], fill=W2)             # tail tip
    # neck rising from the right of the coil, head at the top right facing east
    d.polygon([(54, 48), (66, 50), (72, 32), (78, 20), (70, 16), (62, 30)], fill=W0)
    d.polygon([(58, 46), (64, 48), (70, 32), (74, 22), (68, 30)], fill=(232, 226, 200))  # pale belly
    d.polygon([(66, 12), (80, 10), (90, 15), (91, 19), (82, 22), (70, 22)], fill=W0)  # head
    d.polygon([(70, 12), (66, 4), (74, 10)], fill=IC1)                              # horns / crest
    d.polygon([(74, 10), (74, 2), (78, 10)], fill=IC1)
    for x, y in ((62, 26), (58, 34), (54, 42), (40, 38), (28, 40), (18, 44)):       # icy back ridge
        d.polygon([(x - 2, y + 2), (x, y - 3), (x + 2, y + 2)], fill=IC1)
    d.point((82, 14), fill=DK)
    d.line((84, 19, 90, 18), fill=DK)
    return outline_img(im)


def paint_wolf2():
    """v2: smaller ears, long tapering muzzle, thick neck ruff, bushy tail hanging low - a wolf, not a goat/dog."""
    im = Image.new("RGBA", (32, 26))
    d = ImageDraw.Draw(im)
    d.polygon([(8, 10), (4, 12), (1, 17), (3, 18), (6, 16), (9, 14)], fill=W1)        # bushy tail hanging low
    d.line((2, 17, 4, 14), fill=W2)
    d.rectangle((10, 15, 11, 23), fill=W3)                                          # far legs (darker)
    d.rectangle((21, 15, 22, 23), fill=W3)
    d.ellipse((7, 8, 23, 17), fill=W1)                                             # body
    d.ellipse((8, 8, 22, 13), fill=W0)                                             # lit back
    d.polygon([(9, 15), (21, 15), (19, 17), (11, 17)], fill=W2)                    # belly shade
    d.rectangle((8, 15, 9, 23), fill=W1)                                            # near hind leg
    d.rectangle((18, 15, 19, 23), fill=W1)                                          # near fore leg
    d.polygon([(18, 7), (22, 5), (24, 7), (24, 14), (19, 15)], fill=W0)             # thick neck ruff
    d.polygon([(21, 6), (25, 5), (28, 7), (31, 9), (31, 11), (27, 12), (23, 11)], fill=W0)  # head + long muzzle
    d.line((26, 11, 31, 11), fill=W2)                                               # jaw line
    d.polygon([(22, 6), (23, 2), (25, 5)], fill=W1)                                 # small pointed ears
    d.polygon([(24, 5), (26, 2), (27, 6)], fill=W2)
    d.point((26, 7), fill=DK)                                                       # eye
    d.point((31, 9), fill=DK)                                                       # nose
    return outline_img(im)


BELLY = [(236, 228, 200), (204, 196, 168)]


def paint_wyrm2():
    """v2: thick scaled serpent body lying in two overlapping S-coils, belly plates, icy ridge spikes, horned head."""
    im = Image.new("RGBA", (96, 72))
    d = ImageDraw.Draw(im)

    def tube(pts, r, fill, belly=None):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(abs(x1 - x0), abs(y1 - y0))
            for i in range(n + 1):
                x = x0 + (x1 - x0) * i / max(1, n)
                y = y0 + (y1 - y0) * i / max(1, n)
                d.ellipse((x - r, y - r * 0.8, x + r, y + r * 0.8), fill=fill)
        if belly:
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                n = max(abs(x1 - x0), abs(y1 - y0))
                for i in range(0, n + 1, 3):
                    x = x0 + (x1 - x0) * i / max(1, n)
                    y = y0 + (y1 - y0) * i / max(1, n)
                    d.line((x - r * 0.5, y + r * 0.45, x + r * 0.5, y + r * 0.45), fill=belly)
    # back coil (further away, darker) then front coil
    tube([(6, 60), (14, 56), (26, 50), (40, 48), (54, 50), (62, 54)], 6, W2)
    front = [(18, 64), (30, 62), (44, 63), (56, 62), (64, 58), (66, 50)]
    tube(front, 9, NAVY[:3])                                                       # separates the coils
    tube(front, 8, W1, BELLY[1])
    # neck rising to the head
    neck = [(66, 52), (70, 42), (71, 32), (73, 24)]
    tube(neck, 8, NAVY[:3])
    tube(neck, 7, W0, BELLY[0])
    d.polygon([(66, 14), (78, 11), (88, 13), (93, 17), (92, 20), (84, 22), (72, 24), (67, 20)], fill=W0)  # head
    d.polygon([(80, 20), (92, 20), (86, 23), (76, 24)], fill=W1)                    # lower jaw
    d.polygon([(68, 14), (62, 6), (72, 12)], fill=IC1)                              # horns
    d.polygon([(72, 12), (73, 3), (77, 11)], fill=IC0)
    d.polygon([(64, 18), (58, 16), (66, 21)], fill=IC1)                             # cheek frill
    for x, y in ((66, 26), (64, 34), (62, 42), (48, 42), (36, 42), (24, 46), (14, 50)):  # icy ridge spikes
        d.polygon([(x - 2, y + 3), (x, y - 3), (x + 2, y + 3)], fill=IC1)
        d.point((x - 1, y), fill=IC0)
    d.polygon([(4, 58), (0, 62), (4, 63), (8, 61)], fill=IC1)                       # tail fin
    d.point((81, 15), fill=DK)
    d.point((82, 15), fill=DK)
    d.line((88, 19, 92, 19), fill=DK)
    return outline_img(im)


INITS2 = {"wolf": paint_wolf2, "wyrm": paint_wyrm2}


def paint_wraith2():
    """v2: pointed hood, tattered robe flaring into a curled wispy tail, two raised icy clawed hands."""
    im = Image.new("RGBA", (28, 32))
    d = ImageDraw.Draw(im)
    d.polygon([(9, 18), (6, 24), (3, 28), (1, 31), (6, 30), (10, 27), (13, 25)], fill=IC1)   # wispy tail
    d.polygon([(8, 11), (19, 11), (22, 19), (19, 23), (15, 22), (12, 25), (9, 21)], fill=IC0)  # robe
    d.polygon([(12, 16), (18, 14), (20, 20), (15, 21)], fill=IC1)                    # robe fold
    d.polygon([(6, 12), (9, 3), (13, 1), (18, 3), (21, 8), (21, 13), (8, 14)], fill=IC1)  # pointed hood
    d.polygon([(7, 9), (4, 4), (9, 5)], fill=IC1)                                     # hood tip trailing back
    d.ellipse((13, 5, 21, 12), fill=DK)                                              # face opening (east)
    d.point((16, 8), fill=(150, 250, 255))
    d.point((19, 8), fill=(150, 250, 255))
    d.polygon([(19, 14), (23, 11), (25, 9), (24, 14), (21, 17)], fill=IC0)           # front arm raised
    for x, y in ((24, 8), (26, 9), (26, 11)):                                        # claws
        d.line((x - 1, y + 1, x, y - 1), fill=(220, 248, 255))
    d.polygon([(9, 14), (6, 12), (5, 9), (7, 15), (10, 17)], fill=IC1)              # back arm
    return outline_img(im)




INITS2["wraith"] = paint_wraith2
INITS = {"wolf": paint_wolf, "yeti": paint_yeti, "wraith": paint_wraith, "beetle": paint_beetle, "wyrm": paint_wyrm}


def init():
    for k, f in INITS.items():
        f().save(d_of(k) / "init.png")
    for k, f in INITS2.items():
        f().save(d_of(k) / "init2.png")
    big = []
    for k in list(INITS) + [k + "2" for k in INITS2]:
        im = Image.open(d_of(k.rstrip("2")) / ("init2.png" if k.endswith("2") else "init.png"))
        big.append(im.resize((im.width * 4, im.height * 4), Image.NEAREST))
    sheet = Image.new("RGBA", (sum(i.width + 8 for i in big), max(i.height for i in big)), (60, 60, 70, 255))
    x = 0
    for i in big:
        sheet.alpha_composite(i, (x, 0))
        x += i.width + 8
    sheet.save(GEN / "frost_inits.png")
    print("wrote inits")


# ---------------------------------------------------------------- terrain deco retakes (bitforge from paintings)
GR = [(176, 180, 192), (140, 146, 162), (106, 112, 132), (76, 80, 102)]
SN = [(236, 242, 250), (206, 216, 236), (170, 182, 214)]


def paint_snowrock():
    im = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(im)
    d.ellipse((5, 11, 27, 29), fill=GR[1])
    d.ellipse((5, 18, 27, 29), fill=GR[2])
    d.ellipse((7, 21, 25, 29), fill=GR[3])
    d.ellipse((8, 13, 16, 19), fill=GR[0])
    d.chord((6, 7, 26, 21), 180, 360, fill=SN[0])                 # thick snow cap
    d.polygon([(7, 14), (10, 17), (13, 15), (17, 18), (21, 15), (25, 16), (25, 14), (7, 14)], fill=SN[1])
    return outline_img(im)


def shard(d, base_l, base_r, tip, light, dark):
    mx = (base_l[0] + base_r[0]) // 2
    d.polygon([base_l, tip, (mx, base_l[1])], fill=light)
    d.polygon([(mx, base_l[1]), tip, base_r], fill=dark)


def paint_icecrystal():
    im = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(im)
    shard(d, (8, 25), (14, 25), (7, 13), IC0, IC1)
    shard(d, (12, 25), (20, 25), (16, 5), IC0, IC1)
    shard(d, (18, 25), (24, 25), (25, 12), IC0, IC2)
    d.chord((5, 20, 27, 31), 180, 360, fill=SN[1])
    d.chord((8, 21, 22, 29), 180, 360, fill=SN[0])
    return outline_img(im)


def paint_crystals():
    im = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(im)
    d.ellipse((5, 22, 27, 30), fill=GR[3])
    shard(d, (4, 26), (10, 26), (3, 13), IC0, IC1)
    shard(d, (8, 26), (16, 26), (10, 4), IC0, IC1)
    shard(d, (14, 26), (22, 26), (18, 2), (230, 248, 255), IC1)
    shard(d, (20, 27), (27, 27), (28, 11), IC0, IC2)
    shard(d, (11, 28), (18, 28), (14, 16), IC1, IC2)
    return outline_img(im)


BONE = [(240, 234, 214), (204, 196, 170), (150, 142, 124)]


def paint_bones():
    im = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(im)
    d.ellipse((3, 17, 29, 30), fill=SN[1])                        # frost patch
    d.line((6, 26, 24, 19), fill=BONE[0], width=2)                # long bone
    for x, y in ((5, 25), (6, 27), (24, 18), (25, 20)):
        d.ellipse((x - 1, y - 1, x + 1, y + 1), fill=BONE[0])
    d.line((10, 20, 18, 27), fill=BONE[1], width=2)               # crossing bone
    d.ellipse((15, 11, 25, 20), fill=BONE[0])                     # skull
    d.rectangle((17, 18, 23, 21), fill=BONE[1])
    d.point((18, 15), fill=DK)
    d.point((19, 15), fill=DK)
    d.point((22, 15), fill=DK)
    d.point((23, 15), fill=DK)
    d.ellipse((4, 22, 13, 29), fill=SN[0])                        # frost covering part of the bones
    d.ellipse((20, 23, 28, 29), fill=SN[0])
    return outline_img(im)


DECO2 = {  # (theme, name): (painter, prompt)
    (12, "snowrock"): (paint_snowrock, "single rounded grey granite boulder with a thick white snow cap on top, grey rock "
                       "clearly visible on the lower half, SNES Zelda A Link to the Past style, muted colors"),
    (12, "icecrystal"): (paint_icecrystal, "small cluster of three sharp pointed pale blue ice crystal shards poking up "
                         "out of a small snow mound, faceted, SNES Zelda A Link to the Past style"),
    (13, "crystals"): (paint_crystals, "big cluster of five tall sharp pointed pale blue and white ice crystal shards "
                       "growing up from a dark rock, faceted, SNES Zelda A Link to the Past style"),
    (13, "bones"): (paint_bones, "a skull and two old white bones lying on the ground half buried in pale blue frost "
                    "and snow, SNES Zelda A Link to the Past style, muted colors"),
}


def gen_decos2():
    """Retakes of the weak terrain decos: the first takes move to deco_<t>_<n>_try1/."""
    import shutil
    from terrain_gen import NEG as TNEG
    for (t, n), (paint, desc) in DECO2.items():
        d = GEN / f"deco_{t}_{n}"
        try1 = GEN / f"deco_{t}_{n}_try1"
        if not try1.exists():
            shutil.move(str(d), str(try1))
        d.mkdir(exist_ok=True)
        if (d / "image.png").exists():
            continue
        paint().save(d / "init.png")
        body = {"description": desc, "image_size": {"width": 32, "height": 32}, "no_background": True,
                "outline": "single color black outline", "shading": "basic shading", "detail": "low detail",
                "view": "low top-down", "color_image": b64img(PAL / f"theme{t}_deco.png"),
                "negative_description": TNEG, "init_image": b64img(d / "init.png"), "init_image_strength": 330}
        r = frost_api.sync(f"terrain theme{t} deco {n} retake", "/create-image-bitforge", body)
        save_b64(r["image"], d / "image.png")
        print("saved", d / "image.png", flush=True)


BONEW = [(232, 236, 240), (192, 198, 210), (140, 146, 164)]


def paint_bones2():
    """v2 (v1 read as a bald head in a bathtub): two crossed knobby bones and a small skull with big dark
    sockets, bone-white with grey shading, on a frost patch."""
    im = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(im)
    d.ellipse((2, 20, 30, 30), fill=SN[2])                                     # frost patch
    d.ellipse((4, 21, 28, 28), fill=SN[1])
    for (x0, y0, x1, y1) in ((5, 26, 25, 16), (8, 16, 27, 27)):                # crossed bones
        d.line((x0, y0, x1, y1), fill=BONEW[1], width=3)
        d.line((x0, y0 - 1, x1, y1 - 1), fill=BONEW[0], width=1)
        for x, y in ((x0, y0), (x1, y1)):                                       # knobby ends
            d.ellipse((x - 2, y - 2, x + 1, y + 1), fill=BONEW[0])
            d.point((x + 1, y + 1), fill=BONEW[2])
    d.ellipse((10, 6, 21, 16), fill=BONEW[0])                                   # skull
    d.rectangle((12, 15, 19, 18), fill=BONEW[1])                                # jaw
    d.ellipse((11, 9, 14, 12), fill=DK)                                        # sockets
    d.ellipse((17, 9, 20, 12), fill=DK)
    d.point((15, 13), fill=DK)
    for x in (13, 15, 17):
        d.point((x, 17), fill=DK)
    return outline_img(im)


DECO3 = {
    (12, "snowrock"): (paint_snowrock, "single rounded grey granite boulder with a thick white snow cap on top, grey rock "
                       "clearly visible on the lower half, simple clean shape, SNES Zelda A Link to the Past style, muted colors", 7),
    (13, "bones"): (paint_bones2, "frozen animal bones lying on the ground: a white ribcage, a long leg bone and a small "
                    "horned animal skull with dark eye sockets, half buried in pale blue frost, SNES Zelda A Link to the "
                    "Past style, muted colors", 0),
}


def gen_decos3():
    """Third takes (snowrock had a stray spike, bones read as a head): the 2nd takes move to deco_<t>_<n>_try2/."""
    import shutil
    from terrain_gen import NEG as TNEG
    for (t, n), (paint, desc, seed) in DECO3.items():
        d = GEN / f"deco_{t}_{n}"
        try2 = GEN / f"deco_{t}_{n}_try2"
        if not try2.exists():
            shutil.move(str(d), str(try2))
        d.mkdir(exist_ok=True)
        if (d / "image.png").exists():
            continue
        paint().save(d / "init.png")
        body = {"description": desc, "image_size": {"width": 32, "height": 32}, "no_background": True,
                "outline": "single color black outline", "shading": "basic shading", "detail": "low detail",
                "view": "low top-down", "color_image": b64img(PAL / f"theme{t}_deco.png"),
                "negative_description": TNEG + ", face, head, person", "init_image": b64img(d / "init.png"),
                "init_image_strength": 380}
        if seed:
            body["seed"] = seed
        r = frost_api.sync(f"terrain theme{t} deco {n} take3", "/create-image-bitforge", body)
        save_b64(r["image"], d / "image.png")
        print("saved", d / "image.png", flush=True)


# ---------------------------------------------------------------- pipelines
VIEW = "low top-down three-quarter view seen from the side and slightly above, facing right"


def p_wolf(k):
    bf(k, "base", f"lean white-grey snow wolf standing on four legs, pale blue shading, pointed ears, long snout, "
       f"bushy tail, {VIEW}, whole body visible", 32, 26, init=d_of(k) / "init.png", strength=380)
    anim(k, "base.png", "run", "wolf running fast to the right, legs galloping, body stretching")
    anim(k, "base.png", "attack", "wolf lunging forward to the right with its jaws wide open, biting")


def p_yeti(k):
    bf(k, "base", f"big shaggy white yeti monster standing, thick white fur, blue-grey face, huge long arms with "
       f"big fists, short legs, {VIEW}, whole body visible", 40, 44, init=d_of(k) / "init.png", strength=380)
    anim(k, "base.png", "walk", "yeti lumbering heavily forward to the right, stomping, arms swinging")
    anim(k, "base.png", "attack", "yeti raising a big snowball overhead with both arms and throwing it forward to the right")


def p_wraith(k):
    bf(k, "base", f"floating hooded frost wraith spirit made of ice and mist, translucent pale cyan robe, dark hood "
       f"with two glowing cyan eyes, icy clawed hands, a wispy tail instead of legs, {VIEW}", 28, 32,
       init=d_of(k) / "init.png", strength=380)
    anim(k, "base.png", "idle", "ghost spirit hovering in place, bobbing gently up and down, wispy tail waving")
    anim(k, "base.png", "attack", "ghost spirit raising its icy claws high and lunging forward to the right")


def p_beetle(k):
    bf(k, "base", f"squat ice beetle, a round shell covered in jagged pale blue ice crystals, small dark head, "
       f"short dark legs, {VIEW}, whole body visible", 28, 22, init=d_of(k) / "init.png", strength=380)
    anim(k, "base.png", "crawl", "beetle crawling forward to the right, legs moving")
    bf(k, "shell", f"ice beetle hunkered down flat on the ground, legs tucked under its jagged pale blue ice crystal "
       f"shell, head pulled in, only the crystal shell visible, {VIEW}", 28, 22,
       init=d_of(k) / "base.png", strength=300)


WYRM_SUBJ = "a long serpentine white-blue ice dragon wyrm with no wings and no legs, icy crest and horns, pale belly"


def p_wyrm(k):
    bf(k, "base", f"frost wyrm, a long serpentine ice dragon without wings and without legs, coiled on the ground, "
       f"frosty white and pale blue scales, icy blue crest and horns, pale cream belly, head raised on the right "
       f"facing right, {VIEW}, whole body visible", 96, 72, init=d_of(k) / "init.png", strength=380,
       neg=NEG + ", legs, arms, feathers")
    minimax(k, "base.png", "idle", "the coiled serpent breathes slowly, its raised neck and head sway gently left "
            "and right and its coils swell and settle, staying in place", WYRM_SUBJ,
            "coiled on the ground with its neck and head raised, facing right")
    minimax(k, "base.png", "attack", "the serpent rears its head and neck up high, then thrusts its head forward to "
            "the right with its jaws opened very wide as if breathing frost, staying in place", WYRM_SUBJ,
            "coiled on the ground with its neck and head raised, facing right")


def p_cave(k):
    mapobj(k, "base", "icy cave entrance in a wide low snowy rock hillside mound, top-down three-quarter view, the "
           "whole mound visible, a large dark black arched cave mouth opening at the bottom centre of the mound, "
           "front facing the camera, grey rock covered with thick white snow on top, a row of long pale blue "
           "icicles hanging over the dark opening, a few ice crystals at the base, SNES Zelda A Link to the Past "
           "style, rich natural colors, not neon", 192, 144, color=PAL / "theme12_deco.png")


def p_charm(k):
    bf(k, "base", "a small pale blue snowflake ice crystal amulet pendant hanging on a thin silver chain, game item "
       "icon, single object centred, bold black outline, simple readable shape, SNES Zelda item style", 32, 32,
       direction=None, style="SNES Zelda A Link to the Past style, not neon")


def p_wolf2(k="wolf"):
    bf(k, "base2", f"lean white-grey snow wolf standing on four long legs, pale blue shading, small pointed ears, long "
       f"narrow wolf muzzle, thick neck ruff, bushy tail hanging low, {VIEW}, whole body visible", 32, 26,
       init=d_of(k) / "init2.png", strength=300, neg=NEG + ", dog, goat, horns")
    anim(k, "base2.png", "run2", "wolf running fast to the right, legs galloping, body stretching")
    anim(k, "base2.png", "attack2", "wolf lunging forward to the right with its jaws wide open, biting")


def p_wyrm2(k="wyrm"):
    bf(k, "base2", f"frost wyrm, a long thick serpentine ice dragon without wings and without legs, its scaled body "
       f"lying in coils on the ground, frosty white and pale blue scales with darker blue scale shading, cream belly "
       f"plates, icy blue spikes along its back, horned dragon head raised on the right facing right, menacing, "
       f"{VIEW}, whole body visible", 96, 72, init=d_of(k) / "init2.png", strength=280,
       neg=NEG + ", legs, arms, feathers, toy, ring")


YETI_SUBJ = "a big shaggy white yeti with a blue-grey face, huge furry arms and big blue-grey fists"


def p_yeti2(k="yeti"):
    # animate-with-text hardly moved the yeti (take 1): PixMiniMax for both clips
    minimax(k, "base.png", "mmwalk", "the yeti lumbers forward with heavy stomping steps, legs stepping in turn, body "
            "swaying side to side and arms swinging, staying in place", YETI_SUBJ,
            "standing hunched with its long arms hanging down, facing right")
    minimax(k, "base.png", "mmattack", "the yeti scoops up a big white snowball, lifts it high above its head with both "
            "arms, then hurls it forward to the right and its arms swing down, staying in place", YETI_SUBJ,
            "standing hunched with its long arms hanging down, facing right")


WYRM_MAP = {(166, 241, 223): (176, 220, 248), (241, 248, 246): (236, 244, 252), (157, 198, 188): (140, 178, 222),
            (120, 116, 149): (88, 102, 156), (147, 176, 172): (120, 150, 198), (112, 106, 144): (74, 86, 140),
            (140, 163, 164): (108, 138, 186), (20, 122, 75): (60, 170, 240), (164, 227, 29): (210, 250, 255)}


def wyrm_base3():
    """base2 (the good scaled design) recoloured from mint/teal to the frost family blues with navy outlines,
    mode-downscaled to ~82x63 and placed on the 96x72 canvas with head room for rearing."""
    k = "wyrm"
    out = d_of(k) / "base3.png"
    if out.exists():
        return out
    im = load(d_of(k) / "base2.png")
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            p = px[x, y]
            if p[3]:
                c = p[:3]
                px[x, y] = (*WYRM_MAP.get(c, NAVY[:3] if max(c) < 40 else c), 255)
    im = im.crop(im.getbbox())
    im = objects.mode_downscale(im, round(im.width * 0.875), round(im.height * 0.875))
    canvas = Image.new("RGBA", (96, 72))
    canvas.alpha_composite(im, ((96 - im.width) // 2, 70 - im.height))
    canvas.save(out)
    return out


def p_wyrm3(k="wyrm"):
    wyrm_base3()
    minimax(k, "base3.png", "idle3", "the coiled serpent breathes slowly, its raised neck and head sway gently left "
            "and right and its coils swell and settle, staying in place", WYRM_SUBJ,
            "coiled on the ground with its neck and head raised, facing right")
    minimax(k, "base3.png", "attack3", "the serpent rears its head and neck back, then thrusts its head forward to "
            "the right with its jaws opened very wide as if breathing frost, staying in place", WYRM_SUBJ,
            "coiled on the ground with its neck and head raised, facing right")


WRAITH_SUBJ = "a floating hooded frost wraith spirit of ice and mist with a translucent pale cyan robe and icy claws"


def p_wraith2(k="wraith"):
    bf(k, "base2", f"floating hooded frost wraith spirit made of ice and mist, pointed hood with a dark face and two "
       f"glowing cyan eyes, translucent pale cyan tattered robe, two icy clawed hands raised, a wispy curling tail "
       f"instead of legs, {VIEW}", 28, 32, init=d_of(k) / "init2.png", strength=300)
    minimax(k, "base2.png", "mmattack", "the spirit rears back and raises both icy clawed hands high above its hood, "
            "then slashes them down and forward to the right, staying in place", WRAITH_SUBJ,
            "floating in the air facing right with its clawed hands raised in front")


def paint_charm():
    """Bold 32x32 icon layout: short silver chain loop on top, big round pendant with a white snowflake."""
    im = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(im)
    SIL = [(228, 232, 240), (176, 184, 200), (120, 128, 148)]
    d.arc((9, 1, 23, 15), 200, 340, fill=SIL[1], width=2)                      # chain loop
    for x, y in ((10, 6), (13, 3), (16, 2), (19, 3), (22, 6)):
        d.point((x, y), fill=SIL[0])
    d.rectangle((15, 8, 17, 11), fill=SIL[1])                                   # bail
    d.ellipse((6, 10, 26, 30), fill=SIL[2])                                     # silver rim
    d.ellipse((8, 12, 24, 28), fill=IC1)                                        # pale blue crystal face
    d.ellipse((9, 13, 18, 20), fill=IC0)
    c = (16, 20)
    for dx, dy in ((0, -6), (0, 6), (-5, -3), (5, 3), (-5, 3), (5, -3)):          # snowflake arms
        d.line((c[0], c[1], c[0] + dx, c[1] + dy), fill=(250, 252, 255), width=1)
    d.point(c, fill=(255, 255, 255))
    return outline_img(im)


def p_charm2(k="charm"):
    # take 1 was a thin 10x20 pendant on a long brown cord: unreadable at 16 px
    d = d_of(k)
    if not (d / "init2.png").exists():
        paint_charm().save(d / "init2.png")
    bf(k, "base2", "a pale blue snowflake ice crystal amulet: a round pale blue crystal pendant with a white snowflake "
       "on it, in a silver rim, hanging from a short silver chain loop, game item icon, single object filling the "
       "frame, bold black outline, simple readable shape, SNES Zelda item style", 32, 32, init=d / "init2.png",
       strength=350, direction=None, style="SNES Zelda A Link to the Past style, not neon")


def p_wraith3(k="wraith"):
    # take 3: back to the clean take-1 ghost (base.png) - take 2 was a muddled blob; PixMiniMax for the claws
    minimax(k, "base.png", "mmattack1", "the spirit raises both icy clawed hands high, then slashes them forward to "
            "the right, staying in place", WRAITH_SUBJ, "floating in the air facing right, one clawed hand raised")


PIPES = {"wolf": p_wolf, "yeti": p_yeti, "wraith": p_wraith, "beetle": p_beetle, "wyrm": p_wyrm,
         "cave": p_cave, "charm": p_charm,
         "wolf2": lambda k: p_wolf2(), "wyrm2": lambda k: p_wyrm2(),
         "yeti2": lambda k: p_yeti2(), "decos2": lambda k: gen_decos2(), "terrain13": lambda k: _terrain(13),
         "wyrm3": lambda k: p_wyrm3(), "wraith2": lambda k: p_wraith2(),
         "decos3": lambda k: gen_decos3(), "charm2": lambda k: p_charm2(), "wraith3": lambda k: p_wraith3()}


def _terrain(t):
    import terrain_gen
    terrain_gen.gen_wall(t)
    terrain_gen.gen_water(t)


def gen(keys):
    def run(k):
        try:
            PIPES[k](k)
            print("DONE", k, flush=True)
        except frost_api.Stop as e:
            print("STOPPED", k, e, flush=True)
        except Exception as e:  # keep the other pipelines going
            print("FAIL", k, repr(e)[:400], flush=True)
    ts = [threading.Thread(target=run, args=(k,)) for k in keys]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    t, n = frost_api.spent()
    print(f"ALL DONE; frost batch total so far {t} generations", flush=True)


# ---------------------------------------------------------------- image helpers
def load(p):
    return Image.open(p).convert("RGBA")


def harden(im, thr=110):
    im = im.copy()
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            px[x, y] = (r, g, b, 255) if a >= thr else (0, 0, 0, 0)
    return im


def despeckle(im, min_px=12):
    """Drop detached components smaller than min_px (keeps the biggest one whatever its size)."""
    im = im.copy()
    px = im.load()
    comps = list(objects._components(im.width, im.height, lambda x, y: px[x, y][3] > 0))
    if not comps:
        return im
    big = max(len(c) for c in comps)
    for c in comps:
        if len(c) < min_px and len(c) < big:
            for x, y in c:
                px[x, y] = (0, 0, 0, 0)
    return im


def palette_of(im, n=24):
    c = Counter(p[:3] for p in im.getdata() if p[3])
    return [k for k, _ in c.most_common(n)]


def snap(im, pal):
    im = im.copy()
    px = im.load()
    cache = {}
    for y in range(im.height):
        for x in range(im.width):
            p = px[x, y]
            if p[3]:
                c = p[:3]
                if c not in cache:
                    cache[c] = min(pal, key=lambda q: (q[0] - c[0]) ** 2 * 3 + (q[1] - c[1]) ** 2 * 4 + (q[2] - c[2]) ** 2 * 2)
                px[x, y] = (*cache[c], 255)
    return im


def navy_outline(im, lim=72):
    """Very dark pixels -> the shared dark navy outline colour."""
    im = im.copy()
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a and max(r, g, b) < lim:
                px[x, y] = NAVY
    return im


def tidy(im, pal=None):
    im = despeckle(harden(im))
    if pal:
        im = snap(im, pal)
    return navy_outline(im)


def flip(im):
    return im.transpose(Image.FLIP_LEFT_RIGHT)


def shift(im, dx=0, dy=0):
    out = Image.new("RGBA", im.size)
    out.alpha_composite(im, (dx, dy)) if dx >= 0 and dy >= 0 else out.paste(im, (dx, dy), im)
    return out


def squash(im, rows=1):
    """Lift the upper half by `rows` px (breathing frame), base fixed."""
    bb = im.getbbox()
    mid = (bb[1] + bb[3]) // 2
    out = Image.new("RGBA", im.size)
    out.alpha_composite(im.crop((0, mid, im.width, im.height)), (0, mid))
    up = im.crop((0, 0, im.width, mid))
    out.paste(up, (0, -rows), up)
    seam = im.crop((0, mid, im.width, mid + rows))
    out.paste(seam, (0, mid - rows), seam)
    return out


def ghostly(im, alpha=215):
    out = im.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = px[x, y]
            if a and max(r, g, b) > 70:
                px[x, y] = (r, g, b, min(a, alpha))
    return out


# ---------------------------------------------------------------- packing
SPRITES = {}


def put(name, rows, cell):
    """rows: [(anim, [imgs on one shared canvas], fps)]. Every row's lowest pixel lands 2 px above the cell
    bottom; one x offset for the whole sprite (union bbox centred) so rows do not jump sideways."""
    cw, ch = cell
    allf = [im for _, fr, _ in rows for im in fr]
    bbs = [im.getbbox() for im in allf]
    ux0, ux1 = min(b[0] for b in bbs), max(b[2] for b in bbs)
    if ux1 - ux0 > cw:
        print(f"WARN {name}: union width {ux1 - ux0} > cell {cw}, clipping", flush=True)
    xoff = (cw - (ux1 - ux0)) // 2 - ux0
    cols = max(len(fr) for _, fr, _ in rows)
    sheet = Image.new("RGBA", (cw * cols, ch * len(rows)))
    anims = {}
    for ri, (a, fr, fps) in enumerate(rows):
        bottom = max(im.getbbox()[3] for im in fr)
        yoff = (ch - 2) - bottom
        for fi, im in enumerate(fr):
            if im.getbbox()[1] + yoff < 0:
                print(f"WARN {name}/{a}/{fi}: top clipped by {-(im.getbbox()[1] + yoff)} px", flush=True)
            cellim = Image.new("RGBA", (cw, ch))
            cellim.paste(im, (xoff, yoff), im)
            sheet.paste(cellim, (fi * cw, ri * ch))
        anims[a] = {"row": ri, "frames": len(fr), "fps": fps}
    sheet.save(SHEETS / f"{name}.png")
    SPRITES[name] = {"file": f"{name}.png", "cell": [cw, ch], "anims": anims}
    print("packed", name, cell, {a: (v["frames"], v["fps"]) for a, v in anims.items()}, flush=True)


def save_manifest():
    m = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {"sprites": {}}
    m.setdefault("sprites", {}).update(SPRITES)
    m["sprites"] = dict(sorted(m["sprites"].items()))
    MANIFEST.write_text(json.dumps(m, indent=2))


def frames(key, prefix, pick):
    return [load(d_of(key) / f"{prefix}_{i}.png") for i in pick]


# per-creature build choices (set after looking at the raws)
FLIP = set()  # keys whose raws face west


def prep(key, ims, pal):
    out = [tidy(im, pal) for im in ims]
    return [flip(im) for im in out] if key in FLIP else out


def rescale(im, f):
    """Shrink a whole frame canvas by f (mode downscale, keeps every frame of a clip aligned), re-centred
    bottom-aligned on the original canvas size."""
    sm = objects.mode_downscale(im, round(im.width * f), round(im.height * f))
    out = Image.new("RGBA", im.size)
    out.paste(sm, ((im.width - sm.width) // 2, im.height - sm.height), sm)
    return out


WOLF_F = 0.87


def b_wolf():
    # take 2 (base2 / run2 / attack2): take 1 read as a goat-dog
    k = "wolf"
    base = tidy(load(d_of(k) / "base2.png"))
    pal = palette_of(base)
    run = prep(k, frames(k, "run2", (1, 2, 3, 4)), pal)
    atk = prep(k, frames(k, "attack2", (1, 2, 3, 4)), pal)
    base, run, atk = rescale(base, WOLF_F), [rescale(f, WOLF_F) for f in run], [rescale(f, WOLF_F) for f in atk]
    put("enemy_snow_wolf", [("idle", [base, squash(base)], 3), ("move", run, 10), ("attack", atk, 12)], (32, 26))


YETI_WALK = (2, 4, 6, 8)
# mm frames 5-6 turned the yeti's back to the camera: scoop (3), arms up (4, + snowball overhead),
# throw (7, + snowball leaving to the right), follow-through (8)
YETI_ATK = (3, 4, 7, 8)
YETI_F = 0.88
SNOWBALL_IN = {1: (19, 7, 4), 2: (36, 16, 3)}  # attack frame index -> (cx, cy, r) on the rescaled canvas


def snowball(im, cx, cy, r=3):
    im = im.copy()
    d = ImageDraw.Draw(im)
    d.ellipse((cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1), fill=NAVY)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=SNOWR[1])
    d.ellipse((cx - r, cy - r, cx + r - 2, cy + r - 2), fill=SNOWR[0])
    d.point((cx + r - 1, cy + r - 1), fill=SNOWR[2])
    return im


def b_yeti():
    # moves: PixMiniMax clips (take 1 animate-with-text barely moved)
    k = "yeti"
    walk = [rescale(tidy(f), YETI_F) for f in frames(k, "mmwalk", YETI_WALK)]
    atk = [rescale(tidy(f), YETI_F) for f in frames(k, "mmattack", YETI_ATK)]
    atk = [snowball(f, *SNOWBALL_IN[i]) if i in SNOWBALL_IN else f for i, f in enumerate(atk)]
    put("enemy_yeti", [("move", walk, 6), ("attack", atk, 8)], (40, 44))


def hover(im, dy, sway):
    """Ghost hover frame: whole sprite bobs by dy, the bottom 40 % (wispy tail) sways sideways by `sway`."""
    bb = im.getbbox()
    cut = bb[1] + int((bb[3] - bb[1]) * 0.6)
    out = Image.new("RGBA", im.size)
    top = im.crop((0, 0, im.width, cut))
    bot = im.crop((0, cut, im.width, im.height))
    out.paste(top, (0, dy), top)
    out.paste(bot, (sway, cut + dy), bot)
    return out


WRAITH_ATK = (2, 4, 7, 8)
WRAITH_F = 0.86


def b_wraith():
    # take 3: the clean take-1 ghost (base.png); idle is a code hover (animate-with-text squashed the body),
    # attack is PixMiniMax mmattack1 (claws up, slash, follow-through). Take 2 (base2/mmattack) was a muddled blob.
    k = "wraith"
    base = rescale(tidy(load(d_of(k) / "base.png")), WRAITH_F)
    idle = [hover(base, dy, sw) for dy, sw in ((0, 0), (-1, 1), (-2, 0), (-1, -1))]
    atk = [rescale(tidy(f), WRAITH_F) for f in frames(k, "mmattack1", WRAITH_ATK)]
    put("enemy_frost_wraith", [("idle", [ghostly(f) for f in idle], 6), ("attack", [ghostly(f) for f in atk], 8)], (28, 32))


BEETLE_LEG_TOP = 18  # first row of the legs in frost_beetle/base.png (rows above are the crystal shell)


def b_beetle():
    k = "beetle"
    base = tidy(load(d_of(k) / "base.png"))
    pal = palette_of(base)
    crawl = prep(k, frames(k, "crawl", (1, 2, 3, 4)), pal)
    # hunkered: the shell without legs, dropped to the ground (bitforge 'shell' kept its legs)
    shell = Image.new("RGBA", base.size)
    top = base.crop((0, 0, base.width, BEETLE_LEG_TOP))
    shell.paste(top, (0, 2), top)
    put("enemy_ice_beetle", [("move", crawl, 8), ("shell", [shell, squash(shell)], 2)], (28, 22))


WYRM_IDLE = (0, 2, 4, 6)
WYRM_ATK = (2, 5, 7, 8)


def b_wyrm():
    # take 3: base3 = base2 recoloured + downscaled (wyrm_base3); PixMiniMax idle3 / attack3; burrow in code
    k = "wyrm"
    base = tidy(load(d_of(k) / "base3.png"))
    idle = [tidy(f) for f in frames(k, "idle3", WYRM_IDLE)]
    atk = [tidy(f) for f in frames(k, "attack3", WYRM_ATK)]
    put("enemy_frost_wyrm", [("idle", idle, 5), ("attack", atk, 8), ("burrow", burrow(base), 8)], (96, 72))


SNOWR = [(236, 242, 250, 255), (206, 216, 236, 255), (170, 182, 214, 255), (132, 144, 186, 255)]


def snow_mound(img, cx, base_y, half_w, height):
    """Paint a shaded snow mound (half ellipse) with a navy outline, base on base_y."""
    px = img.load()
    for y in range(base_y - height, base_y + 1):
        t = (base_y - y) / max(1, height)
        w = half_w * math.sqrt(max(0.0, 1 - t * t))
        for x in range(int(cx - w), int(cx + w) + 1):
            if not (0 <= x < img.width and 0 <= y < img.height):
                continue
            u = (x - (cx - w)) / max(1, 2 * w)
            c = SNOWR[0] if t > 0.6 and u < 0.6 else SNOWR[1] if u < 0.55 else SNOWR[2] if u < 0.85 else SNOWR[3]
            if y == base_y:
                c = SNOWR[3]
            px[x, y] = c
    # outline
    src = img.copy().load()
    for y in range(base_y - height - 1, base_y + 2):
        for x in range(int(cx - half_w) - 1, int(cx + half_w) + 2):
            if not (0 <= x < img.width and 0 <= y < img.height) or src[x, y][3]:
                continue
            if any(0 <= x + dx < img.width and 0 <= y + dy < img.height and src[x + dx, y + dy][:3] in
                   [s[:3] for s in SNOWR] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                px[x, y] = NAVY


def burrow(base):
    """4 frames, fully up -> fully under: the wyrm sinks behind a growing snow mound; in the last frame only
    the mound and the icy crest/horn tips poking out of it are left. (The game plays it backwards to emerge.)"""
    bb = base.getbbox()
    ground = bb[3]
    cx = (bb[0] + bb[2]) // 2
    out = [base.copy()]
    # (pixels of the wyrm left above the mound top, mound height, mound half width)
    for show, mh, hw in ((34, 9, 30), (18, 12, 33), (6, 14, 36)):
        f = Image.new("RGBA", base.size)
        top_after = ground - mh - show
        dy = top_after - bb[1]
        body = base.crop((0, 0, base.width, base.height - dy))
        f.paste(body, (0, dy), body)
        px = f.load()
        cut = ground - mh // 2
        for y in range(cut, f.height):
            for x in range(f.width):
                px[x, y] = (0, 0, 0, 0)
        snow_mound(f, cx, ground - 1, hw, mh)
        for j, (ox, oy) in enumerate(((-hw - 4, -2), (hw + 3, -3), (-hw + 6, -mh - 2), (hw - 8, -mh - 1))):
            if mh >= 12 or j < 2:  # scattered snow clods
                for ddx, ddy in ((0, 0), (1, 0), (0, 1), (1, 1)):
                    x, y = cx + ox + ddx, ground - 1 + oy + ddy
                    if 0 <= x < f.width and 0 <= y < f.height and not px[x, y][3]:
                        px[x, y] = SNOWR[1] if ddy == 0 else SNOWR[2]
        out.append(f)
    return out


def add_icicles(im):
    """Hang a row of pale blue icicles from the top edge of the dark cave mouth (the map-objects take put snow
    drips on the mound but no icicles over the opening)."""
    im = im.copy()
    px = im.load()
    W, H = im.size
    dark = lambda x, y: px[x, y][3] and max(px[x, y][:3]) < 70
    # the mouth: the largest dark component in the lower 70 % of the sprite
    comps = list(objects._components(W, H, lambda x, y: y > H * 0.3 and dark(x, y)))
    mouth = max(comps, key=len)
    tops = {}
    for x, y in mouth:
        tops[x] = min(tops.get(x, H), y)
    xs = sorted(tops)
    x0, x1 = xs[0] + 3, xs[-1] - 3
    lens = (5, 3, 6, 4, 3, 5, 4, 6, 3, 5)
    for n, x in enumerate(range(x0, x1 - 1, 3)):
        y0 = tops[x]
        L = lens[n % len(lens)]
        for t in range(L):
            y = y0 + t
            if y >= H:
                break
            if t < L - 2:
                px[x, y] = IC0 + (255,)
                px[x + 1, y] = IC1 + (255,)
            else:
                px[x, y] = IC1 + (255,) if t == L - 2 else (230, 248, 255, 255)
    return im


def b_cave():
    im = objects.clean(Image.open(d_of("cave") / "base.png"))
    im = im.crop(im.getbbox())
    cw, ch = 96, 72
    f = max(im.width / cw, im.height / (ch - 2), 1.0)
    if abs(f - round(f)) < 0.08:
        f = round(f)
        im = im.resize((max(1, round(im.width / f)), max(1, round(im.height / f))), Image.NEAREST)
    else:
        im = objects.mode_downscale(im, max(1, round(im.width / f)), max(1, round(im.height / f)))
    im = add_icicles(despeckle(im.crop(im.getbbox()), 12))
    cell = Image.new("RGBA", (cw, ch))
    cell.alpha_composite(im, ((cw - im.width) // 2, ch - 2 - im.height))
    cell.save(SHEETS / "obj_cave_frost.png")
    SPRITES["obj_cave_frost"] = {"file": "obj_cave_frost.png", "cell": [cw, ch],
                                 "anims": {"idle": {"row": 0, "frames": 1, "fps": 4}}}
    print("packed obj_cave_frost", im.size)


def silver(im):
    """The chain came out as a brown cord: brown/orange pixels -> silver greys by value."""
    import colorsys
    im = im.copy()
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a:
                h, s_, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
                if (h < 0.12 or h > 0.9) and s_ > 0.15:
                    g2 = int(70 + v * 170)
                    px[x, y] = (g2, g2, min(255, g2 + 12), a)
    return im


def b_charm():
    import itempack
    # take 2 (base2, bitforge from a painted bold layout); take 1 was a thin pendant on a brown cord
    im = itempack.cellify(itempack.shrink(load(d_of("charm") / "base2.png")))
    im.save(SHEETS / "frost_items.png")
    SPRITES["frost_items"] = {"file": "frost_items.png", "cell": [16, 16],
                              "anims": {"charm": {"row": 0, "frames": 1, "fps": 1}}}
    print("packed frost_items")


BUILDS = {"wolf": b_wolf, "yeti": b_yeti, "wraith": b_wraith, "beetle": b_beetle, "wyrm": b_wyrm,
          "cave": b_cave, "charm": b_charm}


def build(keys):
    for k in keys or BUILDS:
        try:
            BUILDS[k]()
        except Exception as e:
            print("BUILD FAIL", k, repr(e)[:300])
    save_manifest()


# ---------------------------------------------------------------- preview
def preview():
    m = json.loads(MANIFEST.read_text())["sprites"]
    mm = json.loads((SHEETS / "manifest.json").read_text())["sprites"]
    mcw, mch = mm["mage_ice"]["cell"]
    mage = Image.open(SHEETS / "mage_ice.png").convert("RGBA").crop((0, 0, mcw, mch))
    snow = Image.open(SHEETS / "terrain" / "theme12_wall.png").convert("RGBA").crop((0, 0, 24, 24)) \
        if (SHEETS / "terrain" / "theme12_wall.png").exists() else None
    tiles = []
    for name, e in m.items():
        sh = Image.open(SHEETS / e["file"]).convert("RGBA")
        cw, ch = e["cell"]
        rows = sorted(e["anims"].items(), key=lambda kv: kv[1]["row"])
        cols = max(v["frames"] for _, v in rows)
        lab = 84
        h = max(len(rows) * (ch + 4), mch + 4)
        W = lab + cols * (cw + 4) + mcw + 8
        t = objects.checker(W, h + 4, 4)
        if snow:  # snow floor behind the frames (the real backdrop)
            for yy in range(0, h + 4, 24):
                for xx in range(lab, W, 24):
                    t.alpha_composite(snow, (xx, yy))
        d = ImageDraw.Draw(t)
        for ri, (a, v) in enumerate(rows):
            y = 2 + ri * (ch + 4)
            for fi in range(v["frames"]):
                fr = sh.crop((fi * cw, v["row"] * ch, (fi + 1) * cw, (v["row"] + 1) * ch))
                d.rectangle([lab + fi * (cw + 4) - 1, y - 1, lab + fi * (cw + 4) + cw, y + ch], outline=(255, 90, 90, 255))
                t.alpha_composite(fr, (lab + fi * (cw + 4), y))
            d.rectangle([0, y, lab - 4, y + 9], fill=(32, 32, 40, 255))
            d.text((1, y - 1), f"{a[:10]} {v['frames']}@{v['fps']}", fill=(240, 240, 240, 255))
        t.alpha_composite(mage, (W - mcw - 4, 2 + max(0, ch - mch)))
        t = t.resize((t.width * 2, t.height * 2), Image.NEAREST)
        tiles.append((f"{name} cell {cw}x{ch}", t))
    import subprocess
    from build_terrain import wall_dir, water_dir
    for t in (12, 13):
        for kind, dd in (("wall", wall_dir(t)), ("water", water_dir(t))):
            if (dd / "tileset.json").exists():
                p = dd / "demo24.png"
                subprocess.run([sys.executable, str(ART / "tools" / "wang_demo.py"), str(dd), str(p), "24", "2"],
                               check=True, capture_output=True)
                tiles.append((f"theme{t} {kind} (wang demo, 24px x2)", Image.open(p).convert("RGBA")))
        decos = sorted((SHEETS / "terrain").glob(f"theme{t}_deco_*.png"))
        if decos:
            strip = Image.new("RGBA", (len(decos) * 56, 52), (70, 70, 80, 255))
            for i, p in enumerate(decos):
                bg = Image.new("RGBA", (24, 24))
                if snow and t == 12:
                    bg.alpha_composite(snow)
                elif (SHEETS / "terrain" / "theme13_wall.png").exists():
                    bg.alpha_composite(Image.open(SHEETS / "terrain" / "theme13_wall.png").convert("RGBA").crop((0, 0, 24, 24)))
                bg.alpha_composite(Image.open(p).convert("RGBA"))
                strip.alpha_composite(bg.resize((48, 48), Image.NEAREST), (i * 56 + 4, 2))
            tiles.append((f"theme{t} decos " + " ".join(p.stem.split("_deco_")[1] for p in decos), strip))
    WMAX = 1700
    x = y = rowh = 0
    pos = []
    for lab_, t in tiles:
        if x and x + t.width > WMAX:
            x, y, rowh = 0, y + rowh + 22, 0
        pos.append((lab_, t, x, y))
        x += t.width + 12
        rowh = max(rowh, t.height)
    out = Image.new("RGBA", (WMAX, y + rowh + 22), (32, 32, 40, 255))
    d = ImageDraw.Draw(out)
    for lab_, t, x, y in pos:
        d.text((x + 2, y + 2), lab_, fill=(255, 230, 140, 255))
        out.alpha_composite(t, (x, y + 16))
    out.save(GEN / "preview_frost.png")
    print("wrote", GEN / "preview_frost.png", out.size)


def raws(key):
    """Contact sheet of every raw png of one key at 4x (for review)."""
    fs = sorted(p for p in d_of(key).glob("*.png") if not p.name.startswith("_"))
    ims = [(p.stem, load(p)) for p in fs]
    z = 4 if max(i.width for _, i in ims) <= 48 else 2
    cw = max(i.width for _, i in ims) * z + 8
    chh = max(i.height for _, i in ims) * z + 18
    cols = 6
    out = Image.new("RGBA", (cw * cols, chh * ((len(ims) + cols - 1) // cols)), (60, 64, 80, 255))
    d = ImageDraw.Draw(out)
    for i, (n, im) in enumerate(ims):
        x, y = (i % cols) * cw, (i // cols) * chh
        d.text((x + 2, y + 2), n, fill=(255, 255, 255, 255))
        out.alpha_composite(im.resize((im.width * z, im.height * z), Image.NEAREST), (x + 4, y + 14))
    out.save(d_of(key) / "_raws.png")
    print("wrote", d_of(key) / "_raws.png")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "init":
        init()
    elif a[0] == "gen":
        gen(a[1:])
    elif a[0] == "build":
        build(a[1:])
    elif a[0] == "preview":
        preview()
    elif a[0] == "raws":
        for k in a[1:]:
            raws(k)
    elif a[0] == "decos2":
        gen_decos2()
    elif a[0] == "spent":
        t, n = frost_api.spent()
        print(f"frost batch: {t} generations over {n} charged calls")
