"""Cartoon story videos (styles `cartoon` and `cartoon_*`, 20 Dec 2026): company, money, history and how-it-works stories
told by our own cut-out characters. Everything is drawn by code: no AI pictures, no stock clips, no GPU.

  python3 cartoon.py setup                    -> the drawing library works (fetched once if missing), one test frame
  python3 cartoon.py recipe --job <dir> [--style cartoon] [--notes "<Notes cell>"] [--language en]
                                              -> cartoon_recipe.json: this video's look, colours, people, music
  python3 cartoon.py guide                    -> every ready-made scene with its parameters, icons, mascots, places
  python3 cartoon.py check  --job <dir>       -> checks cartoon.json (Muse writes it) against script.txt
  python3 cartoon.py plan   --job <dir>       -> after the voice: cartoon_plan.json (every scene and moment timed to the words)
  python3 cartoon.py sheet  --job <dir>       -> preview/sheet_NN.jpg: two frames of every scene, look before rendering
  python3 cartoon.py render --job <dir> [--music auto|none|file.mp3] [--music-db -22]
                                              -> out/video.mp4, description.txt, timestamps.txt, then verify
  python3 cartoon.py verify --job <dir>
Every command prints one JSON line ({"ok": ...}) like the other scripts. A stopped render goes on where it stopped.
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import StepError, log, main_wrap, probe, read_json, write_json  # noqa: E402

FPS, SR, LEAD, TAIL, LOOKS_KEEP = 30, 48000, 0.25, 1.6, 40
VER = 1                                    # part of every scene file's name: a new engine never reuses old frames
TRANSITIONS = ("rip", "iris", "stripes", "slide", "spin", "dots")
MUSIC = ("sneaky", "swing", "bright", "tense", "lofi", "march")
POOLS = ("look", "palette", "head", "transition", "music")
PLAN_STYLE = re.compile(r"^cartoon(?:_(\w+))?$")


def work_dir(job): return Path(job).resolve().parent.parent
def jid(job): return Path(job).resolve().name


# ================================================================================================ recipe
def parse_notes(notes):
    m = re.search(r"cartoon\s*:\s*([^\n]+)", notes or "", re.I); out = {}
    for part in (m.group(1).split(";") if m else []):
        if "=" in part:
            k, v = part.split("=", 1); out[k.strip().lower()] = v.strip().lower()
    return out


def cmd_recipe(a):
    import cartoon_draw as D
    job = Path(a.job); job.mkdir(parents=True, exist_ok=True); f = parse_notes(a.notes); m = PLAN_STYLE.match(a.style or "cartoon")
    if not m:
        raise StepError("cartoon_recipe", f"style '{a.style}' is not a cartoon style", retry=False)
    if m.group(1):
        f.setdefault("look", m.group(1))
    opts = {"look": list(D.THEMES), "palette": list(D.PALETTES), "transition": list(TRANSITIONS), "music": list(MUSIC)}
    for k, v in list(f.items()):
        if v == "random":
            del f[k]
        elif k not in opts:
            raise StepError("cartoon_recipe", f"unknown option '{k}': use {', '.join(opts)}", retry=False)
        elif v not in opts[k]:
            raise StepError("cartoon_recipe", f"{k}={v}: use one of {', '.join(opts[k])}", retry=False)
    have = read_json(job / "cartoon_recipe.json", {}) or {}
    if have and have.get("forced") == f:
        return {"recipe": {k: have[k] for k in POOLS}, "kept": True}
    seed = int(hashlib.md5(jid(job).encode()).hexdigest()[:8], 16); looks = read_json(work_dir(job) / "cartoon_looks.json", {}) or {}
    recent = [v["recipe"] for k, v in sorted(looks.items(), key=lambda kv: -kv[1].get("t", 0)) if k != jid(job)][:LOOKS_KEEP]; best = None
    for n in range(80):           # the draw furthest from the last videos; the newest ones count most
        r = random.Random(seed + 7919 * n); c = {k: f.get(k) or r.choice(v) for k, v in opts.items()}; c["head"] = r.choice(D.THEMES[c["look"]]["head"])
        near = max([sum(c[k] == x.get(k) for k in POOLS) / len(POOLS) - .02 * i for i, x in enumerate(recent)] or [0])
        if best is None or near < best[0] - 1e-9:
            best = (near, c, n)
    r = dict(best[1], seed=seed + 7919 * best[2], language=a.language or "en", forced=f, closest_recent=round(max(0, best[0]), 2))
    write_json(job / "cartoon_recipe.json", r)
    return {"recipe": {k: r[k] for k in POOLS}, "closest_recent_video_shares": r["closest_recent"]}


def recipe(job):
    r = read_json(Path(job) / "cartoon_recipe.json", {}) or {}
    if not r:
        raise StepError("cartoon", "no cartoon_recipe.json: run recipe first", retry=False)
    return r


# ================================================================================================ guide and check
def cmd_guide(a):
    import cartoon_draw as D
    import cartoon_scenes as S
    o = []
    for n, s in S.SCENES.items():
        o.append(f"### {n}  ({s['secs'][0]}-{s['secs'][1]} s)\n{s['about']}")
        o += [f"- **{k}** (needed): {v}" for k, v in s["req"].items()] + [f"- {k}: {v}" for k, v in s["opt"].items()]
        if s["hits"]: o.append("- moments (`at`): " + ", ".join(s["hits"]))
    o += ["", "icons: " + ", ".join(D.ICONS), "mascot kinds: " + ", ".join(D.HEADS), "places: " + ", ".join(D.PLACES),
          "moods: happy, scared, worry, angry, sad, smug, puzzled, tired", "colours: " + ", ".join(COLORS) + " or #rrggbb"]
    print("\n".join(o)); return {"scenes": len(S.SCENES), "icons": len(D.ICONS), "mascots": len(D.HEADS)}


COLORS = {"navy": "#2f3c7e", "coral": "#f0523c", "mustard": "#f6b92f", "teal": "#1f9f8b", "mint": "#a8dcc6", "sky": "#8fcbe9", "pink": "#f7b8a6", "lavender": "#b9a9e3",
          "plum": "#6a3f7d", "green": "#57b65f", "red": "#d8342b", "gray": "#9aa0b5", "brown": "#b98250", "tan": "#d9a873", "olive": "#7d8f3a", "white": "#fffaf0", "black": "#1d2143"}
def hexcol(v): return COLORS.get(str(v).lower(), v)


def load(job):
    p = Path(job) / "cartoon.json"
    if not p.exists():
        raise StepError("cartoon_check", "cartoon.json missing: write it first (references/cartoon.md)", retry=False)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise StepError("cartoon_check", f"cartoon.json is not valid JSON: {e}", retry=False)
    if not isinstance(d, dict) or not isinstance(d.get("scenes"), list) or not isinstance(d.get("cast"), dict) or not d["cast"]:
        raise StepError("cartoon_check", "cartoon.json needs 'cast' (1-6 mascots) and 'scenes'", retry=False)
    return d


def toks(s): return str(s).split()
def norm(s): return re.sub(r"[^\w]+", "", str(s).lower())


def find(phrase, words):
    """index in words where phrase starts (punctuation and case ignored); None if it is not there"""
    p = [x for x in (norm(t) for t in toks(phrase)) if x]; w = [norm(t) for t in words]
    return next((i for i in range(len(w)) if p and w[i:i + len(p)] == p), None)


def problems_of(job, d):
    import cartoon_draw as D
    import cartoon_scenes as S
    bad = []; say = lambda i, t: bad.append(f"scene {i + 1}: {t}")
    for k, h in d["cast"].items():
        if not isinstance(h, dict) or h.get("kind") not in D.HEADS: bad.append(f"cast {k}: kind must be one of {', '.join(D.HEADS)}")
        elif any(h.get(c) and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(hexcol(h[c]))) for c in ("color", "suit", "tie")): bad.append(f"cast {k}: colours are #rrggbb or a name from guide")
        elif len(str(h.get("label", ""))) > 16: bad.append(f"cast {k}: label at most 16 characters")
    if len(d["cast"]) > 6: bad.append("cast: at most 6 mascots")
    script = toks((Path(job) / "script.txt").read_text(encoding="utf-8")); got = [t for s in d["scenes"] for t in toks(s.get("text", ""))]
    if [norm(t) for t in got] != [norm(t) for t in script]:
        i = next((i for i, (x, y) in enumerate(zip(got + [""] * 9, script + [""] * 9)) if norm(x) != norm(y)), 0)
        bad.append(f"the scenes' texts joined must be script.txt word for word: they differ at word {i + 1} (scenes '{' '.join(got[i:i + 5])}', script '{' '.join(script[i:i + 5])}')")
    used, n = {}, len(d["scenes"]); cap = max(2, math.ceil(n / 8)); prev = None

    def text_len(i, k, v, m):
        if len(str(v)) > m: say(i, f"{k} is {len(str(v))} characters, at most {m}")
    for i, s in enumerate(d["scenes"]):
        nm, p = s.get("scene"), s.get("params") or {}
        if nm not in S.SCENES: say(i, f"unknown scene '{nm}'"); prev = None; continue
        sp = S.SCENES[nm]; used[nm] = used.get(nm, 0) + 1
        if nm == prev: say(i, f"'{nm}' twice in a row: use another scene")
        prev = nm
        for k in sp["req"]:
            if p.get(k) in (None, "", []): say(i, f"'{nm}' needs '{k}' ({sp['req'][k]})")
        allp = {**sp["req"], **sp["opt"], "hero": "", "speaks": "", "mood": "", "icon": "", "grow": "", "guest_color": ""}
        for k, v in p.items():
            if k not in allp: say(i, f"'{nm}' has no parameter '{k}'"); continue
            ty = str(allp[k])
            if k == "hero" and v not in d["cast"]: say(i, f"hero '{v}' is not in the cast")
            if k == "place" and v not in D.PLACES: say(i, f"place '{v}': use {', '.join(D.PLACES)}")
            if (k.endswith("icon") or ty == "icon") and v not in D.ICONS: say(i, f"{k} '{v}' is not an icon from guide")
            if k == "guest_color" and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(hexcol(v))): say(i, f"guest_color '{v}' is not a colour from guide")
            if k == "guest" and v not in D.HEADS: say(i, f"guest '{v}' is not a mascot kind")
            if isinstance(v, str): text_len(i, k, v, 70 if k in ("headline", "text", "question", "speech", "thought", "title") else 44)
        try:
            for k in ("items", "bars", "events", "labels", "ticks", "milestones", "calendar", "icons"):
                if k in p and not (isinstance(p[k], list) and p[k]): say(i, f"{k} must be a list"); p[k] = []
            for x in p.get("items", []) if nm == "icon_row" else []:
                if x.get("icon") not in D.ICONS: say(i, f"icon '{x.get('icon')}' is not in guide")
                text_len(i, "item", x.get("text", ""), 30)
            for x in p.get("items", []) if nm == "checklist" else []: text_len(i, "item", x["text"], 24)
            for x in p.get("icons", []):
                if x not in D.ICONS: say(i, f"icon '{x}' is not in guide")
            for x in p.get("bars", []): float(x["size"]); x["label"], x["value"]
            if "bars" in p and not 2 <= len(p["bars"]) <= 4: say(i, "bars: 2 to 4")
            for x in p.get("events", []): text_len(i, "date", x["date"], 16); text_len(i, "event", x["text"], 60)
            if "labels" in p and not 3 <= len(p["labels"]) <= 6: say(i, "labels: 3 to 6")
            for sd in ("left", "right") if nm == "split_compare" else ():
                if p[sd]["icon"] not in D.ICONS: say(i, f"icon '{p[sd]['icon']}' is not in guide")
                text_len(i, sd, p[sd]["title"], 22); [text_len(i, sd, q, 34) for q in p[sd].get("points", [])]
            for sd in ("a", "b") if nm == "dialog" else (): text_len(i, sd, p[sd]["says"], 90)
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            say(i, f"'{nm}': wrong shape of its parameters ({type(e).__name__}: {e})")
        w = toks(s.get("text", ""))
        if len(w) < 3: say(i, "needs at least 3 words of the script")
        for k, v in (s.get("at") or {}).items():
            if k not in sp["hits"]: say(i, f"'{nm}' has no moment '{k}' (it has {', '.join(sp['hits']) or 'none'})")
            elif find(v, w) is None: say(i, f"at.{k} '{v}' is not in this scene's text")
        if sp["hits"] and not s.get("at") and nm not in ("ending", "title_card"): say(i, f"give at least one moment in 'at' ({', '.join(sp['hits'])}) so the picture follows the voice")
    over = [f"{k} x{v}" for k, v in used.items() if v > cap]
    if over: bad.append(f"too many of the same scene in {n} scenes (at most {cap} each): {', '.join(over)}")
    if n >= 12 and len(used) < 9: bad.append(f"only {len(used)} different scenes: use at least 9")
    return bad


def cmd_check(a):
    d = load(a.job)
    if not (Path(a.job) / "script.txt").exists():
        raise StepError("cartoon_check", "script.txt missing", retry=False)
    bad = problems_of(a.job, d)
    if bad:
        raise StepError("cartoon_check", "; ".join(bad[:14]) + (f" (+{len(bad) - 14} more)" if len(bad) > 14 else ""), retry=False)
    return {"scenes": len(d["scenes"]), "different": len({s["scene"] for s in d["scenes"]}), "cast": list(d["cast"])}


# ================================================================================================ plan
def cmd_plan(a):
    import cartoon_scenes as S
    import eyewisdom as E          # borrowed, not changed: word timings from the AI33 transcript
    job = Path(a.job); d = load(job); bad = problems_of(job, d)
    if bad:
        raise StepError("cartoon_plan", "run check first: " + bad[0], retry=False)
    tw, dur, how = E.timed_words(job); k, out = 0, []
    for i, s in enumerate(d["scenes"]):
        w = toks(s["text"]); t = [x for x, _ in tw[k:k + len(w)]]; k += len(w); hits = {}
        for m, ph in (s.get("at") or {}).items():
            hits[m] = round(max(0, t[find(ph, w)] + LEAD - .06), 3)
        out.append(dict(scene=s["scene"], params={k: hexcol(v) if k.endswith("color") else v for k, v in (s.get("params") or {}).items()}, n=i, t0=0.0 if i == 0 else round(t[0] + LEAD - .14, 3), hits=hits, text=s["text"]))
    total = round(dur + LEAD + TAIL, 3); bad, notes, slow = [], [], []
    for i, s in enumerate(out):
        s["t1"] = out[i + 1]["t0"] if i + 1 < len(out) else total; s["f0"], s["f1"] = round(s["t0"] * FPS), round(s["t1"] * FPS)
        for m in s["hits"]: s["hits"][m] = min(s["hits"][m], s["t1"] - .45)
        L, (lo, hi) = s["t1"] - s["t0"], S.SCENES[s["scene"]]["secs"]
        if L > hi * 1.25: bad.append(f"scene {i + 1} ({s['scene']}) is {L:.1f} s, at most {hi}: split its text into two scenes")
        elif L < min(1.4, lo): bad.append(f"scene {i + 1} ({s['scene']}) is only {L:.1f} s: join it with its neighbour")
        elif L < lo: notes.append(f"scene {i + 1} ({s['scene']}) {L:.1f} s is short")
        ks = [m for m in S.SCENES[s["scene"]]["hits"] if m in s["hits"]]        # moments must come in the order the scene plays them
        if any(s["hits"][x] > s["hits"][y] + .01 for x, y in zip(ks, ks[1:])): bad.append(f"scene {i + 1} ({s['scene']}): moments must come in the order {', '.join(ks)}")
        given = min(s["hits"].values(), default=None); fill_hits(S, s); first = given if given is not None else min(s["hits"].values(), default=s["t0"])
        if i == 0 and first > 3.2: bad.append(f"scene 1: nothing happens for {first:.1f} s. The hook must move in the first 3 seconds: give its first moment an earlier word")
        elif first - s["t0"] > 3.8: slow.append(f"scene {i + 1} ({s['scene']}): first moment after {first - s['t0']:.1f} s")
    if len(slow) > max(1, len(out) // 6): bad.append("too many slow scenes, give them earlier words or split the text: " + "; ".join(slow[:5]))
    if bad:
        raise StepError("cartoon_plan", "; ".join(bad[:10]), retry=False)
    ts, last = [], -99
    for s in out:
        if s["scene"] == "title_card" and s["t0"] - last >= 10: ts.append((s["t0"], s["params"]["title"])); last = s["t0"]
    if ts and ts[0][0] >= 10: ts.insert(0, (0.0, "Intro"))
    elif ts: ts[0] = (0.0, ts[0][1])
    pl = dict(scenes=out, cast=d["cast"], duration=total, frames=out[-1]["f1"], voice_seconds=round(dur, 3), timing=how, timestamps=[f"{E.fmt_ts(t)} {n}" for t, n in ts] if len(ts) >= 3 else [])
    write_json(job / "cartoon_plan.json", pl)
    return {"duration": total, "minutes": round(total / 60, 1), "scenes": len(out), "timing": how, "average_scene_s": round(total / len(out), 1), "short_scenes": notes[:6], "slow_scenes": slow[:6], "timestamps": len(pl["timestamps"])}


def fill_hits(S, s):
    """moments Muse gave no words for: spread between the given ones, always in the scene's own order"""
    H = S.SCENES[s["scene"]]["hits"]; names = list(H); a, b = s["t0"], s["t1"]; got = s["hits"]; t = {}
    for i, n in enumerate(names):
        if n in got: t[n] = got[n]; continue
        lo = next(((H[m], got[m]) for m in reversed(names[:i]) if m in got), (0.0, a)); hi = next(((H[m], got[m]) for m in names[i + 1:] if m in got), (1.0, b)); sh = (H[n] - lo[0]) / max(.01, hi[0] - lo[0]); t[n] = lo[1] + (hi[1] - lo[1]) * min(.95, max(.05, sh))
    s["hits"] = {n: round(min(v, b - .35), 3) for n, v in t.items()}


# ================================================================================================ drawing the frames
class Film:
    def __init__(self, job):
        import numpy as np
        import cartoon_draw as D
        import cartoon_scenes as S
        self.np, self.D, self.S = np, D, S; job = Path(job); r = self.r = recipe(job); self.pl = read_json(job / "cartoon_plan.json", {}) or {}
        if not self.pl: raise StepError("cartoon_render", "no cartoon_plan.json: run plan first", retry=False)
        D.G.th = D.Theme(r["look"], r["palette"], r["seed"] % 997, r["head"]); self.people = D.make_people(r["seed"]); rnd = random.Random(r["seed"])
        self.cast = {k: {**{"suit": rnd.choice(D.SUITS), "tie": D.CORAL}, **{q: hexcol(v) for q, v in h.items()}} for k, h in self.pl["cast"].items()}
        self.voice = None
        if any(s["params"].get("speaks") for s in self.pl["scenes"]) and (job / "voice.mp3").exists(): self.voice = pcm(job / "voice.mp3")
        self.stages = [S.Stage(s, self.cast, self.people, r["seed"] % 9973 + i * 31, self.lip) for i, s in enumerate(self.pl["scenes"])]; self.step = D.G.th.d.get("step"); self.last = (None, None)

    def lip(self, T):
        if self.voice is None: return 0
        i = int((T - LEAD) * SR); x = self.voice[max(0, i - 900):i + 900]
        return 0 if i < 0 or len(x) < 10 else max(0, min(1, (float(self.np.sqrt((x ** 2).mean())) - .015) * 7))

    def frame(self, f):
        D = self.D; T = f / FPS
        if self.step: T = int(T * self.step + 1e-6) / self.step
        i = next((k for k, s in enumerate(self.pl["scenes"]) if f < s["f1"]), len(self.stages) - 1)
        if self.last[0] == (T, i): return self.last[1]
        st = self.stages[i]; st.T = D.G.T = max(T, st.a); s = D.cairo.ImageSurface(D.cairo.FORMAT_RGB24, D.WD, D.HT); c = D.cairo.Context(s); c.save(); st.spec["fn"](c, st); c.restore()
        for j in (i, i + 1):
            if 0 < j < len(self.stages) and self.wipes(j): self.wipe(c, T - self.stages[j].a, j)
        if T < .2: D.src(c, D.G.th.col(D.CREAM, "bg"), 1 - T / .2); c.paint()
        s.flush(); a = self.np.frombuffer(s.get_data(), self.np.uint8).reshape(D.HT, D.WD, 4); a = D.G.th.post(a); self.last = ((T, i), a); return a

    def wipes(self, j):                    # most cuts are hard cuts; about every third one gets the video's transition
        return random.Random(self.r["seed"] + j).random() < .38 or self.pl["scenes"][j]["scene"] == "title_card"

    def wipe(self, c, t, j):
        D = self.D
        if abs(t) >= .2: return
        k = self.r["transition"]; col = [D.MUST, D.TEAL, D.CREAM, D.CORAL, D.NAVY][j % 5]; u = (t + .2) / .4; e = 1 - abs(t) / .2; r = random.Random(j); L = D.lerp
        if k == "rip":
            x = L(-3000, 2400, u); P = [(x - 420 + 80 * (i % 2) + r.uniform(-20, 20) + i * 18, -60 + i * 1200 / 14) for i in range(15)]; D.shape(c, P + [(a + 2500 + r.uniform(-20, 20), b) for a, b in P][::-1], col, 12, amp=0, ht=True)
        elif k == "iris":
            c.save(); c.rectangle(0, 0, D.WD, D.HT); c.new_sub_path(); c.arc(960, 540, max(1, 1130 * (1 - min(1, e * 1.15))), 0, math.tau); c.set_fill_rule(D.cairo.FILL_RULE_EVEN_ODD); D.src(c, D.G.th.col(D.INK, "bg")); c.fill(); c.restore()
        elif k == "stripes":
            [D.rect(c, (0 if i % 2 else D.WD * (1 - min(1, e * 1.2))) if t < 0 else (D.WD * (1 - min(1, e * 1.2)) if i % 2 else 0), i * 135 - 1, D.WD * min(1, e * 1.2), 137, [col, D.CREAM][i % 2], 0, amp=0) for i in range(8)]
        elif k == "slide": D.shape(c, [(L(-2300, 2300, u) + a, b) for a, b in ((0, -20), (2100, -20), (1900, 1100), (-200, 1100))], col, 10, amp=0)
        elif k == "spin": D.shape(c, D.star_pts(960, 540, 1900 * min(1, e * 1.1), 1350 * min(1, e * 1.1), 9, t * 5), col, 12, amp=0)
        else: [D.ell(c, 60 + x * 200, 60 + y * 192, 165 * min(1, e * 1.2), None, col, 0, amp=0) for x in range(10) for y in range(6)]


def pcm(path):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def seg_name(r, s, cast):
    return "c_" + hashlib.md5(json.dumps([VER, {k: r[k] for k in POOLS + ("seed",)}, s, cast], sort_keys=True).encode()).hexdigest()[:16] + ".mp4"


FILMS = {}                                  # one open Film per worker: a 30-minute video has 300+ scenes


def draw_scenes(job, idx):
    """one worker: its scenes, each to its own file"""
    os.environ["OMP_NUM_THREADS"] = "1"; F = FILMS.get(job) or FILMS.setdefault(job, Film(job)); rd = Path(job) / "render"; n = 0
    for i in idx:
        s = F.pl["scenes"][i]; o = rd / seg_name(F.r, dict(s, next=i + 1 < len(F.stages)), F.pl["cast"])
        if o.exists(): continue
        tmp = rd / ("tmp_" + o.name)
        ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", "1920x1080", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-tune", "animation",
                               "-crf", "20" if F.pl["duration"] < 900 else "22", "-g", "150", "-pix_fmt", "yuv420p", "-threads", "1", str(tmp)], stdin=subprocess.PIPE)
        try:
            for f in range(s["f0"], s["f1"]): ff.stdin.write(F.frame(f).tobytes()); n += 1
            ff.stdin.close()
        except BrokenPipeError:
            pass
        if ff.wait() != 0: raise StepError("cartoon_render", f"ffmpeg stopped on scene {i + 1}")
        os.replace(tmp, o); log(f"scene {i + 1}/{len(F.stages)} {s['scene']}")
    return n


# ================================================================================================ sound
def sounds():
    import numpy as np
    R = np.random.default_rng(1); t_ = lambda d: np.arange(int(d * SR)) / SR; sin, pi, cs = np.sin, np.pi, np.cumsum; N = lambda t: R.normal(size=len(t))

    def bp(x, lo, hi):           # band-pass by FFT: no SciPy needed
        F = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); g = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4); return np.fft.irfft(F * g, len(x))

    def swp(f0, f1, d): t = t_(d); return sin(2 * pi * cs(f0 + (f1 - f0) * t / d) / SR) * np.minimum(1, t / .04) * np.minimum(1, (d - t) / .06)

    def ding(f=1320, d=1.1): t = t_(d); return sum(sin(2 * pi * f * m * t) * g * np.exp(-t * k) for m, g, k in ((1, .5, 4), (2.01, .25, 6), (3.9, .15, 9)))

    def thud(): t = t_(.5); return sin(2 * pi * cs(48 + 95 * np.exp(-t * 22)) / SR) * np.exp(-t * 8) + bp(N(t), 20, 900) * np.exp(-t * 28) * .9

    def tick(v=1): t = t_(.03); return bp(N(t), 2500, 7000) * np.exp(-t * 160) * v

    def pop(f=560): t = t_(.1); return sin(2 * pi * cs(f * (1 + 12 * t)) / SR) * np.exp(-t * 38) * .5

    def stamp(): t = t_(.25); return thud()[:len(t)] * .8 + bp(N(t), 600, 3000) * np.exp(-t * 50) * .8

    def whoosh(d=.42): t = t_(d); e = sin(pi * t / d) ** 2; x = N(t); return bp(x, 400, 1600) * e * .7 + bp(x, 1800, 5000) * e ** 3 * .4

    def step(v=1): t = t_(.07); return bp(N(t), 60, 700) * np.exp(-t * 60) * 1.5 * v

    def seq(items, d):
        o = np.zeros(int(d * SR))
        for at, x in items: i = int(at * SR); x = x[:max(0, len(o) - i)]; o[i:i + len(x)] += x
        return o
    bell = lambda: (lambda t: sum(sin(2 * pi * 620 * m * t) * g * np.exp(-t * k) for m, g, k in ((.5, .3, 2), (1, .5, 2.4), (1.19, .3, 3), (2, .3, 4), (2.74, .2, 6))))(t_(2.0)) * .7
    boing = lambda: (lambda t: sin(2 * pi * cs(190 + 150 * sin(2 * pi * 9 * t) * np.exp(-t * 4) + 120 * t) / SR) * np.exp(-t * 6) * .5)(t_(.6))
    L = {"thud": thud(), "stamp": stamp(), "whoosh": whoosh(), "pop": pop(), "ding": ding(1568, .9) * .55, "bell": bell(), "boing": boing(), "slide_down": swp(1400, 260, .8) * .34, "slide_up": swp(260, 1300, .9) * .3,
         "ticks": seq([(i * .075, tick()) for i in range(10)], .9), "rattle": seq([(i * .07, step()) for i in range(10)], .8), "printer": seq([(i * .06, tick(1.2)) for i in range(16)], 1.1), "chalk": (lambda t: bp(N(t), 2500, 6500) * sin(pi * t / .12) * .7)(t_(.12)),
         "run": seq([(i * .05 + R.uniform(0, .02), step(R.uniform(.3, .8))) for i in range(22)], 1.2), "sneak": step(.9), "buzz": (lambda t: np.sign(sin(2 * pi * 130 * t)) * .16 * np.minimum(1, (.4 - t) / .05))(t_(.4)),
         "creak": (lambda t: bp(np.sign(sin(2 * pi * cs(70 + 40 * sin(2 * pi * 2 * t)) / SR)), 300, 1800) * .25 * sin(pi * t / .7))(t_(.7)), "popcorn": seq([(i * .022, pop(440 + i * 28) * .5) for i in range(21)], .7),
         "drum": seq([(i * .045, step(.35 + .03 * i)) for i in range(26)], 1.35), "engine": (lambda t: bp(np.sign(sin(2 * pi * cs(60 + 25 * t) / SR)), 50, 500) * .3 * sin(pi * t / 1.5))(t_(1.5)), "pump": (lambda t: bp(N(t), 500, 2500) * sin(pi * t / .26) * .5)(t_(.26)),
         "bang": thud() * 1.0 + (lambda t: bp(N(t), 300, 5000) * np.exp(-t * 16) * 1.2)(t_(.5)), "gavel": (lambda t: (sin(2 * pi * 210 * t) * np.exp(-t * 26) + bp(N(t), 700, 2600) * np.exp(-t * 60)))(t_(.3)), "alarm": seq([(i * .3, swp(760, 1080, .28) * .3) for i in range(4)], 1.2),
         "win": seq([(i * .07, ding(f, 1.4) * .45) for i, f in enumerate((1047, 1319, 1568, 2093))], 1.8)}
    return {k: (v / max(1e-6, np.abs(v).max()) * {"thud": .95, "bang": 1, "stamp": .7, "whoosh": .42, "pop": .42, "ticks": .35, "run": .5, "sneak": .3, "slide_down": .34, "slide_up": .3, "chalk": .35}.get(k, .45)).astype(np.float32) for k, v in L.items()}


GROOVES = {   # tempo, chords (root, notes), bass steps, drive
    "sneaky": (112, [(45, (57, 60, 64)), (45, (57, 60, 66)), (50, (57, 62, 65)), (52, (56, 59, 64))], (0, 7, 12, 7), 0), "swing": (126, [(48, (60, 64, 69)), (45, (57, 60, 67)), (50, (57, 62, 65)), (43, (59, 62, 65))], (0, 4, 7, 9), 1),
    "bright": (118, [(48, (60, 64, 67)), (53, (60, 65, 69)), (55, (59, 62, 67)), (48, (60, 64, 72))], (0, 4, 7, 9), 1), "tense": (98, [(40, (55, 59, 64)), (40, (55, 60, 64)), (43, (55, 58, 62)), (42, (54, 57, 60))], (0, 0, 7, 0), 0),
    "lofi": (84, [(50, (60, 65, 69)), (43, (59, 65, 69)), (48, (59, 64, 67)), (45, (60, 64, 67))], (0, 7, 5, 7), 2), "march": (108, [(43, (59, 62, 67)), (48, (60, 64, 67)), (50, (57, 62, 66)), (43, (59, 62, 71))], (0, 7, 0, 7), 1)}


def groove(name, seed, secs):
    """light plucked music made new for this video; parts come and go so it never sits on one loop"""
    import numpy as np
    bpm, prog, walk, drive = GROOVES[name]; r = random.Random(seed); bpm *= r.uniform(.95, 1.06); tr = r.choice((-3, -2, -1, 0, 1, 2, 3)); B = 60 / bpm; R = np.random.default_rng(seed % 2 ** 31); n_ = int(secs * SR) + SR; out = np.zeros(n_, np.float32); cache = {}

    def lp(x, a):
        F = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); return np.fft.irfft(F / (1 + (f / a) ** 4), len(x))

    def pluck(m, d, br):
        if (m, d, br) not in cache:
            n = int(SR / (440 * 2 ** ((m - 69) / 12))); b = lp(R.uniform(-1, 1, n * 2), 6000 * br + 900)[n:]; N = int(d * SR); o = np.empty(N + n); o[:n] = b
            for i in range(n, N, n): s = o[i - n:i]; o[i:i + n] = (.5 * (s + np.roll(s, 1)) * .992)[:len(o[i:i + n])]
            o = o[:N] * np.minimum(1, (N - np.arange(N)) / (SR * .05)); cache[(m, d, br)] = (lp(o, 700) if br < .3 else o).astype(np.float32)
        return cache[(m, d, br)]
    t = np.arange(int(.2 * SR)) / SR; kick = (np.sin(2 * np.pi * np.cumsum(45 + 70 * np.exp(-t * 35)) / SR) * np.exp(-t * 18)).astype(np.float32)
    nz = lambda lo, k, d: (lambda t: ((lambda x: x - lp(x, lo))(R.normal(size=len(t))) * np.exp(-t * k)).astype(np.float32))(np.arange(int(d * SR)) / SR); snap, hat = nz(1500, 55, .12), nz(7000, 90, .05)

    def add(at, x, g):
        i = int(at * SR)
        if i < n_: x = x[:n_ - i]; out[i:i + len(x)] += x * g
    bar, t = 0, 0.0
    while t < secs:
        sec = (bar // 8) % 4; ro, ch = prog[(bar + (2 if sec == 2 else 0)) % 4]; ro += tr; ch = [x + tr for x in ch]; full = sec != 3 or bar % 8 >= 4
        for q in range(4):
            tq = t + q * B; add(tq, pluck(ro + walk[(q + (bar // 4) % 2) % 4], .6, .25), .75)
            if full: add(tq, kick, .5) if q % 2 == 0 else add(tq, snap, .3); add(tq, hat, .08); add(tq + (.62 if drive == 1 and name == "swing" else .5) * B, hat, .13)
            for e in ((.5,) if drive == 0 else (0, .5) if drive == 1 else (.25, .75)): k = (q + int(e * 2) + sec + r.randrange(2)) % 3; add(tq + e * B, pluck(ch[k] + 12, .45, .6), .26)
            if sec == 1 and q in (1, 3): add(tq + .5 * B, pluck(ch[2] + 24, .3, .7), .12)
        t += 4 * B; bar += 1
    out = out[:int(secs * SR)]; return out / (float(np.sqrt((out ** 2).mean())) + 1e-9)


def mix_audio(job, r, pl, music, music_db):
    import numpy as np
    import cartoon_scenes as S
    total = int(pl["frames"] / FPS * SR); v = pcm(job / "voice.mp3"); v = v / (float(np.sqrt((v[np.abs(v) > .02] ** 2).mean())) + 1e-9) * .14; vo, fx = np.zeros(total, np.float32), np.zeros(total, np.float32)
    i = int(LEAD * SR); v = v[:total - i]; vo[i:i + len(v)] = v; bank = sounds(); cast = pl["cast"]; miss = set()

    def put(nm, at, g=1.0):
        if nm not in bank: miss.add(nm); return
        k = int(max(0, at) * SR)
        if k < total: x = bank[nm][:total - k]; fx[k:k + len(x)] += x * g
    for s in pl["scenes"]:
        st = S.Stage(s, cast, [{}], 1, lambda T: 0); [put(nm, at) for nm, at in st.spec["sfx"](st) if at < s["t1"]]
    if music == "auto": m = groove(r["music"], r["seed"], total / SR)
    elif music and music != "none":
        m = pcm(music); m = np.tile(m, math.ceil(total / max(1, len(m)))) / (float(np.sqrt((m ** 2).mean())) + 1e-9)
    else: m = np.zeros(total, np.float32)
    m = np.pad(m[:total], (0, max(0, total - len(m)))).astype(np.float32); n = SR // 100; e = np.sqrt((vo[:total // n * n].reshape(-1, n) ** 2).mean(1)); k = np.ones(22) / 22; e = np.clip(np.convolve(e, k, "same") / .06, 0, 1)
    g = 10 ** (music_db / 20) * .55
    for i in range(0, total, SR * 30): j = min(total, i + SR * 30); m[i:j] *= (np.interp(np.arange(i, j) / n, np.arange(len(e)), 1 - .42 * e) * g).astype(np.float32)
    fd = min(total, int(1.2 * SR)); m[-fd:] *= np.linspace(1, 0, fd, dtype=np.float32)
    fx *= .23; fx += vo; fx += m; fx *= 1.12; np.tanh(fx, out=fx); fx[-SR // 3:] *= np.linspace(1, 0, SR // 3, dtype=np.float32); np.clip(fx, -1, 1, out=fx); o = job / "render" / "mix.wav"
    with wave.open(str(o), "wb") as w:            # written in pieces: long videos must not fill the memory
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        for i in range(0, total, SR * 30): w.writeframes((fx[i:i + SR * 30] * 32000).astype("<i2").tobytes())
    if miss: log(f"unknown sounds: {sorted(miss)}")
    return o


# ================================================================================================ sheet, render, verify
def cmd_sheet(a):
    import cv2
    import numpy as np
    job = Path(a.job); F = Film(job); pd = job / "preview"; pd.mkdir(exist_ok=True); [p.unlink() for p in pd.glob("sheet_*.jpg")]; cells = []
    for i, s in enumerate(F.pl["scenes"]):
        for q in (.45, .9):
            im = cv2.resize(F.frame(int(s["f0"] + (s["f1"] - s["f0"] - 1) * q))[:, :, :3], (640, 360), interpolation=cv2.INTER_AREA).copy(); cv2.putText(im, f"{i + 1} {s['scene']}", (9, 350), 0, .6, (0, 0, 0), 4); cv2.putText(im, f"{i + 1} {s['scene']}", (9, 350), 0, .6, (255, 255, 255), 1); cells.append(im)
    out = []
    for k in range(0, len(cells), 16):
        g = cells[k:k + 16]; g += [g[0] * 0] * (-len(g) % 4); p = pd / f"sheet_{k // 16 + 1:02d}.jpg"; cv2.imwrite(str(p), np.vstack([np.hstack(g[j:j + 4]) for j in range(0, len(g), 4)]), [1, 88]); out.append(str(p))
    return {"sheets": out}


def cmd_render(a):
    job = Path(a.job); t0 = time.time(); r = recipe(job); pl = read_json(job / "cartoon_plan.json", {}) or {}
    if not pl: raise StepError("cartoon_render", "no cartoon_plan.json: run plan first", retry=False)
    (job / "render").mkdir(exist_ok=True); (job / "out").mkdir(exist_ok=True); n = len(pl["scenes"]); names = [seg_name(r, dict(s, next=i + 1 < n), pl["cast"]) for i, s in enumerate(pl["scenes"])]; todo = [i for i in range(n) if not (job / "render" / names[i]).exists()]
    W = max(1, min(int(a.workers or 0) or (os.cpu_count() or 1), 4)); chunks = [[i] for i in todo]; prog = job / "state" / "render_progress.json"; done = n - len(todo); write_json(prog, {"done": done, "total": n})
    if todo:
        import multiprocessing as mp
        with cf.ProcessPoolExecutor(W, mp_context=mp.get_context("spawn")) as ex:
            for _ in cf.as_completed([ex.submit(draw_scenes, str(job), c) for c in chunks]): _.result(); done += 1; write_json(prog, {"done": done, "total": n})
    mix = mix_audio(job, r, pl, a.music if a.music in ("auto", "none") else str(Path(a.music) if Path(a.music).is_absolute() else job / a.music), a.music_db); lst = job / "render" / "list.txt"; lst.write_text("".join(f"file '{x}'\n" for x in names)); tmp = job / "out" / "video.tmp.mp4"
    p = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(mix), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart", str(tmp)], capture_output=True, text=True)
    if p.returncode: raise StepError("cartoon_render", "joining failed: " + p.stderr[-300:])
    os.replace(tmp, job / "out" / "video.mp4"); ts = pl["timestamps"]; (job / "timestamps.txt").write_text("\n".join(ts) + "\n" if ts else "", encoding="utf-8"); intro = job / "description_intro.txt"; head = intro.read_text(encoding="utf-8").strip() if intro.exists() else ""
    (job / "description.txt").write_text((head + ("\n\nTimestamps:\n" + "\n".join(ts) if ts else "")).strip() + "\n", encoding="utf-8"); res = cmd_verify(a); looks = read_json(work_dir(job) / "cartoon_looks.json", {}) or {}; looks[jid(job)] = {"t": int(time.time()), "recipe": {k: r[k] for k in POOLS}}; write_json(work_dir(job) / "cartoon_looks.json", looks)
    s = time.time() - t0; res.update(render_seconds=round(s), scenes_drawn=len(todo), workers=W, seconds_per_video_second=round(s / pl["duration"], 2)); return res


def cmd_verify(a):
    import numpy as np
    job = Path(a.job); pl = read_json(job / "cartoon_plan.json", {}) or {}; v = job / "out" / "video.mp4"
    if not v.exists() or not pl: raise StepError("cartoon_verify", "no out/video.mp4 or plan", retry=False)
    p = probe(v); bad = []
    if (p.get("width"), p.get("height")) != (1920, 1080): bad.append(f"size {p.get('width')}x{p.get('height')}")
    if not p.get("has_audio"): bad.append("no audio")
    if abs(p["duration"] - pl["duration"]) > .6: bad.append(f"video {p['duration']:.2f} s, planned {pl['duration']:.2f} s")
    for s in pl["scenes"][:: max(1, len(pl["scenes"]) // 14)]:
        t = (s["f0"] + s["f1"]) / 2 / FPS; raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(v), "-frames:v", "1", "-vf", "scale=96:54", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
        if len(raw) == 96 * 54 and np.frombuffer(raw, np.uint8).std() < 5: bad.append(f"flat frame at {t:.1f} s")
    if bad: raise StepError("cartoon_verify", "; ".join(bad), retry=False)
    return {"video_s": round(p["duration"], 2), "minutes": round(p["duration"] / 60, 1), "mb": round(v.stat().st_size / 1e6, 1)}


def cmd_setup(a):
    import cartoon_draw as D
    t = time.time(); D.G.th = D.Theme("paper_print"); s = D.cairo.ImageSurface(D.cairo.FORMAT_RGB24, 1920, 1080); c = D.cairo.Context(s); D.place(c, "city"); D.mascot(c, 960, 1000, dict(kind="chip", label="TEST")); s.flush()
    return {"cairo": D.cairo.cairo_version_string(), "first_frame_s": round(time.time() - t, 2), "cpus": os.cpu_count()}


def cli():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sp = ap.add_subparsers(dest="cmd", required=True); sp.add_parser("setup"); sp.add_parser("guide")
    x = sp.add_parser("recipe"); x.add_argument("--job", required=True); x.add_argument("--style", default="cartoon"); x.add_argument("--notes", default=""); x.add_argument("--language", default="en")
    for n in ("check", "plan", "sheet", "verify"): sp.add_parser(n).add_argument("--job", required=True)
    x = sp.add_parser("render"); x.add_argument("--job", required=True); x.add_argument("--music", default="auto"); x.add_argument("--music-db", type=float, default=-22.0); x.add_argument("--workers", type=int, default=0)
    a = ap.parse_args(); main_wrap(lambda: globals()["cmd_" + a.cmd](a))


if __name__ == "__main__":
    cli()
