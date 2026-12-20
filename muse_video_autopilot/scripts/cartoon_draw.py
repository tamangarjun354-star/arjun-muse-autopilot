"""Drawing engine for the `cartoon` style (20 Dec 2026): cut-out characters, icons and 10 looks, all drawn by code.

No AI pictures, no stock, no GPU. A look (THEMES) changes how every line, fill, text and frame is drawn, so one scene can
come out as printed paper, chalk, neon, paper cut-outs, black-and-white comic, blueprint, 1930s film, pixel art, crayon
or a notebook sketch. Needs numpy, Pillow, OpenCV and Cairo (ensure_cairo finds or fetches it).
"""
import colorsys
import ctypes
import math
import os
import random
import subprocess
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ASSETS_DIR, StepError, log  # noqa: E402

TOOLS = Path(os.environ.get("CARTOON_TOOLS") or Path.home() / "workspace" / "video-autopilot" / "tools")
CANVAS_TGZ = "https://github.com/Automattic/node-canvas/releases/download/v3.2.0/canvas-v3.2.0-napi-v7-linux-x64.tar.gz"


def ensure_cairo(force_fetch=False):
    """cairocffi + libcairo: what is installed, else fetched once into the tools folder (kept across restarts)"""
    pylib = TOOLS / "pylib"
    if pylib.exists() and str(pylib) not in sys.path:
        sys.path.insert(0, str(pylib))
    so = TOOLS / "cairo" / "build" / "Release"

    def preload():
        need = ("libz.", "libpng", "libexpat", "libfreetype", "libfontconfig", "libpixman", "libcairo.so")
        left = [so / n for n in sorted(os.listdir(so)) if n.startswith(need)]
        for _ in range(8):              # each library loads once the ones it needs are in
            rest = []
            for p in left:
                try:
                    ctypes.CDLL(str(p))      # private: shared symbols would break Pillow's own font code
                except OSError:
                    rest.append(p)
            if len(rest) == len(left):
                break
            left = rest

    def attempt():
        for m in [m for m in sys.modules if m.startswith("cairocffi")]:
            del sys.modules[m]
        import cairocffi
        return cairocffi
    if so.exists():
        preload()
    if not force_fetch:
        try:
            return attempt()
        except Exception as e:
            log(f"cairo not ready ({type(e).__name__}: {str(e)[:80]}): fetching it")
    try:
        import cffi  # noqa: F401
        import importlib.util
        have = importlib.util.find_spec("cairocffi") is not None
    except ImportError:
        have = False
    if not have:
        pylib.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--target", str(pylib), "cairocffi"],
                           capture_output=True, text=True)
        if r.returncode:
            raise StepError("cartoon_setup", "pip could not install cairocffi: " + r.stderr.strip()[-200:])
        sys.path.insert(0, str(pylib))
    if not so.exists():
        from common import download
        (TOOLS / "cairo").mkdir(parents=True, exist_ok=True)
        tgz = download(CANVAS_TGZ, TOOLS / "cairo" / "canvas.tar.gz", "cartoon_setup")
        subprocess.run(["tar", "xzf", str(tgz), "-C", str(TOOLS / "cairo")], check=True)
    preload()
    try:
        return attempt()
    except Exception as e:
        raise StepError("cartoon_setup", f"Cairo does not load on this computer: {e}", retry=False)


cairo = ensure_cairo()
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

cv2.setNumThreads(1)
WD, HT = 1920, 1080
_scale = cairo.Context.scale
cairo.Context.scale = lambda s, x, y=None: _scale(s, x if abs(x) > 1e-3 else 1e-3,
                                                  (lambda q: q if abs(q) > 1e-3 else 1e-3)(x if y is None else y))

INK, CREAM, CORAL, MUST, TEAL, MINT = "#1d2143", "#f8edd6", "#f0523c", "#f6b92f", "#1f9f8b", "#a8dcc6"
SKY, PINK, LAV, NAVY, WHITE, GREEN = "#8fcbe9", "#f7b8a6", "#b9a9e3", "#2f3c7e", "#fffaf0", "#57b65f"
RED, GRAY, BROWN, TAN, PLUM, OLIVE = "#d8342b", "#9aa0b5", "#b98250", "#d9a873", "#6a3f7d", "#7d8f3a"
FIXED = {INK, CREAM, WHITE, GREEN, RED, GRAY, BROWN, TAN, MUST, "#dca05f", "#e7a35f", "#c98a52", "#8a5a34", "#6fca74", "#e8d3ad", "#ecd2a4"}   # never recoloured: ink, paper, gain / loss, wood, gold, sand


class G:
    T = 0.0
    th = None


# ------------------------------------------------------------------------------------------------ maths
def cl(x, a=0.0, b=1.0): return max(a, min(b, x))
def pr(t, a, b): return cl((t - a) / (b - a)) if b != a else float(t >= a)
def eo(x): return 1 - (1 - x) ** 3
def ei(x): return x ** 3
def eio(x): return x * x * (3 - 2 * x)
def back(x, k=1.9): x -= 1; return x * x * ((k + 1) * x + k) + 1
def lerp(a, b, x): return a + (b - a) * x
def elast(x): return 0 if x <= 0 else 1 if x >= 1 else 2 ** (-9 * x) * math.sin((x * 9 - .75) * 2 * math.pi / 3) + 1
def rgb(h): h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
def mix(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
def lum(c): return .299 * c[0] + .587 * c[1] + .114 * c[2]


# ------------------------------------------------------------------------------------------------ looks
PALETTES = {   # hue turn, saturation, brightness: the same scenes in other colours
    "classic": (0, 1, 1), "sunset": (-.045, 1.08, 1), "ocean": (.50, .85, .98), "candy": (.86, .92, 1.03), "forest": (.16, .78, .93),
    "berry": (.78, .95, .95), "autumn": (.03, .82, .9), "mint": (.36, .72, 1.02), "royal": (.64, .9, .95), "soft": (.0, .62, 1.05)}

THEMES = {
    "paper_print": dict(label="printed paper, ink outlines, dots", mode="ink", boil=7, wob=1, lwk=1, shade="dots", head=["LuckiestGuy-Regular", "Bangers-Regular"], body="Grandstander-ExtraBold"),
    "chalk": dict(label="chalk on a blackboard", mode="dark", base="#26423b", boil=6, wob=1.6, lwk=.82, shade="hatch", head=["PatrickHand-Regular", "Kalam-Bold"], body="PatrickHand-Regular", fa=.22),
    "neon": dict(label="glowing neon at night", mode="dark", base="#0c1030", boil=0, wob=0, lwk=.8, shade=None, head=["Bangers-Regular", "Grandstander-ExtraBold"], body="Grandstander-ExtraBold", fa=.17),
    "papercut": dict(label="layered paper cut-outs, no outlines", mode="cut", boil=0, wob=0, lwk=1, shade=None, head=["Grandstander-ExtraBold", "LuckiestGuy-Regular"], body="Grandstander-ExtraBold"),
    "noir": dict(label="black-and-white comic with one red", mode="noir", boil=5, wob=1, lwk=1.25, shade="dots", head=["Bangers-Regular", "Anton-Regular"], body="Bangers-Regular"),
    "blueprint": dict(label="white lines on blue plan paper", mode="dark", base="#1c4a8f", boil=4, wob=.6, lwk=.7, shade="hatch", head=["SpaceGrotesk", "BebasNeue-Regular"], body="SpaceGrotesk", fa=.13),
    "oldfilm": dict(label="1930s cartoon on scratched film", mode="sepia", boil=12, wob=1.1, lwk=1.35, shade=None, head=["LuckiestGuy-Regular", "Bangers-Regular"], body="Grandstander-ExtraBold", step=12),
    "pixel": dict(label="16-bit pixel game", mode="ink", boil=0, wob=0, lwk=1.35, shade=None, head=["LuckiestGuy-Regular"], body="Grandstander-ExtraBold", step=15),
    "crayon": dict(label="children's crayon book", mode="crayon", boil=5, wob=3.0, lwk=.95, shade="crayon", head=["PatrickHand-Regular", "Kalam-Bold"], body="PatrickHand-Regular"),
    "notebook": dict(label="pen and highlighter in a notebook", mode="note", base="#fbf8ec", boil=5, wob=2.0, lwk=.62, shade="marker", head=["Kalam-Bold", "PatrickHand-Regular"], body="PatrickHand-Regular", fa=.55),
}


def _tile(kind, col):
    n = {"dots": 14, "hatch": 16, "marker": 22, "crayon": 220}[kind]
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, n, n); c = cairo.Context(s)
    if kind == "dots":
        c.set_source_rgba(*col, .30)
        for x, y in ((3.5, 3.5), (10.5, 10.5)):
            c.arc(x, y, 2.5, 0, 7); c.fill()
    elif kind in ("hatch", "marker"):
        c.set_source_rgba(*col, .5 if kind == "hatch" else .28); c.set_line_width(2.2 if kind == "hatch" else 7)
        for k in (-n, 0, n):
            c.move_to(k - 4, n + 4); c.line_to(k + n + 4, -4); c.stroke()
    else:
        m = np.random.default_rng(5).normal(0, 1, (n, n)).astype(np.float32); m = cv2.GaussianBlur(np.pad(m, 8, mode="wrap"), (0, 0), 1.7)[8:-8, 8:-8]
        a = np.clip((m / m.std() - .25) * .55, 0, .75); buf = np.zeros((n, n, 4), np.uint8)
        for i in range(4):
            buf[:, :, i] = (a * 255).astype(np.uint8)
        s = cairo.ImageSurface.create_for_data(bytearray(buf.tobytes()), cairo.FORMAT_ARGB32, n, n, n * 4)
    p = cairo.SurfacePattern(s); p.set_extend(cairo.EXTEND_REPEAT); return p


class Theme:
    def __init__(self, name, palette="classic", seed=0, head=None):
        d = THEMES[name]; self.name, self.d = name, d; self.mode = d["mode"]; self.seed = seed
        self.dh, self.ks, self.kv = PALETTES[palette]
        self.base = rgb(d.get("base", "#000000")); self.cache, self.tiles, self.bgs, self.txts = {}, {}, {}, {}
        self.head = head if head in d["head"] else d["head"][seed % len(d["head"])]; self.body = d["body"]
        self.light = {"chalk": rgb("#f3f0e2"), "neon": rgb("#eaf6ff"), "blueprint": rgb("#eef5ff")}.get(name, rgb("#fffaf0"))
        if name == "chalk":
            self.base = rgb(["#26423b", "#2b2f36", "#2a3550"][seed % 3])
        if name == "blueprint":
            self.base = rgb(["#1c4a8f", "#155a72", "#2a3f86"][seed % 3])
        self.r = np.random.default_rng(seed or 3); self.mkpost()

    def pal(self, h):
        if h in FIXED or not (self.dh or self.ks != 1 or self.kv != 1):
            return rgb(h)
        a, s, v = colorsys.rgb_to_hsv(*rgb(h)); return colorsys.hsv_to_rgb((a + self.dh) % 1, cl(s * self.ks), cl(v * self.kv))

    def col(self, h, role="fill"):
        k = (h, role)
        if k not in self.cache:
            self.cache[k] = self._col(h, role)
        return self.cache[k]

    def _col(self, h, role):
        c = self.pal(h); L = lum(c); m = self.mode
        if m == "dark":
            if role == "raw":
                return self.light if L > .5 else mix(self.base, (0, 0, 0), .35) if L < .3 else c
            if role == "bg":
                return mix(self.base, c, .0 if self.name == "blueprint" else .07 if self.name == "neon" else .035)
            if role == "fill":
                return mix(self.base, c if L > .3 else (0, 0, 0), self.d["fa"] * (.5 if L > .8 and h in (CREAM, WHITE) else 1) if L > .3 else .3)
            if self.name == "blueprint":
                return self.light if h not in (CORAL, RED, MUST) else mix(rgb("#ffd75e" if h == MUST else "#ff8f7a"), self.light, .1)
            if L < .3:
                return self.light
            a, s, v = colorsys.rgb_to_hsv(*c)
            return colorsys.hsv_to_rgb(a, s * (.55 if self.name == "chalk" else 1.0), 1.0) if s > .12 else self.light
        if m == "noir":
            if h in (CORAL, RED):
                return rgb("#c8201f")
            if role == "text" and L > .38:
                return (1, 1, .985)
            g = cl((L - .16) * 1.25) ** (1.0 if role != "bg" else 1.15); g = .05 if L < .2 else g
            return (g, g, g * .985)
        if m == "sepia":
            g = 1.0 if role == "text" and L > .38 else cl((L - .1) * 1.2); return mix(rgb("#1d140c"), rgb("#fff2d6"), g)
        if m == "crayon":
            return rgb("#5a3b2e") if L < .2 else mix(c, (1, 1, 1), .25 if role == "bg" else .08)
        if m == "note":
            if role == "bg":
                return self.base
            if role in ("line", "text"):
                return rgb("#223a8c") if L < .3 or L > .86 else mix(c, (0, 0, 0), .22)
            if role == "raw":
                return (1, 1, 1) if L > .5 else rgb("#223a8c")
            return rgb("#3b56ad") if L < .2 else mix(self.base, c, self.d["fa"])
        if m == "cut" and role == "bg":
            return mix(c, (1, 1, 1), .08)
        return c

    def tile(self, kind, col):
        k = (kind, col)
        if k not in self.tiles:
            self.tiles[k] = _tile(kind, col)
        return self.tiles[k]

    # ---- the whole frame, after drawing
    def mkpost(self):
        n, r = self.name, self.r; yy, xx = np.mgrid[0:HT, 0:WD].astype(np.float32)
        d = np.hypot((xx - 960) / 960, (yy - 540) / 540); four = lambda a: np.repeat(np.clip(a, 0, 255).astype(np.uint8)[:, :, None], 4, 2)
        fine = r.normal(0, 1, (HT, WD)).astype(np.float32)
        blur = lambda q, s: cv2.resize(cv2.GaussianBlur(r.normal(0, 1, (HT // q, WD // q)).astype(np.float32), (0, 0), s), (WD, HT))
        cloud = blur(6, 2); cloud /= cloud.std(); vig = lambda k, a=.62: 1 - k * np.clip(d - a, 0, 1) ** 1.4
        if n == "chalk":
            g = cv2.GaussianBlur(fine, (0, 0), .9); g /= g.std(); self.mul = four(255 * np.clip(.93 + .17 * g, .45, 1)); sm = blur(12, 3); sm /= sm.std()
            self.add = four(np.clip(7 + 4 * sm, 0, 24)); self.vig = four(255 * vig(.35, .7))
        elif n == "neon":
            self.vig = four(255 * vig(.5, .6))
        elif n == "blueprint":
            a = np.zeros((HT, WD), np.float32); a[::40, :] = 14; a[:, ::40] = 14; a[::200, :] = 28; a[:, ::200] = 28; self.add = four(a); self.mul = four(250 + 5 * fine)
        elif n == "oldfilm":
            self.grain = [four(248 + 9 * np.roll(fine, (i * 97, i * 211), (0, 1)) * 1.0) for i in range(4)]; self.vig = four(255 * vig(.6, .62))
        elif n == "notebook":
            a = np.full((HT, WD, 4), 255, np.uint8); a[96::54, :] = (238, 214, 190, 255); a[97::54, :] = (238, 214, 190, 255); a[:, 150:153] = (170, 165, 240, 255)
            self.mul = cv2.multiply(a, four(251 + 3 * cloud + 2 * fine), scale=1 / 255)
        elif n == "crayon":
            self.mul = four((249 + 5 * fine + 2 * cloud) * vig(.08))
        elif n == "papercut":
            g = cv2.GaussianBlur(fine, (0, 0), .8); g /= g.std(); self.mul = four((247 + 4.5 * g + 2 * cloud) * vig(.14))
        elif n == "noir":
            self.mul = four((250 + 5 * fine) * vig(.28, .6))
        elif n != "pixel":
            self.mul = four((251 + fine * 3.4 + cloud * 1.8) * vig(.17))

    def post(self, a):
        n = self.name
        if n == "pixel":
            s = cv2.resize(a, (480, 270), interpolation=cv2.INTER_AREA); s = (s // 17) * 17
            return cv2.resize(s, (WD, HT), interpolation=cv2.INTER_NEAREST)
        if n == "chalk":
            b = np.array([self.base[2] * 255, self.base[1] * 255, self.base[0] * 255, 0], np.float64)
            dust = cv2.multiply(cv2.subtract(a, tuple(b)), self.mul, scale=1 / 255)
            return cv2.multiply(cv2.add(cv2.add(dust, tuple(b)), self.add), self.vig, scale=1 / 255)
        if n == "neon":
            s = cv2.resize(a, (480, 270), interpolation=cv2.INTER_AREA); s = cv2.subtract(s, (46, 42, 40, 0)); g = cv2.addWeighted(cv2.GaussianBlur(s, (0, 0), 3), .8, cv2.GaussianBlur(s, (0, 0), 11), .95, 0)
            return cv2.multiply(cv2.add(a, cv2.resize(g, (WD, HT))), self.vig, scale=1 / 255)
        if n == "blueprint":
            return cv2.multiply(cv2.add(a, self.add), self.mul, scale=1 / 255)
        if n == "oldfilm":
            k = int(G.T * 12); r = random.Random(k); a = cv2.warpAffine(a, np.float32([[1, 0, r.uniform(-2, 2)], [0, 1, r.uniform(-3, 3)]]), (WD, HT), borderMode=cv2.BORDER_REPLICATE)
            a = cv2.multiply(cv2.multiply(a, self.grain[k % 4], scale=r.uniform(.97, 1.03) / 255), self.vig, scale=1 / 255)
            for _ in range(r.randint(0, 2)):
                x = r.randint(0, WD - 1); cv2.line(a, (x, 0), (x + r.randint(-6, 6), HT), (200, 225, 240, 0), 1, cv2.LINE_AA)
            for _ in range(r.randint(0, 4)):
                cv2.circle(a, (r.randint(0, WD), r.randint(0, HT)), r.randint(2, 6), (20, 26, 34, 0), -1, cv2.LINE_AA)
            return a
        return cv2.multiply(a, self.mul, scale=1 / 255)


# ------------------------------------------------------------------------------------------------ primitives
def src(c, col, a=1.0): c.set_source_rgba(col[0], col[1], col[2], a)


def boil(key, n, amp):
    f = G.th.d["boil"]; amp *= G.th.d["wob"]
    if not amp:
        return None
    r = random.Random(zlib.crc32(f"{key}:{int(G.T * f)}".encode())); return [(r.uniform(-amp, amp), r.uniform(-amp, amp)) for _ in range(n)]


def path(c, pts, close=True, smooth=False):
    n = len(pts)
    if not smooth:
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        if close:
            c.close_path()
        return
    g = (lambda i: pts[i % n]) if close else (lambda i: pts[max(0, min(n - 1, i))])
    c.move_to(*pts[0])
    for i in range(n if close else n - 1):
        p0, p1, p2, p3 = g(i - 1), g(i), g(i + 1), g(i + 2)
        c.curve_to(p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6, p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6, *p2)
    if close:
        c.close_path()


def shape(c, pts, fill=None, lw=7, close=True, smooth=False, ht=False, sh=0, key="", amp=1.1, ink=INK, raw=False):
    th = G.th; m = th.mode
    if amp:
        b = boil(key + str(len(pts)), len(pts), amp)
        if b:
            pts = [(p[0] + d[0], p[1] + d[1]) for p, d in zip(pts, b)]
    if m == "cut" and fill and close and (lw or sh):
        for k, al in ((1.0, .13), (.55, .16)) if sh else ((.5, .20),):
            c.save(); c.translate(0 + (sh or 7) * .7 * k, (sh or 7) * 1.3 * k); path(c, pts, close, smooth); src(c, rgb(INK), al); c.fill(); c.restore()
    elif sh and m not in ("dark", "note"):
        c.save(); c.translate(sh, sh * 1.2); path(c, pts, close, smooth); src(c, th.col(INK), .22 if m != "noir" else .9); c.fill(); c.restore()
    path(c, pts, close, smooth)
    if fill:
        src(c, th.col(fill, "raw" if raw else "fill")); c.fill_preserve()
    sd = th.d["shade"]
    if fill and not raw and sd and (ht or (sd in ("crayon", "marker", "hatch") and lw)):
        c.save(); c.clip_preserve()
        if sd == "dots" or (sd == "hatch" and ht):
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]; x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            g = cairo.LinearGradient(x0 + (x1 - x0) * .35, y0 + (y1 - y0) * .3, x1, y1)
            g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(.35, 0, 0, 0, .8); g.add_color_stop_rgba(1, 0, 0, 0, 1)
            c.set_source(th.tile(sd, th.col(INK) if sd == "dots" else th.col(fill, "line"))); c.mask(g)
        elif sd == "marker":
            c.set_source(th.tile(sd, th.col(fill, "line"))); c.paint()
        elif sd == "crayon":
            c.set_source(th.tile(sd, (1, 1, 1))); c.paint_with_alpha(.5)
        c.restore(); c.new_path(); path(c, pts, close, smooth)
    if lw:
        c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_cap(cairo.LINE_CAP_ROUND)
        if m == "cut" and fill and close:
            c.save(); c.clip_preserve(); c.set_line_width(5); src(c, (1, 1, 1), .34); c.stroke(); c.restore(); c.new_path(); return
        lc = ink
        if m == "dark" and fill and ink == INK and not raw:
            lc = fill
        c.set_line_width(max(2.5, lw * th.d["lwk"])); src(c, th.col(lc, "line") if not (raw and m == "dark") else th.base); c.stroke_preserve() if m == "note" else c.stroke()
        if m == "note":                # a second, loose pen line
            c.new_path(); b = boil(key + "b", len(pts), 1.6) or [(0, 0)] * len(pts); path(c, [(p[0] + d[0] + 1, p[1] + d[1] - 1) for p, d in zip(pts, b)], close, smooth)
            c.set_line_width(max(2, lw * .3)); src(c, th.col(lc, "line"), .7); c.stroke()
    else:
        c.new_path()


def rrpts(x, y, w, h, r):
    if r <= 0:
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    o = []
    for cx, cy, a in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for k in range(5):
            t = math.radians(a + k * 22.5); o.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return o


def rect(c, x, y, w, h, fill=None, lw=7, r=0, **k):
    k.setdefault("key", f"r{int(w)}{int(h)}"); shape(c, rrpts(x, y, w, h, r), fill, lw, **k)


def ell(c, x, y, rx, ry=None, fill=None, lw=7, rot=0, **k):
    ry = rx if ry is None else ry; p = []
    for i in range(14):
        a = i * math.tau / 14; u, v = rx * math.cos(a), ry * math.sin(a)
        p.append((x + u * math.cos(rot) - v * math.sin(rot), y + u * math.sin(rot) + v * math.cos(rot)))
    k.setdefault("key", f"e{int(rx)}"); k.setdefault("amp", min(1.1, rx * .06)); shape(c, p, fill, lw, smooth=True, **k)


def line(c, pts, lw=8, col=INK, smooth=False, key="l", amp=1.0): shape(c, pts, None, lw, close=False, smooth=smooth, key=key, ink=col, amp=amp)


def star_pts(x, y, R, r, n=5, rot=-math.pi / 2):
    return [(x + (R if k % 2 == 0 else r) * math.cos(k * math.pi / n + rot), y + (R if k % 2 == 0 else r) * math.sin(k * math.pi / n + rot)) for k in range(2 * n)]


def fillall(c, col): src(c, G.th.col(col, "bg")); c.paint()


def rays(c, x, y, col, n=14, rot=0, R=2400, alpha=1.0):
    k = {"dark": .5, "note": .0}.get(G.th.mode, 1)
    src(c, G.th.col(col, "fill" if G.th.mode == "dark" else "bg"), alpha * k)
    for i in range(n):
        a = rot + i * math.tau / n; c.move_to(x, y); c.line_to(x + R * math.cos(a), y + R * math.sin(a))
        c.line_to(x + R * math.cos(a + math.pi / n), y + R * math.sin(a + math.pi / n)); c.close_path()
    c.fill()


class cam:
    def __init__(s, c, cx=960, cy=540, z=1, rot=0, shake=0): s.c = c; s.a = (cx, cy, z, rot, shake)

    def __enter__(s):
        cx, cy, z, r, k = s.a; c = s.c; c.save(); c.translate(960, 540)
        if k > 0:
            f = G.T * 30; c.translate(k * math.sin(f * 2.3), k * math.cos(f * 3.1))
        c.rotate(r); c.scale(z, z); c.translate(-cx, -cy)

    def __exit__(s, *a): s.c.restore()


def cached(c, key, x, y, w, h, fn):
    """a still background, drawn once per look"""
    B = G.th.bgs
    if key not in B:
        if len(B) > 10:
            B.pop(next(iter(B)))
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); k = cairo.Context(s); T = G.T; G.T = 0; fn(k); G.T = T; B[key] = s
    c.save(); c.set_source_surface(B[key], x, y); c.get_source().set_filter(cairo.FILTER_BILINEAR); c.paint(); c.restore()


# ------------------------------------------------------------------------------------------------ text (Pillow: shapes Hindi right)
FONTS = {}


def font_for(s, role):
    f = G.th.head if role == "head" else "PatrickHand-Regular" if role == "hand" else G.th.body
    if any("\u0900" <= ch <= "\u097f" for ch in s):
        return "Kalam-Bold" if G.th.name in ("chalk", "crayon", "notebook") else "Mukta-ExtraBold"
    if any("\u0400" <= ch <= "\u04ff" for ch in s):
        return "BalsamiqSans-Bold"
    return f


def pil_font(name, px):
    k = (name, px)
    if k not in FONTS:
        p = ASSETS_DIR / "fonts" / (name + ".ttf")
        f = ImageFont.truetype(str(p), px)
        if name in ("SpaceGrotesk", "Montserrat", "Inter", "Oswald", "Caveat"):
            try:
                f.set_variation_by_axes([700])
            except Exception:
                pass
        FONTS[k] = f
    return FONTS[k]


CAPS = ("LuckiestGuy-Regular", "Bangers-Regular", "Anton-Regular", "BebasNeue-Regular")     # their small letters are only other capitals


def text_w(s, size, font="head"):
    f = font_for(s, font); return pil_font(f, 100).getlength(s.upper() if f in CAPS else s) * size / 100


def txt(c, s, x, y, size, font="head", fill=INK, out=0, outc=INK, anchor="c", rot=0, sc=1.0, sh=0, alpha=1.0, maxw=0):
    """one line of text, centred on (x, y); maxw shrinks it to fit"""
    s = str(s)
    if sc <= .02 or not s:
        return
    th = G.th; name = font_for(s, font); s = s.upper() if name in CAPS else s
    if name == "PatrickHand-Regular" or name == "Kalam-Bold":
        size *= 1.14
    if maxw:
        w = pil_font(name, 100).getlength(s) * size / 100
        if w > maxw:
            size *= maxw / w
    m = c.get_matrix(); k = math.hypot(m[0] if not hasattr(m, "xx") else m.xx, m[1] if not hasattr(m, "yx") else m.yx) * sc
    px = int(max(12, min(420, math.ceil(size * k / 14) * 14))); r = px / size
    f_col, o_col = th.col(fill, "text"), th.col(outc, "text")
    if th.mode == "dark":
        if lum(rgb(fill)) < .3:
            f_col = th.light
        o_col = mix(th.base, (0, 0, 0), .45); out = out * .55
    elif th.mode == "noir" and out:
        o_col = (0, 0, 0) if lum(f_col) > .35 else (1, 1, 1)
    elif th.mode == "note":
        o_col = th.base; out = out * .6; sh = 0
    elif th.mode == "sepia" and out and abs(lum(f_col) - lum(o_col)) < .35:
        o_col = th.col(INK) if lum(f_col) > .5 else th.col(WHITE)
    ow = int(round(out * r / 2)); key = (s, name, px, f_col, o_col, ow, bool(sh), int(round(sh * r)))
    if key not in th.txts:
        f = pil_font(name, px); box = f.getbbox(s); H = f.getbbox("H") if not any("\u0900" <= ch <= "\u097f" for ch in s) else box
        so = int(round(sh * r)); pad = ow + so + 6; W_, H_ = box[2] - box[0] + 2 * pad, max(box[3], H[3]) - min(box[1], H[1]) + 2 * pad
        ox, oy = pad - box[0], pad - min(box[1], H[1]); im = np.zeros((H_, W_, 4), np.float32)

        def lay(col, al, dx, stroke):
            nonlocal im
            a = Image.new("L", (W_, H_), 0); ImageDraw.Draw(a).text((ox + dx, oy + dx), s, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
            a = np.asarray(a, np.float32)[:, :, None] / 255 * al; im = im * (1 - a) + np.array([col[2], col[1], col[0], 1], np.float32) * a
        if so:
            lay(th.col(INK), 1.0 if out else .25, so, ow)
        if ow:
            lay(o_col, 1.0, 0, ow)
        lay(f_col, 1.0, 0, 0)
        buf = bytearray((im * 255 + .5).astype(np.uint8).tobytes()); sf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, W_, H_, W_ * 4)
        if len(th.txts) > 260:
            th.txts.clear()
        th.txts[key] = (sf, pad, box[2] - box[0], oy + (H[1] + H[3]) / 2)
    sf, pad, w, mid = th.txts[key]
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(sc / r, sc / r)
    dx = {"c": -pad - w / 2, "l": -pad, "r": -pad - w}[anchor]; c.set_source_surface(sf, dx, -mid); c.get_source().set_filter(cairo.FILTER_BILINEAR)
    c.paint_with_alpha(alpha) if alpha < 1 else c.paint(); c.restore()


def wrap(s, size, maxw, font="head", maxl=4):
    """lines that fit maxw; the size shrinks until there are at most maxl lines"""
    ws = str(s).split()
    while True:
        L, cur = [], ""
        for w in ws:
            t = (cur + " " + w).strip()
            if cur and text_w(t, size, font) > maxw:
                L.append(cur); cur = w
            else:
                cur = t
        L.append(cur)
        if (len(L) <= maxl and all(text_w(l_, size, font) <= maxw for l_ in L)) or size < 22:
            return L, size
        size *= .93


def para(c, s, x, y, size, maxw, font="head", maxl=3, lead=1.12, **k):
    """wrapped text block centred on y"""
    L, size = wrap(s, size, maxw, font, maxl)
    for i, l_ in enumerate(L):
        txt(c, l_, x, y + (i - (len(L) - 1) / 2) * size * lead, size, font, **k)
    return size, len(L)


# ------------------------------------------------------------------------------------------------ small props
def noodle(c, a, b, bend, w, col):
    m = ((a[0] + b[0]) / 2 + bend[0], (a[1] + b[1]) / 2 + bend[1]); th = G.th
    out_, in_ = (th.col(INK, "line"), th.col(col))
    if th.mode == "dark":
        out_ = th.col(col, "line")
    for lw, k in (((w + 12 * th.d["lwk"], out_), (w, in_)) if th.mode != "cut" else ((w + 6, th.col(col)),)):
        c.move_to(*a); c.curve_to(a[0] + (m[0] - a[0]) * .75, a[1] + (m[1] - a[1]) * .75, b[0] + (m[0] - b[0]) * .75, b[1] + (m[1] - b[1]) * .75, *b)
        c.set_line_width(lw); c.set_line_cap(cairo.LINE_CAP_ROUND); src(c, k); c.stroke()


def bill(c, x, y, w=150, h=70, rot=0, s=1.0):
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(s, s); rect(c, -w / 2, -h / 2, w, h, GREEN, 6, 6, key="bl"); ell(c, 0, 0, h * .3, fill="#d4efc9", lw=4); txt(c, "$", 0, 0, h * .45, "body"); c.restore()


def bubble(c, x, y, w, h, tail, s, size, sc=1.0, fill=WHITE, col=INK):
    if sc <= .02:
        return
    c.save(); c.translate(*tail); c.scale(sc, sc); c.translate(-tail[0], -tail[1])
    L, size = wrap(s, size, w - 56, "body", 4); h = max(h, len(L) * size * 1.14 + 56)
    p = rrpts(x - w / 2, y - h / 2, w, h, min(46, h / 2.2)); sg = 1 if tail[1] > y else -1
    bx = cl(tail[0], x - w / 2 + 80, x + w / 2 - 80); tri = [(bx - 34, y + sg * (h / 2 - 6)), tail, (bx + 34, y + sg * (h / 2 - 6))]
    shape(c, p, fill, 7, key="bb", sh=8); shape(c, tri, fill, 7, close=False, key="bt")
    for i, l_ in enumerate(L):
        txt(c, l_, x, y + (i - (len(L) - 1) / 2) * size * 1.14, size, "body", col)
    c.restore()


def stars(c, x, y, r=110, n=5):
    for i in range(n):
        a = G.T * 4 + i * math.tau / n; shape(c, star_pts(x + r * math.cos(a), y + r * .3 * math.sin(a), 20, 9), MUST, 5, key=f"str{i}")


def confetti(c, t, seed=5, n=90):
    r = random.Random(seed)
    for i in range(n):
        x, v, d = r.uniform(0, WD), r.uniform(260, 520), r.uniform(0, .9); u = t - d; y = -40 + v * u + 60 * u * u; sp = r.uniform(-6, 6)
        if u > 0 and y < 1120:
            c.save(); c.translate(x + 30 * math.sin(u * 4 + i), y); c.rotate(u * sp); rect(c, -11, -7, 22, 14, [CORAL, MUST, TEAL, LAV, WHITE][i % 5], 0, amp=0, raw=True); c.restore()


def cloud(c, x, y, s=1.0, col=WHITE):
    for dx, dy, r in ((0, 0, 70), (80, -26, 84), (165, 0, 64)):
        ell(c, x + dx * s, y + dy * s, r * s, r * .72 * s, col, 0, amp=0)


# ------------------------------------------------------------------------------------------------ faces
def blinkf(off=0.0): return ((G.T + off) % 2.9) < .1


def eyes(c, y, dx, rx, ry, look, blink, mood, pr_=13):
    cut = G.th.mode == "cut"
    for sx in (-1, 1):
        x = sx * dx
        if blink:
            line(c, [(x - rx, y), (x, y + 6), (x + rx, y)], 7, smooth=True, key=f"bk{sx}"); continue
        ell(c, x, y, rx, ry, WHITE, 6 if not cut else 1, key=f"ey{sx}", raw=True); p = pr_ * (.6 if mood == "scared" else 1)
        px, py = x + look[0] * (rx - p - 3), y + look[1] * (ry - p - 5); ell(c, px, py, p, p * 1.12, INK, 0, raw=True); ell(c, px + p * .35, py - p * .4, p * .3, None, WHITE, 0, amp=0, raw=True)
        if mood in ("smug", "tired"):
            line(c, [(x - rx, y - 6), (x + rx, y - 6)], 9, key=f"ld{sx}")
    b = {"scared": (-22, 8), "worry": (-14, 6), "angry": (10, -12), "smug": (-4, -8), "puzzled": (-16, -2), "sad": (-16, 8)}.get(mood, (0, 0))
    for sx in (-1, 1):
        k = -14 if (mood == "puzzled" and sx > 0) else 0
        if mood == "happy":
            line(c, [(sx * (dx - rx * .8), y - ry - 12), (sx * dx, y - ry - 24), (sx * (dx + rx * .8), y - ry - 12)], 9, smooth=True, key=f"br{sx}"); continue
        line(c, [(sx * (dx - rx * .8), y - ry - 14 + b[0] + k), (sx * (dx + rx * .8), y - ry - 14 + b[1] + k)], 9, key=f"br{sx}")


def mouth(c, x, y, w, mood, op):
    dark = "#7a1f2b"
    if op > .06 and mood in ("happy", "smug"):
        h = 14 + op * w * .95; a = w * (.72 - .08 * op)
        shape(c, [(x - a, y - 8), (x - a * .5, y - 3), (x, y - 2), (x + a * .5, y - 3), (x + a, y - 8), (x + a * .8, y - 8 + h * .6), (x + a * .42, y - 8 + h * .92), (x, y - 8 + h), (x - a * .42, y - 8 + h * .92), (x - a * .8, y - 8 + h * .6)], dark, 6, smooth=True, key="mj")
        if op > .25:
            ell(c, x, y - 8 + h * .74, a * .42, h * .16, CORAL, 0, key="to")
    elif op > .06:
        h = 10 + op * w * .72; ell(c, x, y + h * .25, w * (.62 - .14 * op), h * .62, dark, 6, key="mo")
        if op > .3:
            ell(c, x, y + h * .52, w * .3, h * .2, CORAL, 0, key="to")
    elif mood == "scared": line(c, [(x - w * .6, y + 6), (x - w * .3, y - 6), (x, y + 6), (x + w * .3, y - 6), (x + w * .6, y + 6)], 7, key="ms")
    elif mood in ("worry", "angry", "sad"): line(c, [(x - w * .5, y + 8), (x, y - 6), (x + w * .5, y + 8)], 7, smooth=True, key="mw")
    elif mood in ("puzzled", "tired"): line(c, [(x - w * .4, y + 2), (x + w * .4, y - 6)], 7, key="mp")
    elif mood == "smug": line(c, [(x - w * .45, y), (x, y + 8), (x + w * .6, y - 12)], 7, smooth=True, key="mg")
    else: line(c, [(x - w * .6, y - 6), (x, y + 14), (x + w * .6, y - 6)], 7, smooth=True, key="mh")


# ------------------------------------------------------------------------------------------------ mascots: any company or thing
HEADS = ("chip", "building", "house", "phone", "tv", "coin", "barrel", "battery", "globe", "bag", "car", "bulb", "paper", "box", "truck", "camera", "burger", "pill", "book", "factory")


def head(c, kind, col, label):
    """the thing itself as a head, centred at (0,-308); the face goes on top. Returns (face dy, label y, label colour)"""
    k = dict(ht=True, sh=9, key="hd")
    if kind == "chip":
        for i in (-1.5, -.5, .5, 1.5):
            rect(c, i * 52 - 12, -444, 24, 30, MUST, 5, 4, key="pt")
            for sx in (-1, 1): rect(c, (114 if sx > 0 else -140), -312 + i * 46 - 11, 26, 22, MUST, 5, 4, key="ps")
        rect(c, -120, -420, 240, 224, col, 8, 34, **k); rect(c, -94, -394, 188, 172, CREAM if G.th.mode == "dark" else col, 0, 24, key="hi"); return 0, -380, CREAM
    if kind == "building":
        rect(c, -120, -400, 240, 206, col, 8, 4, **k); rect(c, -134, -466, 268, 72, WHITE, 8, 8, key="hs")
        for sx in (-1, 1):
            for j in (0, 1): rect(c, sx * 98 - 11, -376 + j * 120, 22, 30, MUST, 4, 2, key="wn")
        return 4, -430, INK
    if kind == "factory":
        for i in (0, 1): rect(c, 30 + i * 46, -500 + i * 22, 32, 130, GRAY, 7, key=f"ch{i}"); ell(c, 46 + i * 46 + 8 * math.sin(G.T * 2 + i), -524 + i * 22 - 10 * ((G.T * .7 + i * .5) % 1), 20, 15, WHITE, 5, key=f"sm{i}")
        shape(c, [(-124, -196), (-124, -400), (-62, -440), (-62, -400), (0, -440), (0, -400), (62, -440), (62, -400), (124, -400), (124, -196)], col, 8, **k); return 6, -366, CREAM
    if kind == "house":
        rect(c, -110, -372, 220, 178, col, 8, 4, **k); rect(c, 52, -476, 34, 70, BROWN, 7, key="chm"); shape(c, [(-142, -366), (0, -482), (142, -366)], CORAL, 8, sh=6, key="rf"); return 6, -394, CREAM
    if kind in ("phone", "battery", "book", "paper"):
        if kind == "battery": rect(c, -40, -470, 80, 40, GRAY, 7, 8, key="bt")
        if kind == "paper":
            shape(c, [(-112, -448), (66, -448), (112, -402), (112, -192), (-112, -192)], WHITE, 8, **k); shape(c, [(66, -448), (66, -402), (112, -402)], GRAY, 6, key="pf")
            return 10, -412, INK
        rect(c, -112, -440, 224, 250, INK if kind == "phone" else col, 8, 30 if kind != "book" else 6, **k)
        if kind == "phone": rect(c, -94, -418, 188, 206, col, 0, 16, key="hi"); rect(c, -26, -432, 52, 9, GRAY, 0, 4, key="sp")
        if kind == "book": rect(c, -112, -440, 30, 250, MUST, 6, key="bs")
        return 6, -396, CREAM
    if kind in ("tv", "box"):
        if kind == "tv":
            for sx in (-1, 1): line(c, [(0, -410), (sx * 60, -480)], 8, key=f"an{sx}"); ell(c, sx * 60, -482, 11, fill=MUST, lw=5)
        else:
            for sx in (-1, 1): shape(c, [(sx * 122, -410), (sx * 176, -456), (sx * 60, -430)], TAN, 7, key=f"f{sx}")
        rect(c, -128, -412, 256, 220, col if kind == "tv" else TAN, 8, 22 if kind == "tv" else 6, **k)
        if kind == "tv": rect(c, -104, -372, 208, 162, SKY, 6, 18, key="hi")
        else: rect(c, -22, -412, 44, 42, "#ecd2a4", 0, key="tp")
        return 6, -392, CREAM if kind == "tv" else INK
    if kind in ("coin", "globe", "bulb"):
        if kind == "bulb": rect(c, -42, -222, 84, 40, GRAY, 7, 8, key="bb")
        ell(c, 0, -318, 130, 128, col if kind != "globe" else SKY, 8, **k)
        if kind == "coin": ell(c, 0, -318, 106, 104, None, 5, key="ci")
        if kind == "globe":
            shape(c, [(-112, -360), (-70, -420), (-20, -424), (-30, -390), (-66, -372), (-74, -340)], GREEN, 5, smooth=True, key="g1"); shape(c, [(40, -428), (100, -380), (120, -330), (92, -340), (64, -384)], GREEN, 5, smooth=True, key="g2"); shape(c, [(-60, -214), (-20, -232), (40, -224), (10, -196)], GREEN, 5, smooth=True, key="g3")
        return -8, -404, INK
    if kind == "barrel":
        shape(c, [(-106, -432), (106, -432), (122, -312), (106, -192), (-106, -192), (-122, -312)], col, 8, smooth=False, **k)
        for y in (-410, -214): line(c, [(-110, y), (110, y)], 8, key=f"bh{y}")
        return 4, -384, CREAM
    if kind == "bag":
        shape(c, [(-40, -430), (40, -430), (64, -396), (128, -270), (104, -196), (0, -186), (-104, -196), (-128, -270), (-64, -396)], col, 8, smooth=True, **k); shape(c, [(-52, -474), (-18, -456), (0, -476), (18, -456), (52, -474), (36, -424), (-36, -424)], col, 7, key="bgt"); line(c, [(-44, -424), (44, -424)], 12, BROWN)
        return 12, -372, CREAM
    if kind in ("car", "truck"):
        if kind == "truck": rect(c, -126, -470, 252, 90, GRAY, 8, 8, key="trt")
        shape(c, [(-92, -440), (92, -440), (118, -352), (-118, -352)], SKY, 8, key="wds"); rect(c, -138, -366, 276, 160, col, 8, 34, **k)
        for sx in (-1, 1): ell(c, sx * 112, -232, 17, fill=MUST, lw=6); rect(c, sx * 104 - 22, -206, 44, 24, INK, 5, 5, key="tyr")
        return 4, -398, INK
    if kind == "camera":
        rect(c, -56, -450, 112, 50, GRAY, 8, 10, key="ct"); rect(c, -136, -412, 272, 216, col, 8, 26, **k); ell(c, 0, -290, 92, 88, SKY, 8, key="cl"); ell(c, 108, -384, 12, fill=CORAL, lw=5); return 4, -392, CREAM
    if kind == "burger":
        shape(c, [(-128, -330), (-110, -420), (0, -454), (110, -420), (128, -330)], MUST, 8, smooth=True, key="hd", ht=True, sh=9); shape(c, [(-134, -226), (134, -226), (112, -188), (-112, -188)], MUST, 8, key="bb2"); shape(c, [(-132, -340), (132, -340), (132, -222), (-132, -222)], TAN, 8, key="bp"); rect(c, -138, -350, 276, 22, GREEN, 6, 8, key="lt")
        return 2, -404, INK
    if kind == "pill":
        rect(c, -116, -440, 232, 250, WHITE, 8, 100, **k); c.save(); c.rectangle(-200, -520, 400, 190); c.clip(); rect(c, -116, -440, 232, 250, col, 8, 100, key="hd"); c.restore(); line(c, [(-116, -330), (116, -330)], 6); return 4, -396, CREAM
    rect(c, -120, -420, 240, 224, col, 8, 34, **k); return 0, -380, CREAM


def mascot(c, x, y, H, s=1.0, mood="happy", op=0.0, look=(0, 0), L=(-110, -110), R=(110, -110), lean=0.0, sq=0.0, step=None, cool=0.0, flip=1, held=None, blink=None):
    """a thing in a suit, feet at (x, y). H = {kind, color, label, suit, tie}"""
    c.save(); c.translate(x, y); c.scale(s * flip * (1 + sq * .5), s * (1 - sq)); c.rotate(lean)
    for sx in (-1, 1):
        ph = (step + (0 if sx > 0 else math.pi)) if step is not None else 0; k = math.sin(ph) if step is not None else 0
        fx, fy = sx * 34 + k * 46, -max(0, math.cos(ph)) * 26 if step is not None else 0
        line(c, [(sx * 28, -80), (fx, fy - 12)], 18, key=f"lg{sx}"); shape(c, [(fx - 20, fy - 22), (fx + 12, fy - 22), (fx + 40, fy - 4), (fx + 38, fy + 4), (fx - 22, fy + 4)], H.get("shoe", CORAL), 6, key=f"sh{sx}")
    suit = H.get("suit", NAVY)
    shape(c, [(-62, -190), (62, -190), (78, -66), (-78, -66)], suit, 7, ht=True, sh=8, key="bd"); shape(c, [(-28, -190), (28, -190), (0, -110)], WHITE, 5, key="st"); shape(c, [(-11, -184), (11, -184), (14, -120), (0, -100), (-14, -120)], H.get("tie", CORAL), 4, key="ti")
    if held: held(c, "back")
    dy, ly, lc = head(c, H["kind"], H.get("color", TEAL), H.get("label", ""))
    if H.get("label"):
        c.save()
        if flip < 0: c.scale(-1, 1)
        txt(c, H["label"], 0, ly, 28, "body", lc, maxw=176); c.restore()
    eyes(c, -288 + dy, 44, 31, 36, look, blinkf() if blink is None else blink, mood); mouth(c, 0, -226 + dy, 44, mood, op)
    if cool > 0:
        yy = -288 + dy - (1 - cool) * 260
        for sx in (-1, 1): shape(c, [(sx * 6, yy - 26), (sx * 88, yy - 30), (sx * 82, yy + 22), (sx * 26, yy + 26)], INK, 6, key=f"sg{sx}"); line(c, [(sx * 30, yy - 14), (sx * 46, yy + 6)], 6, WHITE)
        line(c, [(-98, yy - 22), (98, yy - 22)], 10)
    for sx, h in ((-1, L), (1, R)):
        noodle(c, (sx * 64, -168), h, (sx * 26, 26), 15, suit); ell(c, h[0], h[1], 21, fill=WHITE, lw=6, key=f"h{sx}")
    if held: held(c, "front")
    c.restore()


# ------------------------------------------------------------------------------------------------ people
HATS = ("bowler", "top", "bun", "tuft", "cap", "helmet", "chef", "crown", "grad", "hood", "bob", "curly", "beanie", "none")
SKINS = (PINK, LAV, MINT, MUST, TAN, SKY, "#f0a08a", "#cfe08f", "#e8c39e", "#c98f6b")
SUITS = (NAVY, PLUM, "#3d6e5f", "#8c3b4a", "#31525e", "#7a3d30", "#4d4a8a", "#5a3b63")


def person(c, x, y, P, s=1.0, mood="worry", op=0.0, look=(0, 0), L=(-120, -150), R=(120, -150), lean=0.0, step=None, flip=1, hatdy=0.0, off=0.0, held=None):
    """a thumb-shaped person, feet at (x, y). P = {skin, hat, suit, tie, hair, stache, glasses, beard, w, h}"""
    col, suit, hat, hair = P["skin"], P["suit"], P["hat"], P.get("hair", BROWN)
    c.save(); c.translate(x, y); c.scale(s * flip, s); c.rotate(lean); kw, kh = P.get("w", 1), P.get("h", 1)
    for sx in (-1, 1):
        ph = step + (0 if sx > 0 else math.pi) if step is not None else 0; k = math.sin(ph) if step is not None else 0
        fx, fy = sx * 36 + k * 70, -max(0, math.cos(ph)) * 44 if step is not None else 0
        line(c, [(sx * 32, -70), (sx * 32 + k * 30, -40 + fy * .5), (fx, fy - 10)], 20, key=f"il{sx}"); shape(c, [(fx - 22, fy - 20), (fx + 10, fy - 20), (fx + 42, fy - 2), (fx + 40, fy + 6), (fx - 24, fy + 6)], INK, 5, key=f"is{sx}")
    c.save(); c.translate(0, -50); c.scale(kw, kh); c.translate(0, 50)
    if hat in ("bob", "curly"):
        if hat == "bob": shape(c, [(-104, -240), (-112, -380), (-60, -480), (0, -496), (60, -480), (112, -380), (104, -240)], hair, 7, smooth=True, key="hbk")
        else:
            for i in range(9): a = math.pi * (1 + i / 8); ell(c, 88 * math.cos(a), -392 + 92 * math.sin(a), 36, fill=hair, lw=7, key=f"cu{i}")
    shape(c, [(-80, -60), (-92, -200), (-86, -360), (-50, -450), (0, -470), (50, -450), (86, -360), (92, -200), (80, -60), (0, -50)], col, 8, smooth=True, ht=True, sh=9, key="ib")
    shape(c, [(-91, -215), (-30, -196), (0, -170), (30, -196), (91, -215), (90, -120), (80, -58), (0, -50), (-80, -58), (-90, -120)], suit, 7, key="isu", ht=True)
    shape(c, [(-30, -197), (30, -197), (0, -128)], WHITE, 5, key="iw"); shape(c, [(-10, -186), (10, -186), (13, -126), (0, -104), (-13, -126)], P.get("tie", MUST), 4, key="it")
    if P.get("beard"): shape(c, [(-90, -350), (-86, -268), (-50, -216), (0, -198), (50, -216), (86, -268), (90, -350), (68, -292), (34, -276), (0, -282), (-34, -276), (-68, -292)], hair, 6, smooth=True, key="be")
    eyes(c, -352, 32, 25, 31, look, blinkf(off), mood, 11)
    if P.get("glasses"):
        for sx in (-1, 1): ell(c, sx * 34, -352, 35, 37, None, 7, key=f"gl{sx}")
    mouth(c, 2, -246, 38, mood, op); shape(c, [(-8, -322), (10, -324), (27, -292), (8, -276), (-12, -286)], col, 6, smooth=True, key="no")
    if P.get("stache"): shape(c, [(0, -272), (26, -282), (52, -262), (24, -258), (0, -264), (-24, -258), (-52, -262), (-26, -282)], hair if P.get("beard") else INK, 0, smooth=True, key="mu")
    hy = -440 - hatdy
    if hat == "bowler": shape(c, [(-70, hy), (-62, hy - 60), (0, hy - 92), (62, hy - 60), (70, hy)], INK, 7, key="hb"); line(c, [(-100, hy), (100, hy)], 20); line(c, [(-66, hy - 18), (66, hy - 18)], 12, CORAL)
    elif hat == "top": shape(c, [(-60, hy), (-66, hy - 120), (66, hy - 120), (60, hy)], INK, 7, key="ht"); line(c, [(-96, hy), (96, hy)], 18); line(c, [(-60, hy - 24), (60, hy - 24)], 16, MUST)
    elif hat == "bun": ell(c, 0, -480, 44, 40, hair, 7); shape(c, [(-88, -380), (-70, -462), (0, -492), (70, -462), (88, -380), (50, -430), (-50, -430)], hair, 7, smooth=True, key="bn")
    elif hat == "bob": shape(c, [(-92, -372), (-70, -462), (0, -490), (70, -462), (92, -372), (30, -440), (-40, -424)], hair, 7, smooth=True, key="bo")
    elif hat == "tuft":
        for a in (-30, 0, 30): line(c, [(a * .5, -466), (a * 1.4, -510)], 9, key=f"tf{a}")
    elif hat == "cap": shape(c, [(-82, hy + 24), (-66, hy - 40), (0, hy - 58), (66, hy - 40), (82, hy + 24)], CORAL, 7, smooth=False, key="cp"); shape(c, [(40, hy + 24), (138, hy + 34), (134, hy + 46), (40, hy + 40)], CORAL, 7, key="cv")
    elif hat == "helmet": shape(c, [(-86, hy + 20), (-76, hy - 44), (0, hy - 76), (76, hy - 44), (86, hy + 20)], MUST, 7, smooth=False, key="hm"); line(c, [(-104, hy + 20), (104, hy + 20)], 16); line(c, [(0, hy - 72), (0, hy + 10)], 7)
    elif hat == "chef": rect(c, -62, hy - 34, 124, 50, WHITE, 7, 6, key="cf"); [ell(c, dx, hy - 64, 42, fill=WHITE, lw=7, key=f"cf{dx}") for dx in (-46, 46, 0)]
    elif hat == "crown": shape(c, [(-70, hy + 8), (-78, hy - 70), (-36, hy - 30), (0, hy - 84), (36, hy - 30), (78, hy - 70), (70, hy + 8)], MUST, 7, key="cr")
    elif hat == "grad": shape(c, [(-118, hy - 34), (0, hy - 76), (118, hy - 34), (0, hy + 6)], INK, 7, key="gr"); line(c, [(80, hy - 36), (92, hy + 30)], 7, MUST)
    elif hat == "hood":
        shape(c, [(-100, -300), (-104, -400), (-60, -486), (0, -510), (60, -486), (104, -400), (100, -300), (70, -400), (0, -444), (-70, -400)], INK, 7, smooth=True, key="ho"); shape(c, [(-84, -384), (84, -384), (84, -326), (30, -334), (0, -322), (-30, -334), (-84, -326)], INK, 5, key="msk"); eyes(c, -354, 32, 22, 20, look, blinkf(off), "none", 9)
    elif hat == "beanie": shape(c, [(-88, hy + 26), (-74, hy - 40), (0, hy - 66), (74, hy - 40), (88, hy + 26)], TEAL, 7, smooth=False, key="bni"); rect(c, -92, hy + 8, 184, 30, CORAL, 7, 10, key="bn2"); ell(c, 0, hy - 74, 20, fill=WHITE, lw=6)
    c.restore()
    if held: held(c, "back")
    for sx, h in ((-1, L), (1, R)):
        noodle(c, (sx * 84 * kw, -190), h, (sx * 22, 24), 15, suit); ell(c, h[0], h[1], 20, fill=col, lw=6, key=f"ih{sx}")
    if held: held(c, "front")
    c.restore()


def make_people(seed, n=10):
    r = random.Random(seed); sk = list(SKINS); r.shuffle(sk); hs = [h for h in HATS if h not in ("crown", "hood", "chef", "helmet", "grad")]; r.shuffle(hs); out = []
    for i in range(n):
        out.append(dict(skin=sk[i % len(sk)], hat=hs[i % len(hs)], suit=r.choice(SUITS), tie=r.choice((MUST, CORAL, MINT, SKY)), hair=r.choice((BROWN, INK, "#8a4b2a", MUST, GRAY)), stache=r.random() < .3, glasses=r.random() < .28, beard=r.random() < .16, w=r.choice((.94, 1, 1.12)), h=r.choice((.92, 1, 1.06))))
    for q in out:
        if q["hat"] in ("bob", "bun"): q["stache"] = q["beard"] = False
    return out


# ------------------------------------------------------------------------------------------------ icons (about 150 px, centred)
ICONS = ("chip", "phone", "car", "tv", "watch", "robot", "coin", "bill", "bag", "house", "factory", "bank", "barrel", "bolt", "gear", "truck", "ship", "plane", "rocket",
         "paper", "lock", "key", "bulb", "heart", "pill", "cart", "burger", "globe", "book", "clock", "mail", "chart_up", "chart_down", "crown", "people", "box", "camera",
         "battery", "tree", "fire", "drop", "star", "hammer", "x", "check", "question", "fish", "wheat", "shield", "eye", "brain", "building", "laptop", "card", "cup", "shoe", "cassette", "film", "oil", "ring")


def icon(c, k, x, y, s=1.0, rot=0.0, col=None):
    if s < .02:
        return
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(s, s); P = lambda p, f, lw=7, **q: shape(c, p, f, lw, **dict(dict(key="ic" + k), **q)); R = lambda *a, **q: rect(c, *a, **dict(dict(key="ir" + k), **q))
    if k == "chip":
        for i in (-1, 0, 1):
            for a, b in ((i * 30, -68), (i * 30, 54)): rect(c, a - 8, b, 16, 16, MUST, 4, amp=0)
            for a, b in ((-70, i * 30), (54, i * 30)): rect(c, a, b - 8, 16, 16, MUST, 4, amp=0)
        R(-56, -56, 112, 112, col or TEAL, 6, 16, ht=True); R(-30, -30, 60, 60, MINT, 4, 8)
    elif k == "phone": R(-40, -72, 80, 144, INK, 7, 14); R(-30, -58, 60, 108, col or SKY, 0, 6, ink=INK)
    elif k == "laptop": R(-72, -56, 144, 94, INK, 7, 8); R(-60, -44, 120, 70, col or SKY, 0, 4); P([(-92, 40), (92, 40), (104, 60), (-104, 60)], GRAY)
    elif k in ("car", "truck"):
        if k == "car": P([(-88, 30), (-84, -8), (-50, -14), (-26, -50), (34, -50), (58, -14), (88, -4), (88, 30)], col or CORAL, ht=True); P([(-32, -16), (-18, -40), (26, -40), (42, -16)], CREAM, 5)
        else: R(-96, -54, 122, 84, col or MUST, 7, 6, ht=True); P([(30, -30), (68, -30), (94, 0), (94, 30), (30, 30)], CORAL); P([(44, -18), (64, -18), (78, 0), (44, 0)], SKY, 5)
        for a in (-50, 52): ell(c, a, 34, 20, fill=INK, lw=0, raw=G.th.mode == "dark"); ell(c, a, 34, 8, fill=GRAY, lw=0)
    elif k == "tv": R(-80, -58, 160, 100, NAVY, 7, 8); R(-66, -46, 132, 76, col or MINT, 0, 4); line(c, [(-34, 64), (34, 64)], 9); line(c, [(0, 44), (0, 64)], 9)
    elif k in ("watch", "clock"):
        if k == "watch": R(-30, -80, 60, 160, GRAY, 7, 10)
        q = 48 if k == "watch" else 72; ell(c, 0, 0, q, fill=WHITE, lw=8, ht=True); line(c, [(0, 0), (0, -q * .6)], 8); line(c, [(0, 0), (q * .4, q * .18)], 8, CORAL)
    elif k == "robot": line(c, [(0, -50), (0, -76)], 7); ell(c, 0, -80, 10, fill=CORAL, lw=5); R(-62, -50, 124, 100, col or GRAY, 7, 16, ht=True); R(-44, -32, 88, 60, NAVY, 5, 12); [ell(c, a, -6, 9, 12, MINT, 0, raw=G.th.mode == "dark") for a in (-20, 20)]
    elif k == "coin": ell(c, 0, 0, 70, fill=col or MUST, lw=8, ht=True); ell(c, 0, 0, 52, fill=None, lw=4); txt(c, "$", 0, 2, 74, "body")
    elif k == "bill": bill(c, 0, 0, 170, 84)
    elif k == "bag": P([(-24, -46), (24, -46), (50, -14), (70, 36), (46, 66), (-46, 66), (-70, 36), (-50, -14)], col or GREEN, smooth=True, ht=True); P([(-32, -74), (0, -60), (32, -74), (22, -44), (-22, -44)], col or GREEN, 6); txt(c, "$", 0, 20, 64, "body", CREAM)
    elif k == "house": R(-54, -12, 108, 78, col or CREAM, 7, ht=True); P([(-78, -8), (0, -74), (78, -8)], CORAL); R(-16, 20, 32, 46, BROWN, 6)
    elif k == "building": R(-50, -80, 100, 152, col or NAVY, 7, ht=True); [rect(c, a, b, 20, 22, MUST, 3, amp=0) for a in (-32, 12) for b in (-62, -24, 14)]
    elif k == "factory": R(26, -80, 24, 70, GRAY, 7); P([(-80, 60), (-80, -20), (-40, -48), (-40, -20), (0, -48), (0, -20), (40, -48), (40, -20), (80, -20), (80, 60)], col or CORAL, ht=True); ell(c, 46, -92, 17, 12, WHITE, 5)
    elif k == "bank": P([(-84, -26), (0, -72), (84, -26)], col or CREAM); [rect(c, a - 9, -22, 18, 64, CREAM, 6) for a in (-54, -18, 18, 54)]; R(-84, 42, 168, 22, col or CREAM, 7)
    elif k == "barrel": P([(-48, -66), (48, -66), (58, 0), (48, 66), (-48, 66), (-58, 0)], col or NAVY, ht=True); line(c, [(-54, -28), (54, -28)], 6, CREAM); line(c, [(-54, 28), (54, 28)], 6, CREAM)
    elif k == "bolt": P([(14, -80), (-46, 12), (-6, 12), (-18, 80), (48, -18), (8, -18)], col or MUST, 8)
    elif k == "gear":
        p = []
        for i in range(32): q = i * math.tau / 32; rr = 72 if i % 4 < 2 else 56; p.append((rr * math.cos(q), rr * math.sin(q)))
        P(p, col or MUST, ht=True, amp=0); ell(c, 0, 0, 24, fill=CREAM, lw=7)
    elif k == "ship": P([(-96, 10), (96, 10), (66, 58), (-70, 58)], col or CORAL, ht=True); R(-46, -24, 40, 32, TEAL, 6); R(0, -24, 40, 32, MUST, 6); R(-24, -56, 40, 30, SKY, 6)
    elif k == "plane": P([(-92, -6), (-70, -14), (40, -22), (92, -2), (40, 20), (-70, 14)], col or WHITE, smooth=True); P([(-14, 6), (28, 6), (-24, 62), (-44, 62)], SKY, 6); P([(-84, -10), (-96, -52), (-74, -52), (-52, -14)], CORAL, 6)
    elif k == "rocket": P([(0, -88), (34, -38), (34, 36), (-34, 36), (-34, -38)], col or WHITE, smooth=False, ht=True); P([(-34, 6), (-66, 52), (-34, 40)], CORAL, 6); P([(34, 6), (66, 52), (34, 40)], CORAL, 6); ell(c, 0, -20, 15, fill=SKY, lw=6); P([(-18, 40), (18, 40), (0, 78 + 10 * math.sin(G.T * 30))], MUST, 6)
    elif k == "paper": P([(-52, -70), (26, -70), (54, -42), (54, 70), (-52, 70)], col or WHITE, ht=True); [line(c, [(-32, b), (32, b)], 6, GRAY, key=f"pl{b}") for b in (-26, 0, 26, 48)]
    elif k == "lock": P([(-32, -8), (-32, -46), (0, -74), (32, -46), (32, -8)], None, 13, close=False, smooth=True); R(-54, -12, 108, 80, col or MUST, 7, 12, ht=True); ell(c, 0, 22, 12, fill=INK, lw=0, raw=True)
    elif k == "key": ell(c, -42, 0, 34, fill=None, lw=15, ink=col or MUST); line(c, [(-8, 0), (78, 0), (78, 26)], 15, col or MUST); line(c, [(50, 0), (50, 22)], 15, col or MUST)
    elif k == "bulb": ell(c, 0, -18, 54, fill=col or MUST, lw=8, ht=True); R(-24, 34, 48, 34, GRAY, 7, 6); [line(c, [(82 * math.cos(q), -18 + 82 * math.sin(q)), (102 * math.cos(q), -18 + 102 * math.sin(q))], 7, MUST, key=f"by{q}") for q in (-2.6, -2.0, -1.57, -1.1, -.5)]
    elif k == "heart": P([(0, 66), (-72, -8), (-58, -58), (-18, -60), (0, -34), (18, -60), (58, -58), (72, -8)], col or CORAL, 8, smooth=True, ht=True)
    elif k == "pill": c.rotate(.6); R(-78, -32, 156, 64, WHITE, 7, 32); R(-78, -32, 78, 64, col or CORAL, 7, 22)
    elif k == "cart": line(c, [(-92, -54), (-64, -54), (-40, 30), (56, 30)], 10); P([(-58, -34), (78, -34), (60, 14), (-44, 14)], col or SKY); [ell(c, a, 54, 14, fill=INK, lw=0) for a in (-28, 46)]
    elif k == "burger": P([(-74, -14), (-62, -52), (0, -68), (62, -52), (74, -14)], MUST, smooth=True); R(-76, -14, 152, 18, GREEN, 6, 8); R(-72, 4, 144, 24, BROWN, 6, 8); P([(-74, 28), (74, 28), (62, 56), (-62, 56)], MUST)
    elif k == "globe": ell(c, 0, 0, 72, fill=SKY, lw=8, ht=True); P([(-50, -34), (-14, -52), (0, -24), (-24, 0), (-18, 34), (-44, 14)], GREEN, 5, smooth=True); P([(20, -30), (54, -20), (50, 20), (28, 34), (14, 4)], GREEN, 5, smooth=True)
    elif k == "book": R(-56, -70, 112, 140, col or CORAL, 8, 6, ht=True); line(c, [(-36, -70), (-36, 70)], 6); R(-16, -42, 54, 26, CREAM, 5)
    elif k == "mail": R(-80, -52, 160, 104, col or WHITE, 7, 6, ht=True); line(c, [(-78, -48), (0, 12), (78, -48)], 7)
    elif k in ("chart_up", "chart_down"):
        u = k == "chart_up"; line(c, [(-74, -70), (-74, 64), (78, 64)], 9); q = [(-56, 36), (-20, 2), (8, 22), (62, -48)] if u else [(-56, -46), (-20, -10), (8, -26), (62, 40)]; line(c, q, 13, GREEN if u else RED); e = q[-1]; d_ = -1 if u else 1; shape(c, [(e[0] + 12, e[1] + 12 * d_), (e[0] - 26, e[1] + 4 * d_), (e[0] + 4, e[1] - 26 * d_)], GREEN if u else RED, 5)
    elif k == "crown": P([(-66, 46), (-76, -34), (-34, 4), (0, -56), (34, 4), (76, -34), (66, 46)], col or MUST, 8, ht=True)
    elif k == "people":
        for a, q in ((-46, PINK), (46, MINT), (0, MUST)): P([(a - 34, 66), (a - 38, 10), (a - 26, -44), (a, -56), (a + 26, -44), (a + 38, 10), (a + 34, 66)], q, smooth=True); [ell(c, a + b, -16, 5, fill=INK, lw=0, raw=True) for b in (-10, 10)]
    elif k == "box": R(-62, -44, 124, 104, col or TAN, 8, 4, ht=True); R(-14, -44, 28, 40, CREAM, 0); P([(-62, -44), (-84, -68), (-18, -62), (0, -44)], TAN, 6); P([(62, -44), (84, -68), (18, -62), (0, -44)], TAN, 6)
    elif k == "camera": R(-30, -66, 60, 30, GRAY, 7, 6); R(-80, -44, 160, 104, col or NAVY, 8, 14, ht=True); ell(c, 0, 10, 36, fill=SKY, lw=8); ell(c, 0, 10, 16, fill=INK, lw=0); ell(c, 58, -24, 8, fill=CORAL, lw=4)
    elif k == "battery": R(-22, -80, 44, 20, GRAY, 6, 4); R(-44, -62, 88, 134, col or GREEN, 8, 10, ht=True); c.save(); c.scale(.6, .6); c.translate(0, 6); shape(c, [(14, -60), (-36, 10), (-6, 10), (-14, 60), (38, -14), (8, -14)], MUST, 8, key="bz"); c.restore()
    elif k == "tree": R(-12, 24, 24, 50, BROWN, 6); P([(-64, 30), (0, -84), (64, 30)], col or GREEN, 8, ht=True)
    elif k == "fire": P([(0, -84), (30, -34), (52, -44), (58, 20), (34, 64), (-34, 64), (-58, 20), (-40, -20), (-20, -10)], col or CORAL, 8, smooth=True, amp=3); P([(0, -10), (26, 30), (12, 62), (-14, 62), (-24, 30)], MUST, 5, smooth=True, amp=2)
    elif k == "drop": P([(0, -82), (44, -6), (50, 34), (0, 72), (-50, 34), (-44, -6)], col or SKY, 8, smooth=True, ht=True)
    elif k == "star": P(star_pts(0, 4, 82, 36), col or MUST, 8, ht=True)
    elif k == "hammer": c.rotate(.5); R(-11, -20, 22, 104, BROWN, 6, 6); R(-52, -66, 104, 48, col or GRAY, 8, 8, ht=True)
    elif k in ("x", "check"):
        if k == "x": line(c, [(-52, -52), (52, 52)], 30, RED); line(c, [(52, -52), (-52, 52)], 30, RED)
        else: line(c, [(-58, 4), (-16, 46), (62, -52)], 30, GREEN)
    elif k == "question": txt(c, "?", 0, 0, 170, fill=col or CORAL, out=20, outc=WHITE)
    elif k == "fish": P([(-50, 0), (-10, -40), (50, -24), (76, 0), (50, 24), (-10, 40)], col or TEAL, 8, smooth=True, ht=True); P([(-46, 0), (-88, -36), (-80, 36)], col or TEAL, 7); ell(c, 44, -8, 7, fill=INK, lw=0, raw=True)
    elif k == "wheat": line(c, [(0, 80), (0, -60)], 8, MUST); [ell(c, sx * 20, b, 20, 11, MUST, 5, rot=-sx * .7, key=f"wh{b}{sx}") for b in (-52, -22, 8) for sx in (-1, 1)]; ell(c, 0, -74, 11, 20, MUST, 5)
    elif k == "shield": P([(0, -78), (62, -54), (56, 18), (0, 76), (-56, 18), (-62, -54)], col or TEAL, 8, ht=True); line(c, [(-26, -4), (-6, 18), (30, -26)], 14, CREAM)
    elif k == "eye": P([(-84, 0), (-40, -44), (40, -44), (84, 0), (40, 44), (-40, 44)], WHITE, 8, smooth=True, raw=G.th.mode == "dark"); ell(c, 0, 0, 30, fill=col or TEAL, lw=6); ell(c, 0, 0, 13, fill=INK, lw=0, raw=True)
    elif k == "brain": [ell(c, a, b, q, fill=col or PINK, lw=7, key=f"bn{a}{b}") for a, b, q in ((-38, 16, 36), (38, 16, 36), (-30, -26, 36), (30, -26, 36))]; line(c, [(0, -56), (-6, -10), (6, 20), (0, 52)], 7, smooth=True)
    elif k == "card": R(-84, -54, 168, 108, col or NAVY, 8, 12, ht=True); R(-84, -32, 168, 22, INK, 0); R(-64, 14, 40, 24, MUST, 5, 4)
    elif k == "cup": P([(-48, -40), (48, -40), (38, 64), (-38, 64)], col or WHITE, 8, ht=True); line(c, [(46, -14), (78, -8), (70, 34), (42, 34)], 9, smooth=True); [line(c, [(a, -54), (a + 8, -68), (a, -84)], 6, GRAY, smooth=True, key=f"st{a}") for a in (-18, 14)]
    elif k == "shoe": P([(-74, -40), (-24, -40), (0, -8), (66, 10), (80, 38), (-74, 38)], col or CORAL, 8, ht=True); R(-78, 36, 160, 18, WHITE, 6, 6)
    elif k == "cassette":
        R(-88, -56, 176, 112, col or INK, 8, 12, ht=True); R(-66, -42, 132, 46, CREAM, 5, 6)
        for a in (-34, 34): ell(c, a, 22, 17, fill=WHITE, lw=6); line(c, [(a, 22), (a + 13 * math.cos(G.T * 3), 22 + 13 * math.sin(G.T * 3))], 5)
    elif k == "film":
        R(-10, -38, 100, 86, BROWN, 7); [rect(c, a, b, 11, 11, CREAM, 0, amp=0) for a in (34, 52, 70) for b in (-30, 29)]; R(-74, -60, 84, 124, col or MUST, 8, 12, ht=True); R(-46, -82, 28, 24, INK, 6, 4)
    elif k == "oil": R(-8, -84, 16, 60, GRAY, 6); P([(-46, 70), (-10, -60), (10, -60), (46, 70)], None, 10, close=False); line(c, [(-34, 26), (34, 26)], 8); line(c, [(-24, -10), (24, -10)], 8); P([(0, -104), (16, -80), (0, -64), (-16, -80)], col or INK, 5, smooth=True)
    elif k == "ring": ell(c, 0, 22, 48, fill=None, lw=14, ink=col or MUST); P([(-30, -44), (-16, -70), (16, -70), (30, -44), (0, -14)], SKY, 7)
    else: txt(c, k, 0, 0, 60, maxw=180)
    c.restore()


# ------------------------------------------------------------------------------------------------ places
def skyline(k, seed, col, base, hmin, hmax, win):
    r = random.Random(seed); x = -20
    while x < 2700:
        wd = r.randint(110, 210); h = r.randint(hmin, hmax); shape(k, [(x, base), (x, base - h), (x + wd, base - h), (x + wd, base)], col, 6 if win else 0, amp=0)
        if r.random() < .4: line(k, [(x + wd / 2, base - h), (x + wd / 2, base - h - 60)], 6, INK if win else col)
        if win:
            for yy in range(int(base - h + 30), base - 40, 48):
                for xx in range(x + 22, x + wd - 30, 38):
                    if r.random() < .6: rect(k, xx, yy, 18, 24, MUST, 0, amp=0)
        x += wd + r.randint(0, 14)


PLACES = ("city", "office", "factory", "lab", "street", "desert", "stage", "shop", "night", "farm", "sea", "room")


def place(c, name, seed=0, drift=0.0):
    """a full background 2400x1300 drawn at (-240,-110); ground line at y = 880"""
    def fn(k):
        k.translate(240, 110); r = random.Random(seed); hue = r.choice((0, 1, 2)); wall = {"office": (MINT, SKY, CREAM), "factory": (MINT, "#f3cfa2", SKY), "lab": (LAV, MINT, PINK), "shop": (PINK, MUST, MINT), "room": (CREAM, PINK, SKY)}.get(name, ("#f9d48f", SKY, PINK))[hue]
        src(k, G.th.col(wall, "bg")); k.paint(); fl = lambda col: rect(k, -260, 880, 2500, 420, col, 0, amp=0)
        if name in ("city", "street"):
            ell(k, r.choice((380, 1500)), 400, 190, fill=r.choice((CREAM, "#f58a4b")), lw=0, amp=0); k.save(); k.translate(-260, 0); skyline(k, seed + 4, "#d98a8f" if hue != 1 else "#6fb0d3", 882, 180, 470, 0)
            if name == "city": skyline(k, seed + 9, NAVY, 882, 90, 300, 1)
            k.restore(); fl("#e8d3ad" if name == "street" else "#5b628c")
        elif name == "night":
            src(k, G.th.col("#27306b", "bg")); k.paint(); ell(k, 1480, 230, 90, fill=CREAM, lw=0, amp=0)
            for _ in range(60): ell(k, r.randint(-200, 2100), r.randint(0, 560), r.choice((2, 3, 5)), fill=CREAM, lw=0, amp=0)
            k.save(); k.translate(-260, 0); skyline(k, seed + 2, NAVY, 882, 120, 420, 1); k.restore(); fl("#454d80")
        elif name == "desert":
            ell(k, 1500, 300, 120, fill=CREAM, lw=0, amp=0); shape(k, [(-260, 880), (100, 640), (420, 800), (800, 600), (1200, 820), (1700, 660), (2240, 880)], "#e7a35f", 0, smooth=False, amp=0); fl("#dca05f")
        elif name in ("farm", "sea"):
            src(k, G.th.col(SKY, "bg")); k.paint(); ell(k, 400, 230, 100, fill=MUST, lw=0, amp=0); cloud(k, 1100, 200); cloud(k, 1600, 320, .7)
            if name == "farm":
                shape(k, [(-260, 880), (200, 700), (900, 800), (1500, 680), (2240, 860), (2240, 880)], "#8fcf8a", 0, smooth=True, amp=0); fl(GREEN); [line(k, [(i * 200 - 300, 890), (i * 260 - 640, 1290)], 5, "#3f9a4a", amp=0) for i in range(14)]
            else:
                fl(NAVY)
                for j in range(3): line(k, [(i * 60 - 240, 930 + j * 90 + (12 if i % 2 else -12)) for i in range(44)], 6, SKY, smooth=True, amp=0)
        elif name == "stage":
            src(k, G.th.col("#5a2c55", "bg")); k.paint(); fl("#c98a52"); line(k, [(-260, 880), (2240, 880)], 9)
            for x in range(-260, 2240, 200): line(k, [(x, 880), (x - 120, 1300)], 4, "#a86d3d", amp=0)
            for x in list(range(-240, 180, 84)) + list(range(1740, 2160, 84)): shape(k, [(x, -110), (x + 84, -110), (x + 84, 890), (x + 42, 915), (x, 890)], CORAL, 7, ht=True, amp=0)
            for x in range(-240, 2240, 200): shape(k, [(x, -110), (x + 200, -110), (x + 190, 50), (x + 100, 100), (x + 10, 50)], "#d9432f", 7, ht=True, amp=0)
            return
        else:
            fl({"factory": "#4d7f86", "lab": "#8f7fc4", "shop": BROWN, "office": "#c79a6b", "room": "#c98a52"}[name])
            if name == "factory":
                for x in range(-240, 2200, 240): rect(k, x + 40, 50, 160, 240, "#d9f1ea", 8, amp=0); line(k, [(x + 120, 50), (x + 120, 290)], 6); line(k, [(x + 40, 170), (x + 200, 170)], 6)
                rect(k, -260, 340, 2500, 34, "#7dbfa5", 0, amp=0)
            elif name in ("lab", "room", "office"):
                for x in range(-240, 2240, 120): line(k, [(x, -110), (x, 878)], 3, "#b3a5de" if name == "lab" else TAN, amp=0)
                wx = r.choice((180, 1360)); rect(k, wx, 60, 420, 330, SKY if name != "lab" else "#24306b", 10, amp=0); line(k, [(wx + 210, 60), (wx + 210, 390)], 8); line(k, [(wx, 225), (wx + 420, 225)], 8); sx = 1400 if wx < 800 else 100
                rect(k, sx, 300, 440, 26, BROWN, 8, amp=0); [rect(k, sx + 30 + i * 44, 300 - 130 + (i * 29) % 40, 38, 130 - (i * 29) % 40, cc, 6, amp=0) for i, cc in enumerate((CORAL, MUST, TEAL, NAVY, PINK, SKY))]
                if name == "office": rect(k, sx + 60, 460, 300, 200, WHITE, 8, amp=0); line(k, [(sx + 90, 620), (sx + 170, 560), (sx + 230, 590), (sx + 330, 490)], 9, CORAL)
            elif name == "shop":
                for j in range(3):
                    rect(k, -260, 250 + j * 200, 2500, 22, BROWN, 6, amp=0)
                    for i in range(26): q = r.randint(50, 110); rect(k, -230 + i * 92, 250 + j * 200 - q, 66, q, r.choice((CORAL, MUST, TEAL, NAVY, LAV, SKY)), 5, 6, amp=0)
        line(k, [(-260, 880), (2240, 880)], 9)
    if name in ("sea", "farm", "city", "street", "desert"):
        cached(c, (name, seed), -240 - drift, -110, 2500, 1300, fn)
    else:
        cached(c, (name, seed), -240, -110, 2500, 1300, fn)
