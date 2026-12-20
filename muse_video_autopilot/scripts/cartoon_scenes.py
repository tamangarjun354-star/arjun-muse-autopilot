"""Ready-made scenes for the `cartoon` style. Each one is an animated stage: Muse only gives the words, names, icons and
the moment things happen. `python3 cartoon.py guide` prints this list with every parameter."""
import random

from cartoon_draw import *  # noqa: F401,F403
from cartoon_draw import cairo, G

SCENES = {}


def scene(name, about, req=None, opt=None, hits=None, sfx=None, secs=(2.5, 9)):
    """req / opt = {param: "type: what it is"}; hits = {moment: default share of the scene}"""
    def deco(fn):
        SCENES[name] = dict(fn=fn, about=about, req=req or {}, opt=opt or {}, hits=hits or {}, sfx=sfx or (lambda S: []), secs=secs)
        return fn
    return deco


class Stage:
    """what a scene sees: the clock, its words' times, its parameters and the cast"""

    def __init__(s, sc, cast, people, seed, lip):
        s.sc, s.p, s.a, s.b, s.seed, s.lipf = sc, sc.get("params", {}), sc["t0"], sc["t1"], seed, lip
        s.cast, s.people, s.T, s.n = cast, people, sc["t0"], sc.get("n", 0); s.r = random.Random(seed)
        s.spec = SCENES[sc["scene"]]; s.H = cast.get(s.p.get("hero", ""), next(iter(cast.values())))
        s.times = {k: sc.get("hits", {}).get(k, s.a + v * (s.b - s.a)) for k, v in s.spec["hits"].items()}

    def h(s, k): return s.times[k]
    def g(s, k, d=""): return s.p.get(k, d)
    def q(s, a, b): return pr(s.T, a, b)
    def pop(s, t, d=.28): return back(pr(s.T, t, t + d)) if s.T > t else 0
    def slam(s, t, k=2.2): return lerp(k, 1, eo(pr(s.T, t, t + .16)))
    def shake(s, t, k=12, d=.5): return k * (1 - pr(s.T, t, t + d)) if s.T >= t else 0
    def lip(s): return s.lipf(s.T) if s.p.get("speaks") else 0
    def who(s, i=0): return s.people[(s.n * 3 + i) % len(s.people)]
    def pick(s, *o): return o[random.Random(s.seed * 7 + len(o)).randrange(len(o))]
    def drift(s, k=.04): return lerp(1, 1 + k, pr(s.T, s.a, s.b))


def big(c, S, text, x, y, size, t, fill=RED, outc=WHITE, rot=-.05, maxw=900):
    if S.T > t:
        txt(c, text, x, y, size, fill=fill, out=size * .12, outc=outc, sc=S.slam(t), rot=rot, sh=size * .05, maxw=maxw)


def tone(S): return {"good": GREEN, "bad": RED}.get(S.g("mood", "bad"), MUST)


def money_pile(c, x, base, n, w=280, key="b"):
    for i in range(n):
        y = base - 44 * (i + 1); rect(c, x - w / 2 + ((i * 37) % 13 - 6), y, w, 44, GREEN if i % 2 else "#6fca74", 6, 5, sh=6 if i == 0 else 0, key=f"{key}{i}"); txt(c, "$", x, y + 23, 30, "body")


# ================================================================================================ numbers and drama
@scene("hero_fall", "a date on a calendar, the hero stands on a pile of money, the pile collapses and a big number slams in",
       {"value": "text: the number, e.g. -$589 BILLION"}, {"date_top": "text: month", "date_big": "text: day or year", "date_sub": "text", "stamp": "text: e.g. IN ONE DAY", "hero": "cast name", "place": "place"},
       {"fall": .45, "value": .58, "stamp": .86}, lambda S: [("whoosh", S.a + .1), ("stamp", S.a + .5), ("slide_down", S.h("fall")), ("thud", S.h("value"))] + ([("stamp", S.h("stamp"))] if S.g("stamp") else []), (4, 12))
def hero_fall(c, S):
    T, fa, hi = S.T, S.h("fall"), max(S.h("value"), S.h("fall") + .45); cal = S.g("date_big"); q = eio(S.q(S.a + .9, S.a + 2.2)) if cal else 1
    z = lerp(1.45, 1, q) * (1 + .09 * eio(S.q(hi + .5, S.b))); fillall(c, S.pick("#f9d48f", SKY, PINK))
    with cam(c, lerp(560, 960, q), lerp(440, 540 + 45 * eio(S.q(hi + .5, S.b)), q), z, shake=S.shake(hi, 14)):
        place(c, S.g("place", "city"), S.seed % 5, (T - S.a) * 5)
        n = 10; h = lerp(440, 70, ei(S.q(fa, hi - .1)))
        for i in range(n):
            y = 950 - 44 * (i + 1)
            if 950 - y > h + 20:
                k = T - fa - .035 * (n - i)
                if 0 < k < 1.3: bill(c, 1130 + ((i * 97) % 7 - 3) * 150 * k + (i % 2) * 60, y - 320 * k + 1100 * k * k, rot=k * (3 if i % 2 else -4))
                continue
            rect(c, 1010 + ((i * 37) % 13 - 6), y, 280, 44, GREEN if i % 2 else "#6fca74", 6, 5, key=f"b{i}"); txt(c, "$", 1150, y + 23, 30, "body")
        fall = S.q(fa + .1, hi); yb = lerp(950 - n * 44, 950 - 70, ei(fall))
        if T < fa: mascot(c, 1150, yb, S.H, 1, "happy", .5, (-.4, .1), L=(-120, -120), R=(120 + 20 * math.sin(T * 9), -300), sq=.03 * math.sin(T * 5), lean=.04 * math.sin(T * 3))
        elif T < hi: mascot(c, 1150, yb, S.H, 1, "scared", .9, (0, .8), L=(-150, -330 + 20 * math.sin(T * 40)), R=(150, -330 - 20 * math.sin(T * 40)), sq=-.12 * fall, lean=.12 * math.sin(T * 22), blink=False)
        else: mascot(c, 1150, yb, S.H, 1, "worry", 0, (-.5, .7), L=(-120, -60), R=(118, -60), sq=.45 * (1 - eo(S.q(hi, hi + .35))), lean=.05 * math.sin(T * 2)); stars(c, 1150, yb - 500)
        if cal:
            o = ei(S.q(fa - .45, fa - .05))
            if o < 1: calendar(c, 500 - o * 1300, lerp(-400, 430, back(S.q(S.a, S.a + .45))), S.g("date_top"), cal, S.g("date_sub"), 1, .05 * math.sin(T * 1.7) - .04 - o * .4)
        if T > hi:
            L = str(S.g("value")).rsplit(" ", 1); L = L if len(L) == 2 else [L[0]]
            for i, l_ in enumerate(L): big(c, S, l_, 500, (330 if len(L) == 2 else 400) + i * 190, 240 if i == 0 else 160, hi + i * .12, maxw=820)
        if S.g("stamp") and T > S.h("stamp"): label(c, S.g("stamp"), 520, 660, 76, S.slam(S.h("stamp"), 2.6), .06)


def calendar(c, x, y, top, bigt, sub="", s=1.0, rot=0.0):
    c.save(); c.translate(x, y); c.scale(s, s); c.rotate(rot); rect(c, -215, -240, 430, 480, WHITE, 9, 16, sh=14, ht=True, key="cal"); rect(c, -215, -240, 430, 120, CORAL, 9, 16, key="calt")
    for sx in (-1, 1): rect(c, sx * 110 - 11, -272, 22, 62, GRAY, 6, 8)
    txt(c, top, 0, -180, 66, fill=CREAM, maxw=390); txt(c, bigt, 0, 22, 240, maxw=390); txt(c, sub, 0, 190, 42, "body", maxw=390); c.restore()


def label(c, s, x, y, size, sc=1.0, rot=0.0, col=MUST, tcol=INK, maxw=760):
    w = min(maxw, text_w(s, size)) + 70; c.save(); c.translate(x, y); c.rotate(rot); c.scale(sc, sc); rect(c, -w / 2, -size * .75, w, size * 1.5, col, 9, 12, sh=10, key="lab"); txt(c, s, 0, 2, size, fill=tcol, maxw=maxw); c.restore()


@scene("deep_bar", "a bar hangs from the top and keeps falling while the hero clings to its end; the camera follows down",
       {"value": "text: final value"}, {"title": "text", "ticks": "list of up to 6 texts down the side", "hero": "cast name"}, {"drop": .1, "land": .72},
       lambda S: [("slide_down", S.h("drop")), ("thud", S.h("land"))], (3, 9))
def deep_bar(c, S):
    fillall(c, "#27306b"); T = S.T; d, l_ = S.h("drop"), S.h("land"); P = 2700; L = lerp(120, P, eio(S.q(d, l_))); yb = 170 + L; tk = S.g("ticks", [])
    with cam(c, 1000, max(560, lerp(560, yb + 70, eio(S.q(d, d + (l_ - d) * .5)))), 1, shake=S.shake(l_, 10)):
        for i, t in enumerate(tk[:6]): y = 170 + (i + 1) * P / len(tk[:6]); line(c, [(-200, y), (2200, y)], 4, "#4a56a3", key=f"g{i}", amp=0); txt(c, t, 230, y - 34, 58, "body", LAV, maxw=420)
        rect(c, -300, 40, 2600, 130, CREAM, 9, key="tb", ht=True); txt(c, S.g("title"), 960, 108, 66, maxw=1500)
        for i, h in enumerate((70, 150, 95, 190, 120)): rect(c, 420 + i * 110, 170, 76, max(4, h * S.pop(S.a + i * .07, .4)), GRAY, 7, key=f"gb{i}", ht=True)
        rect(c, 1120, 170, 300, L, RED, 9, key="rb", ht=True, sh=14)
        mascot(c, 1270, yb + 430, S.H, .98, "scared", .8 if T < l_ else .15, (0, .9 if T < l_ else .2), L=(-70, -450 + 6 * math.sin(T * 30)), R=(70, -450 - 6 * math.sin(T * 30)), lean=.1 * math.sin(T * 7), blink=False)
        if T > l_: txt(c, S.g("value"), 1690, yb - 120, 120, fill=CREAM, out=20, outc=RED, sc=S.pop(l_), rot=-.05, sh=8, maxw=480)


@scene("chart_line", "a big graph; the hero rides the line down (bad) or up (good) and the result slams in",
       {"value": "text: e.g. -17% or +300%"}, {"mood": "good | bad", "bell": "yes | no", "label": "text under the value", "hero": "cast name"}, {"start": .08, "value": .7},
       lambda S: ([("bell", S.h("start") + .2)] if S.g("bell") == "yes" else []) + [("slide_down" if S.g("mood", "bad") == "bad" else "slide_up", S.h("start") + .1), ("thud", S.h("value"))], (2.5, 8))
def chart_line(c, S):
    fillall(c, S.pick("#202a5c", "#23443f", "#4a2545")); T = S.T; good = S.g("mood", "bad") == "good"; v = S.h("value")
    P = [(330, 460), (400, 435), (460, 490), (520, 462), (580, 560), (635, 535), (690, 680), (740, 655), (800, 800), (840, 780), (890, 935)]
    if good: P = [(x, 1395 - y if y > 460 else 935 - (y - 435)) for x, y in P]; P = [(x, cl(y, 470, 935)) for x, y in P]
    u = eio(S.q(S.h("start"), v)); n = u * (len(P) - 1); i = min(int(n), len(P) - 2); f = n - i; tip = (lerp(P[i][0], P[i + 1][0], f), lerp(P[i][1], P[i + 1][1], f))
    with cam(c, 960, 540, S.drift(.03), shake=S.shake(v)):
        for x in range(240, 1960, 120): line(c, [(x, 60), (x, 980)], 3, "#4a5aa8", amp=0)
        for y in range(100, 1000, 110): line(c, [(240, y), (1900, y)], 3, "#4a5aa8", amp=0)
        line(c, [(240, 60), (240, 985), (1900, 985)], 10, CREAM); pts = P[:i + 1] + [tip]; line(c, pts, 34, INK, amp=0) if G.th.mode != "dark" else None; line(c, pts, 20, GREEN if good else CORAL, amp=0)
        an = math.atan2(P[i + 1][1] - P[i][1], P[i + 1][0] - P[i][0]); up = 14 * math.sin(T * 14)
        mascot(c, tip[0], tip[1] - 8, S.H, .78, "happy" if good else "scared", .8 if T < v + .4 else .2, (.6, -.4 if good else .6), L=(-150, -320 + up), R=(150, -320 - up), lean=cl(an * .5, -.5, .6) if T < v else 0, blink=False)
        if S.g("bell") == "yes":
            t0 = S.h("start") + .2; k = T - t0; c.save(); c.translate(1560, 60); c.rotate(.5 * math.sin(k * 17) * math.exp(-k * 1.2) if k > 0 else 0); line(c, [(0, -100), (0, 40)], 12, CREAM)
            shape(c, [(-28, 40), (28, 40), (62, 110), (78, 220), (116, 262), (-116, 262), (-78, 220), (-62, 110)], MUST, 9, ht=True, key="bell"); ell(c, 0, 280, 26, fill=MUST, lw=8); c.restore()
        big(c, S, S.g("value"), 1470, 640, 290, v, GREEN if good else RED, maxw=680)
        if S.g("label") and T > v + .25: txt(c, S.g("label"), 1480, 840, 70, "body", CREAM, sc=S.pop(v + .25), maxw=760)


@scene("big_number", "a huge number counts up on rays while the hero reacts", {"number": "text: e.g. 120,000"},
       {"prefix": "text", "unit": "text under the number", "kicker": "text above", "mood": "good | bad | neutral", "hero": "cast name", "count": "yes | no"}, {"number": .3, "unit": .6},
       lambda S: [("ticks", S.h("number")), ("thud", S.h("number") + .7)] + ([("pop", S.h("unit"))] if S.g("unit") else []), (2.2, 8))
def big_number(c, S):
    T = S.T; bg = S.pick(CORAL, TEAL, NAVY, MUST, PLUM); fillall(c, bg); rays(c, 1250, 620, CREAM, 18, T * .12, alpha=.16); n = S.h("number"); m = S.g("mood", "neutral"); s = str(S.g("number")); dg = "".join(ch for ch in s if ch.isdigit())
    if S.g("count", "yes") == "yes" and dg and T < n + .7 and "." not in s and len(dg) < 12 and not (len(dg) == 4 and "," not in s and s.strip() == dg):
        v = int(int(dg) * eo(S.q(n, n + .7))); core = f"{v:,}" if "," in s else str(v); a = s.index(next(ch for ch in s if ch.isdigit())); z = len(s) - next(i for i, ch in enumerate(reversed(s)) if ch.isdigit()); s = s[:a] + core + s[z:]
    with cam(c, 960, 540, S.drift(.06), shake=S.shake(n + .7, 10, .4)):
        if T > n: txt(c, S.g("prefix") + s, 1210, 500, 330, fill={"good": GREEN, "bad": RED}.get(m, MUST), out=40, outc=WHITE if m != "neutral" else INK, sc=S.pop(n), rot=-.03, sh=14, maxw=1180)
        if S.g("kicker"): label(c, S.g("kicker"), 1210, 215, 62, S.pop(S.a + .1), -.02, CREAM)
        if S.g("unit") and T > S.h("unit"): para(c, S.g("unit"), 1210, 790, 110, 1100, maxl=2, fill=WHITE, out=20, sc=S.pop(S.h("unit")))
        up = T > n; mascot(c, 340, 1010, S.H, 1.25, {"good": "happy", "bad": "scared"}.get(m, "puzzled") if up else "happy", .7 if up and T < n + 1.1 else 0, (.8, -.3), L=(-130, -330 + 14 * math.sin(T * 12)) if up else (-110, -100), R=(130, -330 - 14 * math.sin(T * 12)) if up else (110, -100), sq=-.05 * S.pop(n) if up else 0, lean=.04 * math.sin(T * 3))


@scene("bars_compare", "2 to 4 bars grow on a stage, the last one biggest; a person gasps", {"bars": "list of {label, value (text), size (number)}"},
       {"title": "text", "badge": "text between the bars, e.g. 2X+", "place": "place"}, {"grow": .08, "last": .4, "badge": .62},
       lambda S: [("pop", S.h("grow")), ("slide_up", S.h("last")), ("thud", S.h("last") + .4)] + ([("pop", S.h("badge"))] if S.g("badge") else []), (3, 9))
def bars_compare(c, S):
    T = S.T; B = S.p["bars"]; n = len(B); m = max(abs(float(b["size"])) for b in B) or 1; wd = {2: 260, 3: 230, 4: 190}.get(n, 190); gap = {2: 640, 3: 420, 4: 330}.get(n, 330)
    with cam(c, 960, 540, S.drift(.05)):
        place(c, S.g("place", "stage"), S.seed % 3); x0 = 860 - gap * (n - 1) / 2
        if S.g("title"): txt(c, S.g("title"), 960, 150, 76, fill=MUST, out=18, maxw=1300, sc=S.pop(S.a + .05), sh=6)
        for i, b in enumerate(B):
            t = S.h("last") if i == n - 1 else S.h("grow") + i * .3; h = max(24, 520 * abs(float(b["size"])) / m); k = S.pop(t, .4)
            if k > 0: x = x0 + i * gap; rect(c, x - wd / 2, 880 - h * k, wd, h * k, (RED if S.g("mood", "bad") == "bad" else GREEN) if i == n - 1 else [GRAY, LAV, SKY][i % 3], 9, ht=True, sh=14, key=f"br{i}"); txt(c, b["value"], x, 880 - h * k - 62, 96, fill=CREAM, out=18, sc=min(1, k), maxw=gap - 30); txt(c, b["label"], x, 940, 52, "body", INK, out=12, outc=CREAM, maxw=gap - 30)
        if S.g("badge") and T > S.h("badge"): txt(c, S.g("badge"), x0 + gap * (n - 1.5), 420, 170, fill=MUST, out=26, sc=S.pop(S.h("badge")), rot=-.08, sh=8, maxw=gap - 140)
        e = eo(S.q(S.a + .3, S.a + 1.2)); gasp = T > S.h("last") + .3; person(c, lerp(2150, 1700, e), 1010, S.who(), .98, "scared" if gasp else "puzzled", .5 if gasp else 0, (-.8, -.5 * math.sin(T * 3)), L=(-130, -330 + 14 * math.sin(T * 12)), R=(110, -100), lean=-.05 + .03 * math.sin(T * 4), step=T * 11 if e < .98 else None)


@scene("tower_rise", "the hero rides a growing money tower from the city into the sky past milestones; confetti at the top", {"value": "text: what is reached, e.g. $5 TRILLION"},
       {"milestones": "list of up to 4 texts passed on the way", "calendar": "list of texts flipped while rising, e.g. 1995, 1996, ...", "calendar_top": "text", "hero": "cast name"}, {"start": .05, "top": .66},
       lambda S: [("slide_up", S.h("start")), ("thud", S.h("top")), ("win", S.h("top"))], (4, 12))
def tower_rise(c, S):
    T = S.T; st, ar = S.h("start"), S.h("top"); Hh = 3300; h = lerp(250, Hh, eio(S.q(st, ar))); top = 950 - h; m = pr(h, 250, Hh); A, B, M = G.th.col("#f9d48f", "bg"), G.th.col("#6fb7e0", "bg"), G.th.col("#f9b7a4", "bg")
    K = lambda m, A, B: mix(A, M, m * 2) if m < .5 else mix(M, B, m * 2 - 1)
    g = cairo.LinearGradient(0, 0, 0, 1080); g.add_color_stop_rgb(0, *K(m, A, B)); g.add_color_stop_rgb(1, *K(m, A, G.th.col("#cdeaf5", "bg"))); c.set_source(g); c.paint()
    if T > ar: rays(c, 960, 560, "#fff3c9", 18, T * .2, alpha=.75 * S.q(ar, ar + .3))
    with cam(c, 960, min(540, top - 120 - 150 * eio(S.q(ar - .5, ar + .1))), 1, shake=S.shake(ar, 9)):
        def sky(k): k.translate(240, 0); skyline(k, S.seed % 7 + 4, "#d98a8f", 860, 180, 470, 0); skyline(k, S.seed % 5 + 9, NAVY, 860, 90, 300, 1); rect(k, -260, 852, 2900, 450, INK, 0, amp=0)
        cached(c, ("tw", S.seed), -240, 90, 2500, 1300, sky)
        for i in range(9): cloud(c, (i * 631) % 1700 + 60 + 30 * math.sin(T + i), -150 - i * 330, 1)
        for i in range(max(0, int((950 - min(540, top - 120) - 800) / 60)), int(h / 60) + 1):
            y = max(950 - 60 * (i + 1), top); rect(c, 790, y, 340, 62, GREEN if i % 2 else "#6fca74", 7, 6, key=f"cb{i % 4}"); txt(c, "$", 960, y + 31, 36, "body")
        ms = S.g("milestones", [])
        for i, l_ in enumerate(ms[:4]): y = 950 - Hh * (i + 1) / (len(ms[:4]) + 1); line(c, [(1130, y), (1260, y)], 9, amp=0); txt(c, l_, 1290, y, 76, anchor="l", out=14, outc=WHITE, maxw=520)
        win = T > ar; cool = eo(S.q(ar + 1.2, ar + 1.6)); w = 18 * math.sin(T * 14)
        mascot(c, 960, top + 4, S.H, 1, "happy", .75 if (win and cool < .9) else .35 if not win else 0, (0, -.5 if not win else 0), L=(-150, -330 - w) if win and cool < .1 else (-112, -95), R=(150, -330 + w) if win else (112, -280), sq=.3 * (1 - eo(S.q(ar, ar + .35))) if win else -.07, cool=cool)
    cs = S.g("calendar", [])
    if cs:
        a = S.pop(S.a, .35) * (1 - ei(S.q(ar - .3, ar))); i = min(len(cs) - 1, int(m * len(cs)))
        if a > .01: c.save(); c.translate(330, 330); c.scale(a, a); calendar(c, 0, 0, S.g("calendar_top", " "), cs[i], "", .8, -.05 + .03 * math.sin(T * 20) * (m < 1)); c.restore()
    if T > ar:
        txt(c, S.g("value"), 960, 190, 200, fill=MUST, out=36, sc=S.slam(ar), sh=14, maxw=1650); confetti(c, T - ar, S.seed)
        for j, x in enumerate((240, 1690)): q = S.pop(ar + .25 + j * .12, .35); hop = abs(math.sin(T * 7 + j)); person(c, x, lerp(1800, 1330, q) - 26 * hop, S.who(j), 1.4, "happy", .6, ((1, -1)[j] * .8, -.3), L=(-130, -420), R=(130, -420), hatdy=40 * hop)


# ================================================================================================ ideas and explanations
@scene("checklist", "the hero inspects with a magnifying glass while items on a clipboard get ticked or crossed", {"title": "text", "items": "list of {text, mark: check | x}"},
       {"verdict": "text at the end", "place": "place", "hero": "cast name"}, {"item1": .35, "item2": .55, "item3": .7, "verdict": .85},
       lambda S: [("whoosh", S.a + .2)] + [("ding" if it.get("mark", "check") == "check" else "buzz", S.h(f"item{i + 1}")) for i, it in enumerate(S.p["items"][:3])] + ([("stamp", S.h("verdict"))] if S.g("verdict") else []), (3.5, 11))
def checklist(c, S):
    T = S.T; pl = S.g("place", "factory")
    with cam(c, 960, 540, lerp(1.12, 1, eo(S.q(S.a, S.a + 1)))):
        place(c, pl, S.seed % 4)
        if pl == "factory":
            icon(c, "gear", 330, 470, 1.6, T * 1.5); icon(c, "gear", 505, 575, 1.1, -T * 2.2, CORAL); rect(c, -60, 690, 2100, 60, INK, 8, 28, key="belt")
            for i in range(15): ell(c, (i * 150 + T * 210) % 2250 - 100, 720, 18, fill=GRAY, lw=5)
            for i in range(8): icon(c, S.g("icon", "box"), (i * 290 + T * 210) % 2320 - 180, 630, .8)
        m = .85 * math.sin(T * 2.4)

        def glass(c, l_):
            if l_ == "front": line(c, [(150, -250), (190, -190)], 16); ell(c, 128, -300, 62, fill=SKY if G.th.mode == "dark" else None, lw=12)
        mascot(c, 760, 1010, S.H, 1, "puzzled", 0, (m, .1), L=(-120, -90), R=(168, -215), lean=.06 * math.sin(T * 2.4), held=glass)
        c.save(); c.translate(1480, lerp(1500, 540, S.pop(S.a + .15, .4))); c.rotate(.035 + .01 * math.sin(T * 2)); rect(c, -290, -340, 580, 680, BROWN, 9, 24, sh=16, key="cb", ht=True); rect(c, -250, -290, 500, 600, WHITE, 6, 6, key="cbp"); rect(c, -90, -370, 180, 70, GRAY, 8, 14, key="cbc")
        txt(c, S.g("title"), 0, -210, 72, fill=CORAL, maxw=450); it = S.p["items"][:3]; st = 150 if len(it) < 3 else 118
        for i, x in enumerate(it):
            y = -80 + i * st; t = S.h(f"item{i + 1}"); txt(c, x["text"], -215, y, 56, "body", anchor="l", maxw=310)
            if T <= t: rect(c, 135, y - 34, 68, 68, None, 7, 8, key=f"bx{i}")
            elif x.get("mark", "check") == "x": u = S.q(t, t + .16); line(c, [(135, y - 34), (135 + 68 * u, y - 34 + 68 * u)], 20, RED); line(c, [(203, y - 34), (203 - 68 * u, y - 34 + 68 * u)], 20, RED)
            else: u = S.q(t, t + .2); p = [(120, y), (150, y + 34), (215, y - 48)]; line(c, p[:2] if u < .4 else [p[0], p[1], (lerp(150, 215, (u - .4) / .6), lerp(y + 34, y - 48, (u - .4) / .6))], 20, GREEN, key=f"ck{i}")
        if S.g("verdict") and T > S.h("verdict"): txt(c, S.g("verdict"), 0, 245, 88, fill=GREEN if all(i.get("mark", "check") == "check" for i in it) else RED, rot=-.06, sc=S.slam(S.h("verdict"), 2), maxw=450)
        c.restore()


@scene("box_reveal", "a shaking box opens and a little robot (or any mascot) pops out, speaks, then a receipt prints an amount", {"box": "text on the box"},
       {"speech": "text it says", "sign": "name on a hanging sign", "receipt_title": "text", "receipt_value": "text", "receipt_note": "text", "guest": "mascot kind that pops out", "place": "place"},
       {"open": .18, "sign": .4, "receipt": .55, "value": .78}, lambda S: [("rattle", S.a + .2), ("boing", S.h("open"))] + ([("pop", S.h("open") + .3)] if S.g("speech") else []) + ([("whoosh", S.h("sign"))] if S.g("sign") else []) + ([("printer", S.h("receipt")), ("stamp", S.h("value"))] if S.g("receipt_value") else []), (3.5, 12))
def box_reveal(c, S):
    T = S.T; op, rc, va = S.h("open"), S.h("receipt"), S.h("value"); rcp = bool(S.g("receipt_value")); q = eio(S.q(rc - .1, rc + .6)) if rcp else 0; z0 = lerp(1.45, 1, eio(S.q(op - .5, op + .5))); k = pr(z0, 1.45, 1)
    with cam(c, lerp(lerp(900, 960, k), 1290, q), lerp(lerp(680, 540, k), 600, q), lerp(z0 * lerp(1, 1.06, S.q(op, S.b)), 1.45, q), shake=S.shake(va, 10, .4) if rcp else 0):
        place(c, S.g("place", "lab"), S.seed % 4); rect(c, 420, 800, 1080, 44, BROWN, 9, 8, key="dsk", ht=True); [rect(c, x, 844, 50, 260, BROWN, 8) for x in (480, 1390)]; o = T > op; j = 0 if o else 10 * math.sin(T * 38) * S.q(S.a + .1, op)
        if o:
            rise = lerp(330, 0, min(1.12, elast(S.q(op, op + .75)))); H = dict(kind=S.g("guest", "box"), color=S.g("guest_color", TAN), label="", suit=GRAY, tie=CORAL)
            c.save(); c.rectangle(-500, -500, 3000, 1235); c.clip(); w = 60 * math.sin(T * 8); mascot(c, 900, 846 + rise, H, 1.12, "happy", .6 * abs(math.sin(T * 11)) if T < op + 1.2 else 0, (.5 * math.sin(T * 1.6), .1), L=(-150, -260 - w) if q < .2 else (-125, -160), R=(150, -260) if q < .2 else (170, -220), lean=.04 * math.sin(T * 3)); c.restore()
        c.save(); c.translate(j, 0)
        if not o: shape(c, [(740, 640), (1060, 640), (1060, 610), (740, 610)], TAN, 8, key="lid", ht=True)
        else: [shape(c, [(900 + sx * 165, 640), (900 + sx * 260, 600), (900 + sx * 250, 570), (900 + sx * 165, 610)], TAN, 7, key=f"fl{sx}") for sx in (-1, 1)]
        rect(c, 735, 640, 330, 165, TAN, 9, 4, sh=10, ht=True, key="crate"); txt(c, S.g("box"), 900, 722, 62, maxw=290); c.restore()
        if S.g("speech") and T > op + .25: bubble(c, 1300, 220, 500, 130, (1050, 330), S.g("speech"), 54, S.pop(op + .25) * (1 - q))
        if S.g("sign") and T > S.h("sign"): a = elast(S.q(S.h("sign"), S.h("sign") + .8)); c.save(); c.translate(500, -40); c.rotate(.04 * math.sin(T * 2.2)); [line(c, [(x, -100), (x, lerp(-200, 500, a))], 6) for x in (-130, 130)]; rect(c, -220, lerp(-400, 480, a), 440, 120, NAVY, 9, 14, sh=10, key="dsn"); txt(c, S.g("sign"), 0, lerp(-340, 540, a), 70, "body", CREAM, maxw=390); c.restore()
        if rcp and T > rc:
            h = lerp(0, 430, eo(S.q(rc, va - .15))); c.save(); c.translate(1290, 420); c.rotate(.03 + .012 * math.sin(T * 2.5)); p = [(-200, 0), (200, 0), (200, h)] + [(200 - 40 * (i + .5), h + (16 if i % 2 == 0 else 0)) for i in range(10)] + [(-200, h)]
            shape(c, p, WHITE, 8, sh=12, key="rcp"); c.rectangle(-200, 0, 400, h); c.clip(); txt(c, S.g("receipt_title"), 0, 52, 42, "body", maxw=360); line(c, [(-160, 90), (160, 90)], 5)
            if T > va: txt(c, S.g("receipt_value"), 0, 205, 128, fill=CORAL, sc=S.slam(va, 1.9), maxw=350)
            line(c, [(-160, 310), (160, 310)], 5); para(c, S.g("receipt_note", " "), 0, 362, 33, 360, "hand", 2); c.restore()


@scene("board_math", "a person at a blackboard writes 'A = B'; items on the right get crossed out or ticked", {"left_icon": "icon", "left": "text", "right_icon": "icon", "right": "text"},
       {"title": "text", "sign": "= | + | > | vs | ->", "crossed": "number 0-6 of the 6 right icons crossed out", "mark": "x | check"}, {"left": .25, "sign": .42, "right": .55, "cross": .7},
       lambda S: [("pop", S.h("left")), ("chalk", S.h("sign")), ("pop", S.h("right"))] + [("chalk", S.h("cross") + i * .13) for i in range(int(S.g("crossed", 0)))], (3, 9))
def board_math(c, S):
    T = S.T; fillall(c, "#f3dfb7"); rect(c, -50, 900, 2100, 300, BROWN, 0, amp=0); line(c, [(-50, 900), (2000, 900)], 9); wt = "#f4f1e4"
    with cam(c, 960, 540, S.drift(.05)):
        rect(c, 110, 110, 1180, 720, BROWN, 10, 14, sh=16, key="bbf"); rect(c, 145, 145, 1110, 650, "#2d5b50", 7, 6, key="bbd", ht=True); txt(c, S.g("title", " "), 700, 215, 64, "body", MUST, maxw=1000)
        if T > S.h("left"): icon(c, S.g("left_icon"), 380, 430, 1.7 * S.pop(S.h("left"))); para(c, S.g("left"), 380, 665, 70, 440, maxl=2, fill=wt, sc=S.pop(S.h("left")))
        if T > S.h("sign"): txt(c, S.g("sign", "="), 655, 470, 170, fill=wt, sc=S.pop(S.h("sign"), .2), maxw=150)
        if T > S.h("right"):
            for i in range(6):
                x, y = 835 + (i % 3) * 150, 385 + (i // 3) * 150; icon(c, S.g("right_icon"), x, y, .85 * S.pop(S.h("right") + i * .03, .2)); t = S.h("cross") + (i - 6 + int(S.g("crossed", 0))) * .13
                if i >= 6 - int(S.g("crossed", 0)) and T > t: icon(c, S.g("mark", "x"), x, y, S.pop(t, .15) * .95)
            para(c, S.g("right"), 985, 665, 70, 500, maxl=2, fill=wt, sc=S.pop(S.h("right")))
        w = 16 * math.sin(T * (14 if T < S.b - .6 else 2)); person(c, 1560, 1040, S.who(), 1.45, "happy", max(S.lip(), .3 * abs(math.sin(T * 9)) if T < S.b - .5 else 0), (-.8, -.1), L=(-210, -330 + w), R=(110, -90), lean=-.05)


@scene("balance", "a big pair of scales tips to one side", {"left_icon": "icon", "left": "text", "right_icon": "icon", "right": "text"}, {"heavy": "left | right | equal", "title": "text"}, {"left": .12, "right": .4, "tip": .62},
       lambda S: [("pop", S.h("left")), ("pop", S.h("right")), ("creak", S.h("tip"))], (3, 9))
def balance(c, S):
    T = S.T; bg = S.pick(MUST, MINT, PINK, SKY); fillall(c, bg); rays(c, 960, 420, CREAM, 16, T * .06, alpha=.3); k = {"left": -1, "right": 1}.get(S.g("heavy", "right"), 0); tp = S.h("tip"); a = (.02 * math.sin(T * 2.5) + (0 if T < tp else k * .2 * elast(S.q(tp, tp + 1.1))))
    with cam(c, 960, 540, S.drift(.05)):
        shape(c, [(925, 360), (995, 360), (1040, 930), (880, 930)], MUST, 9, ht=True, sh=10, key="pole"); rect(c, 760, 925, 400, 50, BROWN, 9, 10); c.save(); c.translate(960, 340); c.rotate(a); rect(c, -560, -16, 1120, 32, MUST, 8, 14, key="beam"); c.restore(); ell(c, 960, 340, 40, fill=CREAM, lw=9)
        for sx, sd in ((-1, "left"), (1, "right")):
            x, y = 960 + sx * 540 * math.cos(a), 340 + sx * 540 * math.sin(a); [line(c, [(x, y), (x + d, y + 280)], 6, key=f"ch{sx}{d}", amp=0) for d in (-170, 170)]; t = S.h(sd)
            if T > t: icon(c, S.g(sd + "_icon"), x, y + 280 - 105 - 120 * (1 - S.pop(t, .3)), 1.45)
            shape(c, [(x - 200, y + 280), (x + 200, y + 280), (x + 130, y + 335), (x - 130, y + 335)], CORAL, 8, key=f"pan{sx}", ht=True)
            if T > t: rect(c, x - 220, y + 360, 440, 104, WHITE, 8, 10, sh=8, key=f"lb{sx}"); txt(c, S.g(sd), x, y + 413, 58, maxw=400, sc=S.pop(t))
        if S.g("title"): txt(c, S.g("title"), 960, 130, 84, fill=WHITE, out=20, maxw=1500, sc=S.pop(S.a + .05), sh=6)


@scene("price_tag", "a hanging price tag shrinks (or grows) while a person wonders, then icons multiply", {"from": "text", "to": "text"},
       {"title": "text on the tag", "icons": "list of icons that multiply", "few": "text at 3 icons", "many": "text at 24 icons", "ask": "yes | no: a question mark"}, {"change": .35, "few": .58, "many": .78},
       lambda S: [("whoosh", S.a), ("slide_down", S.h("change")), ("ding", S.h("change") + .2)] + ([("popcorn", S.h("many"))] if S.g("icons") else []), (3.5, 11))
def price_tag(c, S):
    T = S.T; fillall(c, S.pick(MINT, SKY, PINK, "#f9d48f")); rays(c, 1300, 600, CREAM, 18, T * .06, alpha=.25); ch, fw, mn = S.h("change"), S.h("few"), S.h("many"); ic = S.g("icons", [])
    with cam(c, 960, 540, S.drift(.04), shake=S.shake(mn + .5, 5, .2) if ic else 0):
        c.save(); c.translate(430, -30); c.rotate(.07 * math.sin(T * 2.3)); a = S.pop(S.a, .45); line(c, [(0, -80), (0, lerp(-400, 230, a))], 8); c.translate(0, lerp(-700, 230, a)); s = lerp(1, .68, S.pop(ch, .4)) if S.g("grow") != "yes" else lerp(.68, 1, S.pop(ch, .4)); c.scale(s, s)
        shape(c, [(0, -60), (230, 90), (230, 560), (-230, 560), (-230, 90)], MUST, 10, sh=14, ht=True, key="tag"); ell(c, 0, 50, 30, fill=CREAM, lw=8); txt(c, S.g("title", "PRICE"), 0, 170, 70, "body", maxw=400); txt(c, S.g("from") if T < ch else S.g("to"), 0, 360, 200, fill=CORAL if T < ch else "#178070", sc=1 if T < ch else S.slam(ch, 1.6), maxw=410); c.restore()
        if not ic or T < fw - .5:
            person(c, 1330, 1120, S.who(), 1.5, "puzzled", 0, (-.8, -.3), L=(-120, -90), R=(80, -300), lean=.03 * math.sin(T * 2))
            if S.g("ask", "yes") == "yes": txt(c, "?", 1620, 400, 300, fill=CORAL, out=24, outc=WHITE, sc=S.pop(S.a + .7, .3), rot=.12 + .05 * math.sin(T * 4), sh=10)
        else:
            od = [8, 9, 10] + [i for i in sorted(range(24), key=lambda q: (q * 7) % 24) if i not in (8, 9, 10)]
            for i, o in enumerate(od): t = fw - .5 + i * .1 if i < 3 else mn + .05 + (i - 3) * .022; icon(c, ic[o % len(ic)], 870 + (o % 6) * 178, 220 + (o // 6) * 205 + 6 * math.sin(T * 3 + o), .95 * S.pop(t, .25))
            if S.g("few") and fw < T < mn: txt(c, S.g("few"), 1315, 740, 120, fill=CREAM, out=20, sc=S.pop(fw, .2), maxw=900)
        if S.g("many") and T > mn: txt(c, S.g("many"), 420, 920, 120, fill=CORAL, out=24, outc=WHITE, sc=S.slam(mn, 1.8), rot=-.05, sh=10, maxw=680)


@scene("machine", "a machine on a conveyor swallows one thing and spits out another", {"in_icon": "icon", "out_icon": "icon", "name": "text on the machine"}, {"in_text": "text", "out_text": "text", "place": "place"}, {"work": .35, "out": .6},
       lambda S: [("rattle", S.h("work")), ("ding", S.h("out"))], (3, 9))
def machine(c, S):
    T = S.T; w, o = S.h("work"), S.h("out"); busy = w < T < o + .3
    with cam(c, 960, 560, S.drift(.06), shake=2.5 if busy else 0):
        place(c, S.g("place", "factory"), S.seed % 4); rect(c, -80, 790, 2100, 56, INK, 8, 26, key="belt"); [ell(c, (i * 150 + T * 190) % 2250 - 100, 818, 17, fill=GRAY, lw=5) for i in range(15)]; [rect(c, x, 846, 40, 200, GRAY, 7) for x in (260, 1620)]
        for i in range(4):
            t = w - 1.5 + i * 1.15; x = lerp(-150, 800, pr(T, t, t + 1.7))
            if T > t and x < 790: icon(c, S.g("in_icon"), x, 715, .98)
            t = o + i * 1.0; x = lerp(1120, 2150, pr(T, t, t + 2.4))
            if T > t and x < 2140: icon(c, S.g("out_icon"), x, 715 - 40 * math.sin(math.pi * pr(T, t, t + .4)), 1.05)
        sq = .03 * math.sin(T * 26) if busy else 0; c.save(); c.translate(960, 846); c.scale(1 + sq, 1 - sq); rect(c, -260, -560, 520, 560, S.pick(CORAL, TEAL, NAVY, PLUM), 10, 24, ht=True, sh=16, key="mc"); rect(c, -290, -190, 60, 150, INK, 8, 8); rect(c, 230, -190, 60, 150, INK, 8, 8)
        for i in (0, 1): rect(c, -120 + i * 170, -680, 60, 130, GRAY, 8, 4, key=f"st{i}"); [ell(c, -90 + i * 170 + 14 * math.sin(T * 3 + j), -710 - 120 * ((T * .9 + j / 3 + i * .2) % 1), 24 + 18 * ((T * .9 + j / 3 + i * .2) % 1), None, WHITE, 5, key=f"sm{j}") for j in range(3) if busy]
        rect(c, -210, -500, 420, 110, CREAM, 8, 10, key="nm"); txt(c, S.g("name"), 0, -443, 64, maxw=380); ell(c, 0, -240, 100, fill=WHITE, lw=10, key="dial"); an = -2.2 + (2.6 + .5 * math.sin(T * 20) if busy else .4 * math.sin(T * 2)); line(c, [(0, -240), (80 * math.cos(an), -240 + 80 * math.sin(an))], 11, CORAL)
        [ell(c, -170 + i * 60, -80, 18, fill=(CORAL, MUST, GREEN)[i] if (int(T * 6) + i) % 3 == 0 or not busy else GRAY, lw=6) for i in range(3)]; c.restore()
        if S.g("in_text"): label(c, S.g("in_text"), 360, 520, 56, S.pop(S.a + .2), -.03, CREAM, maxw=520)
        if S.g("out_text") and T > o: label(c, S.g("out_text"), 1560, 520, 56, S.pop(o), .03, MUST, maxw=520)


@scene("split_compare", "screen split in two: two things side by side with short points, one can win", {"left": "{title, icon, points: [texts]}", "right": "{title, icon, points: [texts]}"}, {"winner": "left | right", "vs": "text in the middle"},
       {"left": .05, "right": .4, "winner": .85}, lambda S: [("whoosh", S.h("left")), ("whoosh", S.h("right"))] + ([("ding", S.h("winner"))] if S.g("winner") else []), (4, 12))
def split_compare(c, S):
    T = S.T; a, b = S.pick((TEAL, CORAL), (NAVY, MUST), (PLUM, MINT), (CORAL, NAVY)); fillall(c, a); k = eo(S.q(S.h("right") - .1, S.h("right") + .35))
    shape(c, [(lerp(2100, 1010, k), -60), (2200, -60), (2200, 1200), (lerp(2100, 910, k), 1200)], b, 12, amp=0, key="sp")
    for sd, x in (("left", 470), ("right", 1450)):
        D, t = S.p[sd], S.h(sd)
        if T < t: continue
        win = S.g("winner") == sd and T > S.h("winner"); z = S.pop(t) * (1 + (.06 * abs(math.sin(T * 6)) if win else 0)); txt(c, D["title"], x, 185, 110, fill=WHITE, out=24, sc=z, maxw=760, sh=8); icon(c, D["icon"], x, 420, 1.9 * z, .06 * math.sin(T * 2.5)); pts = D.get("points", [])[:3]
        for i, p in enumerate(pts): tt = t + .35 + i * (S.b - t - 1) / 6; rect(c, x - 340, 610 + i * 128, 680, 104, CREAM, 8, 14, sh=8, key=f"pt{i}") if T > tt else None; txt(c, p, x, 663 + i * 128, 52, "body", maxw=620, sc=S.pop(tt)) if T > tt else None
        if win: icon(c, "crown", x, 78, .8 * S.slam(S.h("winner"), 2)); confetti(c, T - S.h("winner"), S.seed, 50)
    if k > .9: s = S.pop(S.h("right") + .3); shape(c, star_pts(960, 420, 130 * s, 92 * s, 12, T * .4), MUST, 9, key="vs", sh=8); txt(c, S.g("vs", "VS"), 960, 420, 92, sc=s, maxw=170)


@scene("icon_row", "2 to 5 icons pop in one by one with short labels", {"items": "list of {icon, text}"}, {"title": "text", "arrows": "yes | no: a chain"}, {"first": .1, "last": .75},
       lambda S: [("pop", S.h("first") + (S.h("last") - S.h("first")) * i / max(1, len(S.p["items"]) - 1)) for i in range(len(S.p["items"]))], (2.5, 10))
def icon_row(c, S):
    T = S.T; bg = S.pick(SKY, MINT, "#f9d48f", LAV, PINK); fillall(c, bg); it = S.p["items"][:5]; n = len(it); g = 1740 / n; rays(c, 960, 1250, CREAM, 22, T * .03, alpha=.28)
    with cam(c, 960, 540, S.drift(.04)):
        if S.g("title"): para(c, S.g("title"), 960, 165, 92, 1500, maxl=1, fill=WHITE, out=22, sh=8, sc=S.pop(S.a))
        for i, x in enumerate(it):
            t = lerp(S.h("first"), S.h("last"), i / max(1, n - 1)); X = 90 + g * (i + .5); z = S.pop(t, .32); y = 520 + 10 * math.sin(T * 2.4 + i * 1.3)
            if z <= 0: continue
            R = min(150, g * .40); ell(c, X, y, R * z, R * z, [CREAM, WHITE][i % 2], 9, sh=12, ht=True, key=f"dc{i}"); icon(c, x["icon"], X, y, R / 108 * z, .05 * math.sin(T * 2 + i)); para(c, x["text"], X, y + R + 80, 66, g - 40, maxl=2, sc=z)
            if S.g("arrows") == "yes" and i and n > 1: u = S.q(t - .15, t + .1); x0, x1 = X - g + R + 14, X - R - 14; line(c, [(x0, 520), (lerp(x0, x1, u), 520)], 12); shape(c, [(x1 + 8, 520), (x1 - 26, 498), (x1 - 26, 542)], INK, 5) if u >= 1 else None


# ================================================================================================ people and places
@scene("crowd_talk", "three people in close-up, the middle one speaks; a word slams in", {}, {"shout": "text that slams in", "mood": "angry | scared | happy", "speaks": "true: the mouth follows the voice", "falling": "icon that rains behind", "thought": "text in a bubble"}, {"shout": .6},
       lambda S: [("whoosh", S.a)] + ([("stamp", S.h("shout"))] if S.g("shout") else []), (2, 8))
def crowd_talk(c, S):
    T = S.T; fillall(c, S.pick(CORAL, TEAL, NAVY, PLUM, MUST)); rays(c, 960, 900, CREAM, 16, T * .15, alpha=.16); sh = S.h("shout"); m = S.g("mood", "scared"); op = S.lip() or (.5 * abs(math.sin(T * 9)) if not S.g("thought") else 0); hot = T > sh - .4
    with cam(c, 960, 560, lerp(1, 1.1, eo(S.q(S.a, S.b))), shake=S.shake(sh, 5, .35) if S.g("shout") else 0):
        if S.g("falling"):
            for i in range(14): t = (T * .45 + i * .137) % 1; icon(c, S.g("falling"), (i * 263) % 2100 - 60, lerp(-160, 1280, t), .6, math.sin(T * 2 + i) * .8)
        person(c, 330, 1270, S.who(1), 1.75, m if m != "angry" else "scared", .22, (.8, 0), L=(-90, -250), R=(96, -250), off=1, lean=.03 * math.sin(T * 3)); person(c, 1600, 1270, S.who(2), 1.75, m if m != "angry" else "scared", .2, (-.8, 0), L=(-96, -250), R=(90, -250), off=2, lean=-.03 * math.sin(T * 3.3))
        up = -290 - 50 * op; person(c, 960, 1330, S.who(0), 2.15, m if hot or m != "angry" else "scared", op, L=(-150, up) if hot else (-100, -215), R=(150, up) if hot else (100, -215), lean=.03 * math.sin(T * 9) * op, hatdy=30 * op)
        if S.g("thought"): bubble(c, 1330, 190, 700, 160, (1090, 420), S.g("thought"), 62, S.pop(S.a + .3))
        if S.g("shout") and T > sh: txt(c, S.g("shout"), 960, 935, 220, fill=MUST, out=32, sc=S.pop(sh, .2), rot=-.04, sh=10, maxw=1500)


@scene("dialog", "two characters talk with speech bubbles", {"a": "{who: cast name or 'person', says: text}", "b": "{who: cast name or 'person', says: text}"}, {"place": "place", "mood_a": "mood", "mood_b": "mood"}, {"a": .08, "b": .52},
       lambda S: [("pop", S.h("a")), ("pop", S.h("b"))], (3, 10))
def dialog(c, S):
    T = S.T; ta, tb = S.h("a"), S.h("b"); turn = T > tb - .1
    with cam(c, lerp(930, 990, eio(S.q(tb - .4, tb + .2))), 560, S.drift(.07)):
        place(c, S.g("place", "office"), S.seed % 4)
        for sd, x, fl, t, i in (("a", 500, 1, ta, 0), ("b", 1420, -1, tb, 1)):
            on = (T > t) and (turn if sd == "b" else not turn); D = S.p[sd]; op = .55 * abs(math.sin(T * 10 + i)) if on and T < t + 2.2 else 0; m = S.g("mood_" + sd, "happy"); hy = 18 * math.sin(T * 8) if on else 0; kw = dict(L=(-110, -100), R=(130, -290 + hy) if on else (110, -100), lean=.03 * math.sin(T * 4 + i), flip=fl)
            if D.get("who") in S.cast: mascot(c, x, 1000, S.cast[D["who"]], 1.25, m, op, (.7, 0), **kw)
            else: person(c, x, 1000, S.who(i), 1.22, m, op, (.7, 0), **kw)
            if T > t: bubble(c, x + fl * 60, 190, 720, 150, (x + fl * 80, 385 if D.get("who") not in S.cast else 420), D["says"], 56, S.pop(t) * (1 if sd == "b" or not turn else lerp(1, .86, S.q(tb, tb + .2))))


@scene("stampede", "a crowd runs to a door (or away from something)", {"door": "text on the door sign"}, {"place": "place", "mood": "scared | happy"}, {}, lambda S: [("run", S.a), ("run", S.a + 1.0)], (1.8, 6))
def stampede(c, S):
    T = S.T; k = T - S.a; D = S.b - S.a; x0 = eio(S.q(S.a, S.b)) * 900; m = S.g("mood", "scared")
    with cam(c, 960 + x0, 540, 1, shake=3):
        fillall(c, SKY); place(c, S.g("place", "street"), S.seed % 4, -x0 * .9); rect(c, -200, 880, 3600, 400, "#e8d3ad", 0, amp=0); line(c, [(-200, 880), (3400, 880)], 9); rect(c, 2230, 250, 420, 640, CORAL, 11, 10, sh=16, key="ex", ht=True); rect(c, 2290, 390, 300, 500, INK, 9, key="exd"); rect(c, 2270, 270, 340, 96, WHITE, 8, 10, key="exs"); txt(c, S.g("door"), 2440, 320, 74, fill=CORAL, maxw=300)
        for row in (0, 1):
            for i in range(8):
                j = i + row * 8; sp = (470 + ((j * 53) % 9) * 16) * 2.1 / max(1.6, D); x = -520 + i * 235 + row * 90 + k * sp
                if x > 2400: continue
                p = T * 15 + j * 1.7; y = 930 + row * 110
                for q in range(3): u = (T * 2.2 + q / 3 + j * .2) % 1; ell(c, x - 70 - u * 90, y - 10 - u * 30, 26 * (1 - u) + 4, None, CREAM, 4, key=f"du{q}") if x > -300 else None
                person(c, x, y - 24 * abs(math.sin(p)), S.who(j), .92 + row * .12, m, .7, (.8, 0), L=(-120, -330 + 50 * math.sin(p)), R=(130, -330 - 50 * math.sin(p)), lean=.16, step=p, hatdy=30 * abs(math.sin(p)), off=j * .3)


@scene("shop", "the hero behind a market stall; goods pile up unsold or customers queue", {"sign": "text", "goods": "icon"}, {"mood": "bad (nobody comes) | good (a queue)", "hero": "cast name", "place": "place"}, {"react": .4},
       lambda S: [("pop", S.h("react") + i * .25) for i in range(3)], (2.2, 8))
def shop(c, S):
    T = S.T; good = S.g("mood", "bad") == "good"; rt = S.h("react")
    with cam(c, 1010, 560, lerp(1.02, 1.14, eio(S.q(S.a, S.b)))):
        place(c, S.g("place", "city" if good else "desert"), S.seed % 5, (T - S.a) * 6)
        if not good:
            for i in range(26):
                r, k = 0, i
                while k >= 7 - r: k -= 7 - r; r += 1
                icon(c, S.g("goods"), 1480 + k * 118 + r * 59 - 60, 850 - r * 100, .76, ((i * 37) % 9 - 4) * .02)
        for sx in (700, 1300): rect(c, sx - 14, 330, 28, 560, BROWN, 8)
        mascot(c, 1000, 900, S.H, 1, "happy" if good else "worry", .5 * abs(math.sin(T * 5)) if good else 0, (math.sin(T * 2.6) * .9, 0), L=(-130, -120 if not good else -300 + 20 * math.sin(T * 8)), R=(130, -120), lean=.02 * math.sin(T * 2)); rect(c, 640, 760, 720, 190, BROWN, 9, 8, sh=12, key="cnt", ht=True); txt(c, S.g("sign"), 1000, 856, 76, fill=CREAM, maxw=660)
        for i in range(8): a, b = 620 + i * 95, 95; shape(c, [(a, 270), (a + b, 270), (a + b + (i - 3.5) * 6, 380), (a + b / 2 + (i - 4) * 6, 414), (a + (i - 4.5) * 6, 380)], CORAL if i % 2 else CREAM, 7, key=f"aw{i}")
        [icon(c, S.g("goods"), 700 + i * 150, 706, .62) for i in range(5) if not good or T < rt + i * .25 + .2]
        if good:
            for i in range(5): x = 1480 + i * 190 - 24 * math.sin(T * 1.5); person(c, x, 1000 - 12 * abs(math.sin(T * 6 + i)), S.who(i), 1.0, "happy", .3, (-.8, 0), L=(-120, -300 if i % 2 else -110), R=(110, -110), off=i * .4)
            [bill(c, 330, lerp(760, 250, (T * .6 + i / 4) % 1), 120, 58, .3 * math.sin(T * 3 + i)) for i in range(4) if T > rt]
        else:
            x = lerp(-200, 620, S.q(S.a + .1, S.b)); y = 905 - 50 * abs(math.sin(T * 5)); [ell(c, x, y, 78 - i * 8, 52 + i * 5, "#d9a45f" if i == 0 else None, 6, rot=T * 5 + i * .55, ink=INK if i == 0 else "#7d5327", key=f"tw{i}") for i in range(6)]
            [txt(c, "?", 260 + i * 130, 420 - 40 * math.sin(i * 1.3 + T * 2), 190, fill=CORAL, out=20, outc=WHITE, sc=S.pop(rt + i * .25), rot=(i - 1) * .15, sh=8) for i in range(3)]


@scene("spotlight", "a dark stage, a question, the spotlight searches and finds the hero with a trophy", {"question": "text", "answer": "text the hero says"}, {"hero": "cast name", "trophy": "text on the cup, e.g. #1", "mood": "mood", "speaks": "true"}, {"question": .08, "found": .55, "answer": .66},
       lambda S: [("drum", S.h("question")), ("boing", S.h("found")), ("pop", S.h("answer"))], (3.5, 10))
def spotlight(c, S):
    T = S.T; qn, fd, an = S.h("question"), S.h("found"), S.h("answer"); q = eio(S.q(fd, fd + .6)); see = T > fd - .1
    with cam(c, 960, lerp(540, 640, q), lerp(1, 1.5, q) * lerp(1, 1.06, S.q(fd, S.b))):
        place(c, "stage", 0); sx = 960 if see else 960 + 520 * math.sin((T - S.a) * 3.6)

        def cup(c, l_):
            if l_ == "front": shape(c, [(70, -250), (190, -250), (172, -170), (140, -150), (120, -150), (88, -170)], MUST, 7, ht=True, key="cup"); rect(c, 118, -150, 24, 30, MUST, 6); rect(c, 92, -122, 76, 24, BROWN, 6); txt(c, S.g("trophy"), 130, -212, 38, maxw=90)
        if see: c.save(); c.rectangle(0, -200, 2000, 1140 if T < fd + .3 else 1400); c.clip(); m = S.g("mood", "worry"); mascot(c, 960, 960 + 560 * (1 - S.pop(fd - .05, .35)), S.H, 1.12, m, S.lip() or (.45 * abs(math.sin(T * 9)) if an < T < an + 1 else 0), (0 if T > an else .8 * math.sin(T * 5), -.1), L=(-150, -330 if T > fd + .3 else -120), R=(122, -96) if S.g("trophy") else (112, -100), held=cup if S.g("trophy") else None, lean=.03 * math.sin(T * 2.5)); c.restore()
        c.push_group(); src(c, mix(G.th.col("#14163a", "bg"), (0, 0, 0), .35), .82 * S.q(S.a, S.a + .25)); c.paint(); c.set_operator(cairo.OPERATOR_DEST_OUT); c.move_to(sx - 70, -300); c.line_to(sx + 70, -300); c.line_to(sx + 300, 920); c.line_to(sx - 300, 920); c.close_path(); c.set_source_rgba(0, 0, 0, .55); c.fill(); c.save(); c.translate(sx, 800); c.arc(0, 0, 330, 0, 7); c.restore(); c.set_source_rgba(0, 0, 0, .95); c.fill(); c.set_operator(cairo.OPERATOR_OVER); c.pop_group_to_source(); c.paint()
        if not see and T > qn: para(c, S.g("question"), 960, 300, 110, 1400, maxl=2, fill=MUST, out=20, sc=S.pop(qn), sh=6)
        if T > an: bubble(c, 1340, 440, 380, 130, (1120, 600), S.g("answer"), 60, S.pop(an))


@scene("journey", "a vehicle drives, sails or flies from one place to another along a dashed line", {"vehicle": "truck | ship | plane | car | rocket", "from": "text", "to": "text"}, {"from_icon": "icon", "to_icon": "icon", "distance": "text on a sign", "place": "sea | farm | desert | street | night"}, {"go": .15, "arrive": .85},
       lambda S: [("engine", S.h("go")), ("ding", S.h("arrive"))], (2.5, 9))
def journey(c, S):
    T = S.T; v = S.g("vehicle"); sky = v in ("plane", "rocket"); u = eio(S.q(S.h("go"), S.h("arrive"))); y0 = 800
    with cam(c, 960, 540, S.drift(.05)):
        place(c, S.g("place", {"ship": "sea", "plane": "farm", "rocket": "night"}.get(v, "desert")), S.seed % 5, u * 120); path_ = lambda k: (lerp(420, 1390, k), y0 - (330 * math.sin(math.pi * k) if sky else 10 * math.sin(T * 6)))
        for i in range(26):
            k = (i + .5) / 26
            if k < u: x, y = path_(k); ell(c, x, y + (70 if not sky else 0), 8, fill=CORAL, lw=3, amp=0)
        for x, k, ic, t in ((250, "from", S.g("from_icon", "building"), S.a + .05), (1680, "to", S.g("to_icon", "building"), S.a + .3)):
            z = S.pop(t); icon(c, ic, x, 690, 2.0 * z * (1 + (.08 * abs(math.sin(T * 8)) if k == "to" and u >= 1 else 0))); label(c, S.g(k), x, 930, 60, z, -.02, CREAM, maxw=400)
        x, y = path_(u); sl = 0 if not sky else -.5 * math.cos(math.pi * u) * (0 < u < 1); icon(c, v, x, y - (0 if sky else 10), 1.9, (1.57 * .6 if v == "rocket" else 0) + sl + .02 * math.sin(T * 20))
        if not sky and 0 < u < 1: [ell(c, x - 190 - 70 * ((T * 2 + i / 3) % 1), y + 40 - 40 * ((T * 2 + i / 3) % 1), 26 * ((T * 2 + i / 3) % 1) + 8, None, WHITE, 5, key=f"pf{i}") for i in range(3)]
        if S.g("distance"): label(c, S.g("distance"), 960, 190, 92, S.pop(S.h("go") + .2), -.03, MUST, maxw=1200)


@scene("timeline", "the hero walks along a road past signposts with dates", {"events": "list of 2-4 {date, text}"}, {"hero": "cast name", "place": "place"}, {"first": .08, "last": .8},
       lambda S: [("pop", lerp(S.h("first"), S.h("last"), i / max(1, len(S.p["events"]) - 1))) for i in range(len(S.p["events"]))], (4, 13))
def timeline(c, S):
    T = S.T; E = S.p["events"][:4]; n = len(E); gap = 900; f, l_ = S.h("first"), S.h("last"); u = S.q(f, l_) * (n - 1); i = min(int(u), max(0, n - 2)); fr = eio(cl((u - i) * 1.5)) if n > 1 else 0; X = (i + fr) * gap; mv = n > 1 and 0 < fr < 1
    with cam(c, 960, 560, S.drift(.03)):
        place(c, S.g("place", "farm"), S.seed % 5, X * .12); rect(c, -260, 880, 2500, 420, GRAY, 0, amp=0); line(c, [(-260, 880), (2240, 880)], 9); [rect(c, (k * 220 - X * 1.0) % 2420 - 260, 985, 120, 20, CREAM, 0, amp=0) for k in range(11)]
        for k, e in enumerate(E):
            x = 1150 + k * gap - X
            if not -500 < x < 2400: continue
            z = S.pop(lerp(f, l_, k / max(1, n - 1)) - .1, .35) if k else S.pop(S.a)
            if z > 0: rect(c, x - 16, 560, 32, 330, BROWN, 8, key="pst"); c.save(); c.translate(x, 400); c.scale(z, z); c.rotate(.02 * math.sin(T * 2 + k)); rect(c, -330, -190, 660, 370, CREAM, 9, 16, sh=12, ht=True, key=f"sg{k}"); rect(c, -330, -190, 660, 130, (CORAL, TEAL, NAVY, PLUM)[k % 4], 9, 16, key="sgt"); txt(c, e["date"], 0, -122, 92, fill=WHITE, maxw=600); para(c, e["text"], 0, 60, 62, 600, "body", 3); c.restore()
        mascot(c, 520, 1010, S.H, 1.15, "happy", 0, (.8, -.3 if not mv else 0), L=(-112, -110 + (30 * math.sin(T * 9) if mv else 0)), R=(116, -110 - (30 * math.sin(T * 9) if mv else 0)), step=T * 9 if mv else None, lean=.06 if mv else .02 * math.sin(T * 2))


# ================================================================================================ events
@scene("newspaper", "a spinning newspaper lands with the headline", {"headline": "text"}, {"paper": "name of the paper (invented or generic, e.g. THE DAILY NEWS)", "date": "text", "icon": "icon for the picture"}, {"land": .25},
       lambda S: [("whoosh", S.a), ("stamp", S.h("land"))], (2.2, 8))
def newspaper(c, S):
    T = S.T; fillall(c, S.pick(MUST, CORAL, TEAL, NAVY)); rays(c, 960, 540, CREAM, 18, T * .1, alpha=.2); l_ = S.h("land"); u = eo(S.q(S.a, l_)); z = lerp(.1, 1, u) * lerp(1, 1.07, S.q(l_, S.b))
    with cam(c, 960, 540, 1, shake=S.shake(l_, 8, .3)):
        c.save(); c.translate(960, 540); c.rotate((1 - u) * 12.5 - .05); c.scale(z, z); [rect(c, -610 + d, -470 + d, 1220, 940, "#e9dfc8", 7, 4, key=f"np{d}") for d in (22, 11)]; rect(c, -610, -470, 1220, 940, "#f4ecd9", 9, 4, sh=16, key="np"); txt(c, S.g("paper", "THE DAILY NEWS"), 0, -395, 84, maxw=1100); line(c, [(-570, -335), (570, -335)], 6); txt(c, S.g("date", " "), 0, -302, 34, "body", maxw=900); line(c, [(-570, -270), (570, -270)], 6)
        para(c, S.g("headline"), 0, -110, 150, 1120, maxl=2, lead=1.05); rect(c, -570, 60, 520, 360, S.pick(SKY, PINK, MINT), 8, key="ph", ht=True); icon(c, S.g("icon", "question"), -310, 240, 2.1); [line(c, [(0, 80 + i * 42), (560 if i % 4 != 3 else 400, 80 + i * 42)], 9, GRAY, key=f"nl{i}") for i in range(9)]; c.restore()


@scene("clock_deadline", "a giant clock races while the hero sweats; a deadline slams in", {"deadline": "text"}, {"label": "text under it", "hero": "cast name"}, {"deadline": .55}, lambda S: [("ticks", S.a + .2), ("ticks", S.a + 1.1), ("alarm", S.h("deadline"))], (2.5, 8))
def clock_deadline(c, S):
    T = S.T; d = S.h("deadline"); fillall(c, S.pick("#27306b", PLUM, "#23443f")); rays(c, 600, 520, CREAM, 24, -T * .1, alpha=.1); al = T > d
    with cam(c, 960, 540, S.drift(.06), shake=S.shake(d, 10, .8)):
        r = .04 * math.sin(T * 40) if al and T < d + .9 else 0; c.save(); c.translate(600, 560); c.rotate(r); [ell(c, sx * 190, -330, 90, fill=MUST, lw=10, key=f"bl{sx}") for sx in (-1, 1)]; ell(c, 0, 0, 360, fill=CORAL, lw=12, sh=16, ht=True); ell(c, 0, 0, 300, fill=WHITE, lw=10)
        [line(c, [(250 * math.cos(i * math.tau / 12), 250 * math.sin(i * math.tau / 12)), (280 * math.cos(i * math.tau / 12), 280 * math.sin(i * math.tau / 12))], 14, key=f"tk{i}") for i in range(12)]; m = lerp(0, 22, eio(S.q(S.a, d))) - math.pi / 2; line(c, [(0, 0), (150 * math.cos(m / 12 - 1.2), 150 * math.sin(m / 12 - 1.2))], 24); line(c, [(0, 0), (230 * math.cos(m), 230 * math.sin(m))], 16, CORAL); ell(c, 0, 0, 22, fill=INK, lw=0); c.restore()
        mascot(c, 1400, 1050, S.H, 1.15, "scared" if al else "worry", .7 if al else 0, (-.8, -.2), L=(-104, -290), R=(104, -290), lean=.03 * math.sin(T * 18), blink=False if al else None); [icon(c, "drop", 1400 + sx * (170 + 60 * ((T * 1.4 + i / 2) % 1)), 620 - 60 * math.sin(math.pi * ((T * 1.4 + i / 2) % 1)), .28, sx * .6) for sx in (-1, 1) for i in range(2)]
        big(c, S, S.g("deadline"), 1400, 200, 180, d, MUST, INK, maxw=860)
        if S.g("label") and T > d + .3: txt(c, S.g("label"), 1400, 360, 66, "body", CREAM, out=12, sc=S.pop(d + .3), maxw=860)


@scene("domino", "big dominoes with words fall one after another", {"labels": "list of 3-6 short texts"}, {"hero": "cast name"}, {"push": .2, "end": .8}, lambda S: [("thud" if i == len(S.p["labels"]) - 1 else "stamp", lerp(S.h("push") + .3, S.h("end"), i / max(1, len(S.p["labels"]) - 1))) for i in range(len(S.p["labels"]))], (3, 9))
def domino(c, S):
    T = S.T; L = S.p["labels"][:6]; n = len(L); fillall(c, S.pick("#f3cfa2", MINT, SKY)); rect(c, -100, 900, 2200, 300, BROWN, 0, amp=0); line(c, [(-100, 900), (2100, 900)], 9); g = min(330, 860 / (n - 1)); ps = S.h("push")
    with cam(c, 960, 540, S.drift(.04), shake=S.shake(S.h("end"), 12, .4)):
        pu = T > ps - .25; mascot(c, 210, 985, S.H, 1.05, "smug" if T < ps else "scared", 0 if T < ps else .5, (.8, 0), L=(-110, -100), R=(150 if pu else 110, -250 if pu else -110), lean=.12 if ps - .25 < T < ps + .3 else 0)
        for i in range(n - 1, -1, -1):
            t = lerp(ps + .05, S.h("end") - .3, i / max(1, n - 1)); a = ei(S.q(t, t + .42)) * (math.acos(min(.98, g / 470)) * 0 + (1.13 if i < n - 1 else 1.5)); x = 480 + i * g; c.save(); c.translate(x + 90, 900); c.rotate(a); rect(c, -90, -470, 90, 470, (CORAL, MUST, TEAL, NAVY, PLUM, GREEN)[i % 6], 9, 12, sh=8, ht=True, key=f"dm{i}"); c.save(); c.translate(-45, -235); c.rotate(-math.pi / 2); txt(c, L[i], 0, 0, 62, fill=WHITE, out=10, maxw=420); c.restore(); c.restore()


@scene("bubble_burst", "a balloon with a word is pumped bigger and bigger until it pops", {"label": "text on the balloon"}, {"after": "text after the pop", "pumps": "icon pumped in", "hero": "cast name"}, {"pop": .68}, lambda S: [("pump", S.a + .3 + i * .55) for i in range(max(1, int((S.h("pop") - S.a - .4) / .55)))] + [("bang", S.h("pop"))], (3, 9))
def bubble_burst(c, S):
    T = S.T; p = S.h("pop"); fillall(c, S.pick(SKY, PINK, MINT, "#f9d48f")); rect(c, -100, 920, 2200, 300, TEAL, 0, amp=0); line(c, [(-100, 920), (2100, 920)], 9); k = S.q(S.a, p); R = lerp(110, 390, k) + 8 * math.sin(T * 11)
    with cam(c, 960, 540, S.drift(.04), shake=S.shake(p, 18, .6)):
        pm = abs(math.sin((T - S.a - .3) * math.pi / .55)) if T < p else 0; rect(c, 430, 780, 90, 150, GRAY, 8, 8); line(c, [(475, 780), (475, 700 + 60 * pm)], 14); line(c, [(415, 700 + 60 * pm), (535, 700 + 60 * pm)], 18); line(c, [(520, 900), (800, 905), (1150, 880)], 14, smooth=True)
        mascot(c, 330, 985, S.H, 1.05, "happy" if T < p else "scared", .3 if T < p else .8, (.8, -.5), L=(-100, -130), R=(140, -300 + 60 * pm) if T < p else (140, -330), lean=.05 + .06 * pm, flip=1)
        if T < p:
            cy = 870 - R; tr = 5 * k * math.sin(T * 50); shape(c, [(1150 + tr - 22, 868), (1150 + tr + 22, 868), (1150 + tr, 835)], CORAL, 7); ell(c, 1150 + tr, cy, R, R * .96, CORAL, 10, ht=True, sh=12, key="bal"); ell(c, 1150 + tr - R * .4, cy - R * .45, R * .16, R * .1, WHITE, 0, rot=-.6); txt(c, S.g("label"), 1150 + tr, cy, R * .5, fill=WHITE, out=R * .07, maxw=R * 1.7)
            if S.g("pumps"): u = ((T - S.a) * 1.1) % 1; icon(c, S.g("pumps"), lerp(540, 1120, u), 885 - 40 * math.sin(math.pi * u), .5)
        else:
            e = S.q(p, p + .5); r = random.Random(3)
            if e < 1: shape(c, star_pts(1150, 500, 560 * (.5 + e), 330 * (.5 + e), 11, .2), MUST, 10, key="bg"); txt(c, "POP!", 1150, 500, 260, fill=CORAL, out=34, outc=WHITE, rot=-.1)
            for i in range(16): a = r.uniform(0, 6.3); v = r.uniform(400, 1000); u = T - p; x, y = 1150 + v * u * math.cos(a), 480 + v * u * math.sin(a) + 900 * u * u; c.save(); c.translate(x, y); c.rotate(u * 9 + i); shape(c, [(-30, -18), (34, -6), (4, 30)], CORAL, 5, key=f"sc{i}"); c.restore()
            if S.g("after") and T > p + .45: para(c, S.g("after"), 1180, 460, 150, 1150, maxl=2, fill=WHITE, out=28, sc=S.pop(p + .45), sh=10)


@scene("gavel", "a judge bangs the gavel and the verdict slams in", {"verdict": "text"}, {"case": "text on the bench"}, {"bang": .55}, lambda S: [("gavel", S.h("bang")), ("gavel", S.h("bang") + .28)], (2.2, 8))
def gavel(c, S):
    T = S.T; b = S.h("bang"); fillall(c, S.pick("#6b3f2a", "#3d4a6b", "#4a2545"))
    with cam(c, 960, 540, S.drift(.05), shake=max(S.shake(b, 12, .3), S.shake(b + .28, 12, .3))):
        [rect(c, x, 60, 70, 700, CREAM, 8, key="cl", ht=True) for x in (120, 1730)]; [rect(c, x - 20, 40, 110, 40, CREAM, 8) for x in (120, 1730)]; icon(c, "bank", 960, 170, 1.4); P = dict(S.who(0), hat="curly", hair=WHITE, suit=INK, glasses=True, beard=False); sw = -.9 * (1 - eo(S.q(b - .1, b))) + .5 * math.sin(S.q(b + .02, b + .28) * math.pi) * -1 if T < b + .3 else 0
        if T < b - .5: sw = -.5 + .06 * math.sin(T * 3)
        person(c, 820, 1010, P, 1.5, "angry", .6 if T > b else .3 * abs(math.sin(T * 8)), (.3, .1), L=(-120, -190), R=(230, -330 + sw * 160), lean=.02 * math.sin(T * 3)); rect(c, 330, 740, 1260, 420, BROWN, 11, 10, sh=14, ht=True, key="bn"); rect(c, 280, 700, 1360, 60, "#8a5a34", 10, 8); txt(c, S.g("case", " "), 960, 890, 84, fill=CREAM, maxw=1100); rect(c, 1190, 668, 180, 36, "#8a5a34", 8, 8)
        c.save(); c.translate(1130, 520 + sw * 200); c.rotate(sw * .9); rect(c, 0, -14, 190, 28, TAN, 8, 10); rect(c, 120, -74, 100, 148, BROWN, 9, 12, ht=True, key="gv"); c.restore()
        if T > b + .28: label(c, S.g("verdict"), 1420, 330, 110, S.slam(b + .28, 2.4), -.08, RED, WHITE, maxw=760)


@scene("heist", "a thief sneaks past a vault with the goods while a beam sweeps", {"sack": "text on the sack"}, {"vault": "text on the vault", "goods": "icon in the vault", "alarm": "text when the alarm goes"}, {"alarm": .75}, lambda S: [("sneak", S.a + .2 + i * .42) for i in range(max(1, int((S.h("alarm") - S.a - .3) / .42)))] + ([("alarm", S.h("alarm"))] if S.g("alarm") else []), (3, 9))
def heist(c, S):
    T = S.T; al = T > S.h("alarm") and S.g("alarm"); fillall(c, "#27306b" if not al else "#7a2035"); u = S.q(S.a, S.b); x = lerp(900, 1500, u)
    with cam(c, 960, 540, S.drift(.05), shake=4 if al else 0):
        [line(c, [(a, 0), (a, 880)], 3, "#3a4690", amp=0) for a in range(0, 1960, 120)]; rect(c, -60, 880, 2100, 300, INK, 0, amp=0); ell(c, 480, 480, 330, fill=GRAY, lw=12, ht=True, sh=14); ell(c, 480, 480, 262, fill=INK, lw=10); [icon(c, S.g("goods", "bag"), 380 + (i % 3) * 100, 560 - (i // 3) * 100, .6) for i in range(6)]
        c.save(); c.translate(170, 480); c.scale(.42, 1); ell(c, 0, 0, 320, fill=MUST, lw=14, ht=True, key="vd"); [line(c, [(0, 0), (170 * math.cos(i * 2.09 + .5), 170 * math.sin(i * 2.09 + .5))], 24, key=f"vs{i}") for i in range(3)]; c.restore(); label(c, S.g("vault", " "), 480, 110, 64, 1, 0, CREAM) if S.g("vault") else None
        tp = abs(math.sin(T * math.pi / .42)); P = dict(skin=S.who(0)["skin"], hat="hood", suit=GRAY, tie=INK, w=1, h=1)

        def sack(c, l_):
            if l_ == "back": shape(c, [(-230, -330), (-130, -380), (-70, -300), (-60, -190), (-120, -130), (-230, -140), (-280, -220)], TAN, 9, smooth=True, ht=True, key="sk"); txt(c, S.g("sack"), -178, -222, 46, maxw=165)
        person(c, x, 990 - 14 * tp, P, 1.25, "scared" if al else "smug", .6 if al else 0, (.7 * math.sin(T * 3), 0), L=(-96, -345), R=(120, -230 + 20 * tp), lean=.1 + .05 * math.sin(T * 7), step=T * math.pi / .42, held=sack)
        a = .7 * math.sin(T * 1.6); c.move_to(1500, -40); c.line_to(1500 + 1300 * math.sin(a - .13), 1200); c.line_to(1500 + 1300 * math.sin(a + .13), 1200); c.close_path(); src(c, G.th.col(CREAM, "raw"), .16); c.fill()
        if al: txt(c, S.g("alarm"), 1150, 250, 190, fill=MUST, out=32, sc=S.slam(S.h("alarm")) * (1 + .05 * math.sin(T * 14)), rot=-.04, sh=10, maxw=1300)


@scene("idea", "a light bulb moment: the hero thinks, then the idea pops up above with rays", {"idea_icon": "icon"}, {"text": "text under the idea", "place": "place", "hero": "cast name"}, {"idea": .4}, lambda S: [("ding", S.h("idea")), ("pop", S.h("idea") + .25)], (2.2, 8))
def idea(c, S):
    T = S.T; t = S.h("idea"); on = T > t
    with cam(c, lerp(820, 960, eio(S.q(t - .2, t + .3))), 560, lerp(1.15, 1, eio(S.q(t - .2, t + .3))) * S.drift(.04)):
        place(c, S.g("place", "room"), S.seed % 4)
        if on: rays(c, 1260, 430, MUST, 16, T * .3, 1600, .45 * S.q(t, t + .3))
        mascot(c, 620, 1010, S.H, 1.3, "happy" if on else "puzzled", .7 if on and T < t + 1 else 0, (.7, -.6) if on else (math.sin(T * 2), -.6), L=(-112, -100), R=(130, -350) if on else (70, -230), sq=-.08 * math.sin(S.q(t, t + .4) * math.pi), lean=.02 * math.sin(T * 2))
        if not on: [ell(c, 800 + i * 70, 440 - i * 55, 14 + i * 9, fill=WHITE, lw=6, key=f"th{i}") for i in range(3) if T > S.a + .2 + i * .2]
        if on:
            z = S.pop(t, .35); ell(c, 1260, 430, 210 * z, 210 * z, CREAM, 10, sh=14, ht=True, key="idb"); icon(c, S.g("idea_icon"), 1260, 430, 1.9 * z, .06 * math.sin(T * 3))
            if S.g("text") and T > t + .25: para(c, S.g("text"), 1260, 800, 100, 1050, maxl=2, fill=WHITE, out=22, sc=S.pop(t + .25), sh=8)


@scene("title_card", "chapter or title card: big words with the hero peeking in", {"title": "text"}, {"kicker": "small text above", "icon": "icon", "hero": "cast name"}, {"title": .1}, lambda S: [("whoosh", S.a), ("stamp", S.h("title"))], (1.6, 6))
def title_card(c, S):
    T = S.T; a, b = S.pick((CORAL, CREAM), (TEAL, MUST), (NAVY, CORAL), (PLUM, MUST), (MUST, CORAL)); fillall(c, a); rays(c, 960, 1200, b, 20, T * .07, alpha=.3)
    with cam(c, 960, 540, S.drift(.06)):
        if S.g("icon"): icon(c, S.g("icon"), 960, 200, 1.5 * S.pop(S.a + .05), .08 * math.sin(T * 3))
        if S.g("kicker"): label(c, S.g("kicker"), 960, 330 if S.g("icon") else 250, 56, S.pop(S.a + .05), -.02, CREAM)
        if T > S.h("title"): para(c, S.g("title"), 960, 560, 190, 1600, maxl=2, fill=WHITE, out=34, sc=S.slam(S.h("title"), 1.7), sh=14)
        mascot(c, 960, lerp(1650, 1330, S.pop(S.a + .35, .4)), S.H, 1.15, "happy", 0, (.8 * math.sin(T * 1.8), -.5), L=(-128, -330 + 10 * math.sin(T * 8)), R=(120, -150))


@scene("ending", "warm closing picture: the cast waves together under a line of text", {"text": "text"}, {"place": "place", "icon": "icon"}, {"text": .15}, lambda S: [("win", S.h("text"))], (2.5, 9))
def ending(c, S):
    T = S.T; t = S.h("text"); C = list(S.cast.values())[:3]
    with cam(c, 960, 540, S.drift(.05)):
        place(c, S.g("place", "city"), S.seed % 5, (T - S.a) * 6); n = len(C); w = 20 * math.sin(T * 9)
        for j, x in enumerate((200, 1720)): person(c, x, 1030 - 12 * abs(math.sin(T * 5 + j)), S.who(j), 1.2, "happy", .4, ((1, -1)[j] * .5, 0), L=(-130, -420 + w), R=(130, -420 - w) if j else (110, -110), off=j)
        for i, H in enumerate(C): mascot(c, 960 + (i - (n - 1) / 2) * 400, 1010, H, 1.15, "happy", .6 * abs(math.sin(T * 5 + i)) if T < t + 1.4 else 0, L=(-112, -100), R=(130, -340 + w), lean=.04 * math.sin(T * 3 + i))
        para(c, S.g("text"), 960, 260, 130, 1600, maxl=2, fill=MUST, out=28, sc=S.pop(t), sh=12) if T > t else None
