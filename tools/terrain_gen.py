"""Generate terrain tilesets/decos for Elemental Legends themes (uses pixellab.py).

python terrain_gen.py <theme> [wall|water|deco|all]
Skips anything already generated. The water set is chained to the wall set's floor tile
(upper_base_tile_id = wall set's lower terrain id) so the floor is pixel-identical in both.
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ART = Path(__file__).resolve().parent.parent
GEN = ART / "generated"
PAL = GEN / "palettes"
STYLE = "SNES Zelda A Link to the Past style"
WATER_BLUE = f"clear calm blue water with gentle wave highlights, {STYLE} water, not neon"
LAVA = f"glowing molten orange lava with bright yellow hot spots and darker red crust swirls, {STYLE} lava"

THEMES = {
    0: dict(name="GREENWOOD", short="greenwood",
            floor="rich medium green grass field with scattered short darker green grass tufts, gentle shading, SNES Zelda A Link to the Past overworld grass, not pale, not neon",
            wall="thick forest of large round tree crowns seen from directly above, big fluffy leaf clusters, bright green highlights on top, darker green shading underneath, SNES Zelda A Link to the Past trees",
            wall_tr="tree crown shadow falling on the grass",
            water="clear calm blue pond water with gentle wave highlights, SNES Zelda A Link to the Past water, not neon",
            water_tr="grassy bank edge with a thin darker shoreline",
            decos={"tree": "single round leafy green tree with short brown trunk, SNES Zelda A Link to the Past style overworld tree, muted rich greens",
                   "bush": "small round green leafy bush, SNES Zelda A Link to the Past style liftable bush, muted rich greens",
                   "flowers": "small patch of white and yellow and red flowers with a few green leaves, SNES Zelda A Link to the Past style flowers"}),
    1: dict(name="OLD CRYPT", short="crypt",
            floor=f"overgrown graveyard ground, packed brown dirt with scattered grey cobblestones and small patches of dull green moss, gentle shading, {STYLE}, not neon",
            wall=f"crumbling grey stone wall seen from above, thick top of rough stacked grey stone blocks with cracks and a little moss, {STYLE}",
            wall_tr="dark shadow at the base of the stone wall",
            water=WATER_BLUE, water_tr="muddy stone-lined bank edge",
            decos={"tombstone": f"single weathered grey rounded tombstone with a crack, {STYLE} graveyard, muted colors",
                   "deadtree": f"small leafless dead tree with twisted grey-brown branches, {STYLE}, muted colors",
                   "cross": f"single old grey stone cross grave marker with moss at the base, {STYLE}, muted colors"}),
    2: dict(name="MIREFEN", short="mirefen",
            floor=f"murky swamp ground, dark olive-brown mud with patches of dull green moss and small puddle spots, gentle shading, {STYLE}, not neon",
            wall=f"raised mass of big round grey stone boulders heavily covered in bright green moss, seen from above, strong light tops and dark shadowed gaps between boulders, clearly lighter than the mud ground, {STYLE}",
            wall_tr="damp dark shadow around the mossy boulders",
            water=f"dark murky green-brown swamp water, clearly liquid, with pale green reflection ripples and a few floating lily pads, {STYLE}, not neon",
            water_tr="muddy mossy swamp bank",
            decos={"reeds": f"clump of tall swamp reeds and cattails, olive green and brown, {STYLE}, muted colors",
                   "mushrooms": f"cluster of three toadstool mushrooms with round red-brown caps with pale spots and short cream stems, {STYLE}, muted colors",
                   "stump": f"rotting dead tree stump with moss, dark brown wood, {STYLE}, muted colors"}),
    3: dict(name="EMBERPEAK", short="emberpeak",
            floor=f"dark grey volcanic rock ground with a few thin faint glowing orange cracks, gentle shading, {STYLE}, not neon",
            wall=f"raised jagged black basalt rock plateau seen from above, angular dark grey columns with sharp highlights, {STYLE}",
            wall_tr="dark shadow at the foot of the basalt rocks",
            water=LAVA, water_tr="cooling black rock crust edge glowing orange",
            decos={"lavarock": f"single dark volcanic boulder with glowing orange cracks, {STYLE}, muted colors",
                   "obsidian": f"cluster of three jagged black volcanic glass rock shards pointing up from the ground, glossy dark purple highlights, no handle, {STYLE}",
                   "charredtree": f"small burnt charred black dead tree with a few glowing embers, {STYLE}"}),
    4: dict(name="OVERGROWN SHRINE", short="shrine",
            floor=f"dungeon floor of mostly grey square stone flagstones with small tufts of green moss in the cracks, simple and calm, gentle shading, {STYLE} dungeon, not neon",
            wall=f"raised wall top of big light grey stone bricks overgrown with leafy green ivy vines, bright leaf highlights, seen from above, {STYLE} dungeon",
            wall_tr="dark shadow at the base of the vine-covered wall",
            water=WATER_BLUE, water_tr="stone pool edge with moss"),
    5: dict(name="UNDERGROUND CRYPT", short="undercrypt",
            floor=f"dungeon floor of dark grey square stone flagstones with thin dark mortar lines, gentle shading, {STYLE} dungeon, not neon",
            wall=f"raised dungeon wall of grey stone bricks seen from above, thick solid brick wall top, {STYLE} dungeon",
            wall_tr="dark shadow at the base of the brick wall",
            water=WATER_BLUE, water_tr="grey stone pool edge"),
    6: dict(name="RUINED CASTLE", short="castle",
            floor=f"castle dungeon floor of worn tan and light brown stone tiles with small cracks, gentle shading, {STYLE} dungeon, not neon",
            wall=f"raised castle wall of large sandstone blocks seen from above, warm tan and brown, {STYLE} dungeon",
            wall_tr="dark shadow at the base of the sandstone wall",
            water=WATER_BLUE, water_tr="tan stone moat edge"),
    7: dict(name="DRAGON FORTRESS", short="dragon",
            floor=f"fortress dungeon floor of large simple dark charcoal-red square stone tiles with a few small glowing orange lava cracks, calm, gentle shading, {STYLE} dungeon, not neon",
            wall=f"tall raised fortress wall of charred black bricks with lighter grey-brown brick tops and a strong dark shadow, clearly different from the red floor, seen from above, {STYLE} dungeon",
            wall_tr="dark soot shadow at the base of the charred wall",
            water=LAVA, water_tr="dark red stone edge glowing hot orange"),
    8: dict(name="FORGOTTEN SANCTUARY", short="sanctuary",
            floor=f"sanctuary floor of polished pale blue marble tiles with soft white veins, gentle shading, {STYLE} dungeon, not neon",
            wall=f"raised wall of large blue-grey marble blocks seen from above, smooth carved edges, {STYLE} dungeon",
            wall_tr="soft dark blue shadow at the base of the marble wall",
            water=f"deep clear medium blue water, darker and more saturated than the pale marble, gentle white wave highlights, {STYLE} water, not neon", water_tr="blue marble pool edge"),
    9: dict(name="DARK TOWER", short="darktower",
            floor=f"tower floor of glossy purple-black obsidian tiles with faint violet highlights, gentle shading, {STYLE} dungeon, not neon",
            wall=f"raised tower wall of dark purple stone bricks seen from above, {STYLE} dungeon",
            wall_tr="deep dark shadow at the base of the purple brick wall",
            water=WATER_BLUE, water_tr="obsidian pool edge"),
    # 2026-12-13 FROSTMARCH batch (generated with the guarded frost_api path, see gen_guarded)
    12: dict(name="FROSTMARCH", short="frostmarch",
             floor=f"packed snow field, soft light blue-white snow with lavender-blue shading, gentle wind drift ripples and a few faint footprints, mid-light values, not pure white, gentle shading, {STYLE} overworld snow, not neon",
             wall=f"dense wall of dark green pine tree crowns seen from directly above, pointed fir branches heavily laden with white snow on top, dark blue-green shadows between the trees, clearly darker than the snow ground, {STYLE} snowy forest",
             wall_tr="soft lavender-blue tree shadow falling on the snow",
             water=f"dark deep blue icy lake water with a few small floating white ice floes and subtle ripple highlights, clearly liquid, {STYLE} water, not neon",
             water_tr="snowy lake shore edge with a thin rim of pale ice",
             # snowrock/icecrystal (12) and crystals/bones (13): final takes are bitforge from a painted init
             # (frost.py gen_decos2/gen_decos3); first takes kept in generated/deco_<t>_<n>_try1/
             decos={"pine": f"single small snowy pine fir tree, dark green triangular tiers covered with white snow on top, short brown trunk, {STYLE}, muted rich colors",
                    "snowrock": "single rounded grey granite boulder with a thick white snow cap on top, grey rock clearly visible on the lower half, simple clean shape, SNES Zelda A Link to the Past style, muted colors",
                    "icecrystal": "small cluster of three sharp pointed pale blue ice crystal shards poking up out of a small snow mound, faceted, SNES Zelda A Link to the Past style"}),
    # take 1 (tiles_13_rimewater_*_try1) came out inverted: plain mid-blue floor and a dark tiled wall
    13: dict(name="RIMEWATER CAVERN", short="rimewater",
             floor=f"ice cave dungeon floor of dark slate blue-grey stone flagstones with white frost in the cracks and a few patches of smooth glassy pale blue ice, calm, gentle shading, {STYLE} dungeon, not neon",
             wall=f"raised wall of big rounded chunks of thick translucent pale blue glacier ice seen from above, bright white-blue highlights on top, darker blue cracks between the ice chunks, clearly much brighter than the dark stone floor, {STYLE} ice cave",
             wall_tr="dark blue shadow and frost at the foot of the ice wall",
             water=f"dark freezing blue-black still water, deep and cold, faint pale blue ripple highlights, clearly liquid, {STYLE} water, not neon",
             water_tr="frosted stone pool edge with a thin rim of ice",
             decos={"icicle": f"single pale blue ice stalagmite, a pointed cone of translucent ice rising from the floor, a few small ice chips at its base, {STYLE}",
                    "crystals": "big cluster of five tall sharp pointed pale blue and white ice crystal shards growing up from a dark rock, faceted, SNES Zelda A Link to the Past style",
                    "bones": "frozen animal bones lying on the ground: a white ribcage, a long leg bone and a small horned animal skull with dark eye sockets, half buried in pale blue frost, SNES Zelda A Link to the Past style, muted colors"}),
}
GUARDED = (12, 13)
THEMES[12]["postprocess"] = {
    "wall": "snow tones pulled down to mid-light lavender-blue so white sprites read on it (terrain_gen.finalize)",
    "water": "same snow recolour as the wall set (floor stays identical), after tools/floorswap.py"}


def _snow_tone(c):
    """Theme 12: PixelLab's snow came out near-white (231,231,246); scale bright low-saturation pixels so the
    base snow lands on (200,208,232)."""
    import colorsys
    r, g, b = c
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    if v > 0.7 and s < 0.3:
        return (round(r * 0.866), round(g * 0.9), round(b * 0.943))
    return c


TONE = {12: _snow_tone}


def finalize(t):
    """Recolour the wall set and the floor-swapped water set of theme t into *_final dirs (same colour map
    for both, so wall index 0 and water index 15 stay the identical floor tile)."""
    import shutil
    from PIL import Image
    fn = TONE[t]
    for src in (tdir(t, "wall"), tdir(t, "water").with_name(tdir(t, "water").name + "_fixed")):
        kind = "wall" if src.name.endswith("_wall") else "water"
        dst = tdir(t, kind).with_name(tdir(t, kind).name + "_final")
        if dst.exists():
            shutil.rmtree(dst)
        dst.mkdir(parents=True)
        shutil.copy(src / "tileset.json", dst / "tileset.json")
        for f in src.glob("tileset_tiles_*_image.png"):
            im = Image.open(f).convert("RGBA")
            px = im.load()
            for y in range(im.height):
                for x in range(im.width):
                    p = px[x, y]
                    if p[3]:
                        px[x, y] = (*fn(p[:3]), p[3])
            im.save(dst / f.name)
        print("finalized", dst.name)
NEG = "neon colors, background, ground, grass floor, text, frame"


def run(*args):
    print(">>", " ".join(str(a) for a in args[:3]), flush=True)
    subprocess.run([sys.executable, str(ART / "tools" / "pixellab.py"), *map(str, args)], check=True)


def tdir(t, kind):
    return GEN / f"tiles_{t}_{THEMES[t]['short']}_{kind}"


def gen_guarded(t, kind):
    """Themes 12+: same requests as pixellab.py tileset/image, but via frost_api (balance check, 2 slots,
    429 backoff, job resume, frost_usage.log)."""
    import frost_api
    from pixellab import b64img, save_b64, find_b64, find_urls, download
    th = THEMES[t]
    if kind in ("wall", "water"):
        d = tdir(t, kind)
        if (d / "tileset.json").exists():
            return
        if kind == "wall":
            lower, upper, tr, base = th["floor"], th["wall"], th["wall_tr"], {}
        else:
            info = json.loads((tdir(t, "wall") / "tileset.json").read_text())
            lower, upper, tr = th["water"], th["floor"], th["water_tr"]
            base = {"upper_base_tile_id": info["metadata"]["terrain_ids"]["lower"]}
        body = {"lower_description": lower, "upper_description": upper, "transition_description": tr,
                "tile_size": {"width": 32, "height": 32}, "view": "high top-down", "outline": "selective outline",
                "shading": "medium shading", "detail": "medium detail", "transition_size": 0.25,
                "color_image": b64img(PAL / f"theme{t}_{kind}.png"), **base}
        r, j = frost_api.submit(f"terrain theme{t} {kind}", "/create-tileset", body, d / "job.json")
        (d / "create.json").write_text(json.dumps(r, indent=2)[:20000])
        tid = r.get("tileset_id") or r.get("id")
        info = frost_api.call("GET", f"/tilesets/{tid}") if tid else j
        (d / "tileset.json").write_text(json.dumps(info, indent=2))
        for path, url in find_urls(info):
            download(url, d / (path.replace(".", "_") + ".png"))
        for path, img in find_b64(info):
            save_b64(img, d / (path.replace(".", "_") + ".png"))
        (d / "state.json").write_text(json.dumps({"tileset_id": tid, "lower": lower, "upper": upper, **base}, indent=2))
        print("tileset", t, kind, tid, flush=True)
    else:
        for n, desc in th.get("decos", {}).items():
            d = GEN / f"deco_{t}_{n}"
            if (d / "image.png").exists():
                continue
            body = {"description": desc, "image_size": {"width": 32, "height": 32}, "no_background": True,
                    "outline": "single color black outline", "shading": "basic shading", "detail": "low detail",
                    "view": "low top-down", "color_image": b64img(PAL / f"theme{t}_deco.png"), "negative_description": NEG}
            r = frost_api.sync(f"terrain theme{t} deco {n}", "/create-image-bitforge", body)
            save_b64(r["image"], d / "image.png")
            print("saved", d / "image.png", flush=True)


def gen_wall(t):
    if t in GUARDED:
        return gen_guarded(t, "wall")
    th = THEMES[t]
    if not (tdir(t, "wall") / "tileset.json").exists():
        run("tileset", tdir(t, "wall").name, th["floor"], th["wall"], 32, th["wall_tr"], PAL / f"theme{t}_wall.png", "0.25")


def gen_water(t):
    if t in GUARDED:
        gen_guarded(t, "water")
        if (tdir(t, "water") / "tileset.json").exists() and not tdir(t, "water").with_name(tdir(t, "water").name + "_fixed").exists():
            import floorswap
            floorswap.swap(tdir(t, "wall"), tdir(t, "water"))
        return
    th = THEMES[t]
    if (tdir(t, "water") / "tileset.json").exists():
        return
    info = json.loads((tdir(t, "wall") / "tileset.json").read_text())
    floor_id = info["metadata"]["terrain_ids"]["lower"]
    run("tileset", tdir(t, "water").name, th["water"], th["floor"], 32, th["water_tr"], PAL / f"theme{t}_water.png", "0.25", "", floor_id)


def gen_deco(t):
    if t in GUARDED:
        return gen_guarded(t, "deco")
    for n, desc in THEMES[t].get("decos", {}).items():
        d = GEN / f"deco_{t}_{n}"
        if not (d / "image.png").exists():
            run("image", d.name, desc, 32, 32, PAL / f"theme{t}_deco.png", NEG)


if __name__ == "__main__":
    if sys.argv[1] == "finalize":
        finalize(int(sys.argv[2]))
        sys.exit()
    t = int(sys.argv[1])
    what = sys.argv[2] if len(sys.argv) > 2 else "all"
    if what in ("wall", "all"):
        gen_wall(t)
    if what in ("water", "all"):
        gen_water(t)
    if what in ("deco", "all"):
        gen_deco(t)
    for k in ("wall", "water"):
        if (tdir(t, k) / "tileset.json").exists():
            subprocess.run([sys.executable, str(ART / "tools" / "wang_demo.py"), str(tdir(t, k)), str(tdir(t, k) / "demo24.png"), "24", "3"], check=True)
