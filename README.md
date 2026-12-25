# Music Creation · Acoustic Forensics & Creative Dissection Studio

A clean, reproducible repository for downloading, forensically analyzing, quantifying, and documenting reference music tracks across every layer: cultural and emotional essence, critical reception, creative and studio process, instrument-by-instrument timbre, mix/FX signal chains, and primary-source DSP telemetry.

All studies are mirrored into Notion with custom 5:2 editorial banners, zero-background transparent ChatGPT-generated hardware icons, playable reference audio, and high-DPI acoustic plots governed by [DESIGN.md](./DESIGN.md).

## Track Index

| # | Artist (Real / Fictional) | Track | Year | Tempo | Key / Mode | Integrated LUFS | Study & Telemetry |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | **Erasmus** (*Soulwax feat. Emilie De Roo & Sarah Vandeursen / Kenji Minogue*) | **Ti Ricordi Di Me** (*Belgica Original Soundtrack*) | 2016 | `120.19 BPM` | `A Mixolydian / F# vi Bridges` | `-9.7 LUFS` (`+0.60 dBTP`) | [Full Dissection](./tracks/erasmus-ti-ricordi-di-me/analysis/dissection.md) · [DSP Metrics](./tracks/erasmus-ti-ricordi-di-me/analysis/metrics.json) · [Plots](./tracks/erasmus-ti-ricordi-di-me/plots/) |

## Repository Layout

```text
music-creation/
├── DESIGN.md                                  # Canonical visual & Notion asset contract
├── README.md                                  # Studio index & reproduction guide
├── scripts/
│   ├── analyze_track.py                       # Reproducible librosa + scipy + ffmpeg ebur128 pipeline
│   ├── process_icons_and_banners.py           # RGBA alpha-stripping, slicing, and 5:2 banner cropping
│   ├── verify_assets.py                       # Automated QA gate (alpha == 0 border check, audio, plots, zero em dashes)
│   └── publish_notion.py                      # Idempotent Notion hub & study publisher
├── public/notion-ui/
│   ├── banners/                               # 1500x600 (5:2) Notion cover banners
│   └── icons/                                 # 280x280 RGBA transparent icons (0 background pixels)
└── tracks/
    └── erasmus-ti-ricordi-di-me/
        ├── audio/                             # Tagged 320 kbps reference MP3 + ffprobe/SHA-256 metadata
        ├── analysis/                          # Complete monograph (dissection.md) + metrics.json
        └── plots/                             # 5 high-DPI (220 DPI) acoustic & mix diagnostic plates
```

## Methodology & Verification Gates

1. **Primary-Source Listening + DSP Triangulation:** Every structural section, lyric, vocal cue, and FX chain is audited directly from the audio waveform and cross-footed against `ffmpeg ebur128`, `librosa` CQT chromagrams, HPSS separation, stereo Mid/Side correlation, and 7-band spectral power integration.
2. **Zero-Clutter Hygiene:** Raw intermediate `.wav`/`.webm` captures and working scratchpads remain outside the repository; only verified deliverables, reproducible scripts, and structured JSON/Markdown land in Git.
3. **Strict Icon Transparency Gate:** Every Notion icon is generated via the ChatGPT web studio, sliced/cleaned into RGBA PNGs, and verified by `scripts/verify_assets.py` to guarantee `0` opaque border/background pixels on both dark and light Notion themes.
