#!/usr/bin/env python3
"""
glitch_mandala_c64_cyberpunk_v3.py
Watermark-free, full-resolution digital glitch & radial fractal mandala builder.

What's new in v3:
  - Radial mandala chunk-stamping (--layout-mode mandala): samples chunks from
    the source image and arranges them into concentric rings with N-fold
    rotational + dihedral mirror symmetry around the canvas center.
  - Recursive fractal chunk layouts (--layout-mode fractal): spawns smaller
    self-similar sub-rings of cloned stamps around each primary ring anchor.
  - Rebuild mode (--canvas-mode rebuild): constructs a brand-new mandala from
    scratch on a pure void-black canvas using only sampled chunks from your
    source image (or use 'overlay' to stamp over the remapped source).
  - Stamp shapes (--stamp-shape rect|diamond|octagon|circle), global spin
    (--spin), and concentric ring phase twist (--ring-twist).
  - Keeps every v2 feature: hybrid/c64/cyberpunk/phosphor_green/amber_crt/
    greyscale/bw palettes, --invert-prob negative cutouts, --bands tearing &
    datamosh bars, --sort-bands pixel sorting, --scanlines, and --phosphor.

Dependencies:
  pip install numpy pillow

Usage:
  # Build a brand-new 12-fold fractal mandala out of sampled chunks on black
  python3 glitch_mandala_c64_cyberpunk_v3.py IMG_2289.jpeg --layout-mode fractal --canvas-mode rebuild --symmetry 12 --rings 3 --stamp-shape diamond --palette hybrid --invert-prob 0.35 --seed 42

  # Overlay concentric monochrome green phosphor mandala stamps
  python3 glitch_mandala_c64_cyberpunk_v3.py IMG_2289.jpeg --layout-mode mandala --canvas-mode overlay --symmetry 8 --rings 2 --palette phosphor_green --phosphor --invert-prob 0.3 --seed 7

  # Stark B&W spinning octagonal mandala
  python3 glitch_mandala_c64_cyberpunk_v3.py IMG_2289.jpeg --layout-mode mandala --canvas-mode rebuild --symmetry 16 --rings 4 --stamp-shape octagon --spin 15 --ring-twist 11.25 --palette bw --invert-prob 0.5 --seed 99
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


# ---------------------------------------------------------------------------
# Color palettes (hex -> normalized RGB float32 in [0, 1])
# ---------------------------------------------------------------------------

def hex_to_rgb(hx: str) -> np.ndarray:
    hx = hx.lstrip("#")
    return np.array(
        [int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)],
        dtype=np.float32,
    ) / 255.0


PALETTES = {
    "c64": {
        "mode": "duotone",
        "void": hex_to_rgb("#000000"),
        "deep": hex_to_rgb("#352879"),     # C64 royal/indigo blue
        "mid_cool": hex_to_rgb("#6C5EB5"), # C64 light blue / periwinkle
        "mid_warm": hex_to_rgb("#6F3D86"), # C64 purple
        "cyan": hex_to_rgb("#70A4B2"),     # C64 muted cyan
        "pink": hex_to_rgb("#CC44CC"),     # C64 bright purple/magenta
        "accents": [
            hex_to_rgb("#70A4B2"),
            hex_to_rgb("#CC44CC"),
            hex_to_rgb("#6C5EB5"),
            hex_to_rgb("#B8C76F"),         # C64 yellow
        ],
    },
    "cyberpunk": {
        "mode": "duotone",
        "void": hex_to_rgb("#000000"),
        "deep": hex_to_rgb("#1A0A2E"),     # Smog purple
        "mid_cool": hex_to_rgb("#03D8F3"), # Bright cyan
        "mid_warm": hex_to_rgb("#FF007F"), # Hot neon magenta
        "cyan": hex_to_rgb("#00FFFF"),     # Scanner cyan
        "pink": hex_to_rgb("#FF007F"),     # Neon pink
        "accents": [
            hex_to_rgb("#00FFFF"),
            hex_to_rgb("#FF007F"),
            hex_to_rgb("#FF003C"),         # Danger red
            hex_to_rgb("#FCEE0C"),         # Cyberpunk yellow
        ],
    },
    "hybrid": {
        "mode": "duotone",
        "void": hex_to_rgb("#000000"),
        "deep": hex_to_rgb("#352879"),     # C64 indigo blue
        "mid_cool": hex_to_rgb("#6C5EB5"), # C64 periwinkle
        "mid_warm": hex_to_rgb("#CC44CC"), # C64 purple
        "cyan": hex_to_rgb("#00FFFF"),     # Scanner cyan
        "pink": hex_to_rgb("#FF007F"),     # Hot magenta-pink
        "accents": [
            hex_to_rgb("#00FFFF"),         # Scanner cyan
            hex_to_rgb("#FF007F"),         # Hot magenta-pink
            hex_to_rgb("#FF003C"),         # Danger red
            hex_to_rgb("#FCEE0C"),         # Neon yellow flicker
            hex_to_rgb("#6C5EB5"),         # C64 periwinkle
        ],
    },
    "phosphor_green": {
        "mode": "mono",
        "void": hex_to_rgb("#000000"),
        "shadow": hex_to_rgb("#03220E"),   # Deep CRT dark green
        "mid": hex_to_rgb("#00C853"),      # P31 phosphor green
        "bright": hex_to_rgb("#76FF8F"),   # Hot phosphor core
        "glow_tint": hex_to_rgb("#00FF66"),
        "accents": [
            hex_to_rgb("#00FF66"),
            hex_to_rgb("#39FF14"),
            hex_to_rgb("#00A843"),
            hex_to_rgb("#B9FFC7"),
        ],
    },
    "amber_crt": {
        "mode": "mono",
        "void": hex_to_rgb("#000000"),
        "shadow": hex_to_rgb("#261200"),   # Deep amber shadow
        "mid": hex_to_rgb("#FF8F00"),      # P3 phosphor amber
        "bright": hex_to_rgb("#FFD54F"),   # Hot amber core
        "glow_tint": hex_to_rgb("#FFB000"),
        "accents": [
            hex_to_rgb("#FFB000"),
            hex_to_rgb("#FF6D00"),
            hex_to_rgb("#FFE082"),
        ],
    },
    "greyscale": {
        "mode": "mono",
        "void": hex_to_rgb("#000000"),
        "shadow": hex_to_rgb("#202020"),
        "mid": hex_to_rgb("#9A9A9A"),
        "bright": hex_to_rgb("#F0F0F0"),
        "glow_tint": hex_to_rgb("#E0E0E0"),
        "accents": [
            hex_to_rgb("#FFFFFF"),
            hex_to_rgb("#BFBFBF"),
            hex_to_rgb("#666666"),
            hex_to_rgb("#333333"),
        ],
    },
    "bw": {
        "mode": "bw",
        "void": hex_to_rgb("#000000"),
        "bright": hex_to_rgb("#FFFFFF"),
        "glow_tint": hex_to_rgb("#FFFFFF"),
        "accents": [
            hex_to_rgb("#FFFFFF"),
            hex_to_rgb("#000000"),
            hex_to_rgb("#D8D8D8"),
        ],
    },
}


# ---------------------------------------------------------------------------
# Palette remapping
# ---------------------------------------------------------------------------

def remap_palette(img: np.ndarray, palette_name: str) -> np.ndarray:
    """Remap luminance/color into the selected palette while keeping black crisp."""
    pal = PALETTES[palette_name]
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    lum = np.clip(0.299 * r + 0.587 * g + 0.114 * b, 0.0, 1.0)
    lum3 = lum[..., None]
    mode = pal["mode"]

    if mode == "mono":
        mask = np.clip((lum - 0.03) / 0.22, 0.0, 1.0)[..., None]
        if palette_name == "greyscale":
            curved = np.clip((lum - 0.04) / 0.90, 0.0, 1.0) ** 0.85
            return np.clip(curved[..., None] * np.ones(3, dtype=np.float32) * mask, 0.0, 1.0)
        out = (
            pal["shadow"] * (1.0 - lum3) ** 1.35
            + pal["mid"] * np.sin(np.pi * lum3) * 0.9
            + pal["bright"] * (lum3 ** 0.78) * 1.15
        )
        highlight = np.clip((lum - 0.70) / 0.30, 0.0, 1.0)[..., None]
        return np.clip(out * mask + highlight * 0.35 * mask, 0.0, 1.0)

    if mode == "bw":
        t = np.clip((lum - 0.16) / 0.20, 0.0, 1.0)
        bw = t * t * (3.0 - 2.0 * t)
        return np.clip(bw[..., None] * pal["bright"], 0.0, 1.0)

    warmth = np.clip((r - b) * 1.8 + 0.5, 0.0, 1.0)
    mask = np.clip((lum - 0.03) / 0.25, 0.0, 1.0)[..., None]

    cool_col = (
        pal["deep"] * (1.0 - lum3) ** 1.3
        + pal["mid_cool"] * np.sin(np.pi * lum3) * 0.85
        + pal["cyan"] * (lum3 ** 0.75) * 1.25
    )
    warm_col = (
        pal["deep"] * (1.0 - lum3) ** 1.2
        + pal["mid_warm"] * np.sin(np.pi * lum3) * 0.85
        + pal["pink"] * (lum3 ** 0.72) * 1.3
    )
    blended = cool_col * (1.0 - warmth[..., None]) + warm_col * warmth[..., None]
    highlight = np.clip((lum - 0.65) / 0.35, 0.0, 1.0)[..., None]
    return np.clip(blended * mask + highlight * 0.45 * mask, 0.0, 1.0)


# ---------------------------------------------------------------------------
# Stamp sampling & geometric masks
# ---------------------------------------------------------------------------

def sample_chunk(
    src: np.ndarray,
    rng: np.random.Generator,
    palette_name: str,
    cw: int,
    ch: int,
    invert_prob: float,
    max_tries: int = 12,
) -> tuple[np.ndarray, np.ndarray, bool]:
    """Sample a visually dense rectangular chunk from src, tint, optionally invert."""
    h, w, _ = src.shape
    pal = PALETTES[palette_name]
    accents = pal["accents"]
    cw = max(12, min(cw, w - 4))
    ch = max(12, min(ch, h - 4))

    chunk = None
    for _ in range(max_tries):
        sx0 = int(rng.integers(int(w * 0.14), max(int(w * 0.14) + 1, int(w * 0.86) - cw)))
        sy0 = int(rng.integers(int(h * 0.12), max(int(h * 0.12) + 1, int(h * 0.88) - ch)))
        cand = src[sy0 : sy0 + ch, sx0 : sx0 + cw]
        if cand.mean() >= 0.04:
            chunk = cand.copy()
            break
    if chunk is None:
        chunk = src[h // 2 - ch // 2 : h // 2 + ch // 2, w // 2 - cw // 2 : w // 2 + cw // 2].copy()

    accent = accents[int(rng.integers(0, len(accents)))]
    tint_strength = float(rng.uniform(0.08, 0.28))
    chunk = np.clip(
        chunk * (1.0 - tint_strength)
        + chunk.mean(axis=2, keepdims=True) * accent * (1.15 + tint_strength),
        0.0,
        1.0,
    )

    is_inverted = bool(rng.random() < invert_prob)
    if is_inverted:
        chunk = 1.0 - chunk

    if pal["mode"] == "duotone":
        shift = int(rng.integers(1, max(2, cw // 90)))
        chunk[..., 0] = np.roll(chunk[..., 0], shift, axis=1)
        chunk[..., 2] = np.roll(chunk[..., 2], -shift, axis=1)

    return chunk, accent, is_inverted


def build_stamp_image(
    chunk: np.ndarray,
    shape: str,
    accent: np.ndarray,
    is_inverted: bool,
) -> Image.Image:
    """Convert chunk array to RGBA PIL image clipped to the chosen geometric shape."""
    ch, cw, _ = chunk.shape
    rgb_u8 = np.clip(chunk * 255.0, 0, 255).astype(np.uint8)
    mask = Image.new("L", (cw, ch), 0)
    draw = ImageDraw.Draw(mask)

    if shape == "circle":
        draw.ellipse([0, 0, cw - 1, ch - 1], fill=255)
        edge_pts = None
    elif shape == "diamond":
        edge_pts = [(cw / 2, 0), (cw - 1, ch / 2), (cw / 2, ch - 1), (0, ch / 2)]
        draw.polygon(edge_pts, fill=255)
    elif shape == "octagon":
        dx = cw * 0.26
        dy = ch * 0.26
        edge_pts = [
            (dx, 0), (cw - dx, 0),
            (cw - 1, dy), (cw - 1, ch - dy),
            (cw - dx, ch - 1), (dx, ch - 1),
            (0, ch - dy), (0, dy),
        ]
        draw.polygon(edge_pts, fill=255)
    else:  # rect
        draw.rectangle([0, 0, cw - 1, ch - 1], fill=255)
        edge_pts = [(0, 0), (cw - 1, 0), (cw - 1, ch - 1), (0, ch - 1)]

    # Subtle crisp geometric border highlight
    border_col = tuple(int(np.clip(c * (255 if is_inverted else 160), 0, 255)) for c in accent)
    pil_rgb = Image.fromarray(rgb_u8, mode="RGB")
    edge_draw = ImageDraw.Draw(pil_rgb)
    if shape == "circle":
        edge_draw.ellipse([0, 0, cw - 1, ch - 1], outline=border_col, width=1)
    elif edge_pts is not None:
        edge_draw.polygon(edge_pts, outline=border_col)

    pil_rgba = pil_rgb.convert("RGBA")
    pil_rgba.putalpha(mask)
    return pil_rgba


def paste_rotated_stamp(
    canvas: Image.Image,
    stamp_rgba: Image.Image,
    cx: float,
    cy: float,
    angle_deg: float,
    flip_x: bool = False,
) -> None:
    """Paste a rotated (and optionally mirrored) RGBA stamp centered at (cx, cy)."""
    im = stamp_rgba.transpose(Image.FLIP_LEFT_RIGHT) if flip_x else stamp_rgba
    rot = im.rotate(-angle_deg, resample=Image.BICUBIC, expand=True)
    rw, rh = rot.size
    canvas.alpha_composite(rot, dest=(int(round(cx - rw / 2)), int(round(cy - rh / 2))))


# ---------------------------------------------------------------------------
# Layout modes
# ---------------------------------------------------------------------------

def apply_symmetrical_flank_stamps(
    base: np.ndarray,
    src: np.ndarray,
    rng: np.random.Generator,
    palette_name: str,
    num_stamps: int = 8,
    four_way_prob: float = 0.55,
    invert_prob: float = 0.0,
) -> np.ndarray:
    """Classic v2 2-way/4-way mirrored rectangular flank stamps."""
    out = base.copy()
    h, w, _ = out.shape

    for _ in range(num_stamps):
        cw = int(rng.integers(max(24, w // 22), max(40, w // 8)))
        ch = int(rng.integers(max(12, h // 32), max(24, h // 11)))
        chunk, accent, is_inverted = sample_chunk(src, rng, palette_name, cw, ch, invert_prob)
        ch, cw, _ = chunk.shape

        dx = int(rng.integers(int(w * 0.02), max(int(w * 0.02) + 1, int(w * 0.48) - cw)))
        dy = int(rng.integers(int(h * 0.03), max(int(h * 0.03) + 1, h - ch - int(h * 0.03))))

        positions = [(dx, dy, False, False), (w - dx - cw, dy, True, False)]
        if rng.random() < four_way_prob:
            my = h - dy - ch
            positions.extend([(dx, my, False, True), (w - dx - cw, my, True, True)])

        for px, py, flip_x, flip_y in positions:
            stamped = chunk
            if flip_x:
                stamped = stamped[:, ::-1, :]
            if flip_y:
                stamped = stamped[::-1, :, :]
            out[py : py + ch, px : px + cw] = stamped
            if py > 0:
                seam_gain = 0.65 if is_inverted else 0.35
                out[py - 1 : py, px : px + cw] = np.clip(
                    out[py - 1 : py, px : px + cw] + accent * seam_gain, 0.0, 1.0
                )

    return out


def apply_mandala_layout(
    base: np.ndarray,
    src: np.ndarray,
    rng: np.random.Generator,
    palette_name: str,
    rings: int = 3,
    symmetry: int = 12,
    shape: str = "diamond",
    spin_deg: float = 0.0,
    ring_twist_deg: float = 15.0,
    invert_prob: float = 0.0,
    fractal: bool = False,
) -> np.ndarray:
    """Arrange cloned chunks into concentric symmetrical mandala or recursive fractal rings."""
    h, w, _ = base.shape
    cx, cy = w / 2.0, h / 2.0
    max_r = min(w, h) * 0.44

    canvas = Image.fromarray(np.clip(base * 255.0, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")

    # Central hub stamp so the mandala core feels locked in place
    hub_sz = int(max(44, min(w, h) * 0.16))
    hub_chunk, hub_accent, hub_inv = sample_chunk(src, rng, palette_name, hub_sz, hub_sz, invert_prob * 0.5)
    hub_rgba = build_stamp_image(hub_chunk, shape, hub_accent, hub_inv)
    paste_rotated_stamp(canvas, hub_rgba, cx, cy, spin_deg)

    # Outer concentric rings of cloned chunks
    for r_idx in range(1, rings + 1):
        frac = r_idx / float(rings)
        radius = max_r * (0.24 + 0.76 * frac)

        # Alternate stamp density slightly on inner vs outer rings if symmetry is large
        n_fold = symmetry if r_idx > 1 or symmetry <= 8 else max(4, symmetry // 2)
        base_size = int(max(24, min(w, h) * (0.13 - 0.022 * frac)))
        aspect = float(rng.uniform(0.65, 1.35)) if shape in ("rect", "diamond") else 1.0
        cw = max(20, int(base_size * aspect))
        ch = max(20, base_size)

        chunk, accent, is_inv = sample_chunk(src, rng, palette_name, cw, ch, invert_prob)
        stamp_rgba = build_stamp_image(chunk, shape, accent, is_inv)

        phase_deg = spin_deg + (r_idx - 1) * ring_twist_deg

        # Optional smaller satellite chunk for recursive fractal mode
        if fractal:
            sub_sz = max(14, int(base_size * 0.42))
            sub_chunk, sub_accent, sub_inv = sample_chunk(src, rng, palette_name, sub_sz, sub_sz, invert_prob)
            sub_rgba = build_stamp_image(sub_chunk, shape, sub_accent, sub_inv)
            sub_radius = max(18.0, base_size * 0.78)
            sub_fold = max(4, min(8, n_fold))

        for k in range(n_fold):
            ang_deg = phase_deg + (360.0 * k / n_fold)
            ang_rad = math.radians(ang_deg)
            px = cx + math.cos(ang_rad) * radius
            py = cy + math.sin(ang_rad) * radius

            # Dihedral mirror flip on alternating petals for crisp mandala symmetry
            paste_rotated_stamp(canvas, stamp_rgba, px, py, ang_deg + 90.0, flip_x=(k % 2 == 1))

            if fractal:
                for sk in range(sub_fold):
                    sang_deg = ang_deg + (360.0 * sk / sub_fold)
                    sang_rad = math.radians(sang_deg)
                    spx = px + math.cos(sang_rad) * sub_radius
                    spy = py + math.sin(sang_rad) * sub_radius
                    paste_rotated_stamp(
                        canvas,
                        sub_rgba,
                        spx,
                        spy,
                        sang_deg + 90.0,
                        flip_x=(sk % 2 == 1),
                    )

    return np.asarray(canvas.convert("RGB"), dtype=np.float32) / 255.0


# ---------------------------------------------------------------------------
# Glitch distortion stages
# ---------------------------------------------------------------------------

def apply_band_slicing(
    img: np.ndarray,
    rng: np.random.Generator,
    palette_name: str,
    num_bands: int = 24,
    intensity: float = 1.0,
) -> np.ndarray:
    """Horizontal band tearing, offset shifting, and datamosh color-locked bars."""
    out = img.copy()
    h, w, _ = out.shape
    pal = PALETTES[palette_name]
    accents = pal["accents"]
    is_duotone = pal["mode"] == "duotone"
    max_shift = max(8, int(w * 0.055 * intensity))

    for _ in range(num_bands):
        bh = int(rng.integers(max(2, h // 180), max(6, h // 40)))
        y0 = int(rng.integers(0, max(1, h - bh)))
        shift = int(rng.integers(-max_shift, max_shift + 1))

        band = np.roll(out[y0 : y0 + bh, :, :], shift, axis=1)
        if is_duotone and rng.random() < 0.6:
            cshift = int(rng.integers(2, max(4, int(w * 0.015 * intensity))))
            band[..., 0] = np.roll(band[..., 0], cshift, axis=1)
            band[..., 2] = np.roll(band[..., 2], -cshift, axis=1)
        out[y0 : y0 + bh, :, :] = band

        if rng.random() < 0.35:
            bar_w = int(rng.integers(max(20, w // 35), max(40, w // 9)))
            bar_x = int(rng.integers(0, max(1, w - bar_w)))
            accent = accents[int(rng.integers(0, len(accents)))]
            alpha = float(rng.uniform(0.45, 0.85))
            bar_h = min(bh, max(2, int(rng.integers(2, bh + 1))))
            out[y0 : y0 + bar_h, bar_x : bar_x + bar_w, :] = (
                out[y0 : y0 + bar_h, bar_x : bar_x + bar_w, :] * (1.0 - alpha)
                + accent * alpha
            )

    return out


def apply_pixel_sort(
    img: np.ndarray,
    rng: np.random.Generator,
    num_bands: int = 8,
    low_thresh: float = 0.14,
    high_thresh: float = 0.92,
) -> np.ndarray:
    """Intermittent horizontal pixel sorting by brightness inside masked spans."""
    out = img.copy()
    h, w, _ = out.shape

    for _ in range(num_bands):
        bh = int(rng.integers(2, max(4, h // 90)))
        y0 = int(rng.integers(0, max(1, h - bh)))
        x0 = int(rng.integers(0, int(w * 0.5)))
        x1 = int(rng.integers(x0 + max(20, w // 12), w))

        for y in range(y0, min(h, y0 + bh)):
            row = out[y, x0:x1]
            lum = 0.299 * row[:, 0] + 0.587 * row[:, 1] + 0.114 * row[:, 2]
            mask = (lum > low_thresh) & (lum < high_thresh)
            if mask.sum() < 8:
                continue
            idx = np.flatnonzero(mask)
            order = np.argsort(lum[idx])
            out[y, x0 + idx] = row[idx[order]]

    return out


def apply_rgb_split(img: np.ndarray, offset_px: int = 4) -> np.ndarray:
    if offset_px <= 0:
        return img
    out = img.copy()
    out[..., 0] = np.roll(img[..., 0], offset_px, axis=1)
    out[..., 2] = np.roll(img[..., 2], -offset_px, axis=1)
    return out


def apply_scanlines(img: np.ndarray, strength: float = 0.18) -> np.ndarray:
    out = img.copy()
    out[1::2, :, :] *= (1.0 - strength)
    return out


def apply_phosphor_scanlines(
    img: np.ndarray,
    palette_name: str,
    strength: float = 0.34,
    glow_strength: float = 0.55,
    bloom_radius: float = 2.6,
) -> np.ndarray:
    """CRT phosphor glow/bloom + deeper alternating scanlines."""
    pal = PALETTES[palette_name]
    glow_tint = pal.get("glow_tint", np.ones(3, dtype=np.float32))
    pil_src = Image.fromarray(np.clip(img * 255.0, 0, 255).astype(np.uint8), mode="RGB")
    blurred = pil_src.filter(ImageFilter.GaussianBlur(radius=bloom_radius))
    bloom = (np.asarray(blurred, dtype=np.float32) / 255.0) * glow_tint * glow_strength
    out = np.clip(img + bloom, 0.0, 1.0)
    out[1::2, :, :] *= (1.0 - strength)
    out[0::2, :, :] = np.clip(out[0::2, :, :] * 1.08, 0.0, 1.0)
    return out


# ---------------------------------------------------------------------------
# Main CLI
# ---------------------------------------------------------------------------

def process_image(args: argparse.Namespace) -> Path:
    rng = np.random.default_rng(args.seed)
    pal = PALETTES[args.palette]
    src_img = Image.open(args.input).convert("RGB")
    src_raw = np.asarray(src_img, dtype=np.float32) / 255.0

    # 1. Color remap source image (used both for overlay and for sampling chunks)
    remapped = remap_palette(src_raw, args.palette)

    # Start from either void-black (rebuild) or the remapped source (overlay)
    base = np.zeros_like(remapped) if args.canvas_mode == "rebuild" else remapped.copy()

    # 2. Stamp layout
    if args.layout_mode == "glitch":
        if args.stamps > 0:
            arr = apply_symmetrical_flank_stamps(
                base,
                remapped,
                rng,
                palette_name=args.palette,
                num_stamps=args.stamps,
                invert_prob=float(np.clip(args.invert_prob, 0.0, 1.0)),
            )
        else:
            arr = base
    else:
        arr = apply_mandala_layout(
            base,
            remapped,
            rng,
            palette_name=args.palette,
            rings=max(1, args.rings),
            symmetry=max(4, args.symmetry),
            shape=args.stamp_shape,
            spin_deg=args.spin,
            ring_twist_deg=args.ring_twist,
            invert_prob=float(np.clip(args.invert_prob, 0.0, 1.0)),
            fractal=(args.layout_mode == "fractal"),
        )

    # 3. Horizontal band tearing + datamosh bars
    if args.bands > 0:
        arr = apply_band_slicing(
            arr,
            rng,
            palette_name=args.palette,
            num_bands=args.bands,
            intensity=args.intensity,
        )

    # 4. Intermittent pixel sorting
    if args.sort_bands > 0:
        arr = apply_pixel_sort(arr, rng, num_bands=args.sort_bands)

    # 5. Global RGB split (duotone palettes only)
    if pal["mode"] == "duotone":
        rgb_offset = max(0, int(round(arr.shape[1] * 0.0018 * args.intensity)))
        arr = apply_rgb_split(arr, offset_px=rgb_offset)

    # 6. Scanlines / phosphor glow
    if args.phosphor:
        arr = apply_phosphor_scanlines(arr, args.palette)
    elif args.scanlines:
        arr = apply_scanlines(arr, strength=0.18)

    out_path = Path(args.output) if args.output else Path(args.input).with_name(
        f"{Path(args.input).stem}_{args.layout_mode}_{args.palette}_v3.png"
    )
    out_img = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), mode="RGB")
    out_img.save(out_path, format="PNG")
    return out_path


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Watermark-free C64/Cyberpunk/CRT glitch & radial fractal mandala stamp builder (v3)."
    )
    p.add_argument("input", help="Path to source image (JPEG/PNG/etc.)")
    p.add_argument("-o", "--output", help="Output PNG path")
    p.add_argument(
        "--palette",
        choices=sorted(PALETTES.keys()),
        default="hybrid",
        help="Color theme remap (default: hybrid)",
    )
    p.add_argument(
        "--layout-mode",
        choices=["glitch", "mandala", "fractal"],
        default="fractal",
        help="Stamp arrangement: classic flank glitch, concentric mandala, or recursive fractal (default: fractal)",
    )
    p.add_argument(
        "--canvas-mode",
        choices=["overlay", "rebuild"],
        default="rebuild",
        help="Overlay stamps onto source, or rebuild a brand-new image on void black (default: rebuild)",
    )
    p.add_argument("--symmetry", type=int, default=12, help="N-fold radial symmetry for mandala/fractal rings (default: 12)")
    p.add_argument("--rings", type=int, default=3, help="Number of concentric stamp rings (default: 3)")
    p.add_argument(
        "--stamp-shape",
        choices=["rect", "diamond", "octagon", "circle"],
        default="diamond",
        help="Geometric mask shape for radial stamps (default: diamond)",
    )
    p.add_argument("--spin", type=float, default=0.0, help="Global rotation angle in degrees (default: 0.0)")
    p.add_argument("--ring-twist", type=float, default=15.0, help="Rotation offset added per concentric ring (default: 15.0)")
    p.add_argument("--stamps", type=int, default=8, help="Flank stamp count when --layout-mode glitch (default: 8)")
    p.add_argument(
        "--invert-prob",
        type=float,
        default=0.3,
        help="Probability (0.0–1.0) that a sampled stamp uses inverted negative colors (default: 0.3)",
    )
    p.add_argument("--bands", type=int, default=20, help="Number of horizontal torn/datamoshed bands (default: 20)")
    p.add_argument("--sort-bands", type=int, default=8, help="Number of pixel-sorted horizontal bands (default: 8)")
    p.add_argument("--intensity", type=float, default=1.0, help="Shift & RGB split multiplier (default: 1.0)")
    p.add_argument("--scanlines", action="store_true", help="Add subtle alternating CRT scanlines")
    p.add_argument(
        "--phosphor",
        action="store_true",
        help="Add glowing CRT phosphor bloom + deeper scanlines",
    )
    p.add_argument("--seed", type=int, default=None, help="Random seed for reproducible runs")
    return p.parse_args()


if __name__ == "__main__":
    output = process_image(parse_args())
    print(f"Saved watermark-free v3 glitch mandala PNG -> {output}")
