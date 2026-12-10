"""The bog witch's hat (2026-12-10): PixelLab drew a brown farmer's hat. Repaint it in code on every
cell of sheets/npc_bog_witch.png as a dark purple pointed witch hat with a bent tip; the face, body and
outline stay as they are. The original sheet is kept as reference/npc_bog_witch_v1.png.

python witch_hat.py [out.png]     (default: rewrite sheets/npc_bog_witch.png from the v1 copy)
"""
import colorsys
import shutil
import sys
from pathlib import Path

from PIL import Image

ART = Path(__file__).resolve().parent.parent
SHEET = ART / "sheets" / "npc_bog_witch.png"
KEEP = ART / "reference" / "npc_bog_witch_v1.png"
CW, CH = 20, 32
OUT_C = (20, 14, 24, 255)
RAMP = [(34, 22, 46), (52, 34, 70), (74, 50, 98), (104, 76, 132)]


def is_brown(p):
    r, g, b, a = p
    if not a:
        return False
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return 0.03 < h < 0.14 and s > 0.25 and 0.18 < l < 0.75


def fix_cell(cell, facing, back_view=False):
    px = cell.load()
    bb = cell.getbbox()
    if not bb:
        return cell
    top = bb[1]
    zone = top + 12
    hat = [(x, y) for y in range(top, zone) for x in range(CW) if is_brown(px[x, y])]
    if not hat:
        return cell
    # the brown wooden spoon crosses the hat: its columns carry on below the hat, so leave
    # any column that is still brown well under the hat's middle (outside the crown)
    mid_x = sorted(x for x, _ in hat)[len(hat) // 2]
    spoon = {x for x in range(CW) if abs(x - mid_x) > 3 and sum(1 for y in range(zone - 2, min(CH, zone + 8)) if is_brown(px[x, y])) >= 3}
    hat = [(x, y) for x, y in hat if x not in spoon]
    if back_view:
        # seen from behind the spoon runs up past the hat's right side as a 1-2 px line
        hs = set(hat)

        def run(x, y):
            a = b = x
            while (a - 1, y) in hs:
                a -= 1
            while (b + 1, y) in hs:
                b += 1
            return b - a + 1
        hat = [(x, y) for x, y in hat if not (x > mid_x + 4 and run(x, y) <= 2)]
    # 1. recolour the brown hat purple, keeping its shading
    lums = sorted(sum(px[x, y][:3]) for x, y in hat)
    for x, y in hat:
        v = sum(px[x, y][:3])
        k = min(3, int(4 * lums.index(v) / len(lums)))
        px[x, y] = RAMP[k] + (255,)
    # 2. the crown: find the brim (the widest hat row) and the crown's centre above it
    rows = {}
    for x, y in hat:
        rows.setdefault(y, []).append(x)
    brim = max(rows, key=lambda y: max(rows[y]) - min(rows[y]))
    above = [(x, y) for x, y in hat if y < brim]
    cx = round(sum(x for x, _ in above) / len(above)) if above else (bb[0] + bb[2]) // 2
    base_w = 7
    # clear the old rounded crown above the brim
    for y in range(0, brim):
        for x in range(CW):
            if abs(x - cx) <= 4 and px[x, y][3]:
                px[x, y] = (0, 0, 0, 0)
    # draw a cone from the brim up to row 0, its tip bent toward the back of the head
    h = brim - 1
    back = -facing
    for i, y in enumerate(range(brim - 1, -1, -1)):
        t = i / max(1, h)
        half = max(0.5, (base_w / 2) * (1 - t))
        lean = round(back * 2.5 * t * t)
        x0, x1 = round(cx + lean - half), round(cx + lean + half)
        for x in range(x0, x1 + 1):
            if 0 <= x < CW:
                shade = 1 if x < cx + lean else 2
                if x == x1 and x1 - x0 >= 2:
                    shade = 3
                px[x, y] = RAMP[shade] + (255,)
    # a green band just above the brim
    for x in range(cx - 3, cx + 4):
        if 0 <= x < CW and px[x, brim - 1][3]:
            px[x, brim - 1] = (54, 120, 60, 255)
    # 3. outline the new shape
    src = cell.copy().load()
    for y in range(0, brim + 1):
        for x in range(CW):
            if src[x, y][3]:
                continue
            if any(0 <= x + dx < CW and 0 <= y + dy < CH and src[x + dx, y + dy][3] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                px[x, y] = OUT_C
    return cell


def main(out=None):
    out = Path(out) if out else SHEET
    if not KEEP.exists():
        KEEP.parent.mkdir(exist_ok=True)
        shutil.copy(SHEET, KEEP)
    im = Image.open(KEEP).convert("RGBA")
    # rows: idle down/up/side, walk down/up/side; down/up face front/back (bend the tip right), side faces right (bend it back, to the left)
    facing = {0: -1, 1: -1, 2: 1, 3: -1, 4: -1, 5: 1}
    for r in range(im.height // CH):
        for c in range(im.width // CW):
            box = (c * CW, r * CH, c * CW + CW, r * CH + CH)
            cell = fix_cell(im.crop(box), facing.get(r, -1), back_view=r in (1, 4))
            im.paste(cell, box)
    im.save(out)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
