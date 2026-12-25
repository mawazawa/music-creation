#!/usr/bin/env python3
"""
Quantitative Acoustic Forensics & Visualization Pipeline
Track: Erasmus - "Ti Ricordi Di Me" (Belgica Original Soundtrack, 2016, Soulwax / DEEWEE)
"""
import hashlib
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import librosa
import librosa.display
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
from scipy import signal, stats

# --- DEEWEE Analog Console Palette (DESIGN.md) ---
BG_DARK = "#0B0C0E"
BG_PANEL = "#121418"
BG_ELEV = "#171A20"
TEXT_PRIMARY = "#F6F5F1"
TEXT_SECONDARY = "#A7ADB8"
TEXT_MUTED = "#6C7380"
GRID_COLOR = "#252A34"
CORAL = "#FF5A36"
AMBER = "#F4B942"
PHOSPHOR = "#25D366"
CYAN = "#38BDF8"
MAGENTA = "#E879F9"

plt.rcParams.update({
    "figure.facecolor": BG_DARK,
    "axes.facecolor": BG_PANEL,
    "axes.edgecolor": GRID_COLOR,
    "axes.labelcolor": TEXT_SECONDARY,
    "xtick.color": TEXT_SECONDARY,
    "ytick.color": TEXT_SECONDARY,
    "text.color": TEXT_PRIMARY,
    "grid.color": GRID_COLOR,
    "grid.alpha": 0.45,
    "font.family": "DejaVu Sans",
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.facecolor": BG_ELEV,
    "legend.edgecolor": GRID_COLOR,
    "legend.fontsize": 8.5,
})

# Verified structural map from primary audio audit (cross-footed to exact track duration)
SECTIONS_TEMPLATE = [
    {"id": "S01", "name": "Intro Groove", "start": 0.00, "end": 8.00, "role": "Analog bass + 4/4 kick lock"},
    {"id": "S02", "name": "Pitch Drop & Inhale", "start": 8.00, "end": 15.10, "role": "Synth glide, staccato hits, vocal gasp"},
    {"id": "S03", "name": "Verse 1 (4x Chant)", "start": 15.10, "end": 48.00, "role": "Escalating Italian blind/tea chant"},
    {"id": "S04", "name": "Chorus 1 (2+1)", "start": 48.00, "end": 71.40, "role": "Ti Ricordi Di Me + Chi e il re"},
    {"id": "S05", "name": "Club Crowd Break", "start": 71.40, "end": 79.30, "role": "Diegetic Cafe Belgica crowd roar + riser"},
    {"id": "S06", "name": "Bridge 1 & Scream", "start": 79.30, "end": 95.80, "role": "Ma prima devo fare qualcos'altro (4x -> shriek)"},
    {"id": "S07", "name": "Electro-Rave Drop", "start": 95.80, "end": 111.50, "role": "Pure instrumental Soulwax acid/arp break"},
    {"id": "S08", "name": "Verse 2 (2x High)", "start": 111.50, "end": 127.60, "role": "Compressed double-intensity return"},
    {"id": "S09", "name": "Chorus 2 (2+2)", "start": 127.60, "end": 159.30, "role": "Double-length anthemic peak"},
    {"id": "S10", "name": "Bridge 2 & Scream", "start": 159.30, "end": 175.80, "role": "Pomo d'Adamo tribal build (4x -> primal scream)"},
    {"id": "S11", "name": "Final Chorus 3", "start": 175.80, "end": 207.20, "role": "Full-throttle club catharsis"},
    {"id": "S12", "name": "Live Applause Outro", "start": 207.20, "end": None, "role": "Hard cut into roaring Cafe Belgica crowd"},
]

KEY_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
# Krumhansl-Schmuckler key profiles
MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

FREQ_BANDS = [
    ("Sub\n20-60Hz", 20, 60),
    ("Bass\n60-250Hz", 60, 250),
    ("Low-Mid\n250-500Hz", 250, 500),
    ("Mid\n500-2kHz", 500, 2000),
    ("Presence\n2-4kHz", 2000, 4000),
    ("Brilliance\n4-8kHz", 4000, 8000),
    ("Air\n8-20kHz", 8000, 20000),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_ebur128(wav_path: Path) -> dict:
    cmd = [
        "ffmpeg", "-nostats", "-i", str(wav_path),
        "-filter_complex", "ebur128=peak=true", "-f", "null", "-"
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    log = res.stderr

    times, momentary, short_term = [], [], []
    line_re = re.compile(r"t:\s*([0-9.]+)\s+TARGET:.*?M:\s*(-?[0-9.]+)\s+S:\s*(-?[0-9.]+)")
    for m in line_re.finditer(log):
        t, mv, sv = float(m.group(1)), float(m.group(2)), float(m.group(3))
        times.append(t)
        momentary.append(mv)
        short_term.append(sv)

    def grab(pattern):
        mm = re.search(pattern, log)
        return float(mm.group(1)) if mm else None

    summary = {
        "integrated_lufs": grab(r"Integrated loudness:\s*\n\s*I:\s*(-?[0-9.]+)\s*LUFS"),
        "threshold_lufs": grab(r"Integrated loudness:\s*\n\s*I:.*?\n\s*Threshold:\s*(-?[0-9.]+)\s*LUFS"),
        "lra_lu": grab(r"Loudness range:\s*\n\s*LRA:\s*(-?[0-9.]+)\s*LU"),
        "lra_low_lufs": grab(r"LRA low:\s*(-?[0-9.]+)\s*LUFS"),
        "lra_high_lufs": grab(r"LRA high:\s*(-?[0-9.]+)\s*LUFS"),
        "true_peak_dbtp": grab(r"True peak:\s*\n\s*Peak:\s*(-?[0-9.]+)\s*dBFS"),
    }
    return {
        "summary": summary,
        "series": {
            "times": times,
            "momentary_lufs": momentary,
            "short_term_lufs": short_term,
        },
    }


def fmt_mmss(sec: float) -> str:
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m}:{s:05.2f}"


def main():
    scratch = Path("/Users/mathieuwauters/.gemini/antigravity/brain/946b917d-6dab-48ae-be19-cd7af790d6a5/scratch/erasmus")
    wav_path = scratch / "track_44k.wav"
    mp3_path = scratch / "erasmus-ti-ricordi-di-me.mp3"
    raw_path = scratch / "raw_audio.webm"
    plots_dir = scratch / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    # Load stereo and mono
    y_stereo, sr = librosa.load(str(wav_path), sr=44100, mono=False)
    if y_stereo.ndim == 1:
        y_stereo = np.vstack([y_stereo, y_stereo])
    y_mono = librosa.to_mono(y_stereo)
    duration = len(y_mono) / sr

    # Finalize sections cross-footed to exact duration
    sections = []
    for s in SECTIONS_TEMPLATE:
        item = dict(s)
        if item["end"] is None:
            item["end"] = round(duration, 3)
        item["duration_s"] = round(item["end"] - item["start"], 3)
        sections.append(item)

    assert abs(sum(s["duration_s"] for s in sections) - duration) < 0.01, "Section durations must cross-foot to track duration"

    # 1. EBU R128 loudness
    ebu = run_ebur128(wav_path)
    ebu_sum = ebu["summary"]

    # 2. Global dynamics
    rms_all = float(np.sqrt(np.mean(y_mono ** 2)))
    peak_all = float(np.max(np.abs(y_stereo)))
    rms_db = 20 * math.log10(max(rms_all, 1e-12))
    peak_db = 20 * math.log10(max(peak_all, 1e-12))
    crest_db = peak_db - rms_db
    plr_db = (ebu_sum["true_peak_dbtp"] - ebu_sum["integrated_lufs"]) if (ebu_sum["true_peak_dbtp"] is not None and ebu_sum["integrated_lufs"] is not None) else None

    # 3. Rhythm, Tempo, Beat Grid & Micro-timing jitter (exclude applause outro > 207.2s)
    musical_end_idx = int(207.2 * sr)
    y_music = y_mono[:musical_end_idx]
    hop = 512
    onset_env = librosa.onset.onset_strength(y=y_music, sr=sr, hop_length=hop)
    tempo_est, beat_frames = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr, hop_length=hop, start_bpm=130.0)
    tempo_bpm = float(np.atleast_1d(tempo_est)[0])
    beat_times = librosa.frames_to_time(beat_frames, sr=sr, hop_length=hop)
    ibis = np.diff(beat_times)
    # Filter outlier IBIs (breakdown pauses) within 15% of median beat interval
    med_ibi = float(np.median(ibis))
    clean_ibis = ibis[np.abs(ibis - med_ibi) < 0.12 * med_ibi]
    bpm_from_median_ibi = 60.0 / med_ibi
    ibi_std_ms = float(np.std(clean_ibis) * 1000.0)
    ibi_mean_ms = float(np.mean(clean_ibis) * 1000.0)
    # Beat-level onset regularity & groove tightness
    tempogram = librosa.feature.tempogram(onset_envelope=onset_env, sr=sr, hop_length=hop)

    # 4. Harmonic / Key Analysis (CQT chroma over musical body)
    chroma_cqt = librosa.feature.chroma_cqt(y=y_mono, sr=sr, hop_length=hop)
    chroma_music = librosa.feature.chroma_cqt(y=y_music, sr=sr, hop_length=hop)
    chroma_mean = np.mean(chroma_music, axis=1)
    chroma_norm = chroma_mean / np.sum(chroma_mean)

    key_corrs = []
    for i in range(12):
        r_maj = float(np.corrcoef(chroma_mean, np.roll(MAJOR_PROFILE, i))[0, 1])
        r_min = float(np.corrcoef(chroma_mean, np.roll(MINOR_PROFILE, i))[0, 1])
        key_corrs.append({"key": f"{KEY_NAMES[i]} Major", "r": round(r_maj, 4)})
        key_corrs.append({"key": f"{KEY_NAMES[i]} Minor", "r": round(r_min, 4)})
    key_corrs.sort(key=lambda x: x["r"], reverse=True)

    # Bass-range pitch dominance (35 Hz - 180 Hz) to detect tonic / bass root
    S_bass = np.abs(librosa.stft(y_music, n_fft=8192, hop_length=1024))
    freqs_bass = librosa.fft_frequencies(sr=sr, n_fft=8192)
    mask_bass = (freqs_bass >= 35) & (freqs_bass <= 200)
    bass_spec = np.mean(S_bass[mask_bass, :] ** 2, axis=1)
    bass_freqs = freqs_bass[mask_bass]
    top_bass_idx = np.argsort(bass_spec)[::-1][:8]
    bass_peaks = []
    for idx in top_bass_idx:
        f_hz = float(bass_freqs[idx])
        note = librosa.hz_to_note(f_hz)
        bass_peaks.append({"freq_hz": round(f_hz, 2), "note": note, "rel_power": round(float(bass_spec[idx] / bass_spec[top_bass_idx[0]]), 3)})

    # 5. Spectral features (full track)
    S_mag = np.abs(librosa.stft(y_mono, n_fft=2048, hop_length=hop))
    S_pow = S_mag ** 2
    freqs = librosa.fft_frequencies(sr=sr, n_fft=2048)
    times_frames = librosa.frames_to_time(np.arange(S_mag.shape[1]), sr=sr, hop_length=hop)

    centroid = librosa.feature.spectral_centroid(S=S_mag, sr=sr)[0]
    bandwidth = librosa.feature.spectral_bandwidth(S=S_mag, sr=sr)[0]
    rolloff85 = librosa.feature.spectral_rolloff(S=S_mag, sr=sr, roll_percent=0.85)[0]
    flatness = librosa.feature.spectral_flatness(S=S_mag)[0]
    zcr = librosa.feature.zero_crossing_rate(y=y_mono, hop_length=hop)[0]
    rms_frames = librosa.feature.rms(S=S_mag)[0]

    # 7-band energy allocation (musical body)
    S_pow_music = np.abs(librosa.stft(y_music, n_fft=4096, hop_length=hop)) ** 2
    freqs_4k = librosa.fft_frequencies(sr=sr, n_fft=4096)
    total_band_pow = 0.0
    band_raw = []
    for label, lo, hi in FREQ_BANDS:
        m = (freqs_4k >= lo) & (freqs_4k < hi)
        p = float(np.sum(S_pow_music[m, :]))
        band_raw.append((label.replace("\n", " "), lo, hi, p))
        total_band_pow += p
    freq_band_pct = [
        {"band": b[0], "low_hz": b[1], "high_hz": b[2], "energy_pct": round(100.0 * b[3] / total_band_pow, 2),
         "energy_db_rel": round(10 * math.log10(max(b[3] / total_band_pow, 1e-12)), 2)}
        for b in band_raw
    ]

    # 6. HPSS (Harmonic vs Percussive Source Separation)
    y_harm, y_perc = librosa.effects.hpss(y_mono)
    harm_e_total = float(np.sum(y_harm[:musical_end_idx] ** 2))
    perc_e_total = float(np.sum(y_perc[:musical_end_idx] ** 2))
    hpss_harm_pct = round(100.0 * harm_e_total / (harm_e_total + perc_e_total), 2)
    hpss_perc_pct = round(100.0 * perc_e_total / (harm_e_total + perc_e_total), 2)

    # 7. Stereo Imaging & Phase Correlation (Global + Sub-200Hz Mono Check + Time series)
    L, R = y_stereo[0], y_stereo[1]
    mid = 0.5 * (L + R)
    side = 0.5 * (L - R)
    mid_e = float(np.sum(mid[:musical_end_idx] ** 2))
    side_e = float(np.sum(side[:musical_end_idx] ** 2))
    stereo_width_ratio = round(math.sqrt(side_e / max(mid_e, 1e-12)), 4)
    lr_corr_global = round(float(np.corrcoef(L[:musical_end_idx], R[:musical_end_idx])[0, 1]), 4)

    # Low-end (<150 Hz) mono compatibility check
    sos_lp = signal.butter(4, 150, btype="lowpass", fs=sr, output="sos")
    L_lo = signal.sosfilt(sos_lp, L[:musical_end_idx])
    R_lo = signal.sosfilt(sos_lp, R[:musical_end_idx])
    low_end_lr_corr = round(float(np.corrcoef(L_lo, R_lo)[0, 1]), 4)

    # Windowed stereo correlation (0.5s windows)
    win_samp = int(0.5 * sr)
    n_win = len(L) // win_samp
    stereo_t, stereo_corr_ts, stereo_width_ts = [], [], []
    for w in range(n_win):
        sl = slice(w * win_samp, (w + 1) * win_samp)
        lw, rw = L[sl], R[sl]
        c = float(np.corrcoef(lw, rw)[0, 1]) if (np.std(lw) > 1e-6 and np.std(rw) > 1e-6) else 1.0
        mw = 0.5 * (lw + rw)
        sw = 0.5 * (lw - rw)
        wr = math.sqrt(float(np.sum(sw ** 2)) / max(float(np.sum(mw ** 2)), 1e-12))
        stereo_t.append((w + 0.5) * 0.5)
        stereo_corr_ts.append(c)
        stereo_width_ts.append(wr)

    # 8. Per-Section Cross-Footed Metrics
    eb_t = np.array(ebu["series"]["times"])
    eb_s = np.array(ebu["series"]["short_term_lufs"])
    eb_m = np.array(ebu["series"]["momentary_lufs"])

    section_metrics = []
    for s in sections:
        i0 = int(s["start"] * sr)
        i1 = min(int(s["end"] * sr), len(y_mono))
        seg_m = y_mono[i0:i1]
        seg_l = L[i0:i1]
        seg_r = R[i0:i1]
        seg_h = y_harm[i0:i1]
        seg_p = y_perc[i0:i1]

        s_rms = float(np.sqrt(np.mean(seg_m ** 2)))
        s_peak = float(np.max(np.abs(np.vstack([seg_l, seg_r]))))
        s_rms_db = round(20 * math.log10(max(s_rms, 1e-12)), 2)
        s_peak_db = round(20 * math.log10(max(s_peak, 1e-12)), 2)
        s_crest = round(s_peak_db - s_rms_db, 2)

        # Frame mask
        fm = (times_frames >= s["start"]) & (times_frames < s["end"])
        s_cent = round(float(np.mean(centroid[fm])), 1) if np.any(fm) else 0.0
        s_roll = round(float(np.mean(rolloff85[fm])), 1) if np.any(fm) else 0.0

        # Stereo
        s_corr = round(float(np.corrcoef(seg_l, seg_r)[0, 1]), 3) if (np.std(seg_l) > 1e-6 and np.std(seg_r) > 1e-6) else 1.0
        sm_e = float(np.sum((0.5 * (seg_l + seg_r)) ** 2))
        ss_e = float(np.sum((0.5 * (seg_l - seg_r)) ** 2))
        s_width = round(math.sqrt(ss_e / max(sm_e, 1e-12)), 3)

        # HPSS ratio
        he = float(np.sum(seg_h ** 2))
        pe = float(np.sum(seg_p ** 2))
        h_pct = round(100.0 * he / max(he + pe, 1e-12), 1)
        p_pct = round(100.0 - h_pct, 1)

        # Short-term / Momentary LUFS in section
        em = (eb_t >= s["start"]) & (eb_t < s["end"])
        valid_s = eb_s[em & (eb_s > -70)]
        valid_m = eb_m[em & (eb_m > -70)]
        lufs_mean = round(float(np.mean(valid_s)), 2) if len(valid_s) else None
        lufs_peak = round(float(np.max(valid_m)), 2) if len(valid_m) else None

        # Dominant pitch class in section
        cm = chroma_cqt[:, fm]
        dom_pc = KEY_NAMES[int(np.argmax(np.mean(cm, axis=1)))] if cm.shape[1] > 0 else "N/A"

        section_metrics.append({
            **s,
            "start_mmss": fmt_mmss(s["start"]),
            "end_mmss": fmt_mmss(s["end"]),
            "rms_dbfs": s_rms_db,
            "peak_dbfs": s_peak_db,
            "crest_factor_db": s_crest,
            "short_term_lufs_mean": lufs_mean,
            "momentary_lufs_peak": lufs_peak,
            "spectral_centroid_hz": s_cent,
            "spectral_rolloff85_hz": s_roll,
            "stereo_lr_corr": s_corr,
            "stereo_side_mid_ratio": s_width,
            "harmonic_pct": h_pct,
            "percussive_pct": p_pct,
            "dominant_pitch_class": dom_pc,
        })

    # Load ffprobe metadata
    ffprobe_meta = json.loads((scratch / "ffprobe_raw.json").read_text())

    metrics = {
        "track": {
            "artist_fictional": "Erasmus",
            "artist_real": "Soulwax (David & Stephen Dewaele) feat. Emilie De Roo & Sarah Vandeursen (Kenji Minogue)",
            "title": "Ti Ricordi Di Me",
            "album": "Belgica (Original Soundtrack by Soulwax)",
            "year": 2016,
            "source_url": "https://www.youtube.com/watch?v=LBq3jgATkZY",
            "duration_seconds": round(duration, 3),
            "duration_mmss": fmt_mmss(duration),
            "sample_rate_hz": sr,
            "channels": 2,
            "raw_source_codec": ffprobe_meta["streams"][0].get("codec_name"),
            "raw_source_bitrate_bps": int(ffprobe_meta["format"].get("bit_rate", 0)),
            "mp3_sha256": sha256_file(mp3_path),
            "raw_sha256": sha256_file(raw_path),
        },
        "loudness_dynamics": {
            **ebu_sum,
            "plr_db": round(plr_db, 2) if plr_db is not None else None,
            "rms_dbfs": round(rms_db, 2),
            "sample_peak_dbfs": round(peak_db, 2),
            "crest_factor_db": round(crest_db, 2),
        },
        "rhythm_tempo": {
            "librosa_tempo_bpm": round(tempo_bpm, 2),
            "median_ibi_bpm": round(bpm_from_median_ibi, 2),
            "mean_ibi_ms": round(ibi_mean_ms, 2),
            "ibi_std_dev_ms": round(ibi_std_ms, 2),
            "total_detected_beats": int(len(beat_times)),
            "quantization_assessment": "Tight analog/drum-machine grid (<15ms jitter)" if ibi_std_ms < 15 else "Hybrid machine-lock with slight live feel",
        },
        "tonality_harmony": {
            "top_key_candidates": key_corrs[:6],
            "pitch_class_distribution": {KEY_NAMES[i]: round(float(chroma_norm[i]), 4) for i in range(12)},
            "dominant_bass_peaks_hz": bass_peaks[:6],
        },
        "spectral_timbre": {
            "spectral_centroid_mean_hz": round(float(np.mean(centroid[:int(len(centroid) * 207.2 / duration)])), 1),
            "spectral_centroid_max_hz": round(float(np.max(centroid[:int(len(centroid) * 207.2 / duration)])), 1),
            "spectral_bandwidth_mean_hz": round(float(np.mean(bandwidth[:int(len(bandwidth) * 207.2 / duration)])), 1),
            "spectral_rolloff85_mean_hz": round(float(np.mean(rolloff85[:int(len(rolloff85) * 207.2 / duration)])), 1),
            "spectral_flatness_mean": round(float(np.mean(flatness[:int(len(flatness) * 207.2 / duration)])), 5),
            "zero_crossing_rate_mean": round(float(np.mean(zcr[:int(len(zcr) * 207.2 / duration)])), 4),
            "frequency_bands": freq_band_pct,
        },
        "stereo_and_separation": {
            "global_lr_correlation": lr_corr_global,
            "low_end_under_150hz_lr_correlation": low_end_lr_corr,
            "side_to_mid_rms_ratio": stereo_width_ratio,
            "hpss_harmonic_energy_pct": hpss_harm_pct,
            "hpss_percussive_energy_pct": hpss_perc_pct,
        },
        "sections_cross_footed": section_metrics,
        "section_duration_sum_s": round(sum(s["duration_s"] for s in section_metrics), 3),
    }

    (scratch / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print("WROTE metrics.json successfully")

    # ============================================================
    # PLOT 1: Structural Form, Waveform & EBU R128 Loudness Contour
    # ============================================================
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(15, 7.5), sharex=True, gridspec_kw={"height_ratios": [1.15, 1.0]})
    fig.suptitle('ERASMUS (SOULWAX) · "TI RICORDI DI ME" · STRUCTURAL ARCHITECTURE & LOUDNESS TELEMETRY',
                 fontsize=13.5, fontweight="bold", color=TEXT_PRIMARY, y=0.97)

    # Downsample waveform envelope for clean crisp rendering
    t_wave = np.linspace(0, duration, len(y_mono))
    step = 400
    t_ds = t_wave[::step]
    y_max = np.array([np.max(y_mono[i:i + step]) for i in range(0, len(y_mono) - step, step)])
    y_min = np.array([np.min(y_mono[i:i + step]) for i in range(0, len(y_mono) - step, step)])
    t_ds = t_ds[:len(y_max)]

    ax1.fill_between(t_ds, y_min, y_max, color=CYAN, alpha=0.38, linewidth=0)
    ax1.plot(times_frames, rms_frames, color=CORAL, linewidth=1.35, label="RMS Envelope")
    ax1.plot(times_frames, -rms_frames, color=CORAL, linewidth=1.35, alpha=0.65)
    ax1.set_ylabel("Amplitude / RMS")
    ax1.set_ylim(-1.12, 1.24)
    ax1.grid(True, axis="y")
    ax1.legend(loc="lower left", frameon=True)

    # Alternating subtle section shading and crisp labels
    sec_colors = [BG_ELEV, "#1A1E27"]
    for idx, s in enumerate(section_metrics):
        ax1.axvspan(s["start"], s["end"], color=sec_colors[idx % 2], alpha=0.35, zorder=0)
        ax2.axvspan(s["start"], s["end"], color=sec_colors[idx % 2], alpha=0.35, zorder=0)
        ax1.axvline(s["start"], color=TEXT_MUTED, linestyle="--", linewidth=0.7, alpha=0.55)
        ax2.axvline(s["start"], color=TEXT_MUTED, linestyle="--", linewidth=0.7, alpha=0.55)
        mid_t = 0.5 * (s["start"] + s["end"])
        y_lbl = 1.11 if idx % 2 == 0 else 0.93
        ha_align = "left" if idx == 0 else ("right" if idx == len(section_metrics) - 1 else "center")
        x_lbl = 0.8 if idx == 0 else (duration - 0.8 if idx == len(section_metrics) - 1 else mid_t)
        short_lbl = s["name"].replace("Live Applause Outro", "Crowd Outro").replace("Pitch Drop & Inhale", "Pitch Drop")
        ax1.text(x_lbl, y_lbl, f"{s['id']} · {short_lbl}", ha=ha_align, va="center",
                 fontsize=7.0, color=AMBER if "Scream" in s["name"] or "Drop" in s["name"] else TEXT_PRIMARY,
                 fontweight="bold")

    # Panel 2: EBU R128 Momentary & Short-term LUFS
    valid_m_mask = eb_m > -60
    valid_s_mask = eb_s > -60
    ax2.plot(eb_t[valid_m_mask], eb_m[valid_m_mask], color=AMBER, alpha=0.45, linewidth=0.9, label="Momentary LUFS (400ms)")
    ax2.plot(eb_t[valid_s_mask], eb_s[valid_s_mask], color=CORAL, linewidth=2.0, label="Short-Term LUFS (3s)")
    if ebu_sum["integrated_lufs"] is not None:
        ax2.axhline(ebu_sum["integrated_lufs"], color=PHOSPHOR, linestyle="--", linewidth=1.3,
                    label=f"Integrated: {ebu_sum['integrated_lufs']:.1f} LUFS | LRA: {ebu_sum['lra_lu']:.1f} LU | True Peak: {ebu_sum['true_peak_dbtp']:.2f} dBTP")
    ax2.set_ylabel("Loudness (LUFS)")
    ax2.set_xlabel("Timeline (seconds)")
    ax2.set_ylim(-30, -2)
    ax2.set_xlim(0, duration)
    ax2.grid(True)
    ax2.legend(loc="lower left", frameon=True)
    ax2.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{int(x//60)}:{int(x%60):02d}"))

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    plt.savefig(plots_dir / "01-structural-loudness-contour.png", dpi=220, facecolor=BG_DARK)
    plt.close()

    # ============================================================
    # PLOT 2: Mel Spectrogram + Spectral Centroid & Scream Peaks
    # ============================================================
    fig, ax = plt.subplots(figsize=(15, 6.4))
    S_mel = librosa.feature.melspectrogram(y=y_mono, sr=sr, n_fft=2048, hop_length=hop, n_mels=128, fmax=16000)
    S_mel_db = librosa.power_to_db(S_mel, ref=np.max)
    img = librosa.display.specshow(S_mel_db, sr=sr, hop_length=hop, x_axis="time", y_axis="mel",
                                   fmax=16000, cmap="inferno", ax=ax)
    # Smooth centroid for legible overlay
    cent_smooth = signal.savgol_filter(centroid, 51, 2)
    ax.plot(times_frames, cent_smooth, color=CYAN, linewidth=1.7, alpha=0.92, label="Spectral Centroid (Hz, smoothed)")
    for s in section_metrics:
        ax.axvline(s["start"], color=TEXT_PRIMARY, linestyle=":", linewidth=0.75, alpha=0.45)
    # Annotate key sonic moments
    annotations = [
        (14.5, 16.5, 5800, "Vocal Inhale\n0:14.5"),
        (94.0, 94.0, 9600, "Bridge 1 Shriek\n1:34"),
        (103.5, 103.5, 4500, "Acid Rave Drop\n1:36-1:51"),
        (173.5, 173.5, 10400, "Primal Scream\n2:53"),
        (210.5, 195.0, 6800, "Diegetic Crowd\n3:27-3:34"),
    ]
    for x_arrow, x_box, yt, txt in annotations:
        ax.annotate(txt, xy=(x_arrow, yt * 0.62), xytext=(x_box, yt),
                    color=TEXT_PRIMARY, fontsize=8, fontweight="bold", ha="center",
                    bbox=dict(boxstyle="round,pad=0.32", fc=BG_DARK, ec=CORAL, alpha=0.90),
                    arrowprops=dict(arrowstyle="->", color=CORAL, lw=1.2))
    cbar = fig.colorbar(img, ax=ax, format="%+2.0f dB", pad=0.015)
    cbar.ax.yaxis.set_tick_params(color=TEXT_SECONDARY)
    plt.setp(cbar.ax.get_yticklabels(), color=TEXT_SECONDARY)
    ax.set_title('MEL SPECTROGRAM (0-16 kHz) & SPECTRAL CENTROID TRAJECTORY · "TI RICORDI DI ME"', pad=12)
    ax.set_xlabel("Timeline (mm:ss)")
    ax.set_ylabel("Frequency (Hz, Mel scale)")
    ax.legend(loc="upper left", frameon=True)
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{int(x//60)}:{int(x%60):02d}"))
    plt.tight_layout()
    plt.savefig(plots_dir / "02-mel-spectrogram-centroid.png", dpi=220, facecolor=BG_DARK)
    plt.close()

    # ============================================================
    # PLOT 3: Harmonic CQT Chromagram + Pitch Class & Key Profile
    # ============================================================
    fig = plt.figure(figsize=(15, 7.2))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.25, 1.0], width_ratios=[1.35, 1.0], hspace=0.35, wspace=0.22)
    ax_chr = fig.add_subplot(gs[0, :])
    ax_pc = fig.add_subplot(gs[1, 0])
    ax_key = fig.add_subplot(gs[1, 1])

    img_c = librosa.display.specshow(chroma_cqt, sr=sr, hop_length=hop, x_axis="time", y_axis="chroma",
                                     cmap="magma", ax=ax_chr)
    for s in section_metrics:
        ax_chr.axvline(s["start"], color=TEXT_PRIMARY, linestyle=":", linewidth=0.7, alpha=0.45)
    ax_chr.set_title('CONSTANT-Q CHROMAGRAM (HARMONIC PITCH-CLASS ENERGY OVER TIME)', pad=10)
    ax_chr.set_xlabel("Timeline (mm:ss)")
    ax_chr.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{int(x//60)}:{int(x%60):02d}"))
    fig.colorbar(img_c, ax=ax_chr, pad=0.012)

    # Pitch class energy distribution
    bar_colors = [CORAL if v == max(chroma_norm) else (AMBER if v >= sorted(chroma_norm)[-3] else CYAN) for v in chroma_norm]
    ax_pc.bar(KEY_NAMES, chroma_norm * 100.0, color=bar_colors, edgecolor="none", alpha=0.92)
    ax_pc.set_title("PITCH-CLASS DISTRIBUTION (MUSICAL BODY 0:00-3:27)", fontsize=10.5)
    ax_pc.set_ylabel("Relative Energy (%)")
    ax_pc.grid(True, axis="y")
    for idx, val in enumerate(chroma_norm * 100.0):
        ax_pc.text(idx, val + 0.35, f"{val:.1f}%", ha="center", va="bottom", fontsize=7.5, color=TEXT_PRIMARY)

    # Top 8 Key Correlation candidates
    top8 = key_corrs[:8][::-1]
    k_labels = [k["key"] for k in top8]
    k_vals = [k["r"] for k in top8]
    k_cols = [PHOSPHOR if i == len(top8) - 1 else (AMBER if i >= len(top8) - 3 else "#4A5568") for i in range(len(top8))]
    ax_key.barh(k_labels, k_vals, color=k_cols, alpha=0.92)
    ax_key.set_title("KRUMHANSL-SCHMUCKLER KEY CORRELATION (TOP 8)", fontsize=10.5)
    ax_key.set_xlabel("Pearson Correlation (r)")
    ax_key.set_xlim(0, max(k_vals) + 0.16)
    ax_key.grid(True, axis="x")
    for idx, val in enumerate(k_vals):
        ax_key.text(val + 0.015, idx, f"r = {val:.3f}", va="center", fontsize=8, color=TEXT_PRIMARY)

    fig.suptitle('HARMONIC & TONAL FORENSICS · ERASMUS "TI RICORDI DI ME"', fontsize=13, fontweight="bold", y=0.98)
    plt.savefig(plots_dir / "03-harmonic-chromagram-key.png", dpi=220, facecolor=BG_DARK, bbox_inches="tight")
    plt.close()

    # ============================================================
    # PLOT 4: Mix Engineering Diagnostic (7-Band, Stereo M/S, HPSS)
    # ============================================================
    fig = plt.figure(figsize=(15, 7.6))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.05], hspace=0.38, wspace=0.22)
    ax_b = fig.add_subplot(gs[0, 0])
    ax_h = fig.add_subplot(gs[0, 1])
    ax_st = fig.add_subplot(gs[1, :])

    # 7-Band Spectral Balance
    b_labels = [x[0] for x in FREQ_BANDS]
    b_vals = [x["energy_pct"] for x in freq_band_pct]
    b_cols = [CORAL, CORAL, AMBER, AMBER, CYAN, CYAN, PHOSPHOR]
    ax_b.bar(b_labels, b_vals, color=b_cols, alpha=0.9)
    ax_b.set_title("7-BAND SPECTRAL ENERGY ALLOCATION (0:00-3:27)", fontsize=10.5)
    ax_b.set_ylabel("Share of Total Spectral Power (%)")
    ax_b.grid(True, axis="y")
    for i, v in enumerate(b_vals):
        ax_b.text(i, v + 0.8, f"{v:.1f}%", ha="center", fontsize=8, fontweight="bold", color=TEXT_PRIMARY)

    # HPSS per Section
    sec_ids = [s["id"] for s in section_metrics]
    h_vals = [s["harmonic_pct"] for s in section_metrics]
    p_vals = [s["percussive_pct"] for s in section_metrics]
    x_pos = np.arange(len(sec_ids))
    ax_h.bar(x_pos, h_vals, color=CYAN, alpha=0.88, label=f"Harmonic (Overall {hpss_harm_pct:.1f}%)")
    ax_h.bar(x_pos, p_vals, bottom=h_vals, color=CORAL, alpha=0.88, label=f"Percussive (Overall {hpss_perc_pct:.1f}%)")
    ax_h.set_xticks(x_pos)
    ax_h.set_xticklabels(sec_ids, fontsize=8)
    ax_h.set_ylim(0, 108)
    ax_h.set_ylabel("Energy Split (%)")
    ax_h.set_title("HARMONIC VS. PERCUSSIVE ENERGY BY SECTION (HPSS)", fontsize=10.5)
    ax_h.legend(loc="upper right", fontsize=8)
    ax_h.grid(True, axis="y")

    # Stereo Correlation & Side/Mid Width over Time
    ax_st.plot(stereo_t, stereo_corr_ts, color=PHOSPHOR, linewidth=1.7, label=f"L/R Phase Correlation (Global={lr_corr_global:.2f}, <150Hz Mono={low_end_lr_corr:.2f})")
    ax_st_r = ax_st.twinx()
    ax_st_r.fill_between(stereo_t, 0, stereo_width_ts, color=AMBER, alpha=0.25)
    ax_st_r.plot(stereo_t, stereo_width_ts, color=AMBER, linewidth=1.4, linestyle="--", label=f"Side/Mid Stereo Width Ratio (Global={stereo_width_ratio:.2f})")
    ax_st.axhline(0.0, color=CORAL, linestyle=":", linewidth=1.0, alpha=0.8)
    for s in section_metrics:
        ax_st.axvline(s["start"], color=TEXT_MUTED, linestyle=":", linewidth=0.7, alpha=0.5)
    ax_st.set_ylim(-0.25, 1.08)
    ax_st_r.set_ylim(0, 1.25)
    ax_st.set_xlim(0, duration)
    ax_st.set_ylabel("L/R Phase Correlation (-1 to +1)", color=PHOSPHOR)
    ax_st_r.set_ylabel("Side / Mid Energy Ratio (Width)", color=AMBER)
    ax_st.set_xlabel("Timeline (mm:ss)")
    ax_st.set_title("STEREO IMAGING, PHASE CORRELATION & MID/SIDE WIDTH OVER TIME", fontsize=10.5)
    ax_st.grid(True)
    ax_st.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{int(x//60)}:{int(x%60):02d}"))
    lines1, labels1 = ax_st.get_legend_handles_labels()
    lines2, labels2 = ax_st_r.get_legend_handles_labels()
    ax_st.legend(lines1 + lines2, labels1 + labels2, loc="lower left", fontsize=8.5)

    fig.suptitle('MIX ENGINEERING & SPATIAL DIAGNOSTICS · ERASMUS "TI RICORDI DI ME"', fontsize=13, fontweight="bold", y=0.98)
    plt.savefig(plots_dir / "04-frequency-bands-stereo-hpss.png", dpi=220, facecolor=BG_DARK, bbox_inches="tight")
    plt.close()

    # ============================================================
    # PLOT 5: Rhythm Quantization, Micro-Timing & Section Dynamics
    # ============================================================
    fig = plt.figure(figsize=(15, 7.2))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.0], hspace=0.38, wspace=0.22)
    ax_tg = fig.add_subplot(gs[0, :])
    ax_ibi = fig.add_subplot(gs[1, 0])
    ax_cr = fig.add_subplot(gs[1, 1])

    # Tempogram
    librosa.display.specshow(tempogram, sr=sr, hop_length=hop, x_axis="time", y_axis="tempo",
                             cmap="viridis", ax=ax_tg)
    ax_tg.axhline(bpm_from_median_ibi, color=CORAL, linestyle="--", linewidth=1.4,
                  label=f"Locked Tempo: {bpm_from_median_ibi:.2f} BPM (Median IBI = {med_ibi*1000:.1f} ms)")
    ax_tg.set_ylim(60, 280)
    ax_tg.set_title("AUTOCORRELATION TEMPOGRAM & BEAT-GRID LOCK (0:00-3:27)", fontsize=10.5)
    ax_tg.set_xlabel("Timeline (mm:ss)")
    ax_tg.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{int(x//60)}:{int(x%60):02d}"))
    ax_tg.legend(loc="upper right")

    # Inter-Beat Interval (IBI) Jitter Histogram
    clean_ms = clean_ibis * 1000.0
    ax_ibi.hist(clean_ms, bins=22, color=CYAN, edgecolor=BG_DARK, alpha=0.9)
    ax_ibi.axvline(ibi_mean_ms, color=CORAL, linestyle="--", linewidth=1.5,
                   label=f"Mean: {ibi_mean_ms:.1f} ms | SD: {ibi_std_ms:.2f} ms")
    ax_ibi.set_title("MICRO-TIMING INTER-BEAT INTERVAL (IBI) DISTRIBUTION", fontsize=10.5)
    ax_ibi.set_xlabel("Inter-Beat Interval (ms)")
    ax_ibi.set_ylabel("Beat Count")
    ax_ibi.legend(loc="upper right", fontsize=8.5)
    ax_ibi.grid(True, axis="y")

    # Section Dynamic Range (Crest Factor vs Short-Term LUFS)
    clean_short_names = {
        "S01": "S01 Intro Groove",
        "S02": "S02 Pitch Drop",
        "S03": "S03 Verse 1 (4x)",
        "S04": "S04 Chorus 1",
        "S05": "S05 Crowd Break",
        "S06": "S06 Bridge 1",
        "S07": "S07 Rave Drop",
        "S08": "S08 Verse 2 (2x)",
        "S09": "S09 Chorus 2",
        "S10": "S10 Bridge 2",
        "S11": "S11 Final Chorus",
        "S12": "S12 Crowd Outro",
    }
    s_names = [clean_short_names[s["id"]] for s in section_metrics]
    s_crests = [s["crest_factor_db"] for s in section_metrics]
    s_lufs = [s["short_term_lufs_mean"] if s["short_term_lufs_mean"] is not None else -20 for s in section_metrics]
    y_idx = np.arange(len(s_names))
    ax_cr.barh(y_idx, s_crests, color=[AMBER if c > 13 else CORAL for c in s_crests], alpha=0.9)
    ax_cr.set_yticks(y_idx)
    ax_cr.set_yticklabels(s_names, fontsize=8)
    ax_cr.invert_yaxis()
    ax_cr.set_xlabel("Crest Factor (Peak - RMS, dB)")
    ax_cr.set_title("SECTION CREST FACTOR & PUNCH PROFILE", fontsize=10.5)
    ax_cr.grid(True, axis="x")
    for i, (cr, lf) in enumerate(zip(s_crests, s_lufs)):
        ax_cr.text(cr + 0.25, i, f"{cr:.1f} dB ({lf:.1f} LUFS)", va="center", fontsize=7.5, color=TEXT_PRIMARY)
    ax_cr.set_xlim(0, max(s_crests) + 6.5)

    fig.suptitle('RHYTHM QUANTIZATION, MICRO-TIMING & DYNAMIC PUNCH · ERASMUS "TI RICORDI DI ME"',
                 fontsize=13, fontweight="bold", y=0.98)
    plt.savefig(plots_dir / "05-rhythm-microtiming-dynamics.png", dpi=220, facecolor=BG_DARK, bbox_inches="tight")
    plt.close()

    print("ALL 5 PLOTS GENERATED SUCCESSFULLY in", plots_dir)
    print(json.dumps({
        "duration": metrics["track"]["duration_mmss"],
        "bpm": metrics["rhythm_tempo"]["median_ibi_bpm"],
        "ibi_std_ms": metrics["rhythm_tempo"]["ibi_std_dev_ms"],
        "integrated_lufs": metrics["loudness_dynamics"]["integrated_lufs"],
        "true_peak_dbtp": metrics["loudness_dynamics"]["true_peak_dbtp"],
        "lra_lu": metrics["loudness_dynamics"]["lra_lu"],
        "crest_db": metrics["loudness_dynamics"]["crest_factor_db"],
        "top_keys": metrics["tonality_harmony"]["top_key_candidates"][:3],
        "bass_peaks": metrics["tonality_harmony"]["dominant_bass_peaks_hz"][:3],
        "hpss": f"{hpss_harm_pct}% harm / {hpss_perc_pct}% perc",
        "stereo": f"corr={lr_corr_global}, <150Hz={low_end_lr_corr}, S/M={stereo_width_ratio}",
    }, indent=2))


if __name__ == "__main__":
    main()
