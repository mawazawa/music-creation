#!/usr/bin/env python3
"""
Quantitative Acoustic Forensics & Visualization Pipeline
Track #02: Monolink - "Father Ocean" (Amniotic, 2018, Embassy One)
"""
import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

import librosa
import librosa.display
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
from scipy import signal

# --- Canonical DESIGN.md Palette (DEEWEE Analog Console + Ocean Cyan Accent) ---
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

# Exact 12-section architecture verified from full 5:57 primary audio audit
SECTIONS_TEMPLATE = [
    {"id": "S01", "name": "Ocean Prayer Intro", "short": "S01 Ocean Intro", "start": 0.00, "end": 21.00, "role": "Ocean surf, sub-drone & naked vocal prayer"},
    {"id": "S02", "name": "Verse 1B & Filter Lift", "short": "S02 Verse 1B", "start": 21.00, "end": 46.50, "role": "Organic guitar pulse + synth arp sweep"},
    {"id": "S03", "name": "Drop 1 (Arp Groove)", "short": "S03 Drop 1 Arp", "start": 46.50, "end": 79.00, "role": "4/4 deep kick, 16th-note Prophet arp & bass"},
    {"id": "S04", "name": "Warm Pad Expansion", "short": "S04 Pad Swell", "start": 79.00, "end": 97.00, "role": "Opening saw-pad chords & crisp hi-hat lift"},
    {"id": "S05", "name": "Hypnotic Club Plateau", "short": "S05 Club Plateau", "start": 97.00, "end": 130.00, "role": "Polyrhythmic bass-arp lock & filtered tension"},
    {"id": "S06", "name": "Acoustic Guitar Break", "short": "S06 Guitar Break", "start": 130.00, "end": 147.00, "role": "Kick vanishes into shimmering guitar & shaker"},
    {"id": "S07", "name": "Verse 2 (Epiphany)", "short": "S07 Verse 2", "start": 147.00, "end": 188.00, "role": "'Ocean father I was wrong' -> surrender arc"},
    {"id": "S08", "name": "Mantra Build (4x)", "short": "S08 Mantra Build", "start": 188.00, "end": 223.00, "role": "4x 'When we're alone' reverb-drenched climb"},
    {"id": "S09", "name": "Euphoric Peak Drop", "short": "S09 Peak Drop", "start": 223.00, "end": 254.00, "role": "Full-throttle melodic-techno climax & filter open"},
    {"id": "S10", "name": "Final Vocal Catharsis", "short": "S10 Vocal Peak", "start": 254.00, "end": 274.00, "role": "2x 'When we're alone' over peak club wall"},
    {"id": "S11", "name": "Minimal Club Outro", "short": "S11 Club Outro", "start": 274.00, "end": 333.50, "role": "Stripped DJ-friendly bass, hats & percussive lock"},
    {"id": "S12", "name": "Abyssal Dissolution", "short": "S12 Dissolution", "start": 333.50, "end": None, "role": "Kick drops; solitary panning synth arp fades to sea"},
]

KEY_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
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
        "lra_low_lufs": grab(r"LRA low:\s*\n?\s*(-?[0-9.]+)\s*LUFS"),
        "lra_high_lufs": grab(r"LRA high:\s*\n?\s*(-?[0-9.]+)\s*LUFS"),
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
    scratch = Path("/Users/mathieuwauters/.gemini/antigravity/brain/946b917d-6dab-48ae-be19-cd7af790d6a5/scratch/monolink")
    wav_path = scratch / "track_44k.wav"
    mp3_path = scratch / "monolink-father-ocean.mp3"
    raw_path = scratch / "raw_audio.webm"
    plots_dir = scratch / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    y_stereo, sr = librosa.load(str(wav_path), sr=44100, mono=False)
    if y_stereo.ndim == 1:
        y_stereo = np.vstack([y_stereo, y_stereo])
    y_mono = librosa.to_mono(y_stereo)
    duration = len(y_mono) / sr

    sections = []
    for s in SECTIONS_TEMPLATE:
        item = dict(s)
        if item["end"] is None:
            item["end"] = round(duration, 3)
        item["duration_s"] = round(item["end"] - item["start"], 3)
        sections.append(item)

    assert abs(sum(s["duration_s"] for s in sections) - duration) < 0.01, "Section sum mismatch"

    # 1. EBU R128
    ebu = run_ebur128(wav_path)
    ebu_sum = ebu["summary"]

    # 2. Global dynamics
    rms_all = float(np.sqrt(np.mean(y_mono ** 2)))
    peak_all = float(np.max(np.abs(y_stereo)))
    rms_db = 20 * math.log10(max(rms_all, 1e-12))
    peak_db = 20 * math.log10(max(peak_all, 1e-12))
    crest_db = peak_db - rms_db
    plr_db = (ebu_sum["true_peak_dbtp"] - ebu_sum["integrated_lufs"]) if (ebu_sum["true_peak_dbtp"] is not None and ebu_sum["integrated_lufs"] is not None) else None

    # 3. Rhythm & Tempo (measured over main rhythmic body 46.5s - 333.5s)
    hop = 512
    i_r0, i_r1 = int(46.5 * sr), int(333.5 * sr)
    y_rhythm = y_mono[i_r0:i_r1]
    onset_env_full = librosa.onset.onset_strength(y=y_mono, sr=sr, hop_length=hop)
    onset_env_r = librosa.onset.onset_strength(y=y_rhythm, sr=sr, hop_length=hop)
    tempo_est, beat_frames_r = librosa.beat.beat_track(onset_envelope=onset_env_r, sr=sr, hop_length=hop, start_bpm=115.0)
    tempo_bpm = float(np.atleast_1d(tempo_est)[0])
    beat_times_r = librosa.frames_to_time(beat_frames_r, sr=sr, hop_length=hop)
    ibis = np.diff(beat_times_r)
    med_ibi = float(np.median(ibis))
    clean_ibis = ibis[np.abs(ibis - med_ibi) < 0.10 * med_ibi]
    bpm_from_median_ibi = 60.0 / med_ibi
    ibi_std_ms = float(np.std(clean_ibis) * 1000.0)
    ibi_mean_ms = float(np.mean(clean_ibis) * 1000.0)
    tempogram = librosa.feature.tempogram(onset_envelope=onset_env_full, sr=sr, hop_length=hop)

    # 4. Harmonic / Key Analysis
    chroma_cqt = librosa.feature.chroma_cqt(y=y_mono, sr=sr, hop_length=hop)
    chroma_mean = np.mean(chroma_cqt, axis=1)
    chroma_norm = chroma_mean / np.sum(chroma_mean)

    key_corrs = []
    for i in range(12):
        r_maj = float(np.corrcoef(chroma_mean, np.roll(MAJOR_PROFILE, i))[0, 1])
        r_min = float(np.corrcoef(chroma_mean, np.roll(MINOR_PROFILE, i))[0, 1])
        key_corrs.append({"key": f"{KEY_NAMES[i]} Major", "r": round(r_maj, 4)})
        key_corrs.append({"key": f"{KEY_NAMES[i]} Minor", "r": round(r_min, 4)})
    key_corrs.sort(key=lambda x: x["r"], reverse=True)

    # Bass peaks (30 - 180 Hz over rhythmic body)
    S_bass = np.abs(librosa.stft(y_rhythm, n_fft=8192, hop_length=1024))
    freqs_bass = librosa.fft_frequencies(sr=sr, n_fft=8192)
    mask_bass = (freqs_bass >= 32) & (freqs_bass <= 185)
    bass_spec = np.mean(S_bass[mask_bass, :] ** 2, axis=1)
    bass_freqs = freqs_bass[mask_bass]
    top_bass_idx = np.argsort(bass_spec)[::-1][:8]
    bass_peaks = []
    for idx in top_bass_idx:
        f_hz = float(bass_freqs[idx])
        note = librosa.hz_to_note(f_hz)
        bass_peaks.append({"freq_hz": round(f_hz, 2), "note": note, "rel_power": round(float(bass_spec[idx] / bass_spec[top_bass_idx[0]]), 3)})

    # 5. Spectral features
    S_mag = np.abs(librosa.stft(y_mono, n_fft=2048, hop_length=hop))
    times_frames = librosa.frames_to_time(np.arange(S_mag.shape[1]), sr=sr, hop_length=hop)
    centroid = librosa.feature.spectral_centroid(S=S_mag, sr=sr)[0]
    bandwidth = librosa.feature.spectral_bandwidth(S=S_mag, sr=sr)[0]
    rolloff85 = librosa.feature.spectral_rolloff(S=S_mag, sr=sr, roll_percent=0.85)[0]
    flatness = librosa.feature.spectral_flatness(S=S_mag)[0]
    zcr = librosa.feature.zero_crossing_rate(y=y_mono, hop_length=hop)[0]
    rms_frames = librosa.feature.rms(S=S_mag)[0]

    # 7-band energy allocation (full track)
    S_pow_4k = np.abs(librosa.stft(y_mono, n_fft=4096, hop_length=hop)) ** 2
    freqs_4k = librosa.fft_frequencies(sr=sr, n_fft=4096)
    total_band_pow = 0.0
    band_raw = []
    for label, lo, hi in FREQ_BANDS:
        m = (freqs_4k >= lo) & (freqs_4k < hi)
        p = float(np.sum(S_pow_4k[m, :]))
        band_raw.append((label.replace("\n", " "), lo, hi, p))
        total_band_pow += p
    freq_band_pct = [
        {"band": b[0], "low_hz": b[1], "high_hz": b[2], "energy_pct": round(100.0 * b[3] / total_band_pow, 2),
         "energy_db_rel": round(10 * math.log10(max(b[3] / total_band_pow, 1e-12)), 2)}
        for b in band_raw
    ]

    # 6. HPSS
    y_harm, y_perc = librosa.effects.hpss(y_mono)
    harm_e_total = float(np.sum(y_harm ** 2))
    perc_e_total = float(np.sum(y_perc ** 2))
    hpss_harm_pct = round(100.0 * harm_e_total / (harm_e_total + perc_e_total), 2)
    hpss_perc_pct = round(100.0 * perc_e_total / (harm_e_total + perc_e_total), 2)

    # 7. Stereo Imaging & Sub-150Hz Mono Compatibility
    L, R = y_stereo[0], y_stereo[1]
    mid = 0.5 * (L + R)
    side = 0.5 * (L - R)
    mid_e = float(np.sum(mid ** 2))
    side_e = float(np.sum(side ** 2))
    stereo_width_ratio = round(math.sqrt(side_e / max(mid_e, 1e-12)), 4)
    lr_corr_global = round(float(np.corrcoef(L, R)[0, 1]), 4)

    sos_lp = signal.butter(4, 150, btype="lowpass", fs=sr, output="sos")
    L_lo = signal.sosfilt(sos_lp, L)
    R_lo = signal.sosfilt(sos_lp, R)
    low_end_lr_corr = round(float(np.corrcoef(L_lo, R_lo)[0, 1]), 4)

    win_samp = int(0.75 * sr)
    n_win = len(L) // win_samp
    stereo_t, stereo_corr_ts, stereo_width_ts = [], [], []
    for w in range(n_win):
        sl = slice(w * win_samp, (w + 1) * win_samp)
        lw, rw = L[sl], R[sl]
        c = float(np.corrcoef(lw, rw)[0, 1]) if (np.std(lw) > 1e-6 and np.std(rw) > 1e-6) else 1.0
        mw = 0.5 * (lw + rw)
        sw = 0.5 * (lw - rw)
        wr = math.sqrt(float(np.sum(sw ** 2)) / max(float(np.sum(mw ** 2)), 1e-12))
        stereo_t.append((w + 0.5) * 0.75)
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
        seg_l, seg_r = L[i0:i1], R[i0:i1]
        seg_h, seg_p = y_harm[i0:i1], y_perc[i0:i1]

        s_rms = float(np.sqrt(np.mean(seg_m ** 2)))
        s_peak = float(np.max(np.abs(np.vstack([seg_l, seg_r]))))
        s_rms_db = round(20 * math.log10(max(s_rms, 1e-12)), 2)
        s_peak_db = round(20 * math.log10(max(s_peak, 1e-12)), 2)
        s_crest = round(s_peak_db - s_rms_db, 2)

        fm = (times_frames >= s["start"]) & (times_frames < s["end"])
        s_cent = round(float(np.mean(centroid[fm])), 1) if np.any(fm) else 0.0
        s_roll = round(float(np.mean(rolloff85[fm])), 1) if np.any(fm) else 0.0

        s_corr = round(float(np.corrcoef(seg_l, seg_r)[0, 1]), 3) if (np.std(seg_l) > 1e-6 and np.std(seg_r) > 1e-6) else 1.0
        sm_e = float(np.sum((0.5 * (seg_l + seg_r)) ** 2))
        ss_e = float(np.sum((0.5 * (seg_l - seg_r)) ** 2))
        s_width = round(math.sqrt(ss_e / max(sm_e, 1e-12)), 3)

        he = float(np.sum(seg_h ** 2))
        pe = float(np.sum(seg_p ** 2))
        h_pct = round(100.0 * he / max(he + pe, 1e-12), 1)
        p_pct = round(100.0 - h_pct, 1)

        em = (eb_t >= s["start"]) & (eb_t < s["end"])
        valid_s = eb_s[em & (eb_s > -70)]
        valid_m = eb_m[em & (eb_m > -70)]
        lufs_mean = round(float(np.mean(valid_s)), 2) if len(valid_s) else None
        lufs_peak = round(float(np.max(valid_m)), 2) if len(valid_m) else None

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

    ffprobe_meta = json.loads((scratch / "ffprobe_raw.json").read_text())

    metrics = {
        "track": {
            "artist": "Monolink (Steffen Linck)",
            "title": "Father Ocean",
            "album": "Amniotic",
            "label": "Embassy One",
            "year": 2018,
            "source_url": "https://www.youtube.com/watch?v=8L4jJR9ewAk",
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
            "total_detected_beats_rhythmic_body": int(len(beat_times_r)),
            "quantization_assessment": "DAW-locked Ableton Live pulse (<12ms jitter)" if ibi_std_ms < 12 else "Organic live-hybrid timing",
        },
        "tonality_harmony": {
            "top_key_candidates": key_corrs[:6],
            "pitch_class_distribution": {KEY_NAMES[i]: round(float(chroma_norm[i]), 4) for i in range(12)},
            "dominant_bass_peaks_hz": bass_peaks[:6],
        },
        "spectral_timbre": {
            "spectral_centroid_mean_hz": round(float(np.mean(centroid)), 1),
            "spectral_centroid_max_hz": round(float(np.max(centroid)), 1),
            "spectral_bandwidth_mean_hz": round(float(np.mean(bandwidth)), 1),
            "spectral_rolloff85_mean_hz": round(float(np.mean(rolloff85)), 1),
            "spectral_flatness_mean": round(float(np.mean(flatness)), 5),
            "zero_crossing_rate_mean": round(float(np.mean(zcr)), 4),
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
    print("WROTE metrics.json")

    # ============================================================
    # PLATE 01: Structural Architecture, Waveform & EBU R128 Contour
    # ============================================================
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(15, 7.5), sharex=True, gridspec_kw={"height_ratios": [1.15, 1.0]})
    fig.suptitle('MONOLINK · "FATHER OCEAN" (AMNIOTIC, 2018) · STRUCTURAL ARCHITECTURE & LOUDNESS TELEMETRY',
                 fontsize=13.5, fontweight="bold", color=TEXT_PRIMARY, y=0.97)

    t_wave = np.linspace(0, duration, len(y_mono))
    step = 600
    t_ds = t_wave[::step]
    y_max = np.array([np.max(y_mono[i:i + step]) for i in range(0, len(y_mono) - step, step)])
    y_min = np.array([np.min(y_mono[i:i + step]) for i in range(0, len(y_mono) - step, step)])
    t_ds = t_ds[:len(y_max)]

    ax1.fill_between(t_ds, y_min, y_max, color=CYAN, alpha=0.42, linewidth=0)
    ax1.plot(times_frames, rms_frames, color=AMBER, linewidth=1.3, label="RMS Envelope")
    ax1.plot(times_frames, -rms_frames, color=AMBER, linewidth=1.3, alpha=0.65)
    ax1.set_ylabel("Amplitude / RMS")
    ax1.set_ylim(-1.12, 1.26)
    ax1.grid(True, axis="y")
    ax1.legend(loc="lower left", frameon=True)

    sec_colors = [BG_ELEV, "#1A1E27"]
    for idx, s in enumerate(section_metrics):
        ax1.axvspan(s["start"], s["end"], color=sec_colors[idx % 2], alpha=0.35, zorder=0)
        ax2.axvspan(s["start"], s["end"], color=sec_colors[idx % 2], alpha=0.35, zorder=0)
        ax1.axvline(s["start"], color=TEXT_MUTED, linestyle="--", linewidth=0.7, alpha=0.55)
        ax2.axvline(s["start"], color=TEXT_MUTED, linestyle="--", linewidth=0.7, alpha=0.55)
        mid_t = 0.5 * (s["start"] + s["end"])
        y_lbl = 1.12 if idx % 2 == 0 else 0.93
        ha_align = "left" if idx == 0 else ("right" if idx == len(section_metrics) - 1 else "center")
        x_lbl = 1.5 if idx == 0 else (duration - 1.5 if idx == len(section_metrics) - 1 else mid_t)
        highlight = s["id"] in ("S03", "S06", "S09", "S10")
        ax1.text(x_lbl, y_lbl, s["short"], ha=ha_align, va="center",
                 fontsize=7.3, color=CORAL if s["id"] in ("S09", "S10") else (CYAN if highlight else TEXT_PRIMARY),
                 fontweight="bold")

    valid_m_mask = eb_m > -55
    valid_s_mask = eb_s > -55
    ax2.plot(eb_t[valid_m_mask], eb_m[valid_m_mask], color=AMBER, alpha=0.45, linewidth=0.9, label="Momentary LUFS (400ms)")
    ax2.plot(eb_t[valid_s_mask], eb_s[valid_s_mask], color=CYAN, linewidth=2.0, label="Short-Term LUFS (3s)")
    if ebu_sum["integrated_lufs"] is not None:
        ax2.axhline(ebu_sum["integrated_lufs"], color=PHOSPHOR, linestyle="--", linewidth=1.35,
                    label=f"Integrated: {ebu_sum['integrated_lufs']:.1f} LUFS | LRA: {ebu_sum['lra_lu']:.1f} LU | True Peak: {ebu_sum['true_peak_dbtp']:.2f} dBTP")
    ax2.set_ylabel("Loudness (LUFS)")
    ax2.set_xlabel("Timeline (mm:ss)")
    ax2.set_ylim(-36, -2)
    ax2.set_xlim(0, duration)
    ax2.grid(True)
    ax2.legend(loc="lower left", frameon=True)
    ax2.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{int(x//60)}:{int(x%60):02d}"))
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    plt.savefig(plots_dir / "01-structural-loudness-contour.png", dpi=220, facecolor=BG_DARK)
    plt.close()

    # ============================================================
    # PLATE 02: Mel Spectrogram + Spectral Centroid Trajectory
    # ============================================================
    fig, ax = plt.subplots(figsize=(15, 6.4))
    S_mel = librosa.feature.melspectrogram(y=y_mono, sr=sr, n_fft=2048, hop_length=hop, n_mels=128, fmax=16000)
    S_mel_db = librosa.power_to_db(S_mel, ref=np.max)
    img = librosa.display.specshow(S_mel_db, sr=sr, hop_length=hop, x_axis="time", y_axis="mel",
                                   fmax=16000, cmap="magma", ax=ax)
    cent_smooth = signal.savgol_filter(centroid, 71, 2)
    ax.plot(times_frames, cent_smooth, color=CYAN, linewidth=1.7, alpha=0.95, label="Spectral Centroid (Hz, smoothed)")
    for s in section_metrics:
        ax.axvline(s["start"], color=TEXT_PRIMARY, linestyle=":", linewidth=0.75, alpha=0.45)

    annotations = [
        (12.0, 26.0, 5600, "Ocean Surf &\nNaked Prayer"),
        (46.5, 62.0, 9200, "Drop 1 · Prophet\n16th Arp (0:46)"),
        (138.0, 138.0, 8200, "Guitar & Shaker\nBreak (2:10)"),
        (206.0, 200.0, 10800, "'When We're Alone'\nMantra Climb"),
        (258.0, 265.0, 9800, "Peak Vocal\nCatharsis (4:14)"),
        (344.0, 326.0, 5600, "Solitary Arp\nDissolution (5:33)"),
    ]
    for x_arr, x_box, yt, txt in annotations:
        ax.annotate(txt, xy=(x_arr, yt * 0.52), xytext=(x_box, yt),
                    color=TEXT_PRIMARY, fontsize=8, fontweight="bold", ha="center",
                    bbox=dict(boxstyle="round,pad=0.32", fc=BG_DARK, ec=CYAN, alpha=0.90),
                    arrowprops=dict(arrowstyle="->", color=CYAN, lw=1.2))
    cbar = fig.colorbar(img, ax=ax, format="%+2.0f dB", pad=0.015)
    cbar.ax.yaxis.set_tick_params(color=TEXT_SECONDARY)
    plt.setp(cbar.ax.get_yticklabels(), color=TEXT_SECONDARY)
    ax.set_title('MEL SPECTROGRAM (0-16 kHz) & SPECTRAL CENTROID TRAJECTORY · "FATHER OCEAN"', pad=12)
    ax.set_xlabel("Timeline (mm:ss)")
    ax.set_ylabel("Frequency (Hz, Mel scale)")
    ax.legend(loc="upper right", frameon=True)
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{int(x//60)}:{int(x%60):02d}"))
    plt.tight_layout()
    plt.savefig(plots_dir / "02-mel-spectrogram-centroid.png", dpi=220, facecolor=BG_DARK)
    plt.close()

    # ============================================================
    # PLATE 03: Mix Engineering Diagnostics (7-Band, HPSS, Stereo M/S)
    # (Numbered Plate 03 to align sequentially with Section 05 Mix & FX!)
    # ============================================================
    fig = plt.figure(figsize=(15, 7.6))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.05], hspace=0.38, wspace=0.22)
    ax_b = fig.add_subplot(gs[0, 0])
    ax_h = fig.add_subplot(gs[0, 1])
    ax_st = fig.add_subplot(gs[1, :])

    b_labels = [x[0] for x in FREQ_BANDS]
    b_vals = [x["energy_pct"] for x in freq_band_pct]
    b_cols = [CYAN, CYAN, AMBER, AMBER, CORAL, CORAL, PHOSPHOR]
    ax_b.bar(b_labels, b_vals, color=b_cols, alpha=0.92)
    ax_b.set_title("7-BAND SPECTRAL ENERGY ALLOCATION (FULL 5:57 MASTER)", fontsize=10.5)
    ax_b.set_ylabel("Share of Total Spectral Power (%)")
    ax_b.grid(True, axis="y")
    for i, v in enumerate(b_vals):
        ax_b.text(i, v + 0.8, f"{v:.1f}%", ha="center", fontsize=8, fontweight="bold", color=TEXT_PRIMARY)

    sec_ids = [s["id"] for s in section_metrics]
    h_vals = [s["harmonic_pct"] for s in section_metrics]
    p_vals = [s["percussive_pct"] for s in section_metrics]
    x_pos = np.arange(len(sec_ids))
    ax_h.bar(x_pos, h_vals, color=CYAN, alpha=0.90, label=f"Harmonic (Overall {hpss_harm_pct:.1f}%)")
    ax_h.bar(x_pos, p_vals, bottom=h_vals, color=AMBER, alpha=0.90, label=f"Percussive (Overall {hpss_perc_pct:.1f}%)")
    ax_h.set_xticks(x_pos)
    ax_h.set_xticklabels(sec_ids, fontsize=8)
    ax_h.set_ylim(0, 110)
    ax_h.set_ylabel("Energy Split (%)")
    ax_h.set_title("HARMONIC VS. PERCUSSIVE ENERGY BY SECTION (HPSS)", fontsize=10.5)
    ax_h.legend(loc="upper right", fontsize=8)
    ax_h.grid(True, axis="y")

    ax_st.plot(stereo_t, stereo_corr_ts, color=PHOSPHOR, linewidth=1.6,
               label=f"L/R Phase Correlation (Global={lr_corr_global:.2f}, <150Hz Mono={low_end_lr_corr:.2f})")
    ax_st_r = ax_st.twinx()
    ax_st_r.fill_between(stereo_t, 0, stereo_width_ts, color=CYAN, alpha=0.22)
    ax_st_r.plot(stereo_t, stereo_width_ts, color=CYAN, linewidth=1.4, linestyle="--",
                 label=f"Side/Mid Stereo Width Ratio (Global={stereo_width_ratio:.2f})")
    ax_st.axhline(0.0, color=CORAL, linestyle=":", linewidth=1.0, alpha=0.8)
    for s in section_metrics:
        ax_st.axvline(s["start"], color=TEXT_MUTED, linestyle=":", linewidth=0.7, alpha=0.5)
    ax_st.set_ylim(-0.25, 1.08)
    ax_st_r.set_ylim(0, 1.25)
    ax_st.set_xlim(0, duration)
    ax_st.set_ylabel("L/R Phase Correlation (-1 to +1)", color=PHOSPHOR)
    ax_st_r.set_ylabel("Side / Mid Energy Ratio (Width)", color=CYAN)
    ax_st.set_xlabel("Timeline (mm:ss)")
    ax_st.set_title("STEREO IMAGING, PHASE CORRELATION & MID/SIDE WIDTH OVER TIME", fontsize=10.5)
    ax_st.grid(True)
    ax_st.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{int(x//60)}:{int(x%60):02d}"))
    lines1, labels1 = ax_st.get_legend_handles_labels()
    lines2, labels2 = ax_st_r.get_legend_handles_labels()
    ax_st.legend(lines1 + lines2, labels1 + labels2, loc="lower center", bbox_to_anchor=(0.5, 0.02), ncol=2, fontsize=8.3, framealpha=0.92)

    fig.suptitle('MIX ENGINEERING & SPATIAL DIAGNOSTICS · MONOLINK "FATHER OCEAN"', fontsize=13, fontweight="bold", y=0.98)
    plt.savefig(plots_dir / "03-frequency-bands-stereo-hpss.png", dpi=220, facecolor=BG_DARK, bbox_inches="tight")
    plt.close()

    # ============================================================
    # PLATE 04: Harmonic CQT Chromagram + Pitch Class & Key Profile
    # ============================================================
    fig = plt.figure(figsize=(15, 7.2))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.25, 1.0], width_ratios=[1.35, 1.0], hspace=0.35, wspace=0.22)
    ax_chr = fig.add_subplot(gs[0, :])
    ax_pc = fig.add_subplot(gs[1, 0])
    ax_key = fig.add_subplot(gs[1, 1])

    img_c = librosa.display.specshow(chroma_cqt, sr=sr, hop_length=hop, x_axis="time", y_axis="chroma",
                                     cmap="inferno", ax=ax_chr)
    for s in section_metrics:
        ax_chr.axvline(s["start"], color=TEXT_PRIMARY, linestyle=":", linewidth=0.7, alpha=0.45)
    ax_chr.set_title("CONSTANT-Q CHROMAGRAM (HARMONIC PITCH-CLASS PROGRESSION ACROSS 5:57)", pad=10)
    ax_chr.set_xlabel("Timeline (mm:ss)")
    ax_chr.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{int(x//60)}:{int(x%60):02d}"))
    fig.colorbar(img_c, ax=ax_chr, pad=0.012)

    bar_colors = [CORAL if v == max(chroma_norm) else (AMBER if v >= sorted(chroma_norm)[-3] else CYAN) for v in chroma_norm]
    ax_pc.bar(KEY_NAMES, chroma_norm * 100.0, color=bar_colors, edgecolor="none", alpha=0.92)
    ax_pc.set_title("PITCH-CLASS DISTRIBUTION (FULL 5:57 MASTER)", fontsize=10.5)
    ax_pc.set_ylabel("Relative Energy (%)")
    ax_pc.grid(True, axis="y")
    for idx, val in enumerate(chroma_norm * 100.0):
        ax_pc.text(idx, val + 0.35, f"{val:.1f}%", ha="center", va="bottom", fontsize=7.5, color=TEXT_PRIMARY)

    top8 = key_corrs[:8][::-1]
    k_labels = [k["key"] for k in top8]
    k_vals = [k["r"] for k in top8]
    k_cols = [PHOSPHOR if i == len(top8) - 1 else (CYAN if i >= len(top8) - 3 else "#4A5568") for i in range(len(top8))]
    ax_key.barh(k_labels, k_vals, color=k_cols, alpha=0.92)
    ax_key.set_title("KRUMHANSL-SCHMUCKLER KEY CORRELATION (TOP 8)", fontsize=10.5)
    ax_key.set_xlabel("Pearson Correlation (r)")
    ax_key.set_xlim(0, max(k_vals) + 0.18)
    ax_key.grid(True, axis="x")
    for idx, val in enumerate(k_vals):
        ax_key.text(val + 0.015, idx, f"r = {val:.3f}", va="center", fontsize=8, color=TEXT_PRIMARY)

    fig.suptitle('HARMONIC & TONAL FORENSICS · MONOLINK "FATHER OCEAN"', fontsize=13, fontweight="bold", y=0.98)
    plt.savefig(plots_dir / "04-harmonic-chromagram-key.png", dpi=220, facecolor=BG_DARK, bbox_inches="tight")
    plt.close()

    # ============================================================
    # PLATE 05: Rhythm Quantization, Micro-Timing & Dynamic Crest
    # ============================================================
    fig = plt.figure(figsize=(15, 7.2))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.0], hspace=0.38, wspace=0.22)
    ax_tg = fig.add_subplot(gs[0, :])
    ax_ibi = fig.add_subplot(gs[1, 0])
    ax_cr = fig.add_subplot(gs[1, 1])

    librosa.display.specshow(tempogram, sr=sr, hop_length=hop, x_axis="time", y_axis="tempo",
                             cmap="viridis", ax=ax_tg)
    ax_tg.axhline(bpm_from_median_ibi, color=CORAL, linestyle="--", linewidth=1.4,
                  label=f"Locked Tempo: {bpm_from_median_ibi:.2f} BPM (Median IBI = {med_ibi*1000:.1f} ms)")
    ax_tg.set_ylim(55, 260)
    ax_tg.set_title("AUTOCORRELATION TEMPOGRAM & ABLETON PULSE LOCK (0:00-5:57)", fontsize=10.5)
    ax_tg.set_xlabel("Timeline (mm:ss)")
    ax_tg.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{int(x//60)}:{int(x%60):02d}"))
    ax_tg.legend(loc="upper right")

    clean_ms = clean_ibis * 1000.0
    ax_ibi.hist(clean_ms, bins=22, color=CYAN, edgecolor=BG_DARK, alpha=0.92)
    ax_ibi.axvline(ibi_mean_ms, color=CORAL, linestyle="--", linewidth=1.5,
                   label=f"Mean: {ibi_mean_ms:.1f} ms | SD: {ibi_std_ms:.2f} ms")
    ax_ibi.set_title("MICRO-TIMING INTER-BEAT INTERVAL (RHYTHMIC BODY)", fontsize=10.5)
    ax_ibi.set_xlabel("Inter-Beat Interval (ms)")
    ax_ibi.set_ylabel("Beat Count")
    ax_ibi.legend(loc="upper right", fontsize=8.5)
    ax_ibi.grid(True, axis="y")

    s_names = [s["short"] for s in section_metrics]
    s_crests = [s["crest_factor_db"] for s in section_metrics]
    s_lufs = [s["short_term_lufs_mean"] if s["short_term_lufs_mean"] is not None else -24 for s in section_metrics]
    y_idx = np.arange(len(s_names))
    ax_cr.barh(y_idx, s_crests, color=[AMBER if c > 15 else CYAN for c in s_crests], alpha=0.92)
    ax_cr.set_yticks(y_idx)
    ax_cr.set_yticklabels(s_names, fontsize=8)
    ax_cr.invert_yaxis()
    ax_cr.set_xlabel("Crest Factor (Peak - RMS, dB)")
    ax_cr.set_title("SECTION CREST FACTOR & DYNAMIC BREATHING PROFILE", fontsize=10.5)
    ax_cr.grid(True, axis="x")
    for i, (cr, lf) in enumerate(zip(s_crests, s_lufs)):
        ax_cr.text(cr + 0.3, i, f"{cr:.1f} dB ({lf:.1f} LUFS)", va="center", fontsize=7.5, color=TEXT_PRIMARY)
    ax_cr.set_xlim(0, max(s_crests) + 8.5)

    fig.suptitle('RHYTHM QUANTIZATION, MICRO-TIMING & DYNAMIC BREATHING · MONOLINK "FATHER OCEAN"',
                 fontsize=13, fontweight="bold", y=0.98)
    plt.savefig(plots_dir / "05-rhythm-microtiming-dynamics.png", dpi=220, facecolor=BG_DARK, bbox_inches="tight")
    plt.close()

    print("ALL 5 MONOLINK PLOTS GENERATED in", plots_dir)
    print(json.dumps({
        "duration": metrics["track"]["duration_mmss"],
        "bpm": metrics["rhythm_tempo"]["median_ibi_bpm"],
        "ibi_std_ms": metrics["rhythm_tempo"]["ibi_std_dev_ms"],
        "integrated_lufs": metrics["loudness_dynamics"]["integrated_lufs"],
        "true_peak_dbtp": metrics["loudness_dynamics"]["true_peak_dbtp"],
        "lra_lu": metrics["loudness_dynamics"]["lra_lu"],
        "crest_db": metrics["loudness_dynamics"]["crest_factor_db"],
        "top_keys": metrics["tonality_harmony"]["top_key_candidates"][:4],
        "bass_peaks": metrics["tonality_harmony"]["dominant_bass_peaks_hz"][:4],
        "hpss": f"{hpss_harm_pct}% harm / {hpss_perc_pct}% perc",
        "stereo": f"corr={lr_corr_global}, <150Hz={low_end_lr_corr}, S/M={stereo_width_ratio}",
    }, indent=2))


if __name__ == "__main__":
    main()
