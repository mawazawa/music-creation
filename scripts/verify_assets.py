#!/usr/bin/env python3
"""
Automated Multi-Track QA Verification Gate for music-creation repository.
Checks across ALL tracks and Notion UI assets:
1. Audio integrity + metrics.json section cross-foot sum
2. All 5 DSP plots per track exist and meet resolution thresholds
3. All Notion banners are exact 1500x600 (5:2)
4. All ChatGPT-generated Notion icons are 280x280 RGBA with ZERO opaque border/background pixels
5. Zero em dashes (U+2014) across all text files in repository
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image


TRACK_SPECS = [
    (
        "erasmus-ti-ricordi-di-me",
        "erasmus-ti-ricordi-di-me.mp3",
        [
            "01-structural-loudness-contour.png",
            "02-mel-spectrogram-centroid.png",
            "03-harmonic-chromagram-key.png",
            "04-frequency-bands-stereo-hpss.png",
            "05-rhythm-microtiming-dynamics.png",
        ],
    ),
    (
        "monolink-father-ocean",
        "monolink-father-ocean.mp3",
        [
            "01-structural-loudness-contour.png",
            "02-mel-spectrogram-centroid.png",
            "03-frequency-bands-stereo-hpss.png",
            "04-harmonic-chromagram-key.png",
            "05-rhythm-microtiming-dynamics.png",
        ],
    ),
]

EXPECTED_BANNERS = [
    "banner-music-hub.png",
    "banner-erasmus-ti-ricordi-di-me.png",
    "banner-monolink-father-ocean.png",
]

EXPECTED_ICONS = [
    "icon-hub-tape-reel.png",
    "icon-01-stage-mic.png",
    "icon-02-synthi-matrix.png",
    "icon-03-vinyl-reviews.png",
    "icon-04-rotary-mixer.png",
    "icon-05-tape-spool.png",
    "icon-06-oscilloscope.png",
    "icon-monolink-father-ocean.png",
    "icon-fo-01-electric-guitar.png",
    "icon-fo-02-abyssal-wave.png",
    "icon-fo-03-amniotic-vinyl.png",
    "icon-fo-04-analog-polysynth.png",
    "icon-fo-05-reverb-pedal.png",
    "icon-fo-06-sonar-scope.png",
]


def main() -> int:
    root = Path("/Users/mathieuwauters/code/music-creation")
    errors = []

    # 1 & 2. Per-track Audio, Metrics Cross-Foot & Plots
    for slug, mp3_name, plot_names in TRACK_SPECS:
        tdir = root / "tracks" / slug
        mp3 = tdir / "audio" / mp3_name
        metrics_p = tdir / "analysis" / "metrics.json"
        if not mp3.exists() or mp3.stat().st_size < 1_000_000:
            errors.append(f"Missing or undersized MP3: {mp3}")
        if not metrics_p.exists():
            errors.append(f"Missing metrics.json: {metrics_p}")
        else:
            m = json.loads(metrics_p.read_text())
            dur = m["track"]["duration_seconds"]
            sec_sum = sum(s["duration_s"] for s in m["sections_cross_footed"])
            if abs(dur - sec_sum) > 0.01:
                errors.append(f"[{slug}] Section cross-foot mismatch: duration={dur} vs sum={sec_sum}")
            else:
                print(f"[PASS] [{slug}] Audio & DSP cross-foot: {dur}s == {sec_sum:.3f}s ({len(m['sections_cross_footed'])} sections)")

        for pname in plot_names:
            pp = tdir / "plots" / pname
            if not pp.exists():
                errors.append(f"[{slug}] Missing plot: {pp}")
                continue
            im = Image.open(pp)
            if im.size[0] < 2000 or im.size[1] < 1000:
                errors.append(f"[{slug}] Plot resolution too low: {pname} -> {im.size}")
            else:
                print(f"[PASS] [{slug}] Plot {pname}: {im.size[0]}x{im.size[1]}")

    # 3. Banners (1500x600)
    banners_dir = root / "public/notion-ui/banners"
    for bname in EXPECTED_BANNERS:
        bp = banners_dir / bname
        if not bp.exists():
            errors.append(f"Missing banner: {bp}")
            continue
        im = Image.open(bp)
        if im.size != (1500, 600):
            errors.append(f"Banner wrong dimensions: {bname} -> {im.size} (expected 1500x600)")
        else:
            print(f"[PASS] Banner {bname}: 1500x600 (5:2)")

    # 4. Transparent RGBA Icons (0 opaque border/background pixels)
    icons_dir = root / "public/notion-ui/icons"
    for iname in EXPECTED_ICONS:
        ip = icons_dir / iname
        if not ip.exists():
            errors.append(f"Missing icon: {ip}")
            continue
        im = Image.open(ip)
        arr = np.array(im)
        if im.mode != "RGBA" or im.size != (280, 280):
            errors.append(f"Icon invalid format/size: {iname} mode={im.mode} size={im.size}")
            continue
        alpha = arr[:, :, 3]
        border = np.concatenate([alpha[0, :], alpha[-1, :], alpha[:, 0], alpha[:, -1]])
        corners = [int(alpha[0, 0]), int(alpha[0, -1]), int(alpha[-1, 0]), int(alpha[-1, -1])]
        opaque_border_px = int(np.sum(border > 0))
        transparent_pct = float(np.mean(alpha == 0) * 100.0)
        fg_pct = float(np.mean(alpha > 200) * 100.0)
        if opaque_border_px != 0 or any(c != 0 for c in corners):
            errors.append(f"Icon {iname} has opaque background border pixels: border={opaque_border_px}, corners={corners}")
        elif transparent_pct < 15.0 or fg_pct < 8.0:
            errors.append(f"Icon {iname} suspicious fill ratio: transparent={transparent_pct:.1f}%, fg={fg_pct:.1f}%")
        else:
            print(f"[PASS] Icon {iname}: 280x280 RGBA | border_opaque_px=0 | transparent={transparent_pct:.1f}% | fg={fg_pct:.1f}%")

    # 5. Zero em dashes (U+2014) across all repo text files
    em_hits = []
    for p in root.rglob("*"):
        if p.is_file() and ".git" not in p.parts and p.suffix in {".md", ".py", ".json", ".txt", ".html"}:
            txt = p.read_text(errors="ignore")
            if "\u2014" in txt:
                em_hits.append(str(p))
    if em_hits:
        errors.append(f"Em dashes (U+2014) found in: {em_hits}")
    else:
        print("[PASS] Zero em dashes (U+2014) across entire repository")

    if errors:
        print("\nFAILED QA GATES:")
        for e in errors:
            print("  -", e)
        return 1
    print("\nALL QA GATES PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
