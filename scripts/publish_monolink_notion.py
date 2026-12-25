#!/usr/bin/env python3
"""
Publish Track Study #02 (Monolink · "Father Ocean") to the existing Music Creation Notion Hub
and append Track 02 to the Hub's Studio Index table.
- Uploads the 320 kbps MP3, 1500x600 cover banner, 280x280 page icon, and 5 high-DPI DSP plots
  natively via Notion's File Upload API.
- Routes callout icons via immutable commit-pinned jsDelivr GitHub CDN URLs.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import requests

HUB_PAGE_ID = "4419b79c-0cba-81b5-8c06-c41d84ccfb37"
GITHUB_REPO_URL = "https://github.com/mawazawa/music-creation"
NOTION_VERSION = "2022-06-28"


def get_notion_token() -> str:
    res = subprocess.run(
        ["op", "read", "op://AI Agent Service Accounts/NOTION_API_KEY_ANTIGRAVITY/credential"],
        capture_output=True, text=True, check=True,
    )
    return res.stdout.strip()


def rt(text: str, bold: bool = False, italic: bool = False, code: bool = False, color: str = "default", url: str | None = None) -> dict:
    return {
        "type": "text",
        "text": {"content": text, "link": {"url": url} if url else None},
        "annotations": {
            "bold": bold,
            "italic": italic,
            "strikethrough": False,
            "underline": False,
            "code": code,
            "color": color,
        },
    }


def h2(text: str) -> dict:
    return {"object": "block", "type": "heading_2", "heading_2": {"rich_text": [rt(text)]}}


def h3(text: str) -> dict:
    return {"object": "block", "type": "heading_3", "heading_3": {"rich_text": [rt(text)]}}


def para(rich_texts: list[dict]) -> dict:
    return {"object": "block", "type": "paragraph", "paragraph": {"rich_text": rich_texts}}


def bullet(rich_texts: list[dict]) -> dict:
    return {"object": "block", "type": "bulleted_list_item", "bulleted_list_item": {"rich_text": rich_texts}}


def divider() -> dict:
    return {"object": "block", "type": "divider", "divider": {}}


def callout(rich_texts: list[dict], icon_obj: dict, color: str = "gray_background") -> dict:
    return {
        "object": "block",
        "type": "callout",
        "callout": {
            "rich_text": rich_texts,
            "icon": icon_obj,
            "color": color,
        },
    }


def image_block(file_obj: dict, caption: str) -> dict:
    blk = dict(file_obj)
    blk["caption"] = [rt(caption)]
    return {"object": "block", "type": "image", "image": blk}


def bookmark(url: str, caption: str = "") -> dict:
    blk = {"object": "block", "type": "bookmark", "bookmark": {"url": url}}
    if caption:
        blk["bookmark"]["caption"] = [rt(caption)]
    return blk


def code_block(text: str, language: str = "plain text") -> dict:
    return {"object": "block", "type": "code", "code": {"rich_text": [rt(text)], "language": language}}


def table_block(headers: list[str], rows: list[list[str]]) -> dict:
    width = len(headers)
    children = [
        {"object": "block", "type": "table_row", "table_row": {"cells": [[rt(h, bold=True)] for h in headers]}}
    ]
    for row in rows:
        padded = (row + [""] * width)[:width]
        children.append({
            "object": "block",
            "type": "table_row",
            "table_row": {"cells": [[rt(str(c))] for c in padded]},
        })
    return {
        "object": "block",
        "type": "table",
        "table": {
            "table_width": width,
            "has_column_header": True,
            "has_row_header": False,
            "children": children,
        },
    }


def upload_file_to_notion(token: str, file_path: Path, content_type: str) -> str:
    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }
    create_resp = requests.post(
        "https://api.notion.com/v1/file_uploads",
        headers=headers,
        json={"mode": "single_part", "filename": file_path.name, "content_type": content_type},
        timeout=30,
    )
    create_resp.raise_for_status()
    fu_id = create_resp.json()["id"]

    send_headers = {"Authorization": f"Bearer {token}", "Notion-Version": NOTION_VERSION}
    with open(file_path, "rb") as f:
        send_resp = requests.post(
            f"https://api.notion.com/v1/file_uploads/{fu_id}/send",
            headers=send_headers,
            files={"file": (file_path.name, f, content_type)},
            timeout=180,
        )
    send_resp.raise_for_status()
    print(f"Uploaded {file_path.name} -> file_upload_id={fu_id} (status={send_resp.json().get('status')})")
    return fu_id


def append_blocks_batched(token: str, block_id: str, blocks: list[dict]):
    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }
    for i in range(0, len(blocks), 60):
        chunk = blocks[i:i + 60]
        r = requests.patch(
            f"https://api.notion.com/v1/blocks/{block_id}/children",
            headers=headers,
            json={"children": chunk},
            timeout=60,
        )
        if not r.ok:
            print("ERROR appending blocks:", r.status_code, r.text[:600])
            r.raise_for_status()


def update_hub_index_table(token: str):
    headers = {"Authorization": f"Bearer {token}", "Notion-Version": NOTION_VERSION}
    kids = requests.get(f"https://api.notion.com/v1/blocks/{HUB_PAGE_ID}/children?page_size=50", headers=headers, timeout=20)
    kids.raise_for_status()
    table_id = None
    for b in kids.json().get("results", []):
        if b.get("type") == "table":
            table_id = b["id"]
            break
    if not table_id:
        print("WARN: No Studio Index table found on Hub page.")
        return
    # Check if Track 02 row already exists
    rows_resp = requests.get(f"https://api.notion.com/v1/blocks/{table_id}/children?page_size=50", headers=headers, timeout=20)
    rows_resp.raise_for_status()
    for row in rows_resp.json().get("results", []):
        cells = row.get("table_row", {}).get("cells", [])
        if cells and "".join(x.get("plain_text", "") for x in cells[0]).strip() == "02":
            print("Hub Studio Index already contains Row 02; skipping duplicate append.")
            return
    new_row = {
        "object": "block",
        "type": "table_row",
        "table_row": {
            "cells": [
                [rt("02")],
                [rt("Monolink (Steffen Linck)")],
                [rt("Father Ocean (Amniotic)")],
                [rt("2018")],
                [rt("114.84 BPM")],
                [rt("B Minor (i Pedal -> G VI & Em iv)")],
                [rt("-10.5 LUFS (11.0 LU LRA)")],
            ]
        },
    }
    append_blocks_batched(token, table_id, [new_row])
    print(f"APPENDED Row 02 (Monolink Father Ocean) to Hub Studio Index table {table_id}.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit-sha", required=True, help="GitHub commit SHA for immutable jsDelivr callout icons")
    args = parser.parse_args()

    repo = Path("/Users/mathieuwauters/code/music-creation")
    cdn_base = f"https://cdn.jsdelivr.net/gh/mawazawa/music-creation@{args.commit_sha}"
    metrics = json.loads((repo / "tracks/monolink-father-ocean/analysis/metrics.json").read_text())
    mp3_path = repo / "tracks/monolink-father-ocean/audio/monolink-father-ocean.mp3"

    token = get_notion_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }

    def upload_img(rel_path: str) -> dict:
        fu_id = upload_file_to_notion(token, repo / rel_path, "image/png")
        return {"type": "file_upload", "file_upload": {"id": fu_id}}

    def ext_icon(rel_path: str) -> dict:
        url = f"{cdn_base}/{rel_path}"
        r = requests.head(url, timeout=15)
        if r.status_code != 200:
            raise RuntimeError(f"CDN icon URL returned {r.status_code}: {url}")
        return {"type": "external", "external": {"url": url}}

    # Verify all 7 callout icons on immutable jsDelivr CDN first
    icons = {
        "compass": ext_icon("public/notion-ui/icons/icon-monolink-father-ocean.png"),
        "guitar": ext_icon("public/notion-ui/icons/icon-fo-01-electric-guitar.png"),
        "wave": ext_icon("public/notion-ui/icons/icon-fo-02-abyssal-wave.png"),
        "vinyl": ext_icon("public/notion-ui/icons/icon-fo-03-amniotic-vinyl.png"),
        "synth": ext_icon("public/notion-ui/icons/icon-fo-04-analog-polysynth.png"),
        "reverb": ext_icon("public/notion-ui/icons/icon-fo-05-reverb-pedal.png"),
        "sonar": ext_icon("public/notion-ui/icons/icon-fo-06-sonar-scope.png"),
    }
    print("Verified all 7 Monolink callout icon URLs return HTTP 200 on jsDelivr.")

    # Upload MP3, cover banner, page icon, and 5 DSP plots natively to Notion
    audio_fu_id = upload_file_to_notion(token, mp3_path, "audio/mpeg")
    page_icon = upload_img("public/notion-ui/icons/icon-monolink-father-ocean.png")
    page_banner = upload_img("public/notion-ui/banners/banner-monolink-father-ocean.png")
    plots = {
        "p1": upload_img("tracks/monolink-father-ocean/plots/01-structural-loudness-contour.png"),
        "p2": upload_img("tracks/monolink-father-ocean/plots/02-mel-spectrogram-centroid.png"),
        "p3": upload_img("tracks/monolink-father-ocean/plots/03-frequency-bands-stereo-hpss.png"),
        "p4": upload_img("tracks/monolink-father-ocean/plots/04-harmonic-chromagram-key.png"),
        "p5": upload_img("tracks/monolink-father-ocean/plots/05-rhythm-microtiming-dynamics.png"),
    }

    # Update Hub Studio Index table with Row 02
    update_hub_index_table(token)

    # Create Track Study #02 Subpage under Hub
    study_payload = {
        "parent": {"type": "page_id", "page_id": HUB_PAGE_ID},
        "icon": page_icon,
        "cover": page_banner,
        "properties": {
            "title": {
                "title": [rt('Monolink · "Father Ocean" · Complete Forensic Study')]
            }
        },
    }
    study_resp = requests.post("https://api.notion.com/v1/pages", headers=headers, json=study_payload, timeout=30)
    if not study_resp.ok:
        print("STUDY CREATE ERROR:", study_resp.status_code, study_resp.text[:600])
        study_resp.raise_for_status()
    study_page = study_resp.json()
    study_id = study_page["id"]
    study_url = study_page["url"]
    print(f"CREATED MONOLINK STUDY PAGE: {study_id} | {study_url}")

    blocks: list[dict] = [
        callout(
            [
                rt("Provenance Card · ", bold=True),
                rt("Artist: "), rt("Monolink (Steffen Linck)", bold=True),
                rt(" | Album: "), rt("Amniotic", italic=True),
                rt(" (Track #6 of 11, 2018, Embassy One) | Vocal Recording: "), rt("Trevor Coulter", bold=True),
                rt(" | Mastering / Mix Oversight: "), rt("Alex Kloss & Olaf Opal", bold=True),
                rt(" | Analyzed Master: "), rt("5:56.84 Official Album Cut", code=True),
                rt(" | "), rt("114.84 BPM · B Minor · -10.5 LUFS · 11.0 LU LRA · <150 Hz Mono 0.981", code=True),
            ],
            icon_obj=icons["compass"],
            color="gray_background",
        ),
        h2("Reference Track (Playable Audio & Source)"),
        {
            "object": "block",
            "type": "audio",
            "audio": {
                "type": "file_upload",
                "file_upload": {"id": audio_fu_id},
                "caption": [rt("Monolink · Father Ocean (Amniotic Official Master, 320 kbps MP3, 5:56.84) · SHA-256: 535a065be8c9...9a17aa1e")],
            },
        },
        bookmark("https://www.youtube.com/watch?v=8L4jJR9ewAk", "Official Monolink Album Audio Upload (890,397 views · 10,536 likes)"),
        bookmark(f"{GITHUB_REPO_URL}/tree/main/tracks/monolink-father-ocean", "GitHub Archive Folder (Audio, metrics.json, dissection.md, 5 High-DPI Plots)"),
        divider(),

        # Section 01: Essence
        callout(
            [
                rt("01 · The Essence ('The Seence') of the Track", bold=True),
                rt("\nA nocturnal baptism built on acoustic intimacy and Berlin sub-bass gravity: opening alone at sea with water surf and a naked baritone prayer, withholding its harmonic lift for three full minutes, and breathing across an 11.0 LU ocean-tide dynamic arc."),
            ],
            icon_obj=icons["guitar"],
            color="blue_background",
        ),
        para([
            rt("Where conventional melodic techno bolts a short vocal hook onto a preset loop, "),
            rt("Steffen Linck", bold=True),
            rt(" reverses the entire architecture: he starts as a solitary folk songwriter with ocean surf and plucked guitar, lets a velvety "),
            rt("114.84 BPM", code=True),
            rt(" Berlin club pulse rise slowly beneath him like a dark tide ("),
            rt("86.79% spectral power below 250 Hz", bold=True),
            rt(" and only "),
            rt("1.16% above 2 kHz", bold=True),
            rt(" for womb-like underwater warmth), withholds the transcendent "),
            rt("G Major (VI)", bold=True),
            rt(" chord until 3:08, and dissolves back into a solitary panning synth arpeggio at 5:33.5."),
        ]),
        table_block(
            ["Aesthetic Dimension", "Measured Signal Metric", "Perceived Musical & Emotional Effect"],
            [
                ["Tidal Dynamic Arc", "11.0 LU LRA (-26.39 to -8.27 LUFS); 11.8 dB Crest", "Inhales and exhales like an ocean swell (4.2x wider macro-dynamics than standard club masters)"],
                ["Underwater Warmth", "86.79% spectral energy <250 Hz; only 1.16% >2 kHz", "Womb-like (Amniotic) dark-water velvet with zero harsh digital top-end fatigue"],
                ["Subterranean Patience", "114.84 BPM; 8.63 ms IBI SD; 5:56.84 runtime", "Unhurried nocturnal Berlin hypnosis deeper and slower than standard 124 BPM house"],
                ["Harmonic Release", "B Minor (r=0.685); 3:08 shift from B pedal to G (VI) & Em (iv)", "Three minutes of underwater gravity make the 'When we're alone' lift feel transcendent"],
                ["Club-Grade Mono Spine", "Global L/R corr 0.863; <150 Hz mono 0.9807; S11 0.961", "Massive sub-bass translates cleanly onto desert and mega-club PA stacks without phase loss"],
                ["Harmonic Immersion", "93.01% Harmonic / 6.99% Percussive (HPSS)", "Sustained voices, Prophet arps, and reverb tails induce a meditative flow state"],
            ],
        ),
        image_block(plots["p1"], "Plate 01 · Structural Architecture, RMS Envelope & EBU R128 Tidal Loudness Contour (0:00 to 5:56.84)"),
        divider(),

        # Section 02: Emotional Context & Symbolism
        callout(
            [
                rt("02 · Emotional Context, Amniotic Symbolism & The Verse 1 -> Verse 2 Epiphany", bold=True),
                rt("\nCentered at Track #6 of Amniotic (named after the liquid womb reality before birth), 'Father Ocean' charts a two-act psychological shift from chasing external light ('followed just the sun') to integrating shadow and returning to source."),
            ],
            icon_obj=icons["wave"],
            color="gray_background",
        ),
        bullet([
            rt("The Amniotic Womb Metaphor: ", bold=True),
            rt("Steffen Linck explained that "), rt("Amniotic", italic=True),
            rt(" evokes the submerged liquid world an unborn child inhabits purely in the subconscious, mirroring both his debut album's birth and the womb-like collective trance of Berlin clubs (Kater Blau, Sisyphos) and Burning Man desert nights."),
        ]),
        bullet([
            rt("Subconscious Songwriting: ", bold=True),
            rt("Linck relies on intuition rather than rational outlining, stating his "),
            rt('"subconsciousness tends to have better words for most things than my rational brain areas do."', italic=True),
        ]),
        bullet([
            rt("Four Surgical Word Reversals: ", bold=True),
            rt("Verse 1 asks timidly in doubt ("), rt('"Could it be your darkness holds the key? / When we close our eyes we may begin to see"', italic=True),
            rt("). Verse 2 reverses the title to "), rt('"Ocean father I was wrong"', italic=True),
            rt(", confesses "), rt('"Years I followed just the sun"', italic=True),
            rt(", and arrives at direct present-tense awakening: "), rt('"Now I see your darkness holds the key / I close my eyes and I begin to see."', italic=True),
        ]),
        h3("Complete Lyrics & Psychological Arc"),
        table_block(
            ["Section", "Verbatim Lyrics", "Psychological & Narrative Role"],
            [
                [
                    "Verse 1A (S01, 0:05)",
                    "Father ocean hear my song / You're the wave I was made from / Take me back to where we once began",
                    "Dissolution of ego: a lone wave praying to the sea it came from over real ocean surf and sub-drone.",
                ],
                [
                    "Verse 1B (S02, 0:21)",
                    "And tell my love how I went wrong / Years I've tried to be someone / Could it be your darkness holds the key? / When we close our eyes we may begin to see",
                    "Confession of restless striving and tentative questioning of shadow as wisdom.",
                ],
                [
                    "Verse 2A (S07, 2:27)",
                    "Father ocean hear my song / You're the wave I was made from / Take me back to where we once began",
                    "Returns after 1m40s of nocturnal club trance and 17s of shimmering acoustic guitar clearing (S06).",
                ],
                [
                    "Verse 2B (S07, 2:44)",
                    "Ocean father I was wrong / Years I followed just the sun / Now I see your darkness holds the key / I close my eyes and I begin to see",
                    "The epiphany turn: abandoning surface chasing ('just the sun') for Jungian shadow integration and inner sight.",
                ],
                [
                    "Mantra & Peak (S08, S10)",
                    "When we're alone (x4 climbing in S08; x2 over peak drop in S10)",
                    "Sacred solitude sung as collective festival communion; ego dissolves when eyes close together.",
                ],
            ],
        ),
        divider(),

        # Section 03: Online Reviews & Cultural Footprint
        callout(
            [
                rt("03 · Online Reviews, Critical Reception & The Mayan Warrior / Ben Böhmer Ecosystem", bold=True),
                rt("\nPraised by Resident Advisor, Mixmag, and Dancing Astronaut as the flagship of organic singer-songwriter electronica, commanding 26M+ views across official audio, live, Ben Böhmer remix, and Cercle Odyssey releases."),
            ],
            icon_obj=icons["vinyl"],
            color="purple_background",
        ),
        table_block(
            ["Publication / Platform", "Verdict / Scale", "Key Critical & Audience Takeaways"],
            [
                ["Resident Advisor", "Signature Hybrid Style", "Described Monolink's balance of 'hypnotic bass vibrations [and] emotional vocal parts' uniting 'passionate physicality [and] sublime stimulation for the mind.'"],
                ["Mixmag, Dancing Astronaut & Electronic Groove", "Breakthrough Debut LP", "Praised Amniotic for uniting folk confession with Berlin underground electronica alongside Bob Moses, Nicolas Jaar, and Darkside."],
                ["Ben Böhmer Remix (Late 2018)", "14.68M+ YouTube Views", "Faster (~122 BPM) Anjunadeep-style rework propelled Father Ocean to global festival anthem status and continually sends fans back to the darker 114.84 BPM Original."],
                ["Burning Man (Mayan Warrior) & Cercle Odyssey", "4.86M+ Cercle · 4.11M+ Live Video", "Live desert sunrise performances and Cercle Odyssey elevated the track into a generational visual-electronic landmark."],
                ["Official Audio Community (890K Views · 10.5K Likes)", "Deep Spiritual Devotion", "Top comments connect the lyrics to Carl Jung's Shadow (60 likes), call it 'High without drugs' (28 likes), and show working sailors praising its maritime truth."],
            ],
        ),
        divider(),

        # Section 04: Creative Process & Studio Rig
        callout(
            [
                rt("04 · Creative Process & Steffen Linck's Hybrid Folk-to-Berlin Rig", bold=True),
                rt("\nWritten first on guitar and voice before entering Ableton Live, blurring acoustic guitar delays seamlessly into Sequential Prophet-6 arpeggios, u-he Diva pads, and hardware analog filters."),
            ],
            icon_obj=icons["synth"],
            color="yellow_background",
        ),
        para([
            rt("Steffen Linck builds every track from the inside out: acoustic/electric guitar and vocal narrative first, then "),
            rt("Ableton Live", bold=True),
            rt(" (routed via "), rt("Universal Audio Apollo Twin", code=True),
            rt(" and performed live with "), rt("Akai APC Mini / Novation Launch Control XL", code=True),
            rt("). His documented studio and touring palette combines the "),
            rt("Sequential Prophet-6", bold=True),
            rt(" (organic analog arpeggios and warm chords), "),
            rt("Roland Boutique SH-01A", bold=True),
            rt(" (classic bass/lead lines), and "),
            rt("u-he Diva", bold=True),
            rt(" processed through physical analog filters ("),
            rt("MFB FilterBox / Moog filter", code=True),
            rt(") and "),
            rt("Soundtoys Decapitator", code=True),
            rt(" saturation so software and acoustic layers share one continuous dark analog texture."),
        ]),
        divider(),

        # Section 05: Instruments, Sound Effects & Mix Engineering
        callout(
            [
                rt("05 · Instruments, Sound Effects & The 'Underwater' Mix Engineering Chain", bold=True),
                rt("\n86.79% spectral power below 250 Hz, only 1.16% above 2 kHz, 93.01% harmonic HPSS dominance, and a stereo telescope swinging from 0.47 panoramic guitar space to 0.9807 sub-150 Hz mono club lock."),
            ],
            icon_obj=icons["reverb"],
            color="green_background",
        ),
        table_block(
            ["Instrument / Layer", "Frequency Band", "Timbre & Signal Chain", "Structural Role"],
            [
                ["Ocean Surf & Sub-Drone", "30-90 Hz drone + 1.5-7 kHz surf", "Field-recorded water ambience + cavernous bowed harmonic sub pad", "Establishes the Amniotic oceanic womb across S01 (0:00-0:21)."],
                ["Velvety Deep 4/4 Kick", "42-95 Hz warm thump", "Round, damped deep-house kick without harsh EDM beater click", "Drops at 0:46.5, lifts out cleanly at 2:10 (S06), carries 59.5s DJ outro (S11), exits at 5:33.5."],
                ["Analog Glide Sub-Bass", "48.45 Hz (G1), 53.83 Hz (A1), 59.22 Hz (A#/B1)", "Moog/Diva/SH-01A low-passed sub with subtle portamento, kick sidechain & analog saturation", "Carries the 86.8% sub+bass floor locked to 0.9807 <150 Hz mono phase coherence."],
                ["16th-Note Prophet Arp", "180 Hz - 3.5 kHz (filter-swept)", "Warm plucky analog 16th-note sequence with dynamic low-pass cutoff sweeps", "Propels S03/S05/S09 and dissolves as the solitary panning echo in S12 (5:33.5-5:56.8)."],
                ["Fingerpicked Electric Guitar", "220 Hz - 4.5 kHz", "Clean/warm guitar routed through Ableton stereo ping-pong delay & shimmer hall reverb", "Creeps in at 0:21 (S02) and owns the ethereal 2:10 breakdown (S06, 4,431 Hz centroid)."],
                ["Swelling Saw/Horn Pads", "200 Hz - 2.2 kHz", "Multi-tracked detuned Diva/Prophet saw chords opening through filter automation", "Expands S04 (1:19), cradles Verse 2 (S07), and fuels the G -> F# -> Em climax (S08-S10)."],
                ["Micro-Percussion & Shakers", "3 - 11 kHz whisper top air", "Organic shakers, delicate offbeat hi-hats, soft rimshots, reverb-washed claps", "Restrained at 6.99% global percussive HPSS (peaking 19.6% in S04) for zero fatigue."],
                ["Baritone-Tenor Lead Vocal", "130 Hz - 3.8 kHz", "Close-mic tracking (Trevor Coulter), warm tape grit, cathedral hall reverb & ping-pong throws", "Preserves 18-20 dB dynamic crest in verses while soaring effortlessly over S10 peak drop."],
            ],
        ),
        h3("7-Band Submerged Spectral Balance (Full 5:57 Master)"),
        code_block(
            "Sub        (20 - 60 Hz)     : 43.54%  (-3.61 dB rel)  <- Deep oceanic sub-floor (48.45 Hz G1 / 53.83 Hz A1)\n"
            "Bass       (60 - 250 Hz)    : 43.25%  (-3.64 dB rel)  <- Velvety kick body & warm analog bass harmonics\n"
            "Low-Mid    (250 - 500 Hz)   :  7.22% (-11.42 dB rel)  <- Warm chest weight for guitar & baritone voice\n"
            "Mid        (500 - 2000 Hz)  :  4.83% (-13.16 dB rel)  <- Open, uncluttered vocal & Prophet arpeggio lane\n"
            "Presence   (2 - 4 kHz)      :  0.48% (-23.16 dB rel)  <- Smooth analog warmth (zero brittle glare)\n"
            "Brilliance (4 - 8 kHz)      :  0.35% (-24.56 dB rel)  <- Delicate guitar pick & shaker shimmer\n"
            "Air        (8 - 20 kHz)     :  0.33% (-24.84 dB rel)  <- Soft ocean surf & cathedral reverb tail air"
        ),
        image_block(plots["p2"], "Plate 02 · Mel Spectrogram (0-16 kHz) & Spectral Centroid Trajectory Highlighting Ocean Intro, Guitar Break & Solitary Dissolution"),
        image_block(plots["p3"], "Plate 03 · Mix Engineering & Spatial Diagnostics: 7-Band Underwater Tilt, 93% Harmonic HPSS & Stereo Telescope Choreography"),
        divider(),

        # Section 06: Technical Forensics & Cross-Footed Table
        callout(
            [
                rt("06 · Quantitative DSP Telemetry & Cross-Footed 12-Section Arrangement Map", bold=True),
                rt("\nEvery tonal shift (3-minute B pedal -> 3:08 G Major liberation -> 4:25 E Minor peak), millisecond Ableton grid lock (114.84 BPM ± 8.63 ms), and tidal LUFS swing verified directly from the 44.1 kHz stereo waveform."),
            ],
            icon_obj=icons["sonar"],
            color="gray_background",
        ),
        image_block(plots["p4"], "Plate 04 · Constant-Q Chromagram, Pitch-Class Distribution & Key Correlation (Proving B Minor Pedal -> 3:08 G VI & 4:25 Em iv Bloom)"),
        image_block(plots["p5"], "Plate 05 · Autocorrelation Tempogram (114.84 BPM Lock), IBI Micro-Timing Histogram (8.63 ms SD) & Section Dynamic Breathing Profile"),
        h3("Cross-Footed 12-Section Arrangement & Telemetry Matrix (Sum = 356.840 s)"),
        table_block(
            ["ID", "Section", "Window", "Dur (s)", "Root", "LUFS", "Crest", "Centroid", "Corr (S/M)", "HPSS H/P%"],
            [
                [
                    s["id"],
                    s["name"],
                    f"{s['start_mmss']}-{s['end_mmss']}",
                    f"{s['duration_s']:.2f}",
                    s["dominant_pitch_class"],
                    f"{s['short_term_lufs_mean']:.2f}" if s["short_term_lufs_mean"] is not None else "N/A",
                    f"{s['crest_factor_db']:.1f} dB",
                    f"{s['spectral_centroid_hz']:.0f} Hz",
                    f"{s['stereo_lr_corr']:.2f} ({s['stereo_side_mid_ratio']:.2f})",
                    f"{s['harmonic_pct']:.0f}/{s['percussive_pct']:.0f}",
                ]
                for s in metrics["sections_cross_footed"]
            ] + [[
                "SUM",
                "Total Cross-Footed Track",
                "0:00.00-5:56.84",
                f"{metrics['section_duration_sum_s']:.2f}",
                "B",
                f"{metrics['loudness_dynamics']['integrated_lufs']:.2f} (Int)",
                f"{metrics['loudness_dynamics']['crest_factor_db']:.1f} dB",
                f"{metrics['spectral_timbre']['spectral_centroid_mean_hz']:.0f} Hz",
                f"{metrics['stereo_and_separation']['global_lr_correlation']:.2f} ({metrics['stereo_and_separation']['side_to_mid_rms_ratio']:.2f})",
                f"{metrics['stereo_and_separation']['hpss_harmonic_energy_pct']:.0f}/{metrics['stereo_and_separation']['hpss_percussive_energy_pct']:.0f}",
            ]],
        ),
        divider(),

        # Section 07: Producer's Blueprint
        h2("07 · Producer's Blueprint: How to Channel This DNA"),
        bullet([rt("Write the Song Naked First, Then Add the 115 BPM Engine: ", bold=True), rt("If your voice and guitar hold emotion at -21 LUFS with zero drums (S01), adding the club groove multiplies goosebumps instead of faking them.")]),
        bullet([rt("Withhold Your Biggest Chord Shift for Three Full Minutes: ", bold=True), rt("Anchor the first half on a brooding tonic pedal (B) so the VI (G) arrival at 3:08 feels like breaking the ocean surface.")]),
        bullet([rt("Protect 10-11 LU of Tidal Dynamic Range: ", bold=True), rt("Let acoustic breaks breathe at -17 LUFS (20 dB crest) so the -8.3 LUFS drop lands like an actual tidal wave.")]),
        bullet([rt("Tilt the Mix Underwater (<1.5% Energy Above 2 kHz, 0.98 Mono Sub): ", bold=True), rt("Use warm low-pass analog filters on synths/hats and lock sub-150 Hz almost pure mono for infinite PA warmth with zero harsh glare.")]),
        bullet([rt("Use Stereo Width as an Emotional Telescope: ", bold=True), rt("Open wide (corr ~0.47-0.67) during intimate vocal/guitar prayers and snap tight (corr ~0.92-0.96) when the club groove drives.")]),
        bullet([rt("Turn Verse 2 Into an Emotional Reversal: ", bold=True), rt("Shifting four words from doubt ('Could it be / we may') to surrender ('I was wrong / Now I see') turns a hypnotic loop into a lasting personal anthem.")]),
    ]

    append_blocks_batched(token, study_id, blocks)
    print(f"POPULATED MONOLINK STUDY PAGE WITH {len(blocks)} TOP-LEVEL BLOCKS.")

    receipt = {
        "hub_page_id": HUB_PAGE_ID,
        "study_page_id": study_id,
        "study_url": study_url,
        "audio_file_upload_id": audio_fu_id,
        "blocks_written": len(blocks),
        "commit_sha": args.commit_sha,
    }
    print("MONOLINK_NOTION_RECEIPT:", json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
