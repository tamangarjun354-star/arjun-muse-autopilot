#!/usr/bin/env python3
"""Real clips: short, credited segments of a real speaker cut into the narrated video.

Only for channels whose sheet has Settings.real_clips = on (Arjun allowed it for CH-005 Mentors
Explained and LH-08 Hay's Mirror only). Every other channel keeps the "never download YouTube" rule.

The row's `Real Clips` cell, one clip per line (written by Claude, never by Muse):
    CLIP1 | https://www.youtube.com/watch?v=ID | 10:20.6-10:28.8 | Naval Ravikant | The Knowledge Project, 2018
The script has a line `[CLIP1]` where that clip plays (between two sentences).

  prepare --job <dir> --clips "<cell>"   before TTS: checks the cell against the script's [CLIPn] lines,
                                          takes the marker lines out of script.txt (the original stays in
                                          script_with_clips.txt) and writes clips.json
  fetch   --job <dir> [--min-height 720]  downloads ONLY each segment (yt-dlp --download-sections, deno for
                                          YouTube), checks its height, and makes clips/clipN.mp4: 1920x1080,
                                          30 fps, blurred side bars for 4:3, a name + source credit for the
                                          first 4 s, loudness -16 LUFS
  splice  --job <dir>                     after render + qc: finds where each [CLIPn] falls in the voice
                                          (transcript timings, then the nearest pause in voice.mp3) and cuts
                                          the clips into out/video.mp4 there. The video without clips stays in
                                          render/video_noclips.mp4. Adds the clips to CREDITS.md.
Each command ends with one JSON line.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ASSETS_DIR, StepError, log, main_wrap, need_tool, probe, read_json, run, write_json  # noqa: E402
import plan  # noqa: E402  (words, time_points, at: the same word counting the timeline uses)

WORK = Path.home() / "workspace" / "video-autopilot"
FPS, W, H = 30, 1920, 1080
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS), "-g", "60",
       "-maxrate", "16M", "-bufsize", "32M"]
AENC = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
MARK = re.compile(r"^\s*\[\s*CLIP\s*(\d+)\s*\]\s*$", re.I | re.M)
CREDIT_SECONDS = 4.0
MIN_LEN, MAX_LEN = 3.0, 20.0
ENTRIES = ("cut", "dip", "push", "freeze")   # how a clip comes in
FREEZE = 0.5


# ---------- the cell ----------

def ts(s):
    """'10:20.6' / '1:02:03.5' / '620.6' -> seconds"""
    s = s.strip()
    parts = s.split(":")
    try:
        v = 0.0
        for p in parts:
            v = v * 60 + float(p)
        return v
    except ValueError:
        raise StepError("realclips", f"bad time '{s}': use mm:ss.s like 10:20.6", retry=False)


def parse_cell(cell):
    clips = []
    for line in (cell or "").splitlines():
        if not line.strip():
            continue
        f = [x.strip() for x in line.split("|")]
        if len(f) < 5:
            raise StepError("realclips", f"Real Clips line needs 5 parts 'CLIPn | link | start-end | speaker | source': {line[:80]}",
                            retry=False)
        m = re.fullmatch(r"CLIP\s*(\d+)", f[0], re.I)
        if not m:
            raise StepError("realclips", f"Real Clips line must start with CLIPn: {line[:80]}", retry=False)
        if not f[1].startswith("http"):
            raise StepError("realclips", f"CLIP{m.group(1)}: no link", retry=False)
        se = re.split(r"\s*-\s*(?=\d)", f[2], maxsplit=1)
        if len(se) != 2:
            raise StepError("realclips", f"CLIP{m.group(1)}: time must be start-end like 10:20.6-10:28.8", retry=False)
        a, b = ts(se[0]), ts(se[1])
        if not MIN_LEN <= b - a <= MAX_LEN:
            raise StepError("realclips", f"CLIP{m.group(1)}: {b - a:.1f} s long, must be {MIN_LEN:g}-{MAX_LEN:g} s", retry=False)
        clips.append({"n": int(m.group(1)), "url": f[1], "start": a, "end": b, "speaker": f[3], "source": f[4]})
    if not clips:
        raise StepError("realclips", "Real Clips cell is empty", retry=False)
    ns = [c["n"] for c in clips]
    if len(set(ns)) != len(ns):
        raise StepError("realclips", "a CLIP number is used twice in Real Clips", retry=False)
    return clips


def prepare(a):
    job = Path(a.job)
    sp = job / "script.txt"
    if not sp.exists():
        raise StepError("realclips", "script.txt missing: run prepare after the script step", retry=False)
    orig = job / "script_with_clips.txt"
    text = orig.read_text(encoding="utf-8") if orig.exists() else sp.read_text(encoding="utf-8")
    clips = {c["n"]: c for c in parse_cell(a.clips)}
    marks = [(int(m.group(1)), m.start(), m.end()) for m in MARK.finditer(text)]
    in_script = [n for n, _, _ in marks]
    if len(set(in_script)) != len(in_script):
        raise StepError("realclips", "a [CLIPn] line is in the script twice", retry=False)
    missing = sorted(set(clips) - set(in_script))
    extra = sorted(set(in_script) - set(clips))
    if missing or extra:
        raise StepError("realclips", f"script and Real Clips don't match: no [CLIP] line for {missing}, "
                                     f"no Real Clips line for {extra}", retry=False)
    out, last, order = [], 0, []
    for n, s, e in marks:
        before = text[last:s]
        out.append(before)
        widx = len(plan.words("".join(out)))
        c = clips[n]
        c["word_index"] = widx
        order.append(c)
        last = e
    out.append(text[last:])
    clean = re.sub(r"\n{3,}", "\n\n", "".join(out)).strip() + "\n"
    if not orig.exists():
        orig.write_text(text, encoding="utf-8")
    sp.write_text(clean, encoding="utf-8")
    total = len(plan.words(clean))
    for c in order:
        if c["word_index"] in (0, total):
            raise StepError("realclips", f"[CLIP{c['n']}] is at the very start or end of the script: put it between two sentences",
                            retry=False)
    secs = sum(c["end"] - c["start"] for c in order)
    write_json(job / "clips.json", {"clips": order, "script_words": total})
    return {"clips": len(order), "clip_seconds": round(secs, 1), "script_words": total,
            "note": "markers taken out of script.txt; original in script_with_clips.txt"}


# ---------- fetch ----------

def deno_path():
    for p in (WORK / "tools" / "deno" / "bin" / "deno", Path.home() / ".deno" / "bin" / "deno"):
        if p.exists():
            return str(p)
    return shutil.which("deno")


def ytdlp():
    import links
    cmd, env = links.ytdlp_cmd()
    if not cmd:
        raise StepError("realclips", "yt-dlp is missing and could not be installed", retry=True)
    return cmd, env


def font(name):
    p = ASSETS_DIR / "fonts" / name
    return str(p) if p.exists() else None


def esc(s):
    return s.replace("\\", "\\\\").replace(":", r"\:").replace("'", "\u2019").replace("%", r"\%").replace(",", r"\,")


def credit_filter(c):
    """name + source, lower left, for the first CREDIT_SECONDS, fading in and out"""
    bold = font("Mukta-ExtraBold.ttf") or font("Hind-Bold.ttf") or font("Inter.ttf")
    light = font("Hind-SemiBold.ttf") or font("Inter.ttf") or bold
    if not bold:
        return ""
    t0, t1 = 0.3, 0.3 + CREDIT_SECONDS
    al = f"if(lt(t,{t0}),0,if(lt(t,{t0 + 0.4}),(t-{t0})/0.4,if(lt(t,{t1 - 0.4}),1,if(lt(t,{t1}),({t1}-t)/0.4,0))))"
    box = (f"drawbox=x=70:y=ih-232:w=8:h=118:color=0xE8B04A@1:t=fill:enable='between(t,{t0},{t1})'")
    name = (f"drawtext=fontfile='{bold}':text='{esc(c['speaker'])}':fontsize=54:fontcolor=white:"
            f"x=100:y=h-232:alpha='{al}':shadowcolor=black@0.8:shadowx=2:shadowy=2")
    src = (f"drawtext=fontfile='{light}':text='{esc(c['source'])}':fontsize=32:fontcolor=white@0.88:"
           f"x=102:y=h-160:alpha='{al}':shadowcolor=black@0.8:shadowx=2:shadowy=2")
    return ",".join([box, name, src])


def fetch(a):
    job = Path(a.job)
    need_tool("ffmpeg")
    d = read_json(job / "clips.json")
    if not d or not d.get("clips"):
        raise StepError("realclips", "clips.json missing: run prepare first", retry=False)
    cdir = job / "clips"
    cdir.mkdir(exist_ok=True)
    local = Path(a.from_dir) if a.from_dir else None   # tests, or clips already downloaded by hand
    cmd, env = (None, None) if local else ytdlp()
    deno = deno_path()
    if not deno and not local:
        raise StepError("realclips", f"no JavaScript runtime for YouTube: install deno into {WORK}/tools/deno "
                                     "(bin/deno) and run fetch again", retry=False)
    made = []
    for c in d["clips"]:
        final = cdir / f"clip{c['n']}.mp4"
        if final.exists() and abs(probe(final)["duration"] - (c["end"] - c["start"])) < 0.3:
            made.append({"n": c["n"], "skipped": "already made"})
            continue
        raw = cdir / f"raw{c['n']}"
        for old in cdir.glob(f"raw{c['n']}.*"):
            old.unlink()
        if local:
            lf = next(iter(sorted(local.glob(f"clip{c['n']}.*"))), None)
            if not lf:
                raise StepError("realclips", f"--from-dir has no clip{c['n']}.* file", retry=False)
            got = [Path(shutil.copy2(lf, cdir / f"raw{c['n']}{lf.suffix}"))]
        sec = f"*{c['start']:.2f}-{c['end']:.2f}"
        args = None if local else cmd + ["--no-playlist", "--js-runtimes", f"deno:{deno}", "--remote-components", "ejs:github",
                      "-f", f"bestvideo[height<=1080][height>={a.min_height}]+bestaudio/best[height>={a.min_height}]",
                      "--download-sections", sec, "--force-keyframes-at-cuts", "--merge-output-format", "mp4",
                      "-o", str(raw) + ".%(ext)s", c["url"]]
        err = ""
        if not local:
            for attempt in range(3):   # seen live: the first try timed out, the retry worked
                r = subprocess.run(args, capture_output=True, text=True, timeout=900, env=env)
                got = list(cdir.glob(f"raw{c['n']}.*"))
                got = [g for g in got if g.suffix in (".mp4", ".mkv", ".webm")]
                if got:
                    break
                err = (r.stderr or r.stdout or "").strip().splitlines()[-1:] or ["no output"]
                err = err[0]
                if "Requested format is not available" in err:
                    raise StepError("realclips", f"CLIP{c['n']}: no {a.min_height}p or better version of this video; "
                                                 "Claude must pick another source", retry=False)
                log(f"CLIP{c['n']} try {attempt + 1} failed: {err[:160]}")
            else:
                raise StepError("realclips", f"CLIP{c['n']}: yt-dlp: {err[:200]}", retry=True)
        src = got[0]
        info = probe(src)
        if not info["has_video"] or not info["has_audio"]:
            raise StepError("realclips", f"CLIP{c['n']}: the segment has no {'video' if not info['has_video'] else 'sound'}",
                            retry=False)
        if info["height"] < a.min_height:
            raise StepError("realclips", f"CLIP{c['n']}: only {info['height']}p, need {a.min_height}p: Claude must pick "
                                         "another source", retry=False)
        dur = c["end"] - c["start"]
        # 16:9 sharp in the middle; anything narrower gets the same picture blurred behind it
        vf = (f"[0:v]fps={FPS},split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
              f"boxblur=24:2,eq=brightness=-0.08[bg];[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];"
              f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,trim=0:{dur:.3f},setpts=PTS-STARTPTS")
        vf += "[v]"
        af = (f"[0:a]atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,"
              f"afade=t=in:d=0.06,afade=t=out:st={max(0, dur - 0.08):.3f}:d=0.08[a]")
        tmp = cdir / f"clip{c['n']}.tmp.mp4"
        run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-filter_complex", vf + ";" + af,
             "-map", "[v]", "-map", "[a]"] + ENC + AENC + ["-t", f"{dur:.3f}", str(tmp)], "realclips", timeout=900)
        tmp.replace(final)
        fi = probe(final)
        if abs(fi["duration"] - dur) > 0.3:
            raise StepError("realclips", f"CLIP{c['n']}: came out {fi['duration']:.2f} s, expected {dur:.2f} s", retry=True)
        src.unlink(missing_ok=True)
        made.append({"n": c["n"], "source_height": info["height"], "seconds": round(fi["duration"], 2)})
    return {"clips": made}


# ---------- splice ----------

def silences(voice, t0, t1):
    """[(start, end)] pauses in voice.mp3 between t0 and t1"""
    t0 = max(0.0, t0)
    r = subprocess.run(["ffmpeg", "-v", "info", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0:.3f}", "-i", str(voice),
                        "-af", "silencedetect=noise=-38dB:d=0.18", "-f", "null", "-"],
                       capture_output=True, text=True, timeout=120)
    out, st = [], None
    for line in r.stderr.splitlines():
        m = re.search(r"silence_start: ([\d.]+)", line)
        if m:
            st = float(m.group(1)) + t0
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and st is not None:
            out.append((st, float(m.group(1)) + t0))
            st = None
    return out


def cut_times(job, clips):
    voice = job / "voice.mp3"
    vd = probe(voice)["duration"]
    total = len(plan.words((job / "script.txt").read_text(encoding="utf-8")))
    pts, timing = plan.time_points(job, total, vd)
    res = []
    for c in clips:
        t = plan.at(pts, c["word_index"])
        sil = silences(voice, t - 1.6, t + 1.6)
        if sil:
            # nearest pause, but a longer one (a sentence or paragraph end) wins over a short comma pause
            s, e = min(sil, key=lambda p: abs((p[0] + p[1]) / 2 - t) - 1.5 * (p[1] - p[0]))
            cut = (s + e) / 2
        else:
            cut = t
            log(f"CLIP{c['n']}: no pause found near {t:.2f} s, cutting at the transcript time")
        res.append({"n": c["n"], "estimate": round(t, 3), "cut": round(cut, 3), "pause": bool(sil)})
    if any(b["cut"] - a["cut"] < 3 for a, b in zip(res, res[1:])):
        raise StepError("realclips", "two clips are less than 3 s apart in the voice: move a [CLIP] line", retry=False)
    return res, timing


def splice(a):
    job = Path(a.job)
    d = read_json(job / "clips.json")
    if not d or not d.get("clips"):
        raise StepError("realclips", "clips.json missing", retry=False)
    vid = job / "out" / "video.mp4"
    keep = job / "render" / "video_noclips.mp4"
    keep.parent.mkdir(exist_ok=True)
    if not keep.exists():
        if not vid.exists():
            raise StepError("realclips", "out/video.mp4 missing: render first", retry=False)
        shutil.copy2(vid, keep)
    base = probe(keep)
    clips = sorted(d["clips"], key=lambda c: c["word_index"])
    files = []
    for c in clips:
        f = job / "clips" / f"clip{c['n']}.mp4"
        if not f.exists():
            raise StepError("realclips", f"clips/clip{c['n']}.mp4 missing: run fetch", retry=False)
        files.append(f)
    cuts, timing = cut_times(job, clips)
    if cuts[-1]["cut"] >= base["duration"] - 1:
        raise StepError("realclips", "the last clip falls after the end of the video", retry=False)
    # how each clip comes in: varied per video and never the same twice in a row (no template look)
    import random
    rnd = random.Random(job.resolve().name + "|entries")
    modes, last = [], None
    for _ in clips:
        m = rnd.choice([x for x in ENTRIES if x != last])
        modes.append(m)
        last = m
    # pieces: main[0,c1] clip1 main[c1,c2] clip2 ... main[cn,end]
    edges = [0.0] + [x["cut"] for x in cuts] + [base["duration"]]
    fc, labels, extra = [], [], 0.0
    for i in range(len(edges) - 1):
        s, e = edges[i], edges[i + 1]
        into = modes[i] if i < len(files) else None        # how the clip after this piece comes in
        back = modes[i - 1] if i > 0 else None              # how the clip before this piece came in
        fi, vfx = [], []
        if i > 0:
            fi.append("afade=t=in:d=0.12")
        if into:
            fi.append(f"afade=t=out:st={max(0, e - s - 0.12):.3f}:d=0.12")
        if back == "dip":
            vfx.append("fade=t=in:st=0:d=0.25")
        if into == "dip":
            vfx.append(f"fade=t=out:st={max(0, e - s - 0.25):.3f}:d=0.25")
        if into == "freeze":   # the picture holds for half a second, the voice has stopped, then the speaker
            vfx.append(f"tpad=stop_mode=clone:stop_duration={FREEZE}")
            fi.append(f"apad=pad_dur={FREEZE}")
            extra += FREEZE
        vx = ("," + ",".join(vfx)) if vfx else ""
        af = ("," + ",".join(fi)) if fi else ""
        fc.append(f"[0:v]trim=start={s:.3f}:end={e:.3f},setpts=PTS-STARTPTS,fps={FPS},setsar=1{vx}[v{i}]")
        fc.append(f"[0:a]atrim=start={s:.3f}:end={e:.3f},asetpts=PTS-STARTPTS,aresample=48000,"
                  f"aformat=channel_layouts=stereo{af}[a{i}]")
        labels.append(f"[v{i}][a{i}]")
        if into:
            k = i + 1
            cdur = probe(files[i])["duration"]
            cv = [f"[{k}:v]setpts=PTS-STARTPTS,fps={FPS},setsar=1"]
            if into == "push":   # slow push-in over the first 1.2 s
                cv.append(f"zoompan=z='if(lte(on,36),1.07-0.07*on/36,1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                          f":d=1:s={W}x{H}:fps={FPS}")
            if into == "dip":
                cv.append("fade=t=in:st=0:d=0.25")
                cv.append(f"fade=t=out:st={max(0, cdur - 0.2):.3f}:d=0.2")
            crf = credit_filter(clips[i])
            if crf:
                cv.append(crf)
            fc.append(",".join(cv) + f"[cv{i}]")
            fc.append(f"[{k}:a]asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo[ca{i}]")
            labels.append(f"[cv{i}][ca{i}]")
    fc.append("".join(labels) + f"concat=n={len(labels)}:v=1:a=1[v][a]")
    tmp = job / "out" / "video.spliced.tmp.mp4"
    inputs = ["-i", str(keep)]
    for f in files:
        inputs += ["-i", str(f)]
    run(["ffmpeg", "-y", "-v", "error"] + inputs + ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]"]
        + ENC + AENC + ["-movflags", "+faststart", str(tmp)], "realclips", timeout=6 * 3600)
    want = base["duration"] + sum(probe(f)["duration"] for f in files) + extra
    got = probe(tmp)
    if abs(got["duration"] - want) > 1.0 or got["width"] != W or got["height"] != H or not got["has_audio"]:
        raise StepError("realclips", f"spliced video is wrong: {got['duration']:.1f} s (want {want:.1f}), "
                                     f"{got['width']}x{got['height']}, audio {got['has_audio']}", retry=True)
    tmp.replace(vid)
    # credits
    cr = job / "CREDITS.md"
    lines = ["", "## Real clips (short excerpts, credited on screen)"]
    for c in clips:
        lines.append(f"- {c['speaker']}, {c['source']}: {c['url']} ({c['start']:.1f}-{c['end']:.1f} s)")
    old = cr.read_text(encoding="utf-8") if cr.exists() else ""
    if "## Real clips" not in old:
        cr.write_text(old.rstrip() + "\n" + "\n".join(lines) + "\n", encoding="utf-8")
    # where each clip now sits in the final video (for the frame check)
    pos, shift = [], 0.0
    for c, x, f, m in zip(clips, cuts, files, modes):
        dur = probe(f)["duration"]
        if m == "freeze":
            shift += FREEZE
        pos.append({"n": c["n"], "at": round(x["cut"] + shift, 2), "seconds": round(dur, 2), "cut_in_voice": x["cut"],
                    "cut_on_pause": x["pause"], "entry": m})
        shift += dur
    write_json(job / "state" / "splice.json", {"timing": timing, "clips": pos})
    return {"duration": round(got["duration"], 2), "clips": pos, "timing": timing,
            "check": "look at a frame 1 s before, 1 s into and 1 s after every clip ('at')"}


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--job", required=True)
    p.add_argument("--clips", required=True, help="the row's Real Clips cell")
    p = sub.add_parser("fetch")
    p.add_argument("--job", required=True)
    p.add_argument("--min-height", type=int, default=720)
    p.add_argument("--from-dir", help="use clipN.* files already cut to the segment (tests, or files from Drive)")
    p = sub.add_parser("splice")
    p.add_argument("--job", required=True)
    a = ap.parse_args()
    main_wrap(lambda: {"prepare": prepare, "fetch": fetch, "splice": splice}[a.cmd](a))


if __name__ == "__main__":
    main()
