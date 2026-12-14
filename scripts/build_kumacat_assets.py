import json
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

V4_DIR = Path("/mnt/data/Projects/kumacat")
V5_DIR = Path("/mnt/data/Projects/community-plugins/kumacat")
FONT_FILENAME = "kumacat-v3.ttf"
FONT_FAMILY = "KumaCatV3"
OUT_FONT = V5_DIR / "fonts" / FONT_FILENAME
OUT_LUAU = V5_DIR / "runners_data.luau"


def trace_mask_to_contours(img: Image.Image, target_h: int = 800, y_offset: int = 25):
    rgba = img.convert("RGBA")
    w, h = rgba.size
    pixels = rgba.load()

    alphas = [pixels[x, y][3] for y in range(h) for x in range(w)]
    has_transparency = min(alphas) < 250

    solid = [[False] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            r, g, b, a = pixels[x, y]
            if has_transparency:
                solid[y][x] = a >= 128
            else:
                lum = (r + g + b) / 3
                solid[y][x] = lum < 128

    def is_solid(gx: int, gy: int) -> bool:
        if gx < 0 or gx >= w or gy < 0 or gy >= h:
            return False
        return solid[h - 1 - gy][gx]

    edges: dict[tuple[int, int], list[tuple[int, int]]] = {}

    def add_edge(p1: tuple[int, int], p2: tuple[int, int]):
        edges.setdefault(p1, []).append(p2)

    for gy in range(h):
        for gx in range(w):
            if not is_solid(gx, gy):
                continue
            if not is_solid(gx, gy + 1):
                add_edge((gx, gy + 1), (gx + 1, gy + 1))
            if not is_solid(gx + 1, gy):
                add_edge((gx + 1, gy + 1), (gx + 1, gy))
            if not is_solid(gx, gy - 1):
                add_edge((gx + 1, gy), (gx, gy))
            if not is_solid(gx - 1, gy):
                add_edge((gx, gy), (gx, gy + 1))

    contours = []
    while edges:
        start = next(iter(edges))
        nxt = edges[start].pop()
        if not edges[start]:
            del edges[start]

        loop = [start, nxt]
        cur = nxt
        while cur != start:
            candidates = edges[cur]
            if len(candidates) == 1:
                chosen = candidates.pop()
                del edges[cur]
            else:
                prev = loop[-2]
                dx, dy = cur[0] - prev[0], cur[1] - prev[1]
                prefs = [(dy, -dx), (dx, dy), (-dy, dx)]
                chosen_idx = 0
                for pdx, pdy in prefs:
                    target = (cur[0] + pdx, cur[1] + pdy)
                    if target in candidates:
                        chosen_idx = candidates.index(target)
                        break
                chosen = candidates.pop(chosen_idx)
                if not candidates:
                    del edges[cur]
            loop.append(chosen)
            cur = chosen

        loop.pop()

        simplified = []
        n = len(loop)
        for i in range(n):
            p_prev = loop[(i - 1) % n]
            p_curr = loop[i]
            p_next = loop[(i + 1) % n]
            if (p_curr[0] - p_prev[0]) * (p_next[1] - p_curr[1]) != (p_curr[1] - p_prev[1]) * (p_next[0] - p_curr[0]):
                simplified.append(p_curr)
        if len(simplified) >= 3:
            contours.append(simplified)

    scale = target_h / float(h)
    advance_w = int(round(w * scale))

    scaled_contours = []
    for c in contours:
        sc = [(int(round(px * scale)), int(round(py * scale + y_offset))) for px, py in c]
        scaled_contours.append(sc)

    return scaled_contours, advance_w


def utf8_escape(cp: int) -> str:
    return f"\\u{{{cp:X}}}"


def main():
    meta = json.loads((V4_DIR / "runners.json").read_text(encoding="utf-8"))
    runners = [r for r in meta["runners"] if r["id"] != "pixel-cat"]

    glyph_order = [".notdef"]
    cmap = {}
    glyphs_contours = {}
    metrics = {".notdef": (500, 0)}

    next_cp = 0xE000

    v5_runners_dir = V5_DIR / "runners"
    if v5_runners_dir.exists():
        shutil.rmtree(v5_runners_dir)
    v5_runners_dir.mkdir(parents=True, exist_ok=True)

    luau_entries = []

    for r in runners:
        rid = r["id"]
        rname = r["displayName"]
        rtype = r["type"]
        fc = r["frameCount"]
        src_dir = V4_DIR / "runners" / rid

        if rtype == "monochrome":
            frame_cps = []
            for i in range(fc):
                img = Image.open(src_dir / f"frame-{i}.png")
                contours, adv = trace_mask_to_contours(img)
                gname = f"r_{rid.replace('-', '_')}_{i}"
                cp = next_cp
                next_cp += 1
                glyph_order.append(gname)
                cmap[cp] = gname
                glyphs_contours[gname] = contours
                metrics[gname] = (adv, 0)
                frame_cps.append(cp)

            luau_entries.append({
                "id": rid,
                "name": rname,
                "kind": "font",
                "frames": frame_cps,
            })
        else:
            dst_dir = v5_runners_dir / rid
            dst_dir.mkdir(parents=True, exist_ok=True)
            frame_paths = []
            first_img = Image.open(src_dir / "frame-0.png")
            aspect = first_img.size[0] / float(first_img.size[1])
            for i in range(fc):
                src_p = src_dir / f"frame-{i}.png"
                dst_p = dst_dir / f"frame-{i}.png"
                shutil.copy2(src_p, dst_p)
                frame_paths.append(f"runners/{rid}/frame-{i}.png")

            luau_entries.append({
                "id": rid,
                "name": rname,
                "kind": "sprite",
                "aspect": aspect,
                "frames": frame_paths,
            })

    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap(cmap)

    glyf_table = {}
    pen = TTGlyphPen(None)
    glyf_table[".notdef"] = pen.glyph()

    for gname, contours in glyphs_contours.items():
        pen = TTGlyphPen(None)
        for c in contours:
            pen.moveTo(c[0])
            for pt in c[1:]:
                pen.lineTo(pt)
            pen.closePath()
        glyf_table[gname] = pen.glyph()

    fb.setupGlyf(glyf_table)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=850, descent=-150)
    fb.setupNameTable({
        "familyName": FONT_FAMILY,
        "styleName": "Regular",
    })
    fb.setupOS2(sTypoAscender=850, sTypoDescender=-150, usWinAscent=850, usWinDescent=150)
    fb.setupPost()

    OUT_FONT.parent.mkdir(parents=True, exist_ok=True)
    for old_f in OUT_FONT.parent.glob("*.ttf"):
        old_f.unlink()
    for old_f in OUT_FONT.parent.glob("*.otf"):
        old_f.unlink()
    fb.save(str(OUT_FONT))
    print(f"Built {OUT_FONT} ({OUT_FONT.stat().st_size} bytes, {len(glyph_order)} glyphs)")

    font_count = sum(1 for e in luau_entries if e["kind"] == "font")
    sprite_count = sum(1 for e in luau_entries if e["kind"] == "sprite")

    lines = [
        "--!nonstrict",
        f"-- Runner catalog for KumaCat: {font_count} vector-font runners (theme-tinted) and {sprite_count} color sprite packs.",
        "",
        "local RUNNERS = {",
    ]
    for e in luau_entries:
        escaped_name = e["name"].replace("\\", "\\\\").replace('"', '\\"')
        if e["kind"] == "font":
            frames_str = ", ".join(f'"{utf8_escape(cp)}"' for cp in e["frames"])
            lines.append("  {")
            lines.append(f'    id = "{e["id"]}",')
            lines.append(f'    name = "{escaped_name}",')
            lines.append('    kind = "font",')
            lines.append(f"    frames = {{ {frames_str} }},")
            lines.append("  },")
        else:
            frames_str = ", ".join(f'"{p}"' for p in e["frames"])
            lines.append("  {")
            lines.append(f'    id = "{e["id"]}",')
            lines.append(f'    name = "{escaped_name}",')
            lines.append('    kind = "sprite",')
            lines.append(f'    aspect = {e["aspect"]:.4f},')
            lines.append(f"    frames = {{ {frames_str} }},")
            lines.append("  },")
    lines.append("}")
    lines.append("")
    lines.append("local BY_ID = {}")
    lines.append("for _, runner in ipairs(RUNNERS) do")
    lines.append("  BY_ID[runner.id] = runner")
    lines.append("end")
    lines.append("")
    lines.append("return {")
    lines.append("  list = RUNNERS,")
    lines.append("  byId = BY_ID,")
    lines.append("}")
    lines.append("")

    OUT_LUAU.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT_LUAU} ({len(luau_entries)} runners: {font_count} font, {sprite_count} color)")

    # Visual smoke preview of the 8 new monochrome runners
    new_mono_ids = {"alien-wave", "cutting-chai", "dogeza", "formula-car", "penguin", "reindeer-sleigh", "sisyphus", "stick-figure"}
    test_font = ImageFont.truetype(str(OUT_FONT), 36)
    canvas = Image.new("RGBA", (820, 100), (30, 30, 40, 255))
    draw = ImageDraw.Draw(canvas)
    x = 12
    for e in luau_entries:
        if e["id"] in new_mono_ids and e["kind"] == "font":
            ch = chr(e["frames"][0])
            draw.text((x, 26), ch, font=test_font, fill=(140, 200, 255, 255))
            x += 100
    preview_path = Path("/home/mhdomar/.gemini/antigravity/brain/a1a8adb6-a83a-4c5b-898e-e99fc81ff2cb/scratch/new_runners_smoke.png")
    canvas.save(preview_path)
    print(f"Saved new runners preview to {preview_path}")


if __name__ == "__main__":
    main()
