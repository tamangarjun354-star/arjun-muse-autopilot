#!/usr/bin/env python3
"""Word timings measured from the voice itself (v1, 27 Dec 2026).

Found live on CH-005 V0001: text cards came 2-3 s after the words were said. The old timings came from
the TTS transcript cues (a cue can hold 10-20 words) with the words spread evenly inside each cue, and
cards were then placed at scene starts. A TTS voice pauses at commas, full stops and line breaks, so
each phrase's start can be measured: the cue timings give an estimate, and the estimate moves to the
speech onset after the nearest pause. Words inside a phrase (usually 3-8 words) are spread by length.

    word_times(job) -> [(word, t0, t1)] in script order, one entry per plan.words() word, so a
                       word_index from plan / realclips points straight into the list.

    python3 wordtime.py --job <dir> [--check]   prints the phrases with their times (and, with
                                                 --check, how many phrases were snapped to a pause)
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import probe  # noqa: E402
import plan  # noqa: E402

WORD = re.compile(r"[\w'’-]+")
BREAK = re.compile(r"[,.;:?!…—–](\s|$)|[—–]|\n")   # "1:14" and "3.5" are not phrase breaks
WINDOW = 2.0     # speech onsets this close to a phrase's transcript estimate are candidates
MISS = 0.6       # cost of leaving a phrase on its estimate (no onset fits)
SHORT = 0.5      # extra cost of an onset after a very short gap (0.05 s), none from 0.16 s up
LEAD = 0.04      # show a word this much before its sound starts


def pauses(voice, noise="-35dB", d=0.05):
    r = subprocess.run(["ffmpeg", "-v", "info", "-i", str(voice), "-af", f"silencedetect=noise={noise}:d={d}",
                        "-f", "null", "-"], capture_output=True, text=True, timeout=600)
    out, st = [], None
    for line in r.stderr.splitlines():
        m = re.search(r"silence_start: (-?[\d.]+)", line)
        if m:
            st = max(0.0, float(m.group(1)))
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and st is not None:
            out.append((st, float(m.group(1))))
            st = None
    return out


def tokens(text):
    """[(word, phrase_start)] in plan.words() order; phrase_start = a comma, full stop or line break
    comes right before this word"""
    out, last, ms = [], 0, list(WORD.finditer(text))
    for k, m in enumerate(ms):
        gap = text[last:m.start() + 1]   # (+ the word's first letter: "1:14" is not "1:" + end)
        # the word as shown in a caption keeps the punctuation right after it ("tired," "ago.") so the
        # caption pages break at sentence ends and commas
        nxt = ms[k + 1].start() if k + 1 < len(ms) else len(text)
        tail = re.match(r"[^\s\w]*(?=\s|$)", text[m.end():nxt + 1])
        tail = tail.group(0) if tail else ""
        out.append([m.group(0) + tail, not out or bool(BREAK.search(gap))])
        glue = text[m.end():nxt]
        if k + 1 < len(ms) and glue and not glue.isspace() and not re.search(r"\s", glue):
            out[-1][0] += glue + "\x00"   # "1:14", "3.5": shown as one word (the next part shows empty)
        last = m.end()
    res, carry = [], False
    for w, b in out:
        if carry:
            res[-1] = (res[-1][0].replace("\x00", w), res[-1][1])
            res.append(("", b))
        else:
            res.append((w.replace("\x00", ""), b) if "\x00" not in w else (w, b))
        carry = "\x00" in res[-1][0] if not carry else False
    return [(w.replace("\x00", ""), b) for w, b in res]


def word_times(job, voice=None, script=None):
    job = Path(job)
    voice = Path(voice) if voice else job / "voice.mp3"
    text = (Path(script) if script else job / "script.txt").read_text(encoding="utf-8")
    toks = tokens(text)
    n = len(toks)
    if n != len(plan.words(text)):   # same tokenizer as plan.words, so this only guards future edits
        raise RuntimeError("wordtime: token count differs from plan.words")
    dur = probe(voice)["duration"]
    pts, _ = plan.time_points(job, n, dur)
    ps = pauses(voice)
    onsets = [e for s, e in ps]          # speech starts again here
    plen = {e: e - s for s, e in ps}     # a short gap may be inside a word: longer pauses are trusted more
    stops = [s for s, e in ps]           # speech stops here
    starts = [i for i, (_, b) in enumerate(toks) if b]
    ends_ = starts[1:] + [n]
    chars = [sum(len(toks[x][0]) + 1 for x in range(i, j)) for i, j in zip(starts, ends_)]
    # speaking rate of this voice: seconds of sound per character
    silent = sum(e - s for s, e in ps)
    rate = max(0.03, (dur - silent) / max(1, sum(chars)))
    # the gap a pause after each phrase usually has: longer after a full stop or paragraph
    sent_end = set()
    pos = [m for m in WORD.finditer(text)]
    for k, j in enumerate(ends_):
        if j < n:
            gap = text[pos[j - 1].end():pos[j].start()]
            if re.search(r"[.?!]|\n\s*\n", gap):
                sent_end.add(k)
    # best path (dynamic programming): each phrase starts at a speech onset near its transcript estimate,
    # and the time between two starts fits the earlier phrase's length at this voice's rate
    est = [plan.at(pts, i) for i in starts]
    # a phrase that starts exactly where a transcript cue starts has a measured time, not a spread one
    # (the TTS transcript is the script itself, so its word counts match ours)
    anchored = [False] * len(starts)
    for k, i in enumerate(starts):
        near = [(abs(i - w), t) for w, t in pts if abs(i - w) < 0.6]
        if near and k > 0:
            anchored[k] = True
            est[k] = max(t for d, t in near if d == min(x[0] for x in near))   # the cue's start time
    NONE = "none"   # no onset: the phrase stays on its estimate
    cands = []
    for k, e in enumerate(est):
        if k == 0:
            cands.append([ps[0][1] if ps and ps[0][0] <= 0.05 else 0.0])
            continue
        cands.append([o for o in onsets if abs(o - e) <= WINDOW] + [NONE])
    INF = float("inf")
    # state per phrase: choice -> (cost, previous choice, start time)
    best = [{c: (0.0, None, c) for c in cands[0]}]
    for k in range(1, len(starts)):
        row = {}
        exp_gap = 0.5 if (k - 1) in sent_end else 0.12
        for c in cands[k]:
            bc, bp, bt = INF, False, None
            for pc, (pcost, _, pt) in best[k - 1].items():
                pred = pt + chars[k - 1] * rate + exp_gap
                # no onset: the phrase starts where the earlier one should end, pulled a little to the estimate
                if c is NONE:
                    t = est[k] if anchored[k] else 0.75 * pred + 0.25 * est[k]
                else:
                    t = c
                if t <= pt + 0.1:
                    continue
                g = t - pt - chars[k - 1] * rate
                if c is not NONE and g < -max(0.45, 0.3 * chars[k - 1] * rate):
                    continue   # the earlier phrase can't be cut that short
                own = (1.5 if anchored[k] else 0.5) * abs(t - est[k]) + (MISS if c is NONE else SHORT * max(0.0, 0.16 - plen[c]) / 0.11)
                cost = pcost + own + abs(g - exp_gap)
                if cost < bc:
                    bc, bp, bt = cost, pc, t
            if bp is not False:
                row[c] = (bc, bp, bt)
        best.append(row)
    path = [min(best[-1], key=lambda x: best[-1][x][0])]
    for k in range(len(starts) - 1, 0, -1):
        path.append(best[k][path[-1]][1])
    path.reverse()
    times = [best[k][path[k]][2] for k in range(len(starts))]
    phr = []
    for k, (i, j) in enumerate(zip(starts, ends_)):
        phr.append([i, j, times[k], path[k] is not NONE])
    # each phrase ends where the voice stops before the next phrase (or where the next one starts)
    out = [None] * n
    for k, (i, j, t0, _) in enumerate(phr):
        nxt = phr[k + 1][2] if k + 1 < len(phr) else dur
        # the sound stops before the next phrase: only a stop near the end counts (a short gap
        # inside the phrase is not its end -- found in testing: "three days ago" lost its last words)
        inside = [s for s in stops if t0 + 0.8 * (nxt - t0) < s < nxt]
        t1 = max(inside) if inside else nxt
        L = sum(len(toks[x][0]) + 1 for x in range(i, j))  # (punctuation adds a little: fine)
        t = t0
        for x in range(i, j):
            d = (t1 - t0) * (len(toks[x][0]) + 1) / L
            out[x] = (toks[x][0], round(max(0.0, t - LEAD), 3), round(t + d, 3))
            t += d
    stats = {"phrases": len(phr), "snapped": sum(1 for p in phr if p[3])}
    return out, stats, phr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    ws, st, phr = word_times(a.job)
    for i, j, t0, sn in phr[:400]:
        print(f"{t0:8.2f} {'*' if sn else ' '} {' '.join(w for w, _, _ in ws[i:j])}")
    print(st)


if __name__ == "__main__":
    main()
