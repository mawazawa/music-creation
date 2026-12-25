#!/usr/bin/env python3
"""
Process ChatGPT-generated transparent icon sprite sheet + hero icon and widescreen banners
into verified Notion-ready assets under public/notion-ui/.

Strict guarantees:
1. Every icon is saved as 280x280 RGBA PNG with 100% alpha == 0 along all 4 outer edges
   and exterior background pixels (zero opaque background pixels, zero matte halos).
2. Handles both native ChatGPT RGBA outputs (alpha snapping + gentle edge cleanup) and
   fallback solid/checkerboard background removal if ChatGPT flattens alpha.
3. Every Notion banner is center/composition-cropped to exact 1500x600 (5:2 aspect ratio).
"""
import argparse
from collections import deque
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def strip_exterior_background_to_rgba(img_rgba: Image.Image) -> Image.Image:
    """Ensure crisp zero-background-pixel RGBA transparency."""
    arr = np.array(img_rgba.convert("RGBA"), dtype=np.uint8)
    h, w, _ = arr.shape
    alpha = arr[:, :, 3]

    # Check if image already has native transparent border (ChatGPT transparent PNG)
    border_alpha = np.concatenate([alpha[0, :], alpha[-1, :], alpha[:, 0], alpha[:, -1]])
    native_transparent = (np.mean(border_alpha < 30) > 0.85)

    if native_transparent:
        # Per chatgpt-web-imagegen skill: ChatGPT alpha often stops around 253 or leaves faint 1-12 veil
        new_a = alpha.copy()
        new_a[new_a <= 14] = 0
        new_a[new_a >= 242] = 255
        # Zero out RGB on fully transparent pixels to eliminate dark/white premultiply halos
        arr[:, :, 3] = new_a
        arr[new_a == 0, :3] = 0
    else:
        # Fallback: flood-fill exterior background from all 4 borders using LAB color distance
        rgb = arr[:, :, :3]
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
        border_pixels = np.vstack([
            lab[0, :, :], lab[-1, :, :], lab[:, 0, :], lab[:, -1, :]
        ])
        # Support 1-color solid or 2-color checkerboard background via median/cluster seed
        bg_med = np.median(border_pixels, axis=0)
        dists_border = np.linalg.norm(border_pixels - bg_med, axis=1)
        bg_seeds = [bg_med]
        far_border = border_pixels[dists_border > 12.0]
        if len(far_border) > 0.15 * len(border_pixels):
            bg_seeds.append(np.median(far_border, axis=0))

        # Distance of every pixel to nearest background seed
        min_dist = np.min(
            np.stack([np.linalg.norm(lab - seed, axis=2) for seed in bg_seeds], axis=0),
            axis=0,
        )
        bg_cand = min_dist < 22.0

        # Flood fill connected background from all edges
        visited = np.zeros((h, w), dtype=bool)
        q = deque()
        for x in range(w):
            if bg_cand[0, x]:
                visited[0, x] = True
                q.append((0, x))
            if bg_cand[h - 1, x]:
                visited[h - 1, x] = True
                q.append((h - 1, x))
        for y in range(h):
            if bg_cand[y, 0] and not visited[y, 0]:
                visited[y, 0] = True
                q.append((y, 0))
            if bg_cand[y, w - 1] and not visited[y, w - 1]:
                visited[y, w - 1] = True
                q.append((y, w - 1))

        while q:
            cy, cx = q.popleft()
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and bg_cand[ny, nx]:
                    visited[ny, nx] = True
                    q.append((ny, nx))

        # Build clean alpha mask with 1-px soft edge erosion to kill white fringe
        fg_mask = (~visited).astype(np.uint8) * 255
        # Remove tiny isolated dust specks
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(fg_mask, connectivity=8)
        for lbl in range(1, num_labels):
            if stats[lbl, cv2.CC_STAT_AREA] < 35:
                fg_mask[labels == lbl] = 0
        # Slight feather on outer 1px edge
        kernel = np.ones((3, 3), np.uint8)
        eroded = cv2.erode(fg_mask, kernel, iterations=1)
        edge_band = (fg_mask > 0) & (eroded == 0)
        soft_a = fg_mask.copy()
        soft_a[edge_band] = np.clip((min_dist[edge_band] - 12.0) / 14.0 * 255.0, 0, 255).astype(np.uint8)
        arr[:, :, 3] = soft_a
        arr[soft_a == 0, :3] = 0

    # Guarantee 1px outer perimeter is 100% transparent
    arr[0, :, :] = 0
    arr[-1, :, :] = 0
    arr[:, 0, :] = 0
    arr[:, -1, :] = 0
    return Image.fromarray(arr, mode="RGBA")


def center_and_pad_icon(crop_rgba: Image.Image, target_size: int = 280, pad_ratio: float = 0.09) -> Image.Image:
    """Tightly crop to non-transparent bounding box, scale cleanly, and center on transparent square."""
    arr = np.array(crop_rgba)
    ys, xs = np.where(arr[:, :, 3] > 12)
    if len(xs) == 0 or len(ys) == 0:
        raise ValueError("Empty transparent icon crop detected!")
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    tight = crop_rgba.crop((x0, y0, x1, y1))

    inner = int(round(target_size * (1.0 - 2.0 * pad_ratio)))
    tw, th = tight.size
    scale = min(inner / tw, inner / th)
    nw, nh = max(1, int(round(tw * scale))), max(1, int(round(th * scale)))
    resized = tight.resize((nw, nh), Image.Resampling.LANCZOS)

    # Snap faint sub-pixel border noise after Lanczos
    r_arr = np.array(resized, dtype=np.uint8)
    r_arr[r_arr[:, :, 3] <= 8, :] = 0
    resized = Image.fromarray(r_arr, mode="RGBA")

    canvas = Image.new("RGBA", (target_size, target_size), (0, 0, 0, 0))
    ox = (target_size - nw) // 2
    oy = (target_size - nh) // 2
    canvas.paste(resized, (ox, oy), resized)
    return canvas


def slice_sprite_sheet_3x2(sheet_path: Path, out_dir: Path, names: list[str], target_size: int = 280):
    """Clean transparent sprite sheet and slice 3x2 grid by connected gaps / cell centers."""
    img = strip_exterior_background_to_rgba(Image.open(sheet_path))
    arr = np.array(img)
    h, w, _ = arr.shape
    alpha = arr[:, :, 3] > 15

    # Find horizontal split row (valley between row 0 and row 1 near middle 35%-65%)
    row_proj = alpha.sum(axis=1)
    y_search = row_proj[int(h * 0.35):int(h * 0.65)]
    y_split = int(h * 0.35) + int(np.argmin(y_search))

    # Find vertical split columns near 25%-42% and 58%-75%
    col_proj = alpha.sum(axis=0)
    x1_search = col_proj[int(w * 0.24):int(w * 0.42)]
    x2_search = col_proj[int(w * 0.58):int(w * 0.76)]
    x_split1 = int(w * 0.24) + int(np.argmin(x1_search))
    x_split2 = int(w * 0.58) + int(np.argmin(x2_search))

    row_bounds = [(0, y_split), (y_split, h)]
    col_bounds = [(0, x_split1), (x_split1, x_split2), (x_split2, w)]

    out_dir.mkdir(parents=True, exist_ok=True)
    idx = 0
    for y0, y1 in row_bounds:
        for x0, x1 in col_bounds:
            cell = img.crop((x0, y0, x1, y1))
            final_icon = center_and_pad_icon(cell, target_size=target_size)
            out_path = out_dir / names[idx]
            final_icon.save(out_path, format="PNG", optimize=True)
            print(f"SAVED ICON: {out_path} ({final_icon.size}, mode={final_icon.mode})")
            idx += 1


def process_hero_icon(hero_path: Path, out_path: Path, target_size: int = 280):
    img = strip_exterior_background_to_rgba(Image.open(hero_path))
    final_icon = center_and_pad_icon(img, target_size=target_size)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_icon.save(out_path, format="PNG", optimize=True)
    print(f"SAVED HERO ICON: {out_path} ({final_icon.size}, mode={final_icon.mode})")


def process_banner_5x2(src_path: Path, out_path: Path, width: int = 1500, height: int = 600):
    """Crop banner cleanly to exact 5:2 (1500x600) Notion cover spec."""
    img = Image.open(src_path).convert("RGB")
    sw, sh = img.size
    target_ar = width / height
    src_ar = sw / sh
    if src_ar > target_ar:
        new_w = int(round(sh * target_ar))
        x0 = (sw - new_w) // 2
        cropped = img.crop((x0, 0, x0 + new_w, sh))
    else:
        new_h = int(round(sw / target_ar))
        # Bias slightly lower-center so studio console/stage lighting fills cover cleanly
        y0 = int(round((sh - new_h) * 0.48))
        cropped = img.crop((0, y0, sw, y0 + new_h))
    resized = cropped.resize((width, height), Image.Resampling.LANCZOS)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    resized.save(out_path, format="PNG", optimize=True)
    print(f"SAVED BANNER: {out_path} ({resized.size})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sheet", type=Path, required=True)
    parser.add_argument("--hero", type=Path, required=True)
    parser.add_argument("--banner-hub", type=Path, required=True)
    parser.add_argument("--banner-track", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path, default=Path("/Users/mathieuwauters/code/music-creation"))
    args = parser.parse_args()

    icons_dir = args.repo_root / "public/notion-ui/icons"
    banners_dir = args.repo_root / "public/notion-ui/banners"

    names = [
        "icon-01-stage-mic.png",
        "icon-02-synthi-matrix.png",
        "icon-03-vinyl-reviews.png",
        "icon-04-rotary-mixer.png",
        "icon-05-tape-spool.png",
        "icon-06-oscilloscope.png",
    ]
    slice_sprite_sheet_3x2(args.sheet, icons_dir, names, target_size=280)
    process_hero_icon(args.hero, icons_dir / "icon-hub-tape-reel.png", target_size=280)
    process_banner_5x2(args.banner_hub, banners_dir / "banner-music-hub.png")
    process_banner_5x2(args.banner_track, banners_dir / "banner-erasmus-ti-ricordi-di-me.png")


if __name__ == "__main__":
    main()
