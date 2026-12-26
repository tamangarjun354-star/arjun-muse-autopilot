#!/usr/bin/env python3
"""Thumbnail maker (v6.3.0): picture + big text drawn with code, never by the AI picture.

    thumbnail.py --image pic.jpg --text "HE SAW THEM" --style lamplight --out thumbnail.jpg

The text, font, colours and side come from the style's "thumbnail" block:
  {"font": "BebasNeue-Regular.ttf", "color": "#F4E9D4", "accent": "#D9B26A",
   "side": "left", "shade": 0.55, "lines": 3, "prompt": "..."}
Output is 1280x720 JPEG under 2 MB. Prints JSON with what it measured, so the check
(text size, contrast, file size) is numbers, not a guess. Contrast rule: 3:1 or more (the WCAG level for large text).
"""
import argparse, json, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "..", "assets", "fonts")
STYLES = os.path.join(HERE, "..", "styles")
W, H = 1280, 720


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def luma(rgb):
    r, g, b = [c / 255 for c in rgb]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luma(a) + 0.05, luma(b) + 0.05))
    return lb / la


def split_lines(text, n):
    words = text.split()
    if len(words) <= n:
        return words if len(words) > 1 else [text]
    # spread words over n lines, longest lines first
    lines, per = [], -(-len(words) // n)
    for i in range(0, len(words), per):
        lines.append(" ".join(words[i:i + per]))
    return lines


def cover(img):
    s = max(W / img.width, H / img.height)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    l, t = (img.width - W) // 2, (img.height - H) // 2
    return img.crop((l, t, l + W, t + H))


def main():
    # first try the style's shade; if the text is hard to read, darken the text side step by step
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--text", required=True)
    ap.add_argument("--style", default="lamplight")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    st = json.load(open(os.path.join(STYLES, a.style + ".json")))
    t = st.get("thumbnail") or {}
    font_file = os.path.join(FONTS, t.get("font", "BebasNeue-Regular.ttf"))
    color = hex_rgb(t.get("color", "#F4E9D4"))
    accent = hex_rgb(t.get("accent", "#D9B26A"))
    side = t.get("side", "left")
    shade = float(os.environ.get("THUMB_SHADE", t.get("shade", 0.55)))
    paper = t.get("paper")  # e.g. "#EFE6D2": a paper panel instead of a dark shade

    base = cover(Image.open(a.image).convert("RGB"))
    text = a.text.strip().upper() if t.get("upper", True) else a.text.strip()
    lines = split_lines(text, int(t.get("lines", 3)))

    # text box: 46% of the width on the chosen side
    box_w, box_h = int(W * 0.46), int(H * 0.80)
    x0 = 60 if side == "left" else W - 60 - box_w
    y0 = (H - box_h) // 2

    # readability: soft dark gradient (or a paper panel) behind the text side
    over = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(over)
    for x in range(W):
        f = (1 - x / (W * 0.62)) if side == "left" else (x - W * 0.38) / (W * 0.62)
        d.line([(x, 0), (x, H)], fill=int(255 * shade * max(0.0, min(1.0, f))))
    if paper:
        panel = Image.new("RGB", (W, H), hex_rgb(paper))
        base = Image.composite(panel, base, over)
    else:
        base = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), base, over)

    # biggest font size that fits the box
    size = 260
    while size > 40:
        font = ImageFont.truetype(font_file, size)
        widths = [font.getbbox(l)[2] - font.getbbox(l)[0] for l in lines]
        line_h = int(size * 1.02)
        if max(widths) <= box_w and line_h * len(lines) + 30 <= box_h:
            break
        size -= 6
    total_h = line_h * len(lines)
    y = y0 + (box_h - total_h) // 2

    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt)
    last = None
    for i, l in enumerate(lines):
        bb = font.getbbox(l)
        lw = bb[2] - bb[0]
        lx = x0 if side == "left" else x0 + box_w - lw
        ly = y + i * line_h - bb[1]
        sd.text((lx + 4, ly + 6), l, font=font, fill=(0, 0, 0, 200))
        td.text((lx, ly), l, font=font, fill=color + (255,))
        last = (lx, y + i * line_h + (bb[3] - bb[1]) + 14, lw)
    shadow = shadow.filter(ImageFilter.GaussianBlur(8))
    out = base.convert("RGBA")
    out = Image.alpha_composite(out, shadow)
    out = Image.alpha_composite(out, txt)
    if last:  # thin accent line under the last line
        ImageDraw.Draw(out).rectangle([last[0], last[1], last[0] + last[2], last[1] + 6], fill=accent + (255,))
    out = out.convert("RGB")

    q = 92
    while True:
        out.save(a.out, "JPEG", quality=q)
        if os.path.getsize(a.out) < 2_000_000 or q <= 60:
            break
        q -= 6

    # measured checks
    behind = base.crop((x0, y, x0 + box_w, y + total_h))
    bg = tuple(int(v) for v in ImageStat.Stat(behind).mean)
    res = {"ok": True, "out": a.out, "lines": lines, "font_px": size,
           "text_height_share": round(total_h / H, 2), "bytes": os.path.getsize(a.out),
           "contrast_vs_background": round(contrast(color, bg), 2)}
    if res["contrast_vs_background"] < 3.0 or res["text_height_share"] < 0.35:
        res["ok"] = False
        res["why"] = "text too small or too little contrast: pick a darker / plainer picture or fewer words"
    res["shade"] = shade
    if not res["ok"] and shade < 0.86 and res["text_height_share"] >= 0.35:
        os.environ["THUMB_SHADE"] = str(round(shade + 0.1, 2))
        return main()
    print(json.dumps(res))
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
