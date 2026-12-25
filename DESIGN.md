# Design System · Music Creation & Acoustic Forensics Studio

> Generated via `/design-consultation` · Status: Active Canonical Source of Truth
> Last updated: 2026-12-25 · Owner: Mathieu Wauters

## Product Context
- **What this is:** A private-to-public musicological forensics studio, quantitative DSP archive, and Notion visual knowledge hub dedicated to dissecting reference tracks down to their harmonic, rhythmic, timbral, studio-gear, emotional, and cultural DNA.
- **Who it's for:** Mathieu Wauters (producer, creative director, and systems builder) and collaborating musicians, sound designers, and visual directors.
- **Space/industry:** Editorial musicology meets precision mastering telemetry (peers: DEEWEE / Soulwax vinyl sleeves, Teenage Engineering technical manuals, Sound On Sound engineering teardowns, Ableton / FabFilter spectral analyzers).
- **Project type:** GitHub reference repository + high-DPI acoustic data-visualization plates + Notion Studio Hub with custom banners and zero-background transparent hardware icons.
- **The one memorable thing:** *"An analog Ghent mastering desk turned into a museum monograph: tactile hardware floating over deep obsidian surfaces with zero visual clutter and hard numbers behind every feeling."*

## Aesthetic Direction
- **Direction:** **DEEWEE Analog Console meets Editorial Monograph** (Architectural Brutalism + Precision Audio Instrumentation).
- **Decoration level:** Intentional. Zero SaaS chrome, zero purple/violet gradients, zero generic emoji badges. Visual drama comes exclusively from authentic signal waveforms, high-contrast spectral plates, matte obsidian studio photography, and sculptural isometric analog hardware icons.
- **Mood:** Warm-cold European analog precision: matte concrete obsidian framing glowing VU-peak coral and vacuum-tube amber indicators, paired with crisp editorial whitespace on light surfaces.
- **Reference anchors:** Studio DEEWEE (Ghent, architecture by Glenn Sestig), Soulwax / Ill-Studio vinyl sleeves, FabFilter Pro-Q spectral UI, Braun / Dieter Rams instrumentation.

## Typography
- **Display / Hero:** `Hanken Grotesk` (weights 600 to 800, tight `-0.03em` tracking) paired with `Instrument Serif` italic accents for poetic/emotional pull-quotes.
- **Body:** `Hanken Grotesk` (weights 400 to 500, `1.55` line-height).
- **UI / Labels / Eyebrows:** `JetBrains Mono` uppercase (`11px`, `0.12em` letter-spacing).
- **Data / Tables / Plots:** `JetBrains Mono` (web/HTML) and `DejaVu Sans` / `DejaVu Sans Mono` (matplotlib headless rendering), strict `tabular-nums` alignment on all timestamps, frequencies (Hz), loudness (LUFS), and dB values.
- **Scale:** Display `40-52px` (`2.5-3.25rem`), H1 `28-32px`, H2 `20-22px`, Body `15-16px`, Table/Telemetry `13px`, Micro-label `11px`.
- **Forbidden typography:** Inter, Roboto, Arial, Space Grotesk, Papyrus, Comic Sans, and system-ui as primary display.

## Color System
- **Approach:** Restrained high-contrast instrumentation palette (matte neutral surfaces + four functional signal accents).
- **Dark Surface Stack (Primary for DSP Plots & Studio Banners):**
  - Tape Obsidian (Canvas): `#0B0C0E`
  - Console Slate (Panel): `#121418`
  - Elevated Rack (Card): `#171A20`
  - Hairline Grid: `#252A34`
  - Primary Ink (Sleeve Paper): `#F6F5F1`
  - Secondary Ink: `#A7ADB8`
  - Muted Metadata: `#6C7380`
- **Light Surface Stack (Editorial Monograph / Notion Light Mode):**
  - Sleeve Paper (Canvas): `#F6F5F1`
  - Warm Stone Surface: `#ECEAE3`
  - Gallery Card: `#FFFFFF`
  - Primary Ink: `#111317`
  - Secondary Ink: `#49505B`
- **Functional Signal Accents (Semantic Meaning Locked Across Every Chart & Icon):**
  - **VU Peak Coral (`#FF5A36`)**: Primary signature accent, RMS/LUFS peaks, bass/sub energy, scream & climax callouts.
  - **Warm Tube Amber (`#F4B942`)**: Analog warmth, momentary peaks, stereo Side/Mid width, secondary tonal anchors.
  - **Scope Phosphor (`#25D366`)**: Integrated loudness target, L/R phase correlation safety, verified pass state.
  - **Spectral Cyan (`#38BDF8`)**: Mel spectral centroid, harmonic energy (HPSS), waveform envelope, micro-timing distribution.

## Spacing & Layout
- **Base unit:** `8px` (`4px` half-step for tight chart ticks and badges).
- **Density:** Comfortable for prose reading; high-signal compact for telemetry tables and section arrangement matrices.
- **Max content width:** `1240px` for dashboards/previews; Notion Full-Width enabled on hub and study pages so 1500px plots and wide arrangement tables breathe without cramped wrapping.
- **Border radius:** Hierarchical (`6px` data tags, `12px` callouts/cards, `16px` major panels, `999px` pill controls).
- **Elevation:** Seven-layer low-opacity neutral shadow ladder on web previews; zero artificial drop-shadow boxes around transparent Notion icons.

## Notion Visual Asset Contract
- **Cover Banners:**
  - Dimensions: exact `1500 x 600 px` (`5:2` aspect ratio), PNG or high-quality WebP/PNG hosted via immutable `raw.githubusercontent.com` URLs (and/or Notion File Upload API).
  - Composition rule: calm, dark matte negative space in the lower-left `25%` icon-overlap zone so floating transparent icons read cleanly with zero clutter. Zero baked-in text or watermarks.
- **Page & Callout Icons (ChatGPT Browser Generated + Programmatically Verified):**
  - Dimensions: `280 x 280 px` square PNG (mastered from `>= 450 px` source cutouts), centered with `10%` transparent safety padding.
  - Camera consistency: orthographic isometric (`35-degree pitch, 45-degree yaw`), single shared physical material language (anodized obsidian, brushed brass, VU coral).
  - **Strict Alpha Verification Gate (`scripts/verify_assets.py`):**
    1. RGBA color mode mandatory.
    2. `100%` of outer border pixels (top, bottom, left, right edges and all 4 corners) must have `alpha == 0` (zero opaque background pixels, zero white/grey matte halos, zero baked-in checkerboard pixels).
    3. Exterior alpha snapped cleanly (`alpha <= 10 -> 0`, `alpha >= 242 -> 255` with smooth anti-aliased edge preservation on silhouette boundary) so every icon floats cleanly on both Notion Dark Mode (`#191919`) and Light Mode (`#FFFFFF`).
- **Acoustic Data Plots:**
  - Dimensions: `15 x 6.4` to `15 x 7.6 in` rendered at `220 DPI` (`~3300 x 1600 px`), `#0B0C0E` canvas, zero truncated axis labels, zero overlapping annotations.

## Safe Choices vs. Deliberate Creative Risks
- **Safe Choices (Category Literacy):**
  1. Strict `tabular-nums` alignment and SI units (Hz, ms, LUFS, dBTP, LU, BPM) across every table and chart.
  2. Standard EBU R128 loudness and Krumhansl-Schmuckler harmonic profiles so audio engineers can cross-verify every metric immediately.
- **Creative Risks (Signature Identity):**
  1. **Sculptural Analog Hardware Icons with Zero Background Pixels**: Replaces generic Notion emojis with bespoke isometric DEEWEE studio instruments generated via ChatGPT browser and alpha-verified pixel by pixel.
  2. **Cross-Footed Emotional-to-DSP Matrix**: Every subjective artistic claim (tension, absurdity, club euphoria, scream catharsis) is anchored to exact second-by-second timestamps, LUFS shifts, spectral centroid jumps, stereo width openings, and CQT pitch-class pivots.

## Motion & Restraint
- **Approach:** Minimal-functional on web previews (`150-250ms ease-out` theme switches); zero distracting animated GIFs inside technical Notion study blocks so the audio player and spectral plots remain the visual center of gravity.

## Decisions Log
| Date | Decision | Rationale |
| --- | --- | --- |
| 2026-10-19 | Drafted DEEWEE Analog Console aesthetic & Teamwork Launch Packet | Grounded visual system in Studio DEEWEE architecture and mastering instrumentation |
| 2026-12-25 | Locked Erasmus "Ti Ricordi Di Me" as Inaugural Track Study #01 | Confirmed primary audio, live Belgica film context, and triple-layered Erasmus / One-Eyed King lore |
| 2026-12-25 | Enforced zero-border-pixel RGBA alpha verification gate on all ChatGPT icons | Prevents white/checkerboard halos on Notion dark and light surfaces |
| 2026-12-25 | Added Track Study #02 (Monolink "Father Ocean") oceanic cyan/amber icon & banner variant | Extended unified orthographic isometric hardware language with spectral cyan (#38BDF8) + warm amber (#F4B942) palette |
