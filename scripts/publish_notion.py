#!/usr/bin/env python3
"""
Publish the Music Creation Hub and Erasmus "Ti Ricordi Di Me" Forensic Study to Notion.
- Reads NOTION_API_KEY_ANTIGRAVITY from 1Password at runtime (never writes secrets to disk).
- Uploads the 320 kbps MP3 track natively via Notion's File Upload API so it plays inline in Notion.
- Uses immutable raw.githubusercontent.com URLs from mawazawa/music-creation for 5:2 banners,
  280x280 zero-background RGBA icons (ChatGPT browser generated), and 5 high-DPI DSP plots.
"""
import json
import subprocess
import sys
from pathlib import Path

import requests

DASHBOARD_PARENT_ID = "c5ba1285-0aa0-4d75-8701-d2c1428fd3fd"
RAW_BASE = "https://raw.githubusercontent.com/mawazawa/music-creation/main"
GITHUB_REPO_URL = "https://github.com/mawazawa/music-creation"
NOTION_VERSION = "2022-06-28"


def get_notion_token() -> str:
    res = subprocess.run(
        ["op", "read", "op://AI Agent Service Accounts/NOTION_API_KEY_ANTIGRAVITY/credential"],
        capture_output=True, text=True, check=True,
    )
    return res.stdout.strip()


def rt(text: str, bold: bool = False, italic: bool = False, code: bool = False, color: str = "default", url: str | None = None) -> dict:
    obj = {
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
    return obj


def h1(text: str) -> dict:
    return {"object": "block", "type": "heading_1", "heading_1": {"rich_text": [rt(text)]}}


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


def callout(rich_texts: list[dict], icon_url: str, color: str = "gray_background") -> dict:
    return {
        "object": "block",
        "type": "callout",
        "callout": {
            "rich_text": rich_texts,
            "icon": {"type": "external", "external": {"url": icon_url}},
            "color": color,
        },
    }


def image_block(url: str, caption: str) -> dict:
    return {
        "object": "block",
        "type": "image",
        "image": {
            "type": "external",
            "external": {"url": url},
            "caption": [rt(caption)],
        },
    }


def bookmark(url: str, caption: str = "") -> dict:
    blk = {"object": "block", "type": "bookmark", "bookmark": {"url": url}}
    if caption:
        blk["bookmark"]["caption"] = [rt(caption)]
    return blk


def code_block(text: str, language: str = "plain text") -> dict:
    return {
        "object": "block",
        "type": "code",
        "code": {"rich_text": [rt(text)], "language": language},
    }


def table_block(headers: list[str], rows: list[list[str]]) -> dict:
    width = len(headers)
    children = []
    # Header row
    children.append({
        "object": "block",
        "type": "table_row",
        "table_row": {"cells": [[rt(h, bold=True)] for h in headers]},
    })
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
    fu = create_resp.json()
    fu_id = fu["id"]

    send_headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_VERSION,
    }
    with open(file_path, "rb") as f:
        send_resp = requests.post(
            f"https://api.notion.com/v1/file_uploads/{fu_id}/send",
            headers=send_headers,
            files={"file": (file_path.name, f, content_type)},
            timeout=120,
        )
    send_resp.raise_for_status()
    status = send_resp.json().get("status")
    print(f"Uploaded {file_path.name} -> file_upload_id={fu_id} (status={status})")
    return fu_id


def append_blocks_batched(token: str, page_id: str, blocks: list[dict]):
    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }
    for i in range(0, len(blocks), 60):
        chunk = blocks[i:i + 60]
        r = requests.patch(
            f"https://api.notion.com/v1/blocks/{page_id}/children",
            headers=headers,
            json={"children": chunk},
            timeout=60,
        )
        if not r.ok:
            print("ERROR appending blocks:", r.status_code, r.text[:600])
            r.raise_for_status()


def main():
    repo = Path("/Users/mathieuwauters/code/music-creation")
    metrics = json.loads((repo / "tracks/erasmus-ti-ricordi-di-me/analysis/metrics.json").read_text())
    mp3_path = repo / "tracks/erasmus-ti-ricordi-di-me/audio/erasmus-ti-ricordi-di-me.mp3"

    token = get_notion_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }

    # Verify all raw GitHub URLs return 200 before referencing them in Notion
    asset_paths = [
        "public/notion-ui/banners/banner-music-hub.png",
        "public/notion-ui/banners/banner-erasmus-ti-ricordi-di-me.png",
        "public/notion-ui/icons/icon-hub-tape-reel.png",
        "public/notion-ui/icons/icon-01-stage-mic.png",
        "public/notion-ui/icons/icon-02-synthi-matrix.png",
        "public/notion-ui/icons/icon-03-vinyl-reviews.png",
        "public/notion-ui/icons/icon-04-rotary-mixer.png",
        "public/notion-ui/icons/icon-05-tape-spool.png",
        "public/notion-ui/icons/icon-06-oscilloscope.png",
        "tracks/erasmus-ti-ricordi-di-me/plots/01-structural-loudness-contour.png",
        "tracks/erasmus-ti-ricordi-di-me/plots/02-mel-spectrogram-centroid.png",
        "tracks/erasmus-ti-ricordi-di-me/plots/03-harmonic-chromagram-key.png",
        "tracks/erasmus-ti-ricordi-di-me/plots/04-frequency-bands-stereo-hpss.png",
        "tracks/erasmus-ti-ricordi-di-me/plots/05-rhythm-microtiming-dynamics.png",
    ]
    for ap in asset_paths:
        url = f"{RAW_BASE}/{ap}"
        chk = requests.head(url, timeout=15)
        if chk.status_code != 200:
            raise RuntimeError(f"Asset URL not live yet ({chk.status_code}): {url}")
    print(f"Verified all {len(asset_paths)} raw.githubusercontent.com asset URLs return HTTP 200.")

    # Upload MP3 natively to Notion so the audio player plays seamlessly inside Notion
    audio_file_upload_id = upload_file_to_notion(token, mp3_path, "audio/mpeg")

    icons = {
        "hub": f"{RAW_BASE}/public/notion-ui/icons/icon-hub-tape-reel.png",
        "mic": f"{RAW_BASE}/public/notion-ui/icons/icon-01-stage-mic.png",
        "synthi": f"{RAW_BASE}/public/notion-ui/icons/icon-02-synthi-matrix.png",
        "vinyl": f"{RAW_BASE}/public/notion-ui/icons/icon-03-vinyl-reviews.png",
        "mixer": f"{RAW_BASE}/public/notion-ui/icons/icon-04-rotary-mixer.png",
        "spool": f"{RAW_BASE}/public/notion-ui/icons/icon-05-tape-spool.png",
        "scope": f"{RAW_BASE}/public/notion-ui/icons/icon-06-oscilloscope.png",
    }
    banners = {
        "hub": f"{RAW_BASE}/public/notion-ui/banners/banner-music-hub.png",
        "track": f"{RAW_BASE}/public/notion-ui/banners/banner-erasmus-ti-ricordi-di-me.png",
    }
    plots = {
        "p1": f"{RAW_BASE}/tracks/erasmus-ti-ricordi-di-me/plots/01-structural-loudness-contour.png",
        "p2": f"{RAW_BASE}/tracks/erasmus-ti-ricordi-di-me/plots/02-mel-spectrogram-centroid.png",
        "p3": f"{RAW_BASE}/tracks/erasmus-ti-ricordi-di-me/plots/03-harmonic-chromagram-key.png",
        "p4": f"{RAW_BASE}/tracks/erasmus-ti-ricordi-di-me/plots/04-frequency-bands-stereo-hpss.png",
        "p5": f"{RAW_BASE}/tracks/erasmus-ti-ricordi-di-me/plots/05-rhythm-microtiming-dynamics.png",
    }

    # 1. Create Parent Hub Page under MATHIEU's DASHBOARD
    hub_payload = {
        "parent": {"type": "page_id", "page_id": DASHBOARD_PARENT_ID},
        "icon": {"type": "external", "external": {"url": icons["hub"]}},
        "cover": {"type": "external", "external": {"url": banners["hub"]}},
        "properties": {
            "title": {
                "title": [rt("Music Creation · Acoustic Forensics & Creative Dissection Studio")]
            }
        },
        "children": [
            callout(
                [
                    rt("DEEWEE Analog Console meets Editorial Monograph. ", bold=True),
                    rt("Canonical archive for reference track studies, primary-source DSP forensics, mix/FX teardown chains, emotional and cultural context, and producer blueprints. Synced cleanly to "),
                    rt("github.com/mawazawa/music-creation", code=True, url=GITHUB_REPO_URL),
                    rt("."),
                ],
                icon_url=icons["spool"],
                color="gray_background",
            ),
            h2("Studio Index"),
            table_block(
                ["#", "Artist (Fictional / Real)", "Track", "Year", "Tempo", "Tonal Center", "Loudness"],
                [
                    [
                        "01",
                        "Erasmus (Soulwax feat. Emilie De Roo & Sarah Vandeursen)",
                        "Ti Ricordi Di Me (Belgica OST)",
                        "2016",
                        "120.19 BPM",
                        "A Mixolydian (F# vi Bridges)",
                        "-9.7 LUFS (+0.60 dBTP)",
                    ]
                ],
            ),
            bookmark(GITHUB_REPO_URL, "Canonical GitHub Repository · mawazawa/music-creation (Audio, DSP Scripts, Plots, DESIGN.md)"),
            divider(),
            h2("Track Studies"),
        ],
    }
    hub_resp = requests.post("https://api.notion.com/v1/pages", headers=headers, json=hub_payload, timeout=30)
    if not hub_resp.ok:
        print("HUB CREATE ERROR:", hub_resp.status_code, hub_resp.text[:600])
        hub_resp.raise_for_status()
    hub_page = hub_resp.json()
    hub_id = hub_page["id"]
    hub_url = hub_page["url"]
    print(f"CREATED HUB PAGE: {hub_id} | {hub_url}")

    # 2. Create Detailed Track Study Subpage under Hub
    study_payload = {
        "parent": {"type": "page_id", "page_id": hub_id},
        "icon": {"type": "external", "external": {"url": icons["mic"]}},
        "cover": {"type": "external", "external": {"url": banners["track"]}},
        "properties": {
            "title": {
                "title": [rt('Erasmus (Soulwax) · "Ti Ricordi Di Me" · Complete Forensic Study')]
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
    print(f"CREATED STUDY PAGE: {study_id} | {study_url}")

    # Build rich study blocks
    blocks: list[dict] = [
        callout(
            [
                rt("Provenance Card · ", bold=True),
                rt("Fictional Band: "), rt("Erasmus", bold=True),
                rt(" | Real Creators: "), rt("Soulwax (David Dewaele, Stephen Dewaele & Stefaan Van Leuven)", bold=True),
                rt(" with vocals & Italian lyrics by "), rt("Emilie De Roo & Sarah Vandeursen (Kenji Minogue)", bold=True),
                rt(" | Album: "), rt("Belgica (Original Soundtrack by Soulwax)", italic=True),
                rt(" (2016, [PIAS] / DEEWEE) | Analyzed Cut: "), rt("3:34.13 Film-Edit (LP cut is 4:08)", code=True),
                rt(" | "), rt("120.19 BPM · A Mixolydian · -9.7 LUFS · +0.60 dBTP", code=True),
            ],
            icon_url=icons["hub"],
            color="gray_background",
        ),
        h2("Reference Track (Playable Audio & Source)"),
        {
            "object": "block",
            "type": "audio",
            "audio": {
                "type": "file_upload",
                "file_upload": {"id": audio_file_upload_id},
                "caption": [rt("Erasmus (Soulwax) · Ti Ricordi Di Me (Belgica Soundtrack, 320 kbps MP3, 3:34.13) · SHA-256: 53e7969bf2fe...4144781d")],
            },
        },
        bookmark("https://www.youtube.com/watch?v=LBq3jgATkZY", "Official BELGICA Soundtrack Video (357,990 views · 2,751 likes)"),
        bookmark(f"{GITHUB_REPO_URL}/tree/main/tracks/erasmus-ti-ricordi-di-me", "GitHub Archive Folder (Audio, metrics.json, dissection.md, 5 High-DPI Plots)"),
        divider(),

        # Section 1: Essence
        callout(
            [
                rt("01 · The Essence ('The Seence') of the Track", bold=True),
                rt("\nControlled anarchy engineered with Swiss-watch precision: a razor-locked 120.19 BPM Belgian electro-punk chassis carrying 79.4% sub-250 Hz club pressure, dry Afro-percussive polyrhythm, Renaissance humanist irony, and escalating Italian Dadaist shrieks wrapped in live Café Belgica crowd immersion."),
            ],
            icon_url=icons["mic"],
            color="orange_background",
        ),
        para([
            rt("What makes "), rt('"Ti Ricordi Di Me"', bold=True),
            rt(" hit so viscerally is the friction between five opposing forces locked onto one relentless machine grid: "),
            rt("(1) Hyper-quantized machine discipline vs. unhinged human hysteria", bold=True),
            rt(" (8.11 ms beat-grid jitter beneath throat-shredding screams peaking at 6.78 kHz); "),
            rt("(2) Euro-club sub pressure vs. Afro-percussive polyrhythm", bold=True),
            rt(" (44.2% sub + 35.2% bass fused with dry metallic cowbell/agogo ticks and tribal hand-drums); "),
            rt("(3) High-art Renaissance humanism vs. absurd language-tape surrealism", bold=True),
            rt("; "),
            rt("(4) Tight center-punched studio crunch vs. wide panoramic live-room crowd immersion", bold=True),
            rt("; and "),
            rt("(5) Structural asymmetry", bold=True),
            rt(" that halves Verse 2 (16.1 s vs. 32.9 s) while doubling Chorus 2 (31.7 s vs. 23.4 s) for breathless second-half acceleration."),
        ]),
        table_block(
            ["Aesthetic Dimension", "Measured Signal Metric", "Perceived Musical & Emotional Effect"],
            [
                ["Club Physicality", "79.41% energy <250 Hz; -9.7 LUFS; +0.60 dBTP", "Chest-rattling PA sub weight pushed through analog soft-clipping"],
                ["Hypnotic Rigidity", "120.19 BPM; 8.11 ms IBI SD; 2.6 LU LRA", "Motorik trance lock that makes vocal chaos feel dangerous, never sloppy"],
                ["Harmonic Gravity", "A tonic (13.0%), G (10.9%), F# (9.9%)", "Modal tension (I groove -> bVII suspense -> vi claustrophobic scream ramps)"],
                ["Vocals as Weapon", "Centroid 1,302 Hz -> 3,144 Hz -> 6,778 Hz peak", "Voices serve as lead synth, percussion, and organic transition riser"],
                ["Spatial Breathing", "Global L/R corr 0.61; <150 Hz 0.77; Outro 0.26", "Mono-safe punch on drops vs. exploding panoramic live-venue space"],
                ["Harmonic Density", "84.86% Harmonic / 15.14% Percussive (HPSS)", "Saturated analog bass and shouting voices carry dense continuous power"],
            ],
        ),
        image_block(plots["p1"], "Plate 01 · Structural Architecture, RMS Envelope & EBU R128 Loudness Contour (0:00 to 3:34.13)"),
        divider(),

        # Section 2: Emotional Context & Symbolism
        callout(
            [
                rt("02 · Emotional Context, Film Dramaturgy & The Triple-Layered 'Erasmus' Easter Egg", bold=True),
                rt("\nWritten for Felix van Groeningen's 2016 film Belgica (inspired by his father's legendary Ghent club Charlatan), the song acts as a manic Greek chorus aimed directly at the movie's one-eyed protagonist, Jo."),
            ],
            icon_url=icons["spool"],
            color="yellow_background",
        ),
        bullet([
            rt("Layer 1 · Desiderius Erasmus & The One-Eyed King: ", bold=True),
            rt("Co-protagonist Jo (Stef Aerts), idealistic founder of Café Belgica, is permanently blind in one eye from a childhood fungal infection. Dutch Renaissance humanist Desiderius Erasmus popularized the Latin proverb "),
            rt('"In regione caecorum rex est luscus"', italic=True),
            rt(' ("In the land of the blind, the one-eyed man is king") in his 1500 Adagia. Screaming '),
            rt('"Chi è il re nella terra dei ciechi?!"', italic=True),
            rt(" inside Jo's club turns a sweaty rave into a direct prophecy of his ego and downfall."),
        ]),
        bullet([
            rt("Layer 2 · The EU Erasmus Exchange Backstory: ", bold=True),
            rt("In Soulwax's fictional club lore, Erasmus are two Italian university exchange students (referencing Europe's Erasmus Programme) who stayed in Ghent to run an organic coffee bar and accidentally ignited Café Belgica's wild 'Electro Era'."),
        ]),
        bullet([
            rt("Layer 3 · Regal Madness on Stage: ", bold=True),
            rt("Credited in the cast as 'Zangeres Erasmus', Emilie De Roo performs in a gold sequined mini-dress and a medieval metallic knight's shin-guard while crowd-surfing on her back above upturned hands under hot amber tungsten bar lights."),
        ]),
        h3("Complete Italian Lyrics, Literal English Translation & Emotional Function"),
        table_block(
            ["Section", "Original Italian Lyrics", "Literal English Translation", "Emotional & Theatrical Function"],
            [
                [
                    "Verses (S03, S08)",
                    "Com'è possibile che tu non sappia che sono, che sono cieco, che sono, che sono cieco, chi vuole del miele nel proprio tè?",
                    "How is it possible that you don't know that I am blind... who wants honey in their tea?",
                    "Disorienting Dadaist whiplash: collides anguished blindness with mundane hostess politeness as delivery spirals into hysteria.",
                ],
                [
                    "Chorus A (S04, S09, S11)",
                    "Ti ricordi di me! Ti ricordi di me! Ti ricordi di me nella terra dei ciechi!",
                    "Do you remember me! Do you remember me in the land of the blind!",
                    "Confrontational club anthem demanding recognition in an intoxicated room where nobody sees clearly.",
                ],
                [
                    "Chorus B (S04, S09, S11)",
                    "Chi è il re?! Chi è il re?! Chi è il re nella terra dei ciechi?!",
                    "Who is the king?! Who is the king in the land of the blind?!",
                    "Taunting power challenge mirroring the brothers' destructive struggle to rule Café Belgica.",
                ],
                [
                    "Bridge 1 (S06)",
                    "Ma prima devo fare qualcos'altro! (x4 -> banshee shriek at 1:34)",
                    "But first I have to do something else!",
                    "Claustrophobic F# stall tactic tightening tension until language shatters into a wordless scream.",
                ],
                [
                    "Bridge 2 (S10)",
                    "Vorrei pizzicare il tuo pomo d'Adamo! (x4 -> 3s primal scream at 2:53)",
                    "I would like to pinch your Adam's apple!",
                    "Grotesque, tactile bodily absurdity over stripped tribal percussion detonating the final chorus.",
                ],
            ],
        ),
        divider(),

        # Section 3: Online Reviews & Reception
        callout(
            [
                rt("03 · Online Reviews, Critical Reception & Cult Afterlife", bold=True),
                rt("\nPraised across European and UK press as a highlight of Soulwax's 8/10 conceptual comeback, and embraced online as an 'electrobomb' discovered through Red Bull snowboarding films and Belgian cinema."),
            ],
            icon_url=icons["vinyl"],
            color="blue_background",
        ),
        table_block(
            ["Publication / Platform", "Verdict / Signal", "Primary Takeaway on Belgica & Erasmus"],
            [
                ["Drowned in Sound (Derek Robertson, Feb 2016)", "8 / 10", "Praised Soulwax's mastery of musical mimicry across 15 fictional bands, proving how adept the brothers are at bending pop history to their own vision."],
                ["The Arts Desk (2016 Review)", "Standout Highlight", "Specifically spotlighted Erasmus ('Ti Ricordi Di Me') for its infectious, thumping African-flavoured rhythms and hypnotic 'bump and grind' momentum."],
                ["The Student Playlist & Indie Press", "Album Peak", "Grouped Erasmus and White Virgins as the crunchy, high-voltage club peaks echoing Soulwax's beloved Nite Versions era."],
                ["Belgian Press (KW.be, Knack, Vice/Noisey)", "'Electrobomb'", "Celebrated the inspired casting of West Flemish cult electro-comedy duo Kenji Minogue (Emilie De Roo & Sarah Vandeursen) as Ghent's Italian exchange punks."],
                ["Resident Advisor, The Guardian & Clash", "Career Reset", "Credited Belgica with breaking Soulwax's 11-year studio gap and directly birthing Studio DEEWEE, From DEEWEE (2017), and Charlotte Adigéry's career."],
                ["YouTube Official Upload (357,990 views · 2,751 likes)", "Cult Obsession", "Top comments trace discovery to a Red Bull snowboarding film (Travis Rice & Estella), call it 'a medieval themed night club in the year 2452', and show Italians shifting from 'ma cosa stracazzo vuol dire' to 'VABBÈ GENI'."],
            ],
        ),
        divider(),

        # Section 4: Creative Process & Studio DEEWEE
        callout(
            [
                rt("04 · The Creative Process & Studio DEEWEE Provenance", bold=True),
                rt("\nInstead of scoring passively, David Dewaele, Stephen Dewaele, and Stefaan Van Leuven built 15 to 16 fictional bands with distinct gear rules inside their brand-new Glenn Sestig-designed Studio DEEWEE in Ghent."),
            ],
            icon_url=icons["synthi"],
            color="purple_background",
        ),
        para([
            rt("Built around 2015 during the "), rt("Belgica", italic=True),
            rt(" sessions, "), rt("Studio DEEWEE", bold=True),
            rt(" is a four-story architectural laboratory in Ghent housing 60,000+ vinyl records, a custom 1969 Cadac mixing console, live tracking rooms, and an analog synthesizer museum (EMS Synthi 100, EMS Synthi AKS, MacBeth M5N, ARP Odyssey, Korg MS-20, Moog Source, Oberheim Two-Voice Pro, Sequential Prophets, and Roland TR-808/909 drum machines). "),
            rt("Assigning each fictional act strict stylistic constraints forced rapid, decisive live-in-studio tracking rather than overthinking, directly inspiring their single-take 2017 album "),
            rt("From DEEWEE", italic=True),
            rt(". Notice also the version difference: the LP/CD album master runs "),
            rt("4:08", code=True),
            rt(", while this official YouTube film-edit runs "),
            rt("3:34.13", code=True),
            rt(" with live Café Belgica crowd ambience welded into S05 and S12."),
        ]),
        divider(),

        # Section 5: Instruments & Sound Effects
        callout(
            [
                rt("05 · Instruments, Sound Effects & Reconstructed Mix Engineering Chain", bold=True),
                rt("\nMassive sub-250 Hz analog floor (79.4%), surgical 250-500 Hz mud carve (4.16%), aggressive 500-2kHz vocal/acid presence (12.47%), and hot analog converter soft-clipping (+0.60 dBTP at -9.7 LUFS)."),
            ],
            icon_url=icons["mixer"],
            color="green_background",
        ),
        table_block(
            ["Instrument / Layer", "Frequency Band", "Timbre & Probable Hardware / Source", "Arrangement Role"],
            [
                ["Four-on-the-Floor Kick", "45-110 Hz + 2.5-4 kHz click", "Tight TR-808/909-lineage analog sub thump layered with crisp acoustic transient punch", "Relentless 120.19 BPM heartbeat (499.9 ms spacing); mutes only in S02, S05, and S12."],
                ["Overdriven Analog Synth Bass", "53.83 Hz (A1) & 48.45 Hz (G1) + gritty harmonics", "Resonant saw/square mono-synth pushed into console/filter saturation (Moog Source / MS-20 / Odyssey lineage)", "Owns 79.4% sub+bass foundation; locks A pedal, pivots to G in breaks, drops to dark F# in bridges."],
                ["Afro-Percussive Polyrhythm", "180-600 Hz toms + 1.2-5 kHz metallic ticks", "Dry metallic cowbell/agogo hits, tight claps, and rolling hand-drum/tribal tom groove", "Supplies the 'African-flavoured' rhythmic bounce; peaks to 29-37% percussive HPSS in S02, S05, S08, S10."],
                ["Acid / Electro Synth Lead & Stabs", "350 Hz - 4.5 kHz", "Razor sawtooth/pulse chord stabs (periodic D hits every 8s), upper counter-line, snarling acid arp", "Enters mid-Verse 1, dominates the 15.7s instrumental rave drop (S07), crowns Choruses 2 & 3."],
                ["Modular Pitch-Glides & Risers", "200 Hz - 6 kHz sweeps", "Upward oscillator pitch-halt at 0:08, staccato chirps, and rising filtered sweeps (EMS Synthi signature)", "Theatrical punctuation breaking mechanical hypnosis before vocal ambushes."],
                ["Dual Female Vocals (Kenji Minogue)", "500 Hz - 6.8 kHz", "Handheld dynamic mic proximity, aggressive 1176-style FET compression, short room slapback, stereo gang shouts", "Simultaneously delivers surreal lyrics, rhythmic percussion, and organic scream-risers (1:34 & 2:53)."],
                ["Diegetic Live Club Crowd Mics", "400 Hz - 8 kHz wide stereo room", "Cheering, whistling, clapping live venue ambience", "Drops L/R correlation to 0.374 (S05) and 0.261 (S12), opening the walls of Café Belgica."],
            ],
        ),
        h3("7-Band Spectral Balance & Surgical Mud Carve (0:00 to 3:27)"),
        code_block(
            "Sub        (20 - 60 Hz)     : 44.21%  (-3.55 dB rel)  <- Massive PA sub foundation (53.83 Hz A1)\n"
            "Bass       (60 - 250 Hz)    : 35.20%  (-4.54 dB rel)  <- Overdriven synth bass & kick punch\n"
            "Low-Mid    (250 - 500 Hz)   :  4.16% (-13.81 dB rel)  <- SURGICAL MUD CARVE (vocal clarity pocket)\n"
            "Mid        (500 - 2000 Hz)  : 12.47%  (-9.04 dB rel)  <- Vocal bark, snare crack & acid synth body\n"
            "Presence   (2 - 4 kHz)      :  2.60% (-15.85 dB rel)  <- Enunciation bite & upper vocal edge\n"
            "Brilliance (4 - 8 kHz)      :  0.94% (-20.26 dB rel)  <- Screams, hi-hats & club crowd shimmer\n"
            "Air        (8 - 20 kHz)     :  0.43% (-23.67 dB rel)  <- Controlled analog top rolloff (zero harsh icepick)"
        ),
        image_block(plots["p2"], "Plate 02 · Mel Spectrogram (0-16 kHz) & Spectral Centroid Trajectory Highlighting Vocal Inhale, Both Screams & Acid Drop"),
        image_block(plots["p4"], "Plate 04 · Mix Engineering Diagnostics: 7-Band Spectral Allocation, Section HPSS Ratio & Stereo M/S Width Choreography"),
        divider(),

        # Section 6: Technical Forensics & Cross-Footed Table
        callout(
            [
                rt("06 · Quantitative DSP Telemetry & Cross-Footed 12-Section Arrangement Map", bold=True),
                rt("\nEvery harmonic pivot (A -> G -> F#), millisecond beat interval, loudness contour, and stereo shift extracted directly from the 44.1 kHz stereo waveform and cross-footed to exactly 214.134 s."),
            ],
            icon_url=icons["scope"],
            color="gray_background",
        ),
        image_block(plots["p3"], "Plate 03 · Constant-Q Chromagram, Pitch-Class Energy Profile & Krumhansl-Schmuckler Key Correlation (Proving A Tonic + F# vi Bridges)"),
        image_block(plots["p5"], "Plate 05 · Autocorrelation Tempogram (120.19 BPM Lock), Inter-Beat Interval Micro-Timing Histogram (8.11 ms SD) & Section Crest Factors"),
        h3("Cross-Footed 12-Section Arrangement & Telemetry Matrix (Sum = 214.134 s)"),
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
                "0:00.00-3:34.13",
                f"{metrics['section_duration_sum_s']:.2f}",
                "A",
                f"{metrics['loudness_dynamics']['integrated_lufs']:.2f} (Int)",
                f"{metrics['loudness_dynamics']['crest_factor_db']:.1f} dB",
                f"{metrics['spectral_timbre']['spectral_centroid_mean_hz']:.0f} Hz",
                f"{metrics['stereo_and_separation']['global_lr_correlation']:.2f} ({metrics['stereo_and_separation']['side_to_mid_rms_ratio']:.2f})",
                f"{metrics['stereo_and_separation']['hpss_harmonic_energy_pct']:.0f}/{metrics['stereo_and_separation']['hpss_percussive_energy_pct']:.0f}",
            ]],
        ),
        divider(),

        # Section 7: Producer's Takeaway
        h2("07 · Producer's Blueprint: How to Channel This DNA"),
        bullet([rt("Lock the Chassis at 120 BPM (±8 ms), Then Break Everything Above 500 Hz: ", bold=True), rt("Anchor the floor with machine-tight sub/kick physics so vocals and percussion can go completely feral without losing dancefloor gravity.")]),
        bullet([rt("Use Modal Gravity (I -> bVII -> vi), Not Busy Chords: ", bold=True), rt("Hammer one hypnotic tonic pedal (A with D stabs), pivot to bVII (G) for suspended air, and drop to vi (F#) exclusively on pre-drop bridges so the return to I detonates.")]),
        bullet([rt("Scoop 250-500 Hz Ruthlessly: ", bold=True), rt("Hold low-mid energy near ~4-5% so massive sub-bass (~79%) and aggressive midrange vocals (~12.5%) coexist cleanly at -9.5 LUFS without mud.")]),
        bullet([rt("Replace White-Noise Risers with Human Extremity: ", bold=True), rt("One naked breath inhale (0:14.5) and two raw 3-second screams (1:34, 2:53) deliver infinitely more tension and character than generic synth sweeps.")]),
        bullet([rt("Weaponize Stereo Width & Diegetic Room Texture: ", bold=True), rt("Clamp full grooves toward center (corr ~0.65-0.75) and let breakdowns/outros explode wide (corr <0.45) with live room ambience.")]),
        bullet([rt("Invent a Persona Before Touching a Synth: ", bold=True), rt("Constraint breeds originality. Building a fictional band backstory unlocked choices Soulwax would never have made under their own name.")]),
    ]

    append_blocks_batched(token, study_id, blocks)
    print(f"POPULATED STUDY PAGE WITH {len(blocks)} TOP-LEVEL BLOCKS.")

    receipt = {
        "hub_page_id": hub_id,
        "hub_url": hub_url,
        "study_page_id": study_id,
        "study_url": study_url,
        "audio_file_upload_id": audio_file_upload_id,
        "blocks_written": len(blocks),
    }
    print("NOTION_RECEIPT:", json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
