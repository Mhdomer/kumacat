import argparse
import json
import math
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

V4_DIR = Path("/mnt/data/Projects/kumacat")
V5_DIR = Path("/mnt/data/Projects/community-plugins/kumacat")
FONT_FILENAME = "kumacat-v5.ttf"
FONT_FAMILY = "KumaCatV5"
OUT_FONT = V5_DIR / "fonts" / FONT_FILENAME
OUT_LUAU = V5_DIR / "runners_data.luau"
DEFAULT_PREVIEW_PATH = V4_DIR / "out" / "zzz_ttf_smoke.png"


def make_cartoon_z_contour(cx: float, cy: float, size: float, angle_deg: float):
    # Bold cartoon Z polygon, CW winding in y-up coordinates for TrueType outer contour.
    # 0.28 bar thickness stays >= 1px even at small bar font sizes (16px-24px).
    pts = [
        (-0.44,  0.48),
        ( 0.46,  0.48),
        ( 0.46,  0.20),
        (-0.04, -0.20),
        ( 0.46, -0.20),
        ( 0.46, -0.48),
        (-0.46, -0.48),
        (-0.46, -0.20),
        ( 0.04,  0.20),
        (-0.44,  0.20),
    ]
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    return [
        (int(round(cx + (x * ca - y * sa) * size)), int(round(cy + (x * sa + y * ca) * size)))
        for x, y in pts
    ]


def build_zzz_frames(num_frames: int = 8, box_w: int = 640, box_h: int = 840, y_offset: int = 10):
    # 3 staggered bold Z letters rising diagonally up-and-right with crisp air gap
    # between letters at 16px-24px bar sizes and all 3 Zs visible on every frame.
    # Advancing phase by 1/(3*num_frames) per frame gives a seamless 8-frame loop.
    frames = []
    for f in range(num_frames):
        contours = []
        for k in range(3):
            t = (f / float(3 * num_frames) + k / 3.0) % 1.0
            y_up = y_offset + (0.09 + t * 0.80) * box_h
            x_pos = (0.14 + t * 0.68 + 0.04 * math.sin(t * 2.0 * math.pi)) * box_w
            if t < 0.72:
                scale = 0.145 + (t / 0.72) * 0.155
            else:
                scale = 0.30 - ((t - 0.72) / 0.28) * 0.145
            angle = -10.0 + 18.0 * math.sin(t * math.pi)
            contours.append(make_cartoon_z_contour(x_pos, y_up, scale * box_h, angle))
        frames.append((contours, box_w))
    return frames


def contours_xmin(contours) -> int:
    if not contours:
        return 0
    return min(pt[0] for c in contours for pt in c)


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
    parser = argparse.ArgumentParser(description="Compile KumaCat font and Luau runner catalog.")
    parser.add_argument(
        "--preview",
        type=Path,
        default=DEFAULT_PREVIEW_PATH,
        help="Output path for the 8-frame zZz smoke preview PNG.",
    )
    args = parser.parse_args()

    meta = json.loads((V4_DIR / "runners.json").read_text(encoding="utf-8"))
    runners = [r for r in meta["runners"] if r["id"] != "pixel-cat"]

    # Include 'H' (height 850) so Noctalia's Pango cap-height measurement centers
    # y=[25,825] runners symmetrically in TextFixedHeight mode, and U+200B zero-width
    # space so two-codepoint labels opt out of single-PUA tight-ink re-centering.
    glyph_order = [".notdef", "H", "zwsp"]
    cmap = {0x0048: "H", 0x200B: "zwsp"}
    glyphs_contours = {
        "H": [[(0, 0), (0, 850), (500, 850), (500, 0)]],
        "zwsp": [],
    }
    metrics = {".notdef": (500, 0), "H": (500, 0), "zwsp": (0, 0)}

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
        tags = r.get("tags") or []
        src_dir = V4_DIR / "runners" / rid
        first_img = Image.open(src_dir / "frame-0.png")
        aspect = first_img.size[0] / float(first_img.size[1])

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
                metrics[gname] = (adv, contours_xmin(contours))
                frame_cps.append(cp)

            luau_entries.append({
                "id": rid,
                "name": rname,
                "kind": "font",
                "aspect": aspect,
                "tags": tags,
                "frames": frame_cps,
            })
        else:
            dst_dir = v5_runners_dir / rid
            dst_dir.mkdir(parents=True, exist_ok=True)
            frame_paths = []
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
                "tags": tags,
                "frames": frame_paths,
            })

    # Add 8 seamless floating cartoon Zzz vector glyphs
    zzz_cps = []
    for idx, (contours, adv) in enumerate(build_zzz_frames(8)):
        gname = f"sleep_zzz_{idx}"
        cp = next_cp
        next_cp += 1
        glyph_order.append(gname)
        cmap[cp] = gname
        glyphs_contours[gname] = contours
        metrics[gname] = (adv, contours_xmin(contours))
        zzz_cps.append(cp)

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
    fb.setupOS2(
        version=4,
        sTypoAscender=850,
        sTypoDescender=-150,
        usWinAscent=850,
        usWinDescent=150,
        sCapHeight=850,
        sxHeight=500,
    )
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
        tags_str = ", ".join(f'"{t}"' for t in e["tags"])
        if e["kind"] == "font":
            frames_str = ", ".join(f'"{utf8_escape(cp)}"' for cp in e["frames"])
            lines.append("  {")
            lines.append(f'    id = "{e["id"]}",')
            lines.append(f'    name = "{escaped_name}",')
            lines.append('    kind = "font",')
            lines.append(f'    aspect = {e["aspect"]:.4f},')
            lines.append(f"    tags = {{ {tags_str} }},")
            lines.append(f"    frames = {{ {frames_str} }},")
            lines.append("  },")
        else:
            frames_str = ", ".join(f'"{p}"' for p in e["frames"])
            lines.append("  {")
            lines.append(f'    id = "{e["id"]}",')
            lines.append(f'    name = "{escaped_name}",')
            lines.append('    kind = "sprite",')
            lines.append(f'    aspect = {e["aspect"]:.4f},')
            lines.append(f"    tags = {{ {tags_str} }},")
            lines.append(f"    frames = {{ {frames_str} }},")
            lines.append("  },")
    lines.append("}")
    lines.append("")
    lines.append("local BY_ID = {}")
    lines.append("for _, runner in ipairs(RUNNERS) do")
    lines.append("  BY_ID[runner.id] = runner")
    lines.append("end")
    lines.append("")
    zzz_str = ", ".join(f'"{utf8_escape(cp)}"' for cp in zzz_cps)
    lines.append("return {")
    lines.append("  list = RUNNERS,")
    lines.append("  byId = BY_ID,")
    lines.append(f"  zzzFrames = {{ {zzz_str} }},")
    lines.append("}")
    lines.append("")

    OUT_LUAU.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT_LUAU} ({len(luau_entries)} runners: {font_count} font, {sprite_count} color, {len(zzz_cps)} zzz frames)")

    # Visual smoke preview of the 8 floating Zzz glyphs next to Classic Cat at 24px (bar size) and 36px
    f24 = ImageFont.truetype(str(OUT_FONT), 24)
    f21 = ImageFont.truetype(str(OUT_FONT), 21)
    f36 = ImageFont.truetype(str(OUT_FONT), 36)
    f32 = ImageFont.truetype(str(OUT_FONT), 32)
    classic_cp = next(e["frames"][0] for e in luau_entries if e["id"] == "classic-cat")
    cell_w = 104
    canvas = Image.new("RGBA", (16 + len(zzz_cps) * cell_w, 136), (24, 24, 34, 255))
    draw = ImageDraw.Draw(canvas)
    for i, zcp in enumerate(zzz_cps):
        ox = 12 + i * cell_w
        # Top row: 36px preview
        draw.rectangle([ox - 4, 8, ox + cell_w - 10, 68], outline=(48, 52, 68, 255))
        draw.text((ox + 2, 18), chr(classic_cp), font=f36, fill=(140, 200, 255, 255))
        draw.text((ox + 56, 20), chr(zcp), font=f32, fill=(185, 195, 220, 255))
        # Bottom row: actual 24px bar size
        draw.rectangle([ox - 4, 78, ox + cell_w - 10, 126], outline=(48, 52, 68, 255))
        draw.text((ox + 12, 88), chr(classic_cp), font=f24, fill=(140, 200, 255, 255))
        draw.text((ox + 49, 89), chr(zcp), font=f21, fill=(185, 195, 220, 255))
    args.preview.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(args.preview)
    print(f"Saved zZz font smoke preview to {args.preview}")


if __name__ == "__main__":
    main()
