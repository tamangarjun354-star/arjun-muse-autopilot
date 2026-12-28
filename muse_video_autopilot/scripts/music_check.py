"""Does a music track have a beat (drums, a kick, a dance or hip-hop groove) anywhere in it?

  python3 music_check.py <track.mp3> [--window 12] [--json]
      -> {"ok": true, "beat": false, "calm_until_s": 214.0, "beat_windows": [], "max_strength": 0.21, ...}

Why: calm channels (Einstein documentary, Louise Hay, prayer) got videos where the music was calm at the start
and turned into a beat / song later (Arjun, 28 Dec 2026). A track is checked over its WHOLE length, not just
the first minute, because the bed plays the track from the start for as long as the video needs.

How (numpy only): the track is decoded to mono 11025 Hz and split into 24 log-spaced bands. A drum hit makes
most bands jump in the same 23 ms frame; a piano or pad note makes only a few jump. Each 12 s window counts
those broadband hits and, when there are some, tests them for a steady pulse (autocorrelation peak between
70 and 180 BPM). Many hits = a drum kit; a few hits on a steady pulse = a soft kick. Calibrated on
music_gen.py's own moods (the two with a soft kick must read as beat, the three without as calm) and on a
synthetic drum loop laid over a calm track from minute 1 (must read calm, then beat from about 60 s).
"""
import argparse
import json
import subprocess
import sys

import numpy as np

SR = 11025
HOP = 256              # ~23 ms
N_FFT = 1024
RISE = 0.25            # a band "rises" when its log energy jumps this much in one frame
HIT_SHARE = 0.5        # a drum hit: at least half of the 24 bands rise in the same frame (a note rises in a few)
SOFT_HITS = 0.006      # share of frames that are hits: with a steady pulse (soft kick)...
PULSE = 0.30           # ...autocorrelation peak between 70 and 180 BPM
HARD_HITS = 0.03       # ...or this many hits whatever the pulse (a drum kit)
CHUNK = 4096           # frames per FFT block (keeps memory small on a 60-minute track)


def decode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, timeout=900).stdout
    return np.frombuffer(raw, dtype=np.float32)


def hit_envelope(x):
    """per frame: the share of 24 log-spaced bands (40 Hz-5.4 kHz) whose energy jumps at once"""
    frames = (len(x) - N_FFT) // HOP
    if frames < 10:
        return None
    f = np.fft.rfftfreq(N_FFT, 1 / SR)
    edges = np.geomspace(40, 5400, 25)
    masks = [(f >= a) & (f < b) for a, b in zip(edges[:-1], edges[1:])]
    win = np.hanning(N_FFT).astype(np.float32)
    bands = []
    for c0 in range(0, frames, CHUNK):
        c1 = min(frames, c0 + CHUNK)
        idx = np.arange(N_FFT)[None, :] + HOP * np.arange(c0, c1)[:, None]
        spec = np.abs(np.fft.rfft(x[idx] * win, axis=1))
        bands.append(np.stack([spec[:, m].sum(1) for m in masks], 1))
    L = np.log1p(np.concatenate(bands) * 20)
    D = np.diff(L, axis=0, prepend=L[:1])
    return (D > RISE).mean(1)


def pulse(e):
    ee = e - e.mean()
    if not ee.any():
        return 0.0
    ac = np.correlate(ee, ee, mode="full")[len(ee) - 1:]
    ac = ac / (ac[0] + 1e-9)
    fps = SR / HOP
    lo, hi = int(fps * 60 / 180), int(fps * 60 / 70)
    return float(ac[lo:hi].max()) if hi < len(ac) else 0.0


def check(path, window=12.0):
    x = decode(path)
    if len(x) < SR * 4:
        return {"ok": False, "error": "track too short or unreadable"}
    frac = hit_envelope(x)
    fps = SR / HOP
    n = int(window * fps)
    res = []
    for i in range(0, max(1, len(frac) - n + 1), max(1, n // 2)):
        e = frac[i:i + n]
        hits = float((e > HIT_SHARE).mean())
        pl = pulse(e) if hits > 0 else 0.0
        res.append({"t": round(i / fps, 1), "hits": round(hits, 4), "pulse": round(pl, 3),
                    "beat": hits >= HARD_HITS or (hits >= SOFT_HITS and pl >= PULSE)})
    beat_w = [r["t"] for r in res if r["beat"]]
    dur = round(len(x) / SR, 1)
    return {"ok": True, "beat": bool(beat_w), "duration_s": dur, "calm_until_s": beat_w[0] if beat_w else dur,
            "beat_windows": beat_w, "max_hits": max((r["hits"] for r in res), default=0), "windows": len(res)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("track")
    ap.add_argument("--window", type=float, default=12.0)
    a = ap.parse_args()
    r = check(a.track, a.window)
    print(json.dumps(r))
    sys.exit(0 if r.get("ok") else 1)


if __name__ == "__main__":
    main()
