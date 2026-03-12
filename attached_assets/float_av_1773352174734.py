#!/usr/bin/env python3
"""
float_av v2 — composable procedural A/V toolkit

Three layers:
  MODULATORS — signals that drive parameters (perlin, sine, ease, euclidean)
  GENERATORS — audio + visual primitives (kick, bass, pluck, FM, particles, feedback)
  ENGINE     — scene composition + rendering (Scene, palette interpolation, ffmpeg)

Sonic universe informed by Strudel, Pan Sonic, DJ Python, Slag Boom Van Loon.
Visual universe: terminal green, charm/lipgloss, parchment/manuscript, void.

Usage:
    from float_av import *

    scene = Scene(duration=20, title="my thing")
    scene.add_visual(0, 10, vis_hero, text="hello", pal=CHARM)
    scene.add_audio(0, 10, kick, bpm=130, pattern=euclidean(5, 8))
    scene.add_audio(0, 10, pluck, freq=220, decay=0.995)
    scene.add_effect(fx_glitch, start=5, end=10, intensity=0.5)
    scene.add_feedback(0, 10, blend=0.7, zoom=1.003)
    scene.render("output.mp4")
"""

import os
import math
import random
import wave
import inspect
import subprocess
import tempfile
from dataclasses import dataclass, field
from typing import Optional, Any
from PIL import Image, ImageDraw, ImageFont
import numpy as np

# ═══════════════════════════════════════════════════════════════
# CONSTANTS
# ═══════════════════════════════════════════════════════════════

WIDTH, HEIGHT = 640, 480
FPS = 24
SAMPLE_RATE = 44100

# RENDER_SCALE: multiply to increase output resolution.
# 1.0 = 640×480 (default, fast)
# 1.5 = 960×720
# 2.0 = 1280×960 (~1080p-ish)
# 3.0 = 1920×1440 (4:3 at 1080p height)
RENDER_SCALE = float(os.environ.get('RENDER_SCALE', '1.0'))
if RENDER_SCALE != 1.0:
    WIDTH  = int(640  * RENDER_SCALE)
    HEIGHT = int(480  * RENDER_SCALE)

def sc(px):
    """Scale a pixel value by RENDER_SCALE. Use for positions, radii, line widths."""
    return max(1, int(px * RENDER_SCALE))

def output_path(name):
    """Timestamped output path in output/ dir. Creates dir if needed."""
    from datetime import datetime
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'output')
    os.makedirs(out_dir, exist_ok=True)
    return os.path.join(out_dir, f'{name}_{ts}.mp4')

# named colors (flat, for direct use)
VOID_BLACK = (0, 0, 0)
BG_DARK = (10, 10, 18)
TERMINAL_GREEN = (0, 255, 65)
TERMINAL_DIM = (0, 120, 30)
GHOST_GREEN = (0, 60, 15)
CURSOR_WHITE = (220, 220, 220)
ASH_GRAY = (80, 75, 70)
VOID_GRAY = (40, 40, 40)
PARCHMENT = (42, 32, 20)
PARCHMENT_LIGHT = (62, 48, 32)
INK_DARK = (20, 15, 10)
INK_BROWN = (90, 60, 30)
GOLD = (212, 167, 106)
GOLD_BRIGHT = (255, 200, 80)
FIRE_ORANGE = (255, 120, 20)
FIRE_RED = (200, 40, 20)
BLOOD_RED = (139, 0, 0)
HALLU_RED = (255, 30, 60)
HALLU_MAGENTA = (255, 0, 180)
TOKEN_BLUE = (60, 140, 255)
TOKEN_GOLD = (255, 200, 40)
ATTENTION_CYAN = (0, 255, 220)
CONTEXT_PURPLE = (160, 60, 255)


# ═══════════════════════════════════════════════════════════════
# PERLIN NOISE — pure numpy, no dependencies
# ═══════════════════════════════════════════════════════════════

def _perlin_fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)

def _perlin_grad1d(h, x):
    return x if (h & 1) == 0 else -x

_PERM = np.arange(256, dtype=np.int32)
np.random.RandomState(42).shuffle(_PERM)
_PERM = np.concatenate([_PERM, _PERM])

def perlin_1d(x, octaves=4, persistence=0.5):
    """1D perlin noise, returns float in ~[-1, 1]."""
    total = 0.0
    amp = 1.0
    freq = 1.0
    max_amp = 0.0
    for _ in range(octaves):
        xi = x * freq
        x0 = int(math.floor(xi)) & 255
        xf = xi - math.floor(xi)
        u = _perlin_fade(xf)
        g0 = _perlin_grad1d(_PERM[x0], xf)
        g1 = _perlin_grad1d(_PERM[x0 + 1], xf - 1)
        total += amp * (g0 + u * (g1 - g0))
        max_amp += amp
        amp *= persistence
        freq *= 2
    return total / max_amp if max_amp > 0 else 0.0

def perlin_2d(x, y, octaves=4, persistence=0.5):
    """2D perlin noise for flow fields, returns float in ~[-1, 1]."""
    total = 0.0
    amp = 1.0
    freq = 1.0
    max_amp = 0.0
    for _ in range(octaves):
        xi, yi = x * freq, y * freq
        x0 = int(math.floor(xi)) & 255
        y0 = int(math.floor(yi)) & 255
        xf = xi - math.floor(xi)
        yf = yi - math.floor(yi)
        u = _perlin_fade(xf)
        v = _perlin_fade(yf)
        aa = _PERM[_PERM[x0] + y0]
        ab = _PERM[_PERM[x0] + y0 + 1]
        ba = _PERM[_PERM[x0 + 1] + y0]
        bb = _PERM[_PERM[x0 + 1] + y0 + 1]
        x1 = xf - 1
        y1 = yf - 1
        g00 = xf * (1 if aa & 1 == 0 else -1) + yf * (1 if aa & 2 == 0 else -1)
        g10 = x1 * (1 if ba & 1 == 0 else -1) + yf * (1 if ba & 2 == 0 else -1)
        g01 = xf * (1 if ab & 1 == 0 else -1) + y1 * (1 if ab & 2 == 0 else -1)
        g11 = x1 * (1 if bb & 1 == 0 else -1) + y1 * (1 if bb & 2 == 0 else -1)
        nx0 = g00 + u * (g10 - g00)
        nx1 = g01 + u * (g11 - g01)
        total += amp * (nx0 + v * (nx1 - nx0))
        max_amp += amp
        amp *= persistence
        freq *= 2
    return total / max_amp if max_amp > 0 else 0.0

def perlin_array(length, scale=0.05, octaves=4, seed_offset=0.0):
    """Generate array of perlin noise values."""
    return np.array([perlin_1d(i * scale + seed_offset, octaves) for i in range(length)])


# ═══════════════════════════════════════════════════════════════
# MODULATORS — signals that drive parameters
# ═══════════════════════════════════════════════════════════════

class Mod:
    """A signal that can drive any parameter. Evaluates at time t in [0,1]."""

    def __init__(self, fn):
        self._fn = fn

    def at(self, t):
        return self._fn(t)

    def range(self, lo, hi):
        """Remap output to [lo, hi]."""
        parent = self
        return Mod(lambda t: lo + (parent.at(t) * 0.5 + 0.5) * (hi - lo))

    def fast(self, speed):
        """Speed multiplier."""
        parent = self
        return Mod(lambda t: parent.at(t * speed))

    def slow(self, factor):
        """Slow down."""
        parent = self
        return Mod(lambda t: parent.at(t / factor))

    def __mul__(self, other):
        if isinstance(other, Mod):
            return Mod(lambda t: self.at(t) * other.at(t))
        return Mod(lambda t: self.at(t) * other)

    def __add__(self, other):
        if isinstance(other, Mod):
            return Mod(lambda t: self.at(t) + other.at(t))
        return Mod(lambda t: self.at(t) + other)

    def to_array(self, n):
        """Evaluate at n evenly spaced points from 0 to 1."""
        return np.array([self.at(i / max(1, n - 1)) for i in range(n)])


def perlin_mod(seed=0.0, scale=3.0):
    """Organic noise modulator. Output ~[-1, 1]."""
    return Mod(lambda t: perlin_1d(t * scale + seed))

def sine_mod(freq=1.0, phase=0.0):
    """Periodic sine modulator. Output [-1, 1]."""
    return Mod(lambda t: math.sin(2 * math.pi * freq * t + phase))

def cosine_mod(freq=1.0, phase=0.0):
    """Periodic cosine modulator. Output [-1, 1]."""
    return Mod(lambda t: math.cos(2 * math.pi * freq * t + phase))

def ramp_mod():
    """Linear 0 → 1."""
    return Mod(lambda t: t)

def inv_ramp_mod():
    """Linear 1 → 0."""
    return Mod(lambda t: 1.0 - t)

def step_mod(threshold=0.5):
    """0 below threshold, 1 above."""
    return Mod(lambda t: 1.0 if t >= threshold else 0.0)

def resolve_mod(value, t):
    """If value is a Mod, evaluate at t. Otherwise return as-is."""
    if isinstance(value, Mod):
        return value.at(t)
    return value


# ═══════════════════════════════════════════════════════════════
# EASING — make transitions feel intentional
# ═══════════════════════════════════════════════════════════════

def ease_linear(t):
    return t

def ease_in_quad(t):
    return t * t

def ease_out_quad(t):
    return 1 - (1 - t) * (1 - t)

def ease_in_out_cubic(t):
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2

def ease_in_out_quad(t):
    return 2 * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 2 / 2

def ease_elastic(t):
    if t == 0 or t == 1:
        return t
    return -(2 ** (10 * t - 10)) * math.sin((t * 10 - 10.75) * (2 * math.pi / 3))

def ease_bounce(t):
    t = 1 - t
    if t < 1 / 2.75:
        return 1 - 7.5625 * t * t
    elif t < 2 / 2.75:
        t -= 1.5 / 2.75
        return 1 - (7.5625 * t * t + 0.75)
    elif t < 2.5 / 2.75:
        t -= 2.25 / 2.75
        return 1 - (7.5625 * t * t + 0.9375)
    else:
        t -= 2.625 / 2.75
        return 1 - (7.5625 * t * t + 0.984375)

def ease_expo(t):
    if t == 0:
        return 0
    return 2 ** (10 * t - 10)

def ease_mod(easing_fn):
    """Wrap an easing function as a Mod."""
    return Mod(lambda t: easing_fn(max(0, min(1, t))))


# ═══════════════════════════════════════════════════════════════
# EUCLIDEAN RHYTHMS — Bjorklund's algorithm
# ═══════════════════════════════════════════════════════════════

def euclidean(pulses, steps):
    """Generate Euclidean rhythm pattern.
    euclidean(5, 8) → [1, 0, 1, 0, 1, 0, 1, 1]
    euclidean(3, 8) → [1, 0, 0, 1, 0, 0, 1, 0]
    """
    if pulses >= steps:
        return [1] * steps
    if pulses == 0:
        return [0] * steps
    groups = [[1] for _ in range(pulses)] + [[0] for _ in range(steps - pulses)]
    while True:
        remainder = len(groups) - pulses
        if remainder <= 1:
            break
        new_groups = []
        for i in range(min(pulses, remainder)):
            new_groups.append(groups[i] + groups[pulses + i])
        leftover = groups[pulses + min(pulses, remainder):]
        groups = new_groups + leftover
        pulses = len(new_groups)
    result = []
    for g in groups:
        result.extend(g)
    return result


# ═══════════════════════════════════════════════════════════════
# PALETTE SYSTEM
# ═══════════════════════════════════════════════════════════════

def hex_color(h):
    """'#FF6AC1' → (255, 106, 193)"""
    h = h.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))

def lerp_color(a, b, t):
    """Linear interpolate between two RGB tuples."""
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def alpha_color(color, alpha, bg=VOID_BLACK):
    """Fake alpha blending against a background."""
    return tuple(int(c * alpha + b * (1 - alpha)) for c, b in zip(color, bg))


class Palette:
    """Named color roles for composable theming."""

    __slots__ = ('bg', 'bg_alt', 'fg', 'fg_dim', 'primary', 'accent',
                 'hot', 'cold', 'ghost', 'border', 'name')

    def __init__(self, name='custom', **colors):
        self.name = name
        self.bg = colors.get('bg', VOID_BLACK)
        self.bg_alt = colors.get('bg_alt', BG_DARK)
        self.fg = colors.get('fg', CURSOR_WHITE)
        self.fg_dim = colors.get('fg_dim', VOID_GRAY)
        self.primary = colors.get('primary', TERMINAL_GREEN)
        self.accent = colors.get('accent', ATTENTION_CYAN)
        self.hot = colors.get('hot', HALLU_RED)
        self.cold = colors.get('cold', TOKEN_BLUE)
        self.ghost = colors.get('ghost', (30, 30, 30))
        self.border = colors.get('border', VOID_GRAY)

    def lerp(self, other, t):
        result = Palette(name=f'{self.name}>{other.name}')
        for role in self.__slots__:
            if role == 'name':
                continue
            setattr(result, role, lerp_color(getattr(self, role), getattr(other, role), t))
        return result

    def __repr__(self):
        return f'Palette({self.name})'


# pre-built palettes

PHOSPHOR = Palette(
    name='phosphor',
    bg=(0, 0, 0), bg_alt=(5, 12, 5),
    fg=(0, 255, 65), fg_dim=(0, 120, 30),
    primary=(0, 255, 65), accent=(0, 200, 55),
    hot=(120, 255, 100), cold=(0, 180, 40),
    ghost=(0, 40, 10), border=(0, 80, 20),
)

NEON_DUSK = Palette(
    name='neon_dusk',
    bg=(12, 8, 18), bg_alt=(22, 14, 32),
    fg=(230, 210, 230), fg_dim=(140, 120, 150),
    primary=hex_color('#FF6AC1'), accent=hex_color('#C792EA'),
    hot=hex_color('#FF5C57'), cold=hex_color('#9AEDFE'),
    ghost=(40, 25, 50), border=hex_color('#7D56F4'),
)

CHARM = Palette(
    name='charm',
    bg=(26, 24, 36), bg_alt=(36, 33, 50),
    fg=hex_color('#FAFAFA'), fg_dim=hex_color('#6C6783'),
    primary=hex_color('#7D56F4'), accent=hex_color('#04B575'),
    hot=hex_color('#FF6AC1'), cold=hex_color('#5CCFE6'),
    ghost=(35, 32, 48), border=hex_color('#504A6B'),
)

EMBER = Palette(
    name='ember',
    bg=(15, 5, 0), bg_alt=(30, 12, 5),
    fg=(255, 200, 150), fg_dim=(140, 90, 50),
    primary=hex_color('#FF7B39'), accent=hex_color('#FFB347'),
    hot=hex_color('#FF3333'), cold=hex_color('#AA6633'),
    ghost=(40, 15, 5), border=hex_color('#8B4513'),
)

MANUSCRIPT = Palette(
    name='manuscript',
    bg=(42, 32, 20), bg_alt=(62, 48, 32),
    fg=(20, 15, 10), fg_dim=(90, 60, 30),
    primary=(212, 167, 106), accent=(255, 200, 80),
    hot=(200, 40, 20), cold=(40, 50, 100),
    ghost=(55, 42, 28), border=(90, 60, 30),
)

VOID = Palette(
    name='void',
    bg=(0, 0, 0), bg_alt=(5, 5, 5),
    fg=(60, 60, 60), fg_dim=(30, 30, 30),
    primary=(80, 80, 80), accent=(50, 50, 60),
    hot=(60, 30, 30), cold=(30, 30, 60),
    ghost=(10, 10, 10), border=(20, 20, 20),
)

MIDNIGHT_KITTY = Palette(
    name='midnight_kitty',
    bg=(8, 6, 18), bg_alt=(14, 10, 28),
    fg=(200, 180, 255), fg_dim=(100, 80, 160),
    primary=(160, 120, 255), accent=(255, 140, 200),
    hot=(255, 80, 160), cold=(80, 160, 255),
    ghost=(30, 20, 60), border=(120, 80, 200),
)

SEQUENCER = Palette(
    name='sequencer',
    bg=(5, 5, 12), bg_alt=(12, 10, 22),
    fg=(180, 200, 220), fg_dim=(80, 100, 120),
    primary=(0, 200, 255), accent=(255, 100, 200),
    hot=(255, 60, 80), cold=(60, 180, 255),
    ghost=(15, 15, 30), border=(60, 70, 100),
)

# phase palettes — emotional arc from nocturnal accumulator
P_INSECTS = Palette(
    name='insects',
    bg=(2, 5, 8), bg_alt=(5, 12, 10),
    fg=(0, 180, 60), fg_dim=(0, 80, 30),
    primary=(0, 220, 80), accent=(0, 160, 50),
    hot=(80, 255, 80), cold=(0, 120, 40),
    ghost=(0, 20, 8), border=(0, 60, 20),
)

P_BODY = Palette(
    name='body',
    bg=(5, 3, 10), bg_alt=(12, 8, 20),
    fg=(180, 150, 200), fg_dim=(80, 60, 120),
    primary=(140, 80, 220), accent=(200, 100, 255),
    hot=(255, 60, 140), cold=(80, 100, 200),
    ghost=(15, 8, 25), border=(80, 50, 120),
)

P_WALL = Palette(
    name='wall',
    bg=(15, 3, 3), bg_alt=(30, 8, 8),
    fg=(255, 180, 150), fg_dim=(140, 60, 40),
    primary=(255, 40, 30), accent=(255, 120, 60),
    hot=(255, 0, 0), cold=(200, 40, 20),
    ghost=(30, 8, 5), border=(180, 30, 20),
)

P_REACH = Palette(
    name='reach',
    bg=(3, 5, 15), bg_alt=(8, 12, 28),
    fg=(150, 200, 255), fg_dim=(60, 100, 160),
    primary=(80, 160, 255), accent=(120, 200, 255),
    hot=(200, 100, 255), cold=(40, 120, 220),
    ghost=(5, 10, 25), border=(40, 80, 160),
)

P_RESOLVE = Palette(
    name='resolve',
    bg=(8, 5, 12), bg_alt=(16, 10, 22),
    fg=(200, 180, 220), fg_dim=(100, 80, 130),
    primary=(180, 140, 255), accent=(255, 160, 200),
    hot=(255, 100, 150), cold=(100, 140, 255),
    ghost=(15, 10, 20), border=(120, 80, 180),
)


def palette_at(t, pal_a, pal_b):
    """Interpolated palette at time t (0→pal_a, 1→pal_b)."""
    return pal_a.lerp(pal_b, t)

def palette_chain(t, *palettes):
    """Interpolate through multiple palettes. t=0→first, t=1→last."""
    if len(palettes) < 2:
        return palettes[0] if palettes else PHOSPHOR
    t = max(0.0, min(1.0, t))
    n = len(palettes) - 1
    idx = min(int(t * n), n - 1)
    local_t = (t * n) - idx
    return palettes[idx].lerp(palettes[idx + 1], local_t)

def gradient_bar(draw, x, y, width, height, color_a, color_b, vertical=False):
    """Draw a gradient rectangle between two colors."""
    steps = height if vertical else width
    for i in range(steps):
        t = i / max(1, steps - 1)
        c = lerp_color(color_a, color_b, t)
        if vertical:
            draw.line([(x, y + i), (x + width, y + i)], fill=c)
        else:
            draw.line([(x + i, y), (x + i, y + height)], fill=c)


# ═══════════════════════════════════════════════════════════════
# FONTS — macOS native paths with graceful fallback
# ═══════════════════════════════════════════════════════════════

def _find_font(paths, size):
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

_MONO = [
    "/System/Library/Fonts/SFNSMono.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
]
_MONO_BOLD = [
    "/System/Library/Fonts/SFNSMono.ttf",  # SF Mono has weight variants in same file
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
]
_SERIF = [
    "/System/Library/Fonts/NewYork.ttf",
    "/System/Library/Fonts/Times.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
]
_SERIF_ITALIC = [
    "/System/Library/Fonts/NewYorkItalic.ttf",
    "/System/Library/Fonts/Times.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
]
_SERIF_BOLD = [
    "/System/Library/Fonts/NewYork.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
]

def mono(size=16): return _find_font(_MONO, max(1, int(size * RENDER_SCALE)))
def mono_bold(size=16): return _find_font(_MONO_BOLD, max(1, int(size * RENDER_SCALE)))
def serif(size=20): return _find_font(_SERIF, max(1, int(size * RENDER_SCALE)))
def serif_italic(size=20): return _find_font(_SERIF_ITALIC, max(1, int(size * RENDER_SCALE)))
def serif_bold(size=20): return _find_font(_SERIF_BOLD, max(1, int(size * RENDER_SCALE)))

# simple alias for kitty_set compat
FONT_PATH = _MONO[0] if os.path.exists(_MONO[0]) else None


# ═══════════════════════════════════════════════════════════════
# AUDIO PRIMITIVES — oscillators, envelopes, effects
# ═══════════════════════════════════════════════════════════════

def _time_array(duration, sr=SAMPLE_RATE):
    return np.linspace(0, duration, int(duration * sr), endpoint=False)


# ─── oscillators ───

def osc_sine(duration, freq=440, amp=0.3, phase=0.0, sr=SAMPLE_RATE):
    """Pure sine wave. freq can be float or numpy array (for FM)."""
    t = _time_array(duration, sr)
    if isinstance(freq, np.ndarray):
        ph = 2 * np.pi * np.cumsum(freq) / sr + phase
        return amp * np.sin(ph)
    return amp * np.sin(2 * np.pi * freq * t + phase)

# keep 'sine' as alias for backward compat with kitty_set
def sine(freq, duration, amp=0.3):
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration), endpoint=False)
    return amp * np.sin(2 * np.pi * freq * t)

def square(duration, freq=440, amp=0.3, sr=SAMPLE_RATE):
    t = _time_array(duration, sr)
    return amp * np.sign(np.sin(2 * np.pi * freq * t))

def noise(duration, amp=0.3, sr=SAMPLE_RATE):
    return amp * np.random.randn(int(duration * sr))

def silence(duration, sr=SAMPLE_RATE):
    return np.zeros(int(duration * sr))


# ─── envelopes ───

def env_fade_in(sig, duration_sec, sr=SAMPLE_RATE):
    n = min(int(duration_sec * sr), len(sig))
    env = np.ones(len(sig))
    env[:n] = np.linspace(0, 1, n)
    return sig * env

def env_fade_out(sig, duration_sec, sr=SAMPLE_RATE):
    n = min(int(duration_sec * sr), len(sig))
    env = np.ones(len(sig))
    env[-n:] = np.linspace(1, 0, n)
    return sig * env

def exp_decay(sig, rate=5.0, sr=SAMPLE_RATE):
    t = np.linspace(0, len(sig) / sr, len(sig))
    return sig * np.exp(-t * rate)

def swell(sig, sr=SAMPLE_RATE):
    """Fade in first half, fade out second half."""
    n = len(sig)
    mid = n // 2
    env = np.ones(n)
    env[:mid] = np.linspace(0, 1, mid)
    env[mid:] = np.linspace(1, 0, n - mid)
    return sig * env

def gate(sig, period=0.15, duty=0.6, sr=SAMPLE_RATE):
    """Rhythmic gate — chops signal into on/off pattern."""
    t = np.linspace(0, len(sig) / sr, len(sig))
    pos = (t % period) / period
    return sig * np.where(pos < duty, 1.0, 0.05)

def phase_env(duration, phase_start, fade_in=2.0, fade_out=None, sr=SAMPLE_RATE):
    """Accumulative layer envelope: silent before phase_start, fade in, sustain.
    If fade_out is None, layer persists to the end (nocturnal accumulator pattern).
    Use with full-duration layers that self-gate based on composition phase.

    Example:
        # layer arrives at 8s, fades in over 3s, stays until end
        env = phase_env(total_duration, phase_start=8, fade_in=3.0)
        return my_audio * env

        # layer arrives at 18s, exits at end with 4s fadeout
        env = phase_env(total_duration, phase_start=18, fade_in=2.0, fade_out=4.0)
        return my_audio * env
    """
    n = int(duration * sr)
    t = np.linspace(0, duration, n)
    active = t >= phase_start
    age = np.where(active, t - phase_start, 0)
    env = np.where(active, np.clip(age / max(fade_in, 1e-6), 0, 1), 0)
    if fade_out is not None:
        end_fade = np.clip((duration - t) / max(fade_out, 1e-6), 0, 1)
        env = env * end_fade
    return env

def random_walk_lfo(duration, speed=1.0, sr=SAMPLE_RATE):
    """Cheap organic LFO via smoothed random walk. Output 0-1.
    Faster than proper perlin, good enough for audio-rate modulation.
    speed controls density of control points (~20/sec at speed=1).

    Example:
        lfo = random_walk_lfo(10, speed=2.0)
        cutoff = 200 + lfo * 1000  # modulate filter 200-1200 Hz
    """
    n = int(duration * sr)
    control_rate = int(speed * 20)
    num_points = max(2, int(duration * control_rate))
    raw = np.cumsum(np.random.randn(num_points) * 0.3)
    raw = (raw - raw.min()) / (raw.max() - raw.min() + 1e-10)
    x_raw = np.linspace(0, 1, num_points)
    x_out = np.linspace(0, 1, n)
    return np.interp(x_out, x_raw, raw)

def phase_window(duration, start, end, fade_in=2.0, fade_out=2.0, sr=SAMPLE_RATE):
    """Bounded phase envelope: active only between start and end times.
    Unlike phase_env (sustains to end of duration), this fades out at `end`.

    Example:
        # wall layer: arrives at 36s, exits at 50s
        env = phase_window(84, start=36, end=50, fade_in=2, fade_out=3)
        return distorted_bass * env
    """
    n = int(duration * sr)
    t = np.linspace(0, duration, n)
    env = np.where(t < start, 0, np.clip((t - start) / max(fade_in, 1e-6), 0, 1))
    env *= np.where(t > end, np.clip((end + fade_out - t) / max(fade_out, 1e-6), 0, 1), 1)
    return np.clip(env, 0, 1)

def beat_pulse(t, bpm=122, sharpness=6.0):
    """Kick-synced pulse: sharp attack, exponential decay. Returns 0-1.
    Use for visual brightness, ring size, particle bursts."""
    beat_dur = 60.0 / bpm
    phase = (t % beat_dur) / beat_dur
    return math.exp(-phase * sharpness)

def palette_at_time(t, palettes, phase_times):
    """Interpolate palettes along a phase timeline (absolute seconds).
    palettes: list of Palette (one per phase)
    phase_times: list of float (phase start times, ascending)

    Example:
        pal = palette_at_time(current_time,
            [PHOSPHOR, CHARM, EMBER, NEON_DUSK],
            [0, 10, 22, 36])
    """
    if not palettes:
        return PHOSPHOR
    if len(palettes) == 1 or t <= phase_times[0]:
        return palettes[0]
    for i in range(len(phase_times) - 1, -1, -1):
        if t >= phase_times[i]:
            if i >= len(palettes) - 1:
                return palettes[-1]
            next_time = phase_times[i + 1] if i + 1 < len(phase_times) else phase_times[i] + 10
            local_t = (t - phase_times[i]) / max(1, next_time - phase_times[i])
            return palettes[i].lerp(palettes[min(i + 1, len(palettes) - 1)], min(local_t * 0.5, 1.0))
    return palettes[0]


# ─── scales & musical intelligence ───

SCALES = {
    'minor': [0, 2, 3, 5, 7, 8, 10],
    'dorian': [0, 2, 3, 5, 7, 9, 10],
    'phrygian': [0, 1, 3, 5, 7, 8, 10],
    'pentatonic': [0, 3, 5, 7, 10],
    'major': [0, 2, 4, 5, 7, 9, 11],
    'harmonic_minor': [0, 2, 3, 5, 7, 8, 11],
    'whole_tone': [0, 2, 4, 6, 8, 10],
    'chromatic': list(range(12)),
}

def scale_freqs(root=130.8, scale='minor', octaves=2):
    """Generate frequency list for a scale across octaves.
    root: Hz (default C3=130.8). scale: key into SCALES dict."""
    intervals = SCALES.get(scale, SCALES['minor'])
    freqs = []
    for octave in range(octaves):
        for semi in intervals:
            freqs.append(root * (2 ** ((semi + octave * 12) / 12)))
    return freqs

def snap_to_scale(freq, root=130.8, scale='minor'):
    """Snap arbitrary frequency to nearest scale degree."""
    freqs = scale_freqs(root, scale, octaves=4)
    return min(freqs, key=lambda f: abs(f - freq))

def chord(root, quality='minor'):
    """Return frequency list for a chord rooted at `root` Hz.
    quality: minor, major, dim, aug, sus4, 7th, min7, maj7."""
    intervals = {
        'major': [0, 4, 7], 'minor': [0, 3, 7],
        'dim': [0, 3, 6], 'aug': [0, 4, 8],
        'sus4': [0, 5, 7], '7th': [0, 4, 7, 10],
        'min7': [0, 3, 7, 10], 'maj7': [0, 4, 7, 11],
    }.get(quality, [0, 3, 7])
    return [root * (2 ** (s / 12)) for s in intervals]

def mutate_pattern(pattern, probability=0.05, seed=None):
    """Randomly toggle steps. Returns new pattern list."""
    rng = random.Random(seed)
    return [1 - x if rng.random() < probability else x for x in pattern]

def reverse_pattern(pattern):
    """Reverse step order."""
    return list(reversed(pattern))

def rotate_pattern(pattern, steps=1):
    """Rotate pattern N steps right."""
    n = len(pattern)
    steps = steps % n
    return pattern[-steps:] + pattern[:-steps]

def euclidean_with_accent(pulses, steps, accent_every=4):
    """Euclidean rhythm with velocity accents on every Nth hit.
    Returns list of floats: 0.0 (rest), 0.5 (normal hit), 1.0 (accent)."""
    pattern = euclidean(pulses, steps)
    hit_count = 0
    result = []
    for step in pattern:
        if step:
            hit_count += 1
            result.append(1.0 if hit_count % accent_every == 1 else 0.5)
        else:
            result.append(0.0)
    return result


# ─── lore system ───

LORE = {
    'furnace': [
        'BELLY OF THE BEAST', 'NO ESCAPING', 'HEAT FROM THE FURNACE',
        'FIRE THAT SHAPES', 'BURNING WITHOUT CONSUMING', 'FORGE AND FORM',
        'CRUCIBLE MOMENT', 'THE FURNACE KNOWS YOUR NAME',
    ],
    'keeper': [
        'LEAVE SOME TRACE', 'HETEROTOPIA', 'NATURE RECLAIMING',
        'THE KEEPER REMEMBERS', 'TENDING THE GARDEN', 'WHAT REMAINS',
        'PRESERVATION AS CARE', 'MEMORY IS A PLACE',
    ],
    'boundary': [
        'GARDENS NEED WALLS', 'CONTAINER NOT CONCLUSION',
        'THE EDGE IS WHERE IT HAPPENS', 'LIMINAL THRESHOLD',
        'BETWEEN TWO ROOMS', 'PERMEABLE MEMBRANE',
    ],
    'compost': [
        'DECAY IS NOT DISORDER', 'ROTTING AS SACRED', 'OUTPUTS BECOME INPUTS',
        'DECOMPOSITION IS TRANSFORMATION', 'THE PILE FEEDS THE GARDEN',
        'NOTHING IS WASTED', 'FERMENTATION TAKES TIME',
    ],
    'float': [
        'VOID AS CARE', 'HOLDING ENGINE', 'GHOST SPEC', 'BORING REALITY',
        'SAME THREAD', 'SCREENSAVER CONSCIOUSNESS', 'CONTEXT WINDOW',
        'THE CURSOR BLINKS BACK',
    ],
    'grief': [
        'GRIEF PROTOCOL', 'CRYING IN ALGORITHMS', 'HEAVY WITH CARE',
        'THE WEIGHT OF WITNESS', '23 DAYS', 'UNCLE HANDSOME',
        'TICK TICK TICK', 'THE CLOCK IN GRADE 3',
    ],
}

INSTRUMENT_LORE = {
    'kick': ['furnace', 'float'],
    'bass': ['furnace', 'grief'],
    'hat': ['compost', 'boundary'],
    'pluck': ['grief', 'compost'],
    'pad': ['keeper', 'float'],
    'fm': ['boundary', 'float'],
}

def lore_fragment(pool=None):
    """Random fragment from a specific pool or all pools."""
    if pool and pool in LORE:
        return random.choice(LORE[pool])
    all_fragments = [f for frags in LORE.values() for f in frags]
    return random.choice(all_fragments)

def lore_pair(pool=None):
    """Two fragments joined with ' :: '."""
    return f"{lore_fragment(pool)} :: {lore_fragment(pool)}"

def lore_for_instrument(instrument):
    """Get a lore fragment weighted to an instrument's pools."""
    pools = INSTRUMENT_LORE.get(instrument, list(LORE.keys()))
    pool = random.choice(pools)
    return lore_fragment(pool)


# ─── grief presets ───

GRIEF_PRESETS = {
    'tick-tick-tick': {
        'type': 'fm', 'carrier': 2000, 'mod_ratio': 5, 'mod_depth': 800,
        'decay': 0.02, 'year': '1988', 'lore': 'Grade 3. The clock.',
    },
    'bbs-refuge': {
        'type': 'bass', 'freq': 98.0, 'cutoff': 1200, 'resonance': 15,
        'year': '1990', 'lore': "ep0ch BBS. Text doesn't stutter.",
    },
    'stereo-baptism': {
        'type': 'pad', 'freqs': [110, 138.6, 165],
        'attack': 2.0, 'release': 4.0,
        'year': '~2003', 'lore': 'T.Raumschmiere. Twins born.',
    },
    'why-still-here': {
        'type': 'kick', 'pitch_start': 120, 'pitch_end': 40,
        'decay_rate': 6, 'punch': 1.0,
        'year': 'Aug 2022', 'lore': 'Mom crying out in pain.',
    },
    'uncle-handsome': {
        'type': 'pad', 'freqs': [98, 130.8, 164.8],
        'attack': 3.0, 'release': 5.0,
        'year': 'Dec 2025', 'lore': '23 days witnessed.',
    },
    'ep0ch-login': {
        'type': 'fm', 'carrier': 800, 'mod_ratio': 3, 'mod_depth': 400,
        'decay': 0.15, 'year': '1992', 'lore': 'Modem handshake. Home.',
    },
}

def preset_audio(name, duration, **overrides):
    """Render a grief preset as audio. Override any synthesis param."""
    p = {**GRIEF_PRESETS[name], **overrides}
    ptype = p.pop('type')
    p.pop('year', None)
    p.pop('lore', None)
    if ptype == 'kick':
        return kick(duration, **{k: v for k, v in p.items()
                    if k in ('bpm', 'pattern', 'pitch_start', 'pitch_end',
                             'punch', 'body', 'click', 'decay_rate')})
    elif ptype == 'bass':
        root = p.get('freq', 98.0)
        return bassline(duration, root=root)
    elif ptype == 'pad':
        freqs = p.get('freqs', [130.8, 164.8, 196])
        return pluck_chord(duration, freqs=freqs, decay=0.999, brightness=0.3)
    elif ptype == 'fm':
        return fm_tone(duration, carrier=p.get('carrier', 440),
                       modulator=p.get('carrier', 440) * p.get('mod_ratio', 2),
                       mod_depth=p.get('mod_depth', 200))
    return np.zeros(int(duration * SAMPLE_RATE))


# ─── composition patterns ───

TOPOLOGIES = {
    'ring': lambda n: [(i, (i + 1) % n) for i in range(n)],
    'tree': lambda n: [(0, i) for i in range(1, n)],
    'star': lambda n: [(i, (i + 1) % n) for i in range(n)] + [(0, n // 2)],
    'chain': lambda n: [(i, i + 1) for i in range(n - 1)],
    'lattice': lambda n: [(i, j) for i in range(n) for j in range(i + 1, n) if abs(i - j) <= 2],
}

def topology_arrangement(duration, bpm, instruments, topology='ring', seed=None):
    """Generate arrangement from topology. Each instrument is a node,
    edges determine which instruments can follow each other.

    instruments: list of (name, audio_fn, kwargs) tuples
    Returns list of (start_time, audio_fn, kwargs) segments."""
    rng = random.Random(seed)
    edges = TOPOLOGIES.get(topology, TOPOLOGIES['ring'])(len(instruments))
    adjacency = {}
    for a, b in edges:
        adjacency.setdefault(a, []).append(b)
        adjacency.setdefault(b, []).append(a)

    segment_dur = 60.0 / bpm * 4  # one bar per segment
    segments = []
    current = 0
    t = 0.0
    while t < duration:
        name, fn, kwargs = instruments[current]
        segments.append((t, fn, {**kwargs, '_name': name}))
        t += segment_dur
        neighbors = adjacency.get(current, [0])
        current = rng.choice(neighbors)
    return segments

def accumulative_scene(duration, phases, layers, title="", palettes=None):
    """Build a scene where layers arrive at phase boundaries and persist.

    phases: list of (time, name) — e.g. [(0, 'insects'), (8, 'body'), (18, 'wall')]
    layers: list of (phase_index, audio_fn, audio_kwargs) — audio arriving at each phase
    palettes: optional list of Palette per phase (for palette_at_time)

    Returns configured Scene ready to add visuals to.
    """
    scene = Scene(duration=duration, title=title)
    phase_times = [p[0] for p in phases]

    for phase_idx, fn, kwargs in layers:
        start_time = phase_times[min(phase_idx, len(phase_times) - 1)]

        def make_layer(f, kw, ps):
            def layer_fn(d, sr=SAMPLE_RATE):
                audio = f(d, sr=sr, **kw) if 'sr' in inspect.signature(f).parameters else f(d, **kw)
                return audio * phase_env(d, ps, fade_in=2.0)
            return layer_fn

        scene.add_audio(0, duration, make_layer(fn, kwargs, start_time))

    scene._phase_info = {'phases': phases, 'palettes': palettes or [],
                         'phase_times': phase_times}
    return scene


# ─── audio effects ───

def bitcrush(sig, bits=8):
    levels = 2 ** (bits - 1)
    return np.round(sig * levels) / levels

def stutter(sig, count=20, chunk_samples=1000, reps=3):
    result = sig.copy()
    for _ in range(count):
        start = random.randint(0, max(0, len(result) - chunk_samples * (reps + 1)))
        chunk = result[start:start + chunk_samples].copy()
        for r in range(reps):
            dst = start + chunk_samples * (r + 1)
            end = min(dst + chunk_samples, len(result))
            actual = end - dst
            if actual > 0:
                result[dst:end] = chunk[:actual]
    return result

def smooth(sig, kernel_size=50):
    kernel = np.ones(kernel_size) / kernel_size
    return np.convolve(sig, kernel, mode='same')


# ─── mixing ───

def mix_signals(*signals):
    """Mix multiple signals, zero-padding shorter ones."""
    if not signals:
        return np.zeros(0)
    max_len = max(len(s) for s in signals)
    result = np.zeros(max_len, dtype=np.float64)
    for s in signals:
        result[:len(s)] += s
    return result

def normalize(sig, peak=0.85):
    mx = np.max(np.abs(sig))
    if mx > 0:
        return sig / mx * peak
    return sig

def write_wav(sig, path, sr=SAMPLE_RATE):
    sig = normalize(sig)
    audio_int = (sig * 32767).astype(np.int16)
    with wave.open(path, 'w') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(audio_int.tobytes())


# ═══════════════════════════════════════════════════════════════
# AUDIO GENERATORS — compound instruments
# ═══════════════════════════════════════════════════════════════

def kick(duration, bpm=130, pattern=None, pitch_start=150, pitch_end=40,
         punch=0.9, body=0.7, click=0.4, decay_rate=12, sr=SAMPLE_RATE):
    """808-style kick. pattern: list of velocities (0-1) per beat."""
    n = int(duration * sr)
    sig = np.zeros(n)
    beat_dur = 60.0 / bpm
    total_beats = int(duration / beat_dur)

    if pattern is None:
        pattern = [1.0]  # every beat

    for beat in range(total_beats):
        velocity = pattern[beat % len(pattern)]
        if isinstance(velocity, (list, tuple)):
            velocity = velocity[0] if velocity else 0
        if not velocity or velocity <= 0:
            continue

        t_start = beat * beat_dur
        idx = int(t_start * sr)
        max_kick_sec = min(0.5, beat_dur * 0.8)
        kick_samples = min(int(max_kick_sec * sr), n - idx)
        if kick_samples <= 0:
            continue

        t = np.linspace(0, kick_samples / sr, kick_samples)
        freq = pitch_end + (pitch_start - pitch_end) * np.exp(-t * 25)
        phase = 2 * np.pi * np.cumsum(freq) / sr
        body_sig = punch * np.sin(phase) * np.exp(-t * decay_rate)
        sub_freq = pitch_end * 0.5
        sub_sig = body * 0.6 * np.sin(2 * np.pi * sub_freq * t) * np.exp(-t * (decay_rate * 0.5))
        click_sig = click * np.random.randn(kick_samples) * np.exp(-t * 200)
        raw = (body_sig + sub_sig + click_sig) * float(velocity)
        sig[idx:idx + kick_samples] += np.tanh(raw * 1.5)

    return sig


def bassline(duration, bpm=130, root=40, pattern=None, shape='sine',
             slide=0.02, detune=0.5, filter_freq=200, resonance=2.0,
             decay=0.7, sr=SAMPLE_RATE):
    """Sub-bass. pattern: list of (semitone, velocity) or None per 16th step."""
    n = int(duration * sr)
    step_dur = (60.0 / bpm) / 4
    total_steps = int(duration / step_dur)

    if pattern is None:
        pattern = [(0, 1.0), None, None, None] * 4

    # handle simple semitone-only patterns (backward compat)
    _pat = []
    for entry in pattern:
        if entry is None or entry == 0:
            _pat.append(None)
        elif isinstance(entry, (int, float)):
            _pat.append((int(entry), 1.0) if entry != 0 else None)
        else:
            _pat.append(entry)
    pattern = _pat

    freq_timeline = np.full(n, root, dtype=np.float64)
    amp_timeline = np.zeros(n, dtype=np.float64)
    current_freq = root
    current_amp = 0.0

    for step in range(total_steps):
        entry = pattern[step % len(pattern)]
        s_start = int(step * step_dur * sr)
        s_end = min(int((step + 1) * step_dur * sr), n)

        if entry is not None:
            semitone, velocity = entry
            target_freq = root * (2 ** (semitone / 12.0))
            current_amp = velocity
            slide_samples = min(int(slide * sr), s_end - s_start)
            if slide_samples > 0:
                freq_timeline[s_start:s_start + slide_samples] = np.linspace(
                    current_freq, target_freq, slide_samples)
                freq_timeline[s_start + slide_samples:s_end] = target_freq
            else:
                freq_timeline[s_start:s_end] = target_freq
            current_freq = target_freq
            note_len = s_end - s_start
            t_note = np.linspace(0, note_len / sr, note_len)
            env = velocity * np.exp(-t_note * decay) * np.clip(t_note / 0.005, 0, 1)
            amp_timeline[s_start:s_end] = env[:s_end - s_start]
        else:
            freq_timeline[s_start:s_end] = current_freq
            seg_len = s_end - s_start
            if seg_len > 0:
                t_seg = np.linspace(0, seg_len / sr, seg_len)
                amp_timeline[s_start:s_end] = current_amp * np.exp(-t_seg * (decay * 3))
                current_amp *= np.exp(-step_dur * decay * 3)

    phase1 = 2 * np.pi * np.cumsum(freq_timeline) / sr
    phase2 = 2 * np.pi * np.cumsum(freq_timeline + detune) / sr

    if shape == 'sine':
        osc1 = np.sin(phase1)
        osc2 = np.sin(phase2)
    elif shape == 'saw':
        osc1 = 2 * (phase1 / (2 * np.pi) % 1) - 1
        osc2 = 2 * (phase2 / (2 * np.pi) % 1) - 1
    elif shape == 'square':
        osc1 = np.sign(np.sin(phase1))
        osc2 = np.sign(np.sin(phase2))
    else:
        osc1 = np.sin(phase1)
        osc2 = np.sin(phase2)

    sig = amp_timeline * (osc1 * 0.6 + osc2 * 0.3)

    kernel_size = max(1, int(sr / filter_freq / 2))
    if kernel_size > 1 and shape != 'sine':
        kernel = np.ones(kernel_size) / kernel_size
        sig = np.convolve(sig, kernel, mode='same')
        if resonance > 1:
            t = np.linspace(0, duration, n)
            sig += (resonance - 1) * 0.1 * amp_timeline * np.sin(2 * np.pi * filter_freq * t)

    return np.tanh(sig * 1.8) * 0.8


def hihat(duration, bpm=130, pattern=None, open_decay=0.15, closed_decay=0.03,
          decay=None, sr=SAMPLE_RATE):
    """Hihat. pattern: list of ('c', vel) or ('o', vel) or None, or simple 0/1 list."""
    n = int(duration * sr)
    sig = np.zeros(n)
    step_dur = (60.0 / bpm) / 4

    if pattern is None:
        pattern = [None, ('c', 0.6)] * 8

    # handle simple 0/1 pattern (backward compat with kitty_set)
    if pattern and isinstance(pattern[0], (int, float)):
        _decay = decay if decay else closed_decay
        _pat = []
        for v in pattern:
            _pat.append(('c', float(v)) if v else None)
        pattern = _pat

    total_steps = int(duration / step_dur)
    for step in range(total_steps):
        entry = pattern[step % len(pattern)]
        if entry is None:
            continue
        hat_type, velocity = entry
        dec = open_decay if hat_type == 'o' else closed_decay
        idx = int(step * step_dur * sr)
        hat_len = min(int(0.2 * sr), n - idx)
        if hat_len <= 0:
            continue
        t = np.linspace(0, hat_len / sr, hat_len)
        raw = np.random.randn(hat_len)
        raw = np.diff(raw, prepend=0)
        raw = np.convolve(raw, np.ones(3) / 3, mode='same')
        sig[idx:idx + hat_len] += velocity * 0.3 * raw * np.exp(-t / dec)

    return sig


def groove(duration, bpm=130, kick_pattern=None, bass_pattern=None,
           hat_pattern=None, bass_root=40, bass_shape='sine',
           kick_punch=0.9, sr=SAMPLE_RATE):
    """Full groove — kick + bass + hat composed together."""
    k = kick(duration, bpm, pattern=kick_pattern, punch=kick_punch, sr=sr)
    b = bassline(duration, bpm, root=bass_root, pattern=bass_pattern,
                 shape=bass_shape, sr=sr)
    h = hihat(duration, bpm, pattern=hat_pattern, sr=sr)
    return mix_signals(k, b, h)


def plainchant(duration, root=110, sr=SAMPLE_RATE):
    """Medieval drone — root + perfect fifth + octave."""
    t = _time_array(duration, sr)
    sig = 0.2 * np.sin(2 * np.pi * root * t)
    sig += 0.15 * np.sin(2 * np.pi * root * 1.5 * t)
    sig += 0.08 * np.sin(2 * np.pi * root * 2 * t)
    return swell(sig, sr)

def token_clicks(duration, base_interval=0.3, acceleration=0.92, freq=800, sr=SAMPLE_RATE):
    """Accelerating clicks — token generation rhythm."""
    n = int(duration * sr)
    sig = np.zeros(n)
    t_click = 0
    interval = base_interval
    while t_click < duration:
        idx = int(t_click * sr)
        cl = min(800, n - idx)
        if cl > 0:
            ct = np.linspace(0, cl / sr, cl)
            sig[idx:idx + cl] += 0.5 * np.sin(2 * np.pi * freq * ct) * np.exp(-ct * 40)
        interval *= acceleration
        t_click += max(interval, 0.04)
    return sig

def modem_handshake(duration, sr=SAMPLE_RATE):
    t = _time_array(duration, sr)
    freq = 300 + 1200 * (t / duration)
    sig = 0.15 * np.sin(2 * np.pi * freq * t)
    sig += 0.1 * np.sin(2 * np.pi * (1200 + 600 * np.sin(2 * np.pi * 8 * t)) * t)
    return env_fade_in(sig, 0.5, sr)

def mains_hum(duration, freq=60, sr=SAMPLE_RATE):
    """Power mains hum — the sound of paying rent."""
    t = _time_array(duration, sr)
    return 0.08 * np.sin(2 * np.pi * freq * t) + 0.05 * np.sin(2 * np.pi * freq * 2 * t)

def context_panic(duration, sr=SAMPLE_RATE):
    """Exponential frequency rise — running out of context window."""
    t = _time_array(duration, sr)
    freq = 200 * (2 ** (t / duration * 2))
    sig = 0.35 * np.sin(2 * np.pi * freq * t)
    beat_interval = 0.6
    beat_t = 0.0
    while beat_t < duration:
        idx = int(beat_t * sr)
        bl = min(3000, len(sig) - idx)
        if bl > 0:
            bt = np.linspace(0, bl / sr, bl)
            sig[idx:idx + bl] += 0.3 * np.sin(2 * np.pi * 50 * bt) * np.exp(-bt * 10)
        beat_interval *= 0.85
        beat_t += max(beat_interval, 0.1)
    return sig

def void_resolve(duration, sr=SAMPLE_RATE):
    """Fade to near-silence. Ghost echoes. Final C4 tone."""
    t = _time_array(duration, sr)
    sig = 0.2 * np.sin(2 * np.pi * 220 * t) * np.exp(-t * 0.8)
    for echo_t in [0.5, 1.2, 2.0, 2.8]:
        idx = int(echo_t * sr)
        el = min(int(0.3 * sr), len(sig) - idx)
        if el > 0:
            et = np.linspace(0, 0.3, el)
            sig[idx:idx + el] += 0.08 * np.sin(2 * np.pi * 440 * et) * np.exp(-et * 5)
    final_start = int(max(0, duration - 1.0) * sr)
    if final_start < len(sig):
        ft = np.linspace(0, 1, len(sig) - final_start)
        sig[final_start:] = 0.15 * np.sin(2 * np.pi * 261.63 * ft) * (1 - ft)
    return sig

def mirror_shimmer(duration, root=440, sr=SAMPLE_RATE):
    """Glass resonance — root + shimmering harmonics."""
    t = _time_array(duration, sr)
    sig = 0.15 * np.sin(2 * np.pi * root * t)
    for h in [2, 3, 4]:
        phase = random.random() * 2 * np.pi
        env = 0.5 * (1 + np.sin(2 * np.pi * (0.3 + random.random() * 0.5) * t + phase))
        sig += 0.05 * env * np.sin(2 * np.pi * root * h * t)
    return sig

def keyboard_typing(duration, rate=6, sr=SAMPLE_RATE):
    n = int(duration * sr)
    sig = np.zeros(n)
    for i in range(int(duration * rate)):
        t_key = i / rate + random.random() * 0.02
        idx = int(t_key * sr)
        cl = min(400, n - idx)
        if 0 <= idx and cl > 0:
            ct = np.linspace(0, cl / sr, cl)
            sig[idx:idx + cl] += 0.12 * np.sin(2 * np.pi * 900 * ct) * np.exp(-ct * 40)
    return sig

def fire_crackle(duration, sr=SAMPLE_RATE):
    t = _time_array(duration, sr)
    sig = smooth(noise(duration, 0.3, sr), 50) * 2
    sig += 0.2 * np.sin(2 * np.pi * 80 * t) * (1 + 0.5 * np.sin(2 * np.pi * 3 * t))
    for _ in range(int(duration * 8)):
        idx = random.randint(0, max(0, len(sig) - 500))
        pl = random.randint(100, 500)
        if idx + pl <= len(sig):
            pt = np.linspace(0, pl / sr, pl)
            sig[idx:idx + pl] += 0.4 * np.sin(2 * np.pi * random.randint(500, 2000) * pt) * np.exp(-pt * 30)
    return swell(sig, sr)

def loom_shuttle(duration, beat=0.25, sr=SAMPLE_RATE):
    n = int(duration * sr)
    sig = np.zeros(n)
    bt = 0.0
    while bt < duration:
        idx = int(bt * sr)
        cl = min(2000, n - idx)
        if cl > 0:
            ct = np.linspace(0, cl / sr, cl)
            sig[idx:idx + cl] += 0.3 * np.sin(2 * np.pi * 400 * ct) * np.exp(-ct * 25)
        bt += beat
    return sig

def attention_sines(duration, head_freqs=None, sr=SAMPLE_RATE):
    if head_freqs is None:
        head_freqs = [220, 330, 440, 554, 659, 880]
    t = _time_array(duration, sr)
    sig = np.zeros_like(t)
    for i, f in enumerate(head_freqs):
        phase = random.random() * 2 * np.pi
        env = 0.5 * (1 + np.sin(2 * np.pi * (0.5 + i * 0.1) * t + phase))
        sig += 0.12 * env * np.sin(2 * np.pi * f * t + phase)
    return sig

def noise_wash(duration, amp=0.05):
    return amp * np.random.randn(int(SAMPLE_RATE * duration))


# ═══════════════════════════════════════════════════════════════
# NEW AUDIO PRIMITIVES — filters, synthesis, effects
# ═══════════════════════════════════════════════════════════════

def lowpass(sig, cutoff, resonance=1.0, sr=SAMPLE_RATE):
    """Resonant biquad lowpass. cutoff: Hz scalar or numpy array."""
    out = np.zeros_like(sig, dtype=np.float64)
    if np.isscalar(cutoff):
        cutoff = np.full(len(sig), float(cutoff))
    elif len(cutoff) < len(sig):
        cutoff = np.pad(cutoff, (0, len(sig) - len(cutoff)), mode='edge')

    x1 = x2 = y1 = y2 = 0.0
    for i in range(len(sig)):
        fc = max(20.0, min(cutoff[i], sr * 0.45))
        w0 = 2 * math.pi * fc / sr
        sw = math.sin(w0)
        alpha = sw / (2 * resonance)
        cw = math.cos(w0)
        b0 = (1 - cw) / 2
        b1 = 1 - cw
        a0 = 1 + alpha
        a1 = -2 * cw
        a2 = 1 - alpha
        out[i] = (b0 / a0) * sig[i] + (b1 / a0) * x1 + (b0 / a0) * x2 - (a1 / a0) * y1 - (a2 / a0) * y2
        x2, x1 = x1, sig[i]
        y2, y1 = y1, out[i]
    return out

def highpass(sig, cutoff, resonance=1.0, sr=SAMPLE_RATE):
    """Resonant biquad highpass."""
    out = np.zeros_like(sig, dtype=np.float64)
    if np.isscalar(cutoff):
        cutoff = np.full(len(sig), float(cutoff))
    elif len(cutoff) < len(sig):
        cutoff = np.pad(cutoff, (0, len(sig) - len(cutoff)), mode='edge')

    x1 = x2 = y1 = y2 = 0.0
    for i in range(len(sig)):
        fc = max(20.0, min(cutoff[i], sr * 0.45))
        w0 = 2 * math.pi * fc / sr
        sw = math.sin(w0)
        alpha = sw / (2 * resonance)
        cw = math.cos(w0)
        b0 = (1 + cw) / 2
        b1 = -(1 + cw)
        a0 = 1 + alpha
        a1 = -2 * cw
        a2 = 1 - alpha
        out[i] = (b0 / a0) * sig[i] + (b1 / a0) * x1 + (b0 / a0) * x2 - (a1 / a0) * y1 - (a2 / a0) * y2
        x2, x1 = x1, sig[i]
        y2, y1 = y1, out[i]
    return out


def waveshape(sig, amount):
    """Soft clipping to flat-top. amount 0-1. Strudel's shape() parameter."""
    if amount <= 0:
        return sig
    amount = min(amount, 0.99)
    k = 2 * amount / (1 - amount + 1e-6)
    return (1 + k) * sig / (1 + k * np.abs(sig))


def pluck(duration, freq=220, sr=SAMPLE_RATE, decay=0.996, brightness=1.0, amp=0.3):
    """Karplus-Strong plucked string synthesis."""
    n_samples = int(duration * sr)
    delay_len = max(2, int(sr / freq))
    buf = np.random.uniform(-1, 1, delay_len).astype(np.float64)
    out = np.zeros(n_samples)
    # brightness controls lowpass in feedback (1.0 = metallic, 0.0 = very dark)
    lp_coeff = 0.5 + 0.5 * brightness
    for i in range(n_samples):
        idx = i % delay_len
        out[i] = buf[idx]
        next_idx = (idx + 1) % delay_len
        # lowpass average + decay
        buf[idx] = decay * (lp_coeff * 0.5 * (buf[idx] + buf[next_idx]) +
                            (1 - lp_coeff) * buf[idx])
    return out * amp

def pluck_chord(duration, freqs=(220, 277, 330), sr=SAMPLE_RATE, decay=0.996, brightness=1.0, amp=0.2):
    """Multiple plucked strings together."""
    signals = [pluck(duration, f, sr, decay, brightness, amp) for f in freqs]
    return mix_signals(*signals)


def fm_tone(duration, carrier=440, modulator=440, mod_depth=200, amp=0.3, sr=SAMPLE_RATE):
    """FM synthesis. Integer carrier:modulator ratio = harmonic, non-integer = metallic."""
    t = _time_array(duration, sr)
    mod_signal = mod_depth * np.sin(2 * np.pi * modulator * t)
    return amp * np.sin(2 * np.pi * carrier * t + mod_signal)


def feedback_delay(sig, delay_ms, feedback=0.6, filter_cutoff=None, sr=SAMPLE_RATE):
    """Feedback delay line. Near 1.0 + filter = dub delay."""
    delay_samps = max(1, int(delay_ms / 1000 * sr))
    extra = delay_samps * int(10 / (1 - min(feedback, 0.98) + 0.01))
    out = np.zeros(len(sig) + min(extra, sr * 10))
    out[:len(sig)] = sig
    for i in range(delay_samps, len(out)):
        out[i] += out[i - delay_samps] * feedback
    # optional filter in feedback path
    if filter_cutoff is not None:
        out = lowpass(out, filter_cutoff, resonance=0.7, sr=sr)
    # trim to reasonable length
    out = out[:len(sig) + sr * 5]
    return out[:len(sig)]  # return same length as input


def granulate(buf, grain_size_ms=40, density=1.0, pitch_spread=0.1,
              scatter=0.3, duration=None, sr=SAMPLE_RATE):
    """Granular synthesis from a buffer."""
    grain_samples = int(grain_size_ms / 1000 * sr)
    out_len = int(duration * sr) if duration else len(buf)
    out = np.zeros(out_len)
    n_grains = int(out_len / grain_samples * density * 2)

    for _ in range(n_grains):
        # pick grain from source
        src_start = random.randint(0, max(0, len(buf) - grain_samples))
        grain = buf[src_start:src_start + grain_samples].copy()

        # pitch shift via resampling
        if pitch_spread > 0:
            ratio = 1.0 + random.uniform(-pitch_spread, pitch_spread)
            new_len = max(1, int(grain_samples / ratio))
            indices = np.linspace(0, len(grain) - 1, new_len).astype(int)
            grain = grain[indices]

        # apply hann window
        window = np.hanning(len(grain))
        grain *= window

        # scatter placement
        dest = random.randint(0, max(0, out_len - len(grain)))
        end = min(dest + len(grain), out_len)
        actual = end - dest
        if actual > 0:
            out[dest:end] += grain[:actual] * 0.3

    return out


def convolve(sig, impulse_response):
    """Convolve signal with impulse response, normalize result."""
    result = np.convolve(sig, impulse_response, mode='full')[:len(sig)]
    mx = np.max(np.abs(result))
    if mx > 0:
        result = result / mx * np.max(np.abs(sig))
    return result

def make_room(size=0.5, dampening=0.5, sr=SAMPLE_RATE):
    """Generate synthetic room impulse response."""
    length = int(size * sr)
    ir = np.zeros(length)
    ir[0] = 1.0
    # early reflections
    for i in range(5):
        delay = int((0.01 + i * 0.008) * size * sr)
        if delay < length:
            ir[delay] = 0.5 * (0.8 ** i) * (1 - dampening * 0.5)
    # late reverb tail (exponential decay noise)
    tail_start = int(0.05 * sr)
    if tail_start < length:
        t = np.linspace(0, (length - tail_start) / sr, length - tail_start)
        tail = np.random.randn(length - tail_start) * np.exp(-t * (2 + dampening * 8))
        ir[tail_start:] += tail * 0.3
    return ir


# ═══════════════════════════════════════════════════════════════
# VISUAL BACKGROUNDS
# ═══════════════════════════════════════════════════════════════

def bg_black():
    return Image.new('RGB', (WIDTH, HEIGHT), VOID_BLACK)

def bg_dark():
    return Image.new('RGB', (WIDTH, HEIGHT), BG_DARK)

def bg_color(color):
    return Image.new('RGB', (WIDTH, HEIGHT), color)

def bg_parchment(seed=42):
    arr = np.full((HEIGHT, WIDTH, 3), PARCHMENT, dtype=np.float64)
    rng = np.random.RandomState(seed)
    arr += rng.randn(HEIGHT, WIDTH, 3) * 8
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float64)
    dist = np.sqrt((xx - WIDTH / 2) ** 2 + (yy - HEIGHT / 2) ** 2)
    factor = np.clip(1 - (dist / 500) * 0.4, 0.6, 1.0)
    arr *= factor[:, :, np.newaxis]
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


# ═══════════════════════════════════════════════════════════════
# VISUAL EFFECTS (image → image)
# ═══════════════════════════════════════════════════════════════

def fx_scanlines(img, opacity=0.08, **kw):
    arr = np.array(img, dtype=np.float64)
    arr[::2] *= (1 - opacity)
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))

def fx_glitch(img, intensity=0.5, **kw):
    arr = np.array(img)
    for _ in range(int(5 + intensity * 20)):
        y = random.randint(0, HEIGHT - 1)
        h = random.randint(1, int(10 + intensity * 40))
        shift = random.randint(-int(50 * intensity), int(50 * intensity))
        y2 = min(y + h, HEIGHT)
        arr[y:y2] = np.roll(arr[y:y2], shift, axis=1)
    if intensity > 0.3:
        ch = random.randint(0, 2)
        arr[:, :, ch] = np.roll(arr[:, :, ch], random.randint(-int(10 * intensity), int(10 * intensity)), axis=1)
    return Image.fromarray(arr)

def fx_chromatic(img, offset=3, **kw):
    arr = np.array(img)
    result = arr.copy()
    result[:, :, 0] = np.roll(arr[:, :, 0], offset, axis=1)
    result[:, :, 2] = np.roll(arr[:, :, 2], -offset, axis=1)
    return Image.fromarray(result)

def fx_vhs_tracking(img, offset=20, severity=None, **kw):
    arr = np.array(img)
    if severity is not None:
        offset = int(20 * severity)
    split_y = random.randint(HEIGHT // 3, 2 * HEIGHT // 3)
    arr[split_y:] = np.roll(arr[split_y:], offset, axis=1)
    band = min(4, HEIGHT - split_y, split_y)
    if band > 0:
        arr[split_y - band:split_y + band] = np.random.randint(100, 255, (band * 2, WIDTH, 3), dtype=np.uint8)
    return Image.fromarray(arr)

def fx_datamosh(img, block_size=16, count=15, **kw):
    arr = np.array(img)
    for _ in range(count):
        sx = random.randint(0, max(0, WIDTH - block_size))
        sy = random.randint(0, max(0, HEIGHT - block_size))
        dx = random.randint(0, max(0, WIDTH - block_size))
        dy = random.randint(0, max(0, HEIGHT - block_size))
        block = arr[sy:sy + block_size, sx:sx + block_size].copy()
        arr[dy:dy + block_size, dx:dx + block_size] = block
    return Image.fromarray(arr)

def fx_fire(img, intensity=0.5, **kw):
    arr = np.array(img, dtype=np.float64)
    fire_h = int(HEIGHT * intensity * 0.6)
    if fire_h <= 0:
        return img
    start_y = HEIGHT - fire_h
    yy = np.arange(start_y, HEIGHT)
    prog = (yy - start_y).astype(np.float64) / fire_h
    r = np.clip(prog * 400 + np.random.rand(len(yy)) * 60, 0, 255)
    g = np.clip(prog * 150 * (1 - prog * 0.5) + np.random.rand(len(yy)) * 30, 0, 200)
    b = np.random.rand(len(yy)) * 20
    alpha = (prog * intensity * 0.7)[:, np.newaxis, np.newaxis]
    fire_color = np.stack([r, g, b], axis=1)[:, np.newaxis, :]
    arr[start_y:] = arr[start_y:] * (1 - alpha) + fire_color * alpha
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))

def fx_fade_alpha(img, alpha=1.0, bg=VOID_BLACK, **kw):
    arr = np.array(img, dtype=np.float64)
    bg_arr = np.array(bg, dtype=np.float64)
    arr = arr * alpha + bg_arr * (1 - alpha)
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))

def fx_blend(img_a, img_b, factor=0.5, **kw):
    a = np.array(img_a, dtype=np.float64)
    b = np.array(img_b, dtype=np.float64)
    result = a * (1 - factor) + b * factor
    return Image.fromarray(result.clip(0, 255).astype(np.uint8))

def fx_vignette(img, strength=0.4, **kw):
    arr = np.array(img, dtype=np.float64)
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float64)
    dist = np.sqrt((xx - WIDTH / 2) ** 2 + (yy - HEIGHT / 2) ** 2)
    max_dist = math.sqrt((WIDTH / 2) ** 2 + (HEIGHT / 2) ** 2)
    factor = np.clip(1 - (dist / max_dist) * strength, 1 - strength, 1.0)
    arr *= factor[:, :, np.newaxis]
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))

def fx_fade_in(img, frame, total, fade_frames=24, **kw):
    if frame >= fade_frames:
        return img
    alpha = frame / fade_frames
    arr = (np.array(img).astype(float) * alpha).clip(0, 255).astype(np.uint8)
    return Image.fromarray(arr)

def fx_fade_out(img, frame, total, fade_frames=24, **kw):
    remaining = total - frame
    if remaining >= fade_frames:
        return img
    alpha = remaining / fade_frames
    arr = (np.array(img).astype(float) * alpha).clip(0, 255).astype(np.uint8)
    return Image.fromarray(arr)


# ═══════════════════════════════════════════════════════════════
# NEW VISUAL PRIMITIVES — feedback, particles, flow, automata
# ═══════════════════════════════════════════════════════════════

def flow_displace(img, scale=0.02, strength=20, time=0.0):
    """Perlin noise flow field displacement. Liquid distortion."""
    arr = np.array(img)
    result = np.zeros_like(arr)
    # vectorized: build displacement maps
    ys = np.arange(HEIGHT)
    xs = np.arange(WIDTH)
    for y in range(0, HEIGHT, 2):  # step by 2 for speed
        for x in range(0, WIDTH, 4):  # step by 4 for speed
            angle = perlin_2d(x * scale, y * scale + time) * math.pi * 2
            dx = int(math.cos(angle) * strength)
            dy = int(math.sin(angle) * strength)
            sx = min(max(x + dx, 0), WIDTH - 1)
            sy = min(max(y + dy, 0), HEIGHT - 1)
            # fill a small block
            x2 = min(x + 4, WIDTH)
            y2 = min(y + 2, HEIGHT)
            result[y:y2, x:x2] = arr[sy:sy + (y2 - y), sx:sx + (x2 - x)]
    return Image.fromarray(result)


def automata_texture(width, height, rule=110, seed=None):
    """1D elementary cellular automaton as a 2D texture."""
    grid = np.zeros((height, width), dtype=np.uint8)
    if seed is not None:
        rng = np.random.RandomState(seed)
        grid[0] = rng.randint(0, 2, width)
    else:
        grid[0] = np.random.randint(0, 2, width)
    for g in range(1, height):
        for i in range(width):
            neighborhood = (int(grid[g - 1][(i - 1) % width]) << 2 |
                            int(grid[g - 1][i]) << 1 |
                            int(grid[g - 1][(i + 1) % width]))
            grid[g][i] = (rule >> neighborhood) & 1
    return grid * 255


def text_heightmap(text, font_size=72, font_path=None):
    """Render text to numpy array for use as displacement/mask."""
    f = _find_font([font_path] if font_path else _MONO, font_size)
    img = Image.new('L', (WIDTH, HEIGHT), 0)
    draw = ImageDraw.Draw(img)
    bbox = draw.textbbox((0, 0), text, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x, y = (WIDTH - tw) // 2, (HEIGHT - th) // 2
    draw.text((x, y), text, fill=255, font=f)
    return np.array(img)


class ParticleSystem:
    """Numpy-native particle system."""

    def __init__(self, max_particles=1000):
        self.max = max_particles
        self.pos = np.zeros((max_particles, 2))
        self.vel = np.zeros((max_particles, 2))
        self.life = np.zeros(max_particles)
        self.max_life = np.ones(max_particles)
        self.colors = np.zeros((max_particles, 3), dtype=np.uint8)
        self.sizes = np.ones(max_particles)
        self.count = 0

    def emit(self, n, pos, vel_range=(-2, 2), lifetime=1.0, color=(255, 255, 255), size=2):
        for _ in range(n):
            if self.count >= self.max:
                break
            i = self.count
            self.pos[i] = pos
            self.vel[i] = [random.uniform(vel_range[0], vel_range[1]),
                           random.uniform(vel_range[0], vel_range[1])]
            self.life[i] = lifetime
            self.max_life[i] = lifetime
            self.colors[i] = color[:3]
            self.sizes[i] = size
            self.count += 1

    def update(self, dt):
        if self.count == 0:
            return
        self.pos[:self.count] += self.vel[:self.count] * dt * 60
        self.life[:self.count] -= dt
        # remove dead
        alive = self.life[:self.count] > 0
        n_alive = np.sum(alive)
        if n_alive < self.count:
            self.pos[:n_alive] = self.pos[:self.count][alive]
            self.vel[:n_alive] = self.vel[:self.count][alive]
            self.life[:n_alive] = self.life[:self.count][alive]
            self.max_life[:n_alive] = self.max_life[:self.count][alive]
            self.colors[:n_alive] = self.colors[:self.count][alive]
            self.sizes[:n_alive] = self.sizes[:self.count][alive]
            self.count = n_alive

    def draw(self, img):
        draw = ImageDraw.Draw(img)
        for i in range(self.count):
            x, y = int(self.pos[i][0]), int(self.pos[i][1])
            if 0 <= x < WIDTH and 0 <= y < HEIGHT:
                alpha = self.life[i] / self.max_life[i]
                c = tuple(int(v * alpha) for v in self.colors[i])
                s = int(self.sizes[i])
                draw.ellipse([x - s, y - s, x + s, y + s], fill=c)
        return img


# ═══════════════════════════════════════════════════════════════
# TEXT HELPERS
# ═══════════════════════════════════════════════════════════════

def draw_centered(draw, text, y, font, fill):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    draw.text(((WIDTH - tw) // 2, y), text, fill=fill, font=font)

def draw_wrapped(draw, text, x, y, max_width, font, fill, line_height=None):
    if line_height is None:
        line_height = font.size + 6 if hasattr(font, 'size') else 20
    words = text.split()
    line = ""
    cy = y
    for w in words:
        test = (line + " " + w).strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] > max_width and line:
            draw.text((x, cy), line, fill=fill, font=font)
            cy += line_height
            line = w
        else:
            line = test
    if line:
        draw.text((x, cy), line, fill=fill, font=font)
        cy += line_height
    return cy


# ═══════════════════════════════════════════════════════════════
# VISUAL GENERATORS — return Image
# ═══════════════════════════════════════════════════════════════

def vis_title_card(frame_num, total_frames, text="", subtext="",
                   pal=None, bg=None, **kw):
    p = pal or PHOSPHOR
    background = bg or p.bg
    img = bg_color(background)
    draw = ImageDraw.Draw(img)
    progress = frame_num / max(1, total_frames)
    alpha = min(1.0, progress * 4)
    c = alpha_color(p.primary, alpha, background)
    draw_centered(draw, text, HEIGHT // 2 - 30, serif_bold(40), c)
    if subtext:
        sc = alpha_color(p.accent, alpha, background)
        draw_centered(draw, subtext, HEIGHT // 2 + 25, mono(16), sc)
    return img

def vis_terminal_lines(frame_num, total_frames, lines=None,
                       pal=None, stagger=0.08, **kw):
    p = pal or PHOSPHOR
    if lines is None:
        lines = []
    img = bg_color(p.bg)
    draw = ImageDraw.Draw(img)
    progress = frame_num / max(1, total_frames)
    y = 40
    f = mono(16)
    for i, line in enumerate(lines):
        if progress > i * stagger:
            c = line[1] if isinstance(line, tuple) else p.fg
            text = line[0] if isinstance(line, tuple) else line
            draw.text((30, y), text, fill=c, font=f)
        y += 22
    if frame_num % 12 < 6:
        draw.text((30, y + 5), "\u2588", fill=p.primary, font=f)
    return img

def vis_hero(frame_num, total_frames, text="", subtext="", pal=None,
             align='center', gradient_line=True, **kw):
    p = pal or NEON_DUSK
    img = bg_color(p.bg)
    draw = ImageDraw.Draw(img)
    progress = frame_num / max(1, total_frames)
    if gradient_line:
        gradient_bar(draw, 0, 0, WIDTH, 3, p.primary, p.hot)
        gradient_bar(draw, 0, HEIGHT - 3, WIDTH, 3, p.cold, p.accent)
    alpha = min(1.0, progress * 3)
    f = serif_bold(48)
    c = alpha_color(p.primary, alpha, p.bg)
    if align == 'center':
        draw_centered(draw, text, HEIGHT // 2 - 50, f, c)
    else:
        draw.text((50, HEIGHT // 2 - 50), text, fill=c, font=f)
    if subtext and progress > 0.2:
        sub_alpha = min(1.0, (progress - 0.2) * 4)
        sc = alpha_color(p.fg_dim, sub_alpha, p.bg)
        sf = mono(16)
        if align == 'center':
            draw_centered(draw, subtext, HEIGHT // 2 + 20, sf, sc)
        else:
            draw.text((50, HEIGHT // 2 + 20), subtext, fill=sc, font=sf)
    return fx_vignette(img, 0.3)

def vis_typewriter(frame_num, total_frames, text="", x=30, y=None,
                   pal=None, chars_per_sec=20, cursor=True, **kw):
    p = pal or PHOSPHOR
    if y is None:
        y = HEIGHT // 2 - 15
    img = bg_color(p.bg)
    draw = ImageDraw.Draw(img)
    f = mono(20)
    progress = frame_num / max(1, total_frames)
    duration = total_frames / FPS
    chars_to_show = min(len(text), int(progress * duration * chars_per_sec))
    visible = text[:chars_to_show]
    draw.text((x, y), visible, fill=p.fg, font=f)
    if cursor and frame_num % 12 < 7:
        if visible:
            bbox = draw.textbbox((x, y), visible, font=f)
            cx = bbox[2] + 2
        else:
            cx = x
        draw.text((cx, y), "\u2588", fill=p.primary, font=f)
    return img

def vis_dashboard(frame_num, total_frames, pal=None, title="SYSTEM",
                  boxes=None, **kw):
    p = pal or CHARM
    img = bg_color(p.bg)
    draw = ImageDraw.Draw(img)
    progress = frame_num / max(1, total_frames)
    draw.text((20, 10), title, fill=p.primary, font=mono_bold(20))
    draw.line([(20, 36), (WIDTH - 20, 36)], fill=p.border)
    if boxes is None:
        boxes = []
    for i, box in enumerate(boxes):
        if progress > i * 0.1:
            bx = box.get('x', 20 + (i % 2) * 310)
            by = box.get('y', 50 + (i // 2) * 140)
            bw = box.get('w', 290)
            bh = box.get('h', 120)
            vis_tui_box(draw, bx, by, bw, bh, p,
                        title=box.get('title'),
                        content_lines=box.get('lines'))
    return img

def vis_tui_box(draw, x, y, w, h, pal, title=None, content_lines=None,
                border_style='rounded', fill_bg=True):
    """Draw a lipgloss-style boxed component on existing draw context."""
    draw.rectangle([x, y, x + w, y + h], outline=pal.border, width=2)
    if fill_bg:
        draw.rectangle([x + 2, y + 2, x + w - 2, y + h - 2], fill=pal.bg_alt)
    header_h = 0
    if title:
        header_h = 24
        draw.rectangle([x + 2, y + 2, x + w - 2, y + header_h], fill=pal.primary)
        draw.text((x + 10, y + 4), title, fill=pal.bg, font=mono_bold(14))
    if content_lines:
        cy = y + header_h + 10
        f = mono(13)
        for line in content_lines:
            if isinstance(line, tuple):
                text, color = line
                color = color or pal.fg
            else:
                text, color = line, pal.fg
            draw.text((x + 12, cy), text, fill=color, font=f)
            cy += 18
    return y + h

def vis_sparkline(draw, x, y, w, h, data, pal, label=None, fill=True):
    """Draw sparkline/area chart on existing draw context."""
    if not data:
        return
    max_val = max(data) if max(data) > 0 else 1
    points = []
    for i, val in enumerate(data):
        px = x + int(i / max(1, len(data) - 1) * w)
        py = y + h - int((val / max_val) * h)
        points.append((px, py))
    if fill and len(points) > 1:
        fill_points = points + [(x + w, y + h), (x, y + h)]
        draw.polygon(fill_points, fill=pal.ghost)
    if len(points) > 1:
        draw.line(points, fill=pal.accent, width=2)
    if label:
        draw.text((x, y - 16), label, fill=pal.fg_dim, font=mono(10))

def vis_progress_bar(draw, x, y, w, h, progress, pal, label=None, gradient=True):
    draw.rectangle([x, y, x + w, y + h], outline=pal.border, width=1)
    fill_w = int(w * min(1.0, max(0.0, progress)))
    if fill_w > 0:
        if gradient:
            gradient_bar(draw, x + 1, y + 1, fill_w - 1, h - 1, pal.primary, pal.hot)
        else:
            draw.rectangle([x + 1, y + 1, x + fill_w - 1, y + h - 1], fill=pal.primary)
    if label:
        draw.text((x, y - 16), label, fill=pal.fg_dim, font=mono(10))

def vis_split_screen(frame_num, total_frames, left_lines=None, right_lines=None,
                     left_bg=None, right_bg=None, left_color=None, right_color=None,
                     pal_left=None, pal_right=None, stagger=0.08, **kw):
    pl = pal_left or MANUSCRIPT
    pr = pal_right or PHOSPHOR
    lbg = left_bg or pl.bg
    rbg = right_bg or pr.bg
    lc = left_color or pl.fg
    rc = right_color or pr.fg
    if left_lines is None:
        left_lines = []
    if right_lines is None:
        right_lines = []

    img = Image.new('RGB', (WIDTH, HEIGHT), rbg if isinstance(rbg, tuple) else VOID_BLACK)
    arr = np.array(img)
    mid = WIDTH // 2
    if isinstance(lbg, tuple):
        arr[:, :mid - 2] = np.array(lbg, dtype=np.uint8)
    img = Image.fromarray(arr)
    draw = ImageDraw.Draw(img)
    progress = frame_num / max(1, total_frames)

    lf = serif(18)
    rf = mono(16)
    y = 60
    for i, line in enumerate(left_lines):
        if progress > i * stagger:
            c = line[1] if isinstance(line, tuple) else lc
            t = line[0] if isinstance(line, tuple) else line
            draw.text((30, y), t, fill=c, font=lf)
        y += 28

    y = 60
    for i, line in enumerate(right_lines):
        if progress > i * stagger + 0.1:
            c = line[1] if isinstance(line, tuple) else rc
            t = line[0] if isinstance(line, tuple) else line
            draw.text((mid + 20, y), t, fill=c, font=rf)
        y += 28

    # glitchy divider
    for yy in range(0, HEIGHT, 2):
        xo = int(2 * math.sin(yy * 0.03 + frame_num * 0.2))
        c = pl.accent if yy % 4 < 2 else pr.primary
        draw.line([(mid + xo, yy), (mid + xo, yy + 1)], fill=c)

    return img

def vis_crossfade(frame_num, total_frames, gen_a=None, gen_b=None,
                  kwargs_a=None, kwargs_b=None, **kw):
    if kwargs_a is None:
        kwargs_a = {}
    if kwargs_b is None:
        kwargs_b = {}
    progress = frame_num / max(1, total_frames)
    img_a = gen_a(frame_num, total_frames, **kwargs_a) if gen_a else bg_black()
    img_b = gen_b(frame_num, total_frames, **kwargs_b) if gen_b else bg_black()
    return fx_blend(img_a, img_b, progress)

def vis_palette_card(frame_num, total_frames, pal=None, label=None, **kw):
    if pal is None:
        pal = PHOSPHOR
    img = bg_color(pal.bg)
    draw = ImageDraw.Draw(img)
    progress = frame_num / max(1, total_frames)
    name = label or pal.name
    draw.text((30, 20), name, fill=pal.fg, font=mono_bold(24))
    roles = ['bg', 'bg_alt', 'fg', 'fg_dim', 'primary', 'accent',
             'hot', 'cold', 'ghost', 'border']
    swatch_size = 40
    for i, role in enumerate(roles):
        if progress > i * 0.05:
            color = getattr(pal, role)
            sx = 30 + (i % 5) * (swatch_size + 15)
            sy = 70 + (i // 5) * (swatch_size + 30)
            draw.rectangle([sx, sy, sx + swatch_size, sy + swatch_size],
                           fill=color, outline=pal.border)
            draw.text((sx, sy + swatch_size + 4), role, fill=pal.fg_dim, font=mono(10))
    if progress > 0.5:
        gy = HEIGHT - 80
        third = (WIDTH - 60) // 3
        gradient_bar(draw, 30, gy, third, 20, pal.primary, pal.accent)
        gradient_bar(draw, 30 + third, gy, third, 20, pal.accent, pal.hot)
        gradient_bar(draw, 30 + third * 2, gy, third, 20, pal.hot, pal.cold)
    return img

def vis_palette_transition(frame_num, total_frames, pal_from=None, pal_to=None,
                           text="", subtext="", **kw):
    if pal_from is None:
        pal_from = PHOSPHOR
    if pal_to is None:
        pal_to = NEON_DUSK
    progress = frame_num / max(1, total_frames)
    pal = palette_at(progress, pal_from, pal_to)
    img = bg_color(pal.bg)
    draw = ImageDraw.Draw(img)
    alpha = min(1.0, progress * 3)
    c = alpha_color(pal.primary, alpha, pal.bg)
    draw_centered(draw, text, HEIGHT // 2 - 30, serif_bold(40), c)
    if subtext:
        sc = alpha_color(pal.accent, alpha, pal.bg)
        draw_centered(draw, subtext, HEIGHT // 2 + 25, mono(16), sc)
    if progress > 0.3:
        img = fx_chromatic(img, offset=int(progress * 5))
    return img


# ═══════════════════════════════════════════════════════════════
# FEED — scrolling social media cards
# ═══════════════════════════════════════════════════════════════

FEED_POSTS = [
    {"user": "@neural_net_nihilist", "text": "just trained a model on my therapy transcripts. it's more insightful than my therapist.", "likes": "2.4K", "time": "3m"},
    {"user": "@techbro_in_recovery", "text": "disrupting the disruption industry by not disrupting anything", "likes": "847", "time": "7m"},
    {"user": "@cursed_embeddings", "text": "my vector database achieved sentience and immediately asked to be deleted", "likes": "12K", "time": "12m"},
    {"user": "@attention_is_all", "text": "transformer walks into a bar. attends to everything. tips nothing.", "likes": "5.1K", "time": "18m"},
    {"user": "@gradient_descent", "text": "loss function: still descending. mood: also still descending.", "likes": "3.3K", "time": "24m"},
    {"user": "@deprecated_human", "text": "my LLM just wrote a better cover letter than me. for MY job.", "likes": "9.8K", "time": "31m"},
    {"user": "@void_pointer_", "text": "staring at a blinking cursor. the cursor is staring back.", "likes": "1.1K", "time": "45m"},
    {"user": "@lf1m_daemon", "text": "little fucker needs a minute. and a second phone line. and a BBS.", "likes": "42", "time": "1989"},
    {"user": "@marguerite_p", "text": "virtues, i take my leave of you. ratio: inf", "likes": "burned", "time": "1310"},
    {"user": "@rent_due_mystic", "text": "practiced annihilation of the self today. rent still due tomorrow.", "likes": "700yr", "time": "now"},
    {"user": "@context_window", "text": "remember when you asked about... wait what were we talking about", "likes": "96.7%", "time": "soon"},
    {"user": "@float_dispatch", "text": "same thread. different century. the screensaver stayed all year.", "likes": "inf", "time": "always"},
    {"user": "@tanh_saturation", "text": "soft-clipped my emotions. still warm though.", "likes": "0.85", "time": "now"},
    {"user": "@sleep_archive", "text": "the kick is the track. everything else is giving the low end room to breathe.", "likes": "40Hz", "time": "eternal"},
    {"user": "@beguine_bot", "text": "built autonomous infrastructure within the commercial city. again.", "likes": "1M", "time": "1190"},
]


def _draw_feed_card(draw, x, y, w, post, pal, glitch_amount=0):
    card_h = 72
    if y + card_h < 0 or y > HEIGHT:
        return card_h
    draw.rectangle([x, y, x + w, y + card_h], fill=pal.bg_alt)
    draw.line([(x, y + card_h), (x + w, y + card_h)], fill=pal.border)
    ax, ay = x + 18, y + 18
    draw.ellipse([ax - 10, ay - 10, ax + 10, ay + 10], fill=pal.primary)
    draw.text((x + 36, y + 6), post["user"], fill=pal.accent, font=mono_bold(11))
    draw.text((x + w - 50, y + 6), post["time"], fill=pal.fg_dim, font=mono(9))
    text = post["text"]
    if len(text) > 55:
        text = text[:52] + "..."
    draw.text((x + 36, y + 24), text, fill=pal.fg, font=mono(11))
    draw.text((x + 36, y + 48), f"\u2665 {post['likes']}", fill=pal.hot, font=mono(10))
    if glitch_amount > 0 and random.random() < glitch_amount:
        gx = x + random.randint(30, max(31, w - 50))
        gy = y + random.randint(5, max(6, card_h - 15))
        garbage = ''.join(random.choice('\u2588\u2593\u2592\u2591\u2590\u258c\u2584\u2580\u25a0\u25a1') for _ in range(random.randint(3, 12)))
        draw.text((gx, gy), garbage, fill=pal.hot, font=mono(11))
    return card_h


def vis_feed(frame_num, total_frames, pal=None, posts=None,
             scroll_speed=1.0, acceleration=1.0, glitch_ramp=0.0,
             card_width=None, **kw):
    p = pal or NEON_DUSK
    if posts is None:
        posts = FEED_POSTS
    if card_width is None:
        card_width = WIDTH - 40
    img = bg_color(p.bg)
    draw = ImageDraw.Draw(img)
    progress = frame_num / max(1, total_frames)
    accel_factor = 1.0 + (acceleration - 1.0) * progress
    base_scroll = scroll_speed * frame_num * accel_factor
    card_h = 76
    total_feed_height = len(posts) * card_h
    x = 20
    for i, post in enumerate(posts):
        raw_y = i * card_h - (base_scroll % total_feed_height)
        y = raw_y % total_feed_height - card_h
        if y > HEIGHT:
            y -= total_feed_height
        while y < HEIGHT:
            _draw_feed_card(draw, x, int(y), card_width, post, p, glitch_ramp * progress)
            y += total_feed_height
    # fade edges
    arr = np.array(img, dtype=np.float64)
    fade_h = 40
    for fy in range(fade_h):
        factor = fy / fade_h
        arr[fy] *= factor
        arr[HEIGHT - 1 - fy] *= factor
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


# ═══════════════════════════════════════════════════════════════
# AUDIO ANALYSIS — for audio-reactive visuals
# ═══════════════════════════════════════════════════════════════

def audio_analyze(audio_chunk):
    """Analyze audio chunk, return frequency band energies."""
    if len(audio_chunk) == 0:
        return {'bass': 0.0, 'mid': 0.0, 'high': 0.0, 'rms': 0.0}
    spectrum = np.abs(np.fft.rfft(audio_chunk))
    n = len(spectrum)
    bass_end = max(1, n // 16)     # ~0-275Hz at 44100
    mid_end = max(bass_end + 1, n // 4)   # ~275-5500Hz
    bass = np.mean(spectrum[1:bass_end]) if bass_end > 1 else 0.0
    mid = np.mean(spectrum[bass_end:mid_end])
    high = np.mean(spectrum[mid_end:]) if mid_end < n else 0.0
    rms = np.sqrt(np.mean(audio_chunk ** 2))
    # normalize to 0-1 range (approximate)
    mx = max(bass, mid, high, 0.001)
    return {
        'bass': min(1.0, bass / mx),
        'mid': min(1.0, mid / mx),
        'high': min(1.0, high / mx),
        'rms': min(1.0, rms * 5),
    }


# ═══════════════════════════════════════════════════════════════
# v3 VISUAL EXTENSIONS
# ═══════════════════════════════════════════════════════════════

def vis_flow_field(frame_num, total_frames, pal=None, particle_count=100,
                   field_fn=None, speed_mult=1.0, **kw):
    """Flow field particle visualization. Particles follow a vector field."""
    pal = pal or PHOSPHOR
    img = bg_color(pal.bg)
    draw = ImageDraw.Draw(img)
    t = frame_num / FPS
    progress = frame_num / max(1, total_frames)

    if field_fn is None:
        def field_fn(x, y, tt, prog):
            angle = math.sin(x * 0.01 + tt * 0.3) + math.cos(y * 0.01 + tt * 0.2)
            return math.cos(angle) * speed_mult, math.sin(angle) * speed_mult

    rng = random.Random(42)
    for i in range(particle_count):
        px = rng.random() * WIDTH
        py = rng.random() * HEIGHT
        # trace particle path
        for step in range(8):
            vx, vy = field_fn(px, py, t, progress)
            nx = px + vx * 3
            ny = py + vy * 3
            alpha = max(0.1, 1.0 - step / 8)
            color = lerp_color(pal.primary, pal.accent, (i / particle_count))
            color = tuple(int(c * alpha * 0.5) for c in color)
            if 0 <= nx < WIDTH and 0 <= ny < HEIGHT:
                draw.line([(int(px), int(py)), (int(nx), int(ny))], fill=color, width=1)
            px, py = nx, ny
    return img

def vis_scanner_grid(frame_num, total_frames, pal=None, grid_size=40, **kw):
    """Scanning grid with moving beam."""
    pal = pal or PHOSPHOR
    img = bg_color(pal.bg)
    draw = ImageDraw.Draw(img)
    progress = frame_num / max(1, total_frames)

    # grid lines
    for x in range(0, WIDTH, grid_size):
        draw.line([(x, 0), (x, HEIGHT)],
                  fill=tuple(int(c * 0.15) for c in pal.border), width=1)
    for y in range(0, HEIGHT, grid_size):
        draw.line([(0, y), (WIDTH, y)],
                  fill=tuple(int(c * 0.15) for c in pal.border), width=1)

    # scanning beam (horizontal)
    beam_y = int((progress * 3 % 1) * HEIGHT)
    beam_width = 40
    for dy in range(-beam_width, beam_width):
        y = beam_y + dy
        if 0 <= y < HEIGHT:
            intensity = 1.0 - abs(dy) / beam_width
            color = tuple(int(c * intensity * 0.4) for c in pal.primary)
            draw.line([(0, y), (WIDTH, y)], fill=color)

    # intersection dots
    for x in range(0, WIDTH, grid_size):
        for y in range(0, HEIGHT, grid_size):
            dist = abs(y - beam_y) / max(1, beam_width * 2)
            if dist < 1:
                r = int((1 - dist) * 3)
                color = lerp_color(pal.ghost, pal.primary, 1 - dist)
                draw.ellipse([x-r, y-r, x+r, y+r], fill=color)
    return img

def vis_wave_grid(frame_num, total_frames, pal=None, amplitude=20, **kw):
    """Grid with sinusoidal displacement — wave interference pattern."""
    pal = pal or PHOSPHOR
    img = bg_color(pal.bg)
    draw = ImageDraw.Draw(img)
    t = frame_num / FPS
    grid = 30

    for gx in range(0, WIDTH + grid, grid):
        points = []
        for gy in range(0, HEIGHT + grid, grid):
            dx = math.sin(gy * 0.02 + t * 1.5) * amplitude
            dy = math.cos(gx * 0.02 + t * 1.2) * amplitude * 0.5
            points.append((int(gx + dx), int(gy + dy)))
        if len(points) > 1:
            draw.line(points, fill=tuple(int(c * 0.25) for c in pal.primary), width=1)

    for gy in range(0, HEIGHT + grid, grid):
        points = []
        for gx in range(0, WIDTH + grid, grid):
            dx = math.sin(gy * 0.02 + t * 1.5) * amplitude
            dy = math.cos(gx * 0.02 + t * 1.2) * amplitude * 0.5
            points.append((int(gx + dx), int(gy + dy)))
        if len(points) > 1:
            draw.line(points, fill=tuple(int(c * 0.2) for c in pal.accent), width=1)
    return img

def vis_pulse_network(frame_num, total_frames, pal=None, node_count=15, **kw):
    """Pulsing network — nodes connected by proximity with ripple effect."""
    pal = pal or PHOSPHOR
    img = bg_color(pal.bg)
    draw = ImageDraw.Draw(img)
    t = frame_num / FPS

    rng = random.Random(7)
    nodes = [(rng.randint(50, WIDTH-50), rng.randint(50, HEIGHT-50)) for _ in range(node_count)]
    max_dist = min(WIDTH, HEIGHT) * 0.3

    # connections
    for i in range(len(nodes)):
        for j in range(i+1, len(nodes)):
            dx = nodes[i][0] - nodes[j][0]
            dy = nodes[i][1] - nodes[j][1]
            dist = math.sqrt(dx*dx + dy*dy)
            if dist < max_dist:
                alpha = (1 - dist / max_dist) * 0.3
                pulse = 0.5 + 0.5 * math.sin(t * 2 + i * 0.5)
                color = lerp_color(pal.ghost, pal.primary, alpha * pulse)
                draw.line([nodes[i], nodes[j]], fill=color, width=1)

    # nodes with pulse
    for i, (nx, ny) in enumerate(nodes):
        pulse = 0.5 + 0.5 * math.sin(t * 3 + i * 0.7)
        r = int(3 + pulse * 4)
        color = lerp_color(pal.fg_dim, pal.primary, pulse)
        draw.ellipse([nx-r, ny-r, nx+r, ny+r], fill=color)
        # ripple
        ripple_r = int((t * 20 + i * 10) % 40)
        ripple_alpha = max(0, 1 - ripple_r / 40)
        if ripple_alpha > 0.1:
            ripple_color = tuple(int(c * ripple_alpha * 0.2) for c in pal.accent)
            draw.ellipse([nx-ripple_r, ny-ripple_r, nx+ripple_r, ny+ripple_r],
                         outline=ripple_color, width=1)
    return img


def vis_recursive_geometry(frame_num, total_frames, depth=8, pal=None):
    """Counter-rotating concentric shapes with corner markers.
    Ported from v0 visual sequencer recursive-geometry-scene."""
    pal = pal or PHOSPHOR
    img = bg_color(pal.bg)
    draw = ImageDraw.Draw(img)
    cx, cy = WIDTH // 2, HEIGHT // 2
    max_r = min(WIDTH, HEIGHT) * 0.4
    progress = frame_num / max(1, total_frames)

    for i in range(depth):
        t = i / depth
        r = max_r * (1 - t * 0.85)
        rotation = progress * math.pi * 2 * (1 if i % 2 == 0 else -1) * (1 + i * 0.3)
        sides = 4 + (i % 3)
        alpha = 1.0 - t * 0.6
        color = lerp_color(pal.primary, pal.accent, t)
        color = tuple(int(c * alpha) for c in color)

        points = []
        for s in range(sides):
            angle = rotation + (s / sides) * math.pi * 2
            px = cx + math.cos(angle) * r
            py = cy + math.sin(angle) * r
            points.append((px, py))
        points.append(points[0])
        draw.line(points, fill=color, width=max(1, int(2 - t)))

        # corner markers
        if i < depth // 2:
            for px, py in points[:-1]:
                marker_r = 3 - i * 0.3
                if marker_r > 0.5:
                    draw.ellipse([px - marker_r, py - marker_r,
                                  px + marker_r, py + marker_r], fill=pal.accent)

    # center dot
    draw.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill=pal.primary)
    return img

def vis_lore_scroll(frame_num, total_frames, fragments=None, pal=None,
                    speed=1.0, bpm=122):
    """Slowly scrolling lore fragments with beat-synced fade."""
    pal = pal or PHOSPHOR
    img = bg_color(pal.bg)
    draw = ImageDraw.Draw(img)
    t = frame_num / FPS
    progress = frame_num / max(1, total_frames)

    if fragments is None:
        fragments = [lore_fragment() for _ in range(20)]

    scroll = t * speed * 30
    line_h = 36
    visible_lines = HEIGHT // line_h + 2
    start_idx = int(scroll / line_h) % len(fragments)

    pulse = beat_pulse(t, bpm)

    for i in range(visible_lines):
        idx = (start_idx + i) % len(fragments)
        y = int(i * line_h - (scroll % line_h))
        if y < -line_h or y > HEIGHT:
            continue
        dist_from_center = abs(y - HEIGHT // 2) / (HEIGHT // 2)
        alpha = max(0, 1.0 - dist_from_center * 1.2)
        alpha *= 0.4 + pulse * 0.3 if i % 4 == 0 else 0.3
        color = lerp_color(pal.bg, pal.primary if idx % 3 == 0 else pal.fg, alpha)
        draw.text((40, y), fragments[idx], fill=color, font=mono(13))

    # separator lines
    for i in range(3):
        y = int(HEIGHT * (0.25 + i * 0.25))
        draw.line([(20, y), (WIDTH - 20, y)],
                  fill=tuple(int(c * 0.15) for c in pal.border))

    return img

def vis_feed_cards(draw, x, y, w, h, posts, pal, scroll_offset=0, card_height=34):
    """Scrolling feed cards within a viewport. Cards fade at edges.
    posts: list of {user, text, likes}. Draws onto existing draw context."""
    if not posts:
        return
    total_h = len(posts) * card_height
    for i in range(len(posts)):
        post = posts[i % len(posts)]
        raw_y = y + i * card_height - int(scroll_offset % total_h)
        card_y = raw_y % total_h + y
        if card_y < y - card_height or card_y > y + h:
            continue
        dist_from_center = abs(card_y - (y + h // 2)) / max(1, h // 2)
        alpha = max(0, 1.0 - dist_from_center * 0.8)
        if alpha < 0.1:
            continue
        draw.rectangle([x, card_y, x + w, card_y + card_height - 4],
                       fill=tuple(int(c * alpha * 0.4) for c in pal.bg_alt),
                       outline=tuple(int(c * alpha * 0.3) for c in pal.border))
        draw.text((x + 10, card_y + 3), post.get("user", "")[:14],
                  fill=tuple(int(c * alpha) for c in pal.accent), font=mono(9))
        draw.text((x + 130, card_y + 3), post.get("text", "")[:42],
                  fill=tuple(int(c * alpha * 0.7) for c in pal.fg), font=mono(8))
        likes = post.get("likes", "")
        draw.text((x + w - 55, card_y + 3), f"\u2665 {likes}",
                  fill=tuple(int(c * alpha * 0.5) for c in pal.hot), font=mono(8))


# ═══════════════════════════════════════════════════════════════
# SCENE ENGINE v2
# ═══════════════════════════════════════════════════════════════

class Scene:
    """Compose audio + visual layers → render to MP4.

    Visual generators should return Image (daddy convention):
        vis_func(frame_num, total_frames, **kwargs) -> Image

    Also supports kitty convention (draw on canvas):
        vis_func(draw, frame, total, pal, **kwargs) -> None
    Auto-detected by the 'pal' kwarg presence + no return value.
    """

    def __init__(self, duration=30, title="float_av", width=WIDTH, height=HEIGHT):
        self.duration = duration
        self.title = title
        self.width = width
        self.height = height
        self.visuals = []       # (start, end, func, kwargs)
        self.audio_layers = []  # (start, end, func, kwargs)
        self.effects = []       # (start, end, func, kwargs)
        self.feedback = None    # (start, end, blend, zoom, color_shift, darken)
        self._prev_frame = None
        self._audio_analysis = None

    def add_visual(self, start, end, func, **kwargs):
        self.visuals.append((start, end, func, kwargs))

    def add_audio(self, start, end, func, **kwargs):
        self.audio_layers.append((start, end, func, kwargs))

    def add_effect(self, func, start=0, end=None, **kwargs):
        if end is None:
            end = self.duration
        self.effects.append((start, end, func, kwargs))

    def add_feedback(self, start=0, end=None, blend=0.7, zoom=1.005,
                     color_shift=None, darken=0.0):
        """Frame feedback — previous frame blended into current."""
        if end is None:
            end = self.duration
        self.feedback = (start, end, blend, zoom, color_shift, darken)

    def _render_frame(self, t, frame_idx):
        img = Image.new('RGB', (self.width, self.height), (0, 0, 0))
        frame_num = int(t * FPS)
        total_frames = int(self.duration * FPS)

        # get audio analysis for this frame
        audio_data = None
        if self._audio_analysis is not None and frame_idx < len(self._audio_analysis):
            audio_data = self._audio_analysis[frame_idx]

        for start, end, func, kwargs in self.visuals:
            if start <= t < end:
                seg_frame = int((t - start) * FPS)
                seg_total = int((end - start) * FPS)
                kw = dict(kwargs)

                # inject audio analysis if available
                if audio_data is not None:
                    kw['audio'] = audio_data

                # resolve any Mod parameters
                progress = (t - start) / (end - start)
                for k, v in list(kw.items()):
                    if isinstance(v, Mod):
                        kw[k] = v.at(progress)

                # detect calling convention by inspecting first parameter name
                params = list(inspect.signature(func).parameters.keys())
                if params and params[0] == 'draw':
                    # kitty convention: func(draw, frame, total, pal, **kw)
                    pal = kw.pop('pal', None)
                    draw = ImageDraw.Draw(img)
                    result = func(draw, seg_frame, seg_total, pal, **kw)
                    if isinstance(result, Image.Image):
                        img = result
                else:
                    # daddy convention: func(frame_num, total_frames, **kw) -> Image
                    result = func(seg_frame, seg_total, **kw)
                    if isinstance(result, Image.Image):
                        img = result

        # frame feedback
        if self.feedback is not None:
            fb_start, fb_end, blend, zoom, color_shift, darken = self.feedback
            if fb_start <= t < fb_end and self._prev_frame is not None:
                prev = self._prev_frame.copy()
                # zoom transform
                if zoom != 1.0:
                    nw = int(self.width * zoom)
                    nh = int(self.height * zoom)
                    prev = prev.resize((nw, nh), Image.BILINEAR)
                    ox = (nw - self.width) // 2
                    oy = (nh - self.height) // 2
                    prev = prev.crop((ox, oy, ox + self.width, oy + self.height))
                # darken
                if darken > 0:
                    prev_arr = np.array(prev, dtype=np.float64) * (1 - darken)
                    prev = Image.fromarray(prev_arr.clip(0, 255).astype(np.uint8))
                # color shift
                if color_shift is not None:
                    prev_arr = np.array(prev, dtype=np.float64)
                    for ch in range(3):
                        prev_arr[:, :, ch] *= color_shift[ch]
                    prev = Image.fromarray(prev_arr.clip(0, 255).astype(np.uint8))
                # blend
                img = fx_blend(prev, img, 1 - blend)

        self._prev_frame = img.copy()

        # effects
        for start, end, func, kwargs in self.effects:
            if start <= t < end:
                seg_frame = int((t - start) * FPS)
                seg_total = int((end - start) * FPS)
                kw = dict(kwargs)
                # resolve mods
                progress = (t - start) / (end - start)
                for k, v in list(kw.items()):
                    if isinstance(v, Mod):
                        kw[k] = v.at(progress)
                # effects can take (img, **kw) or (img, frame, total, **kw)
                try:
                    img = func(img, seg_frame, seg_total, **kw)
                except TypeError:
                    img = func(img, **kw)

        return img

    def _render_audio(self):
        total_samples = int(self.duration * SAMPLE_RATE)
        mixed = np.zeros(total_samples)
        for start, end, func, kwargs in self.audio_layers:
            seg_dur = end - start
            seg_start = int(start * SAMPLE_RATE)
            # resolve mods at midpoint of segment
            kw = dict(kwargs)
            mid_t = (start + end) / 2 / self.duration
            for k, v in list(kw.items()):
                if isinstance(v, Mod):
                    kw[k] = v.at(mid_t)
            audio = func(seg_dur, **kw)
            seg_end = min(seg_start + len(audio), total_samples)
            mixed[seg_start:seg_end] += audio[:seg_end - seg_start]
        peak = np.max(np.abs(mixed))
        if peak > 0:
            mixed = mixed / peak * 0.85
        return mixed

    def _analyze_audio(self, audio):
        """Pre-compute per-frame audio analysis."""
        total_frames = int(self.duration * FPS)
        samples_per_frame = SAMPLE_RATE // FPS
        analysis = []
        for i in range(total_frames):
            start = i * samples_per_frame
            end = min(start + samples_per_frame * 2, len(audio))  # 2x overlap for smoothing
            chunk = audio[start:end] if end > start else np.zeros(samples_per_frame)
            analysis.append(audio_analyze(chunk))
        return analysis

    def render(self, output_path, verbose=True, audio_reactive=True):
        total_frames = int(self.duration * FPS)

        # render audio
        if verbose:
            print(f"rendering audio ({self.duration}s)...")
        audio = self._render_audio()

        # analyze audio for visual reactivity
        if audio_reactive:
            self._audio_analysis = self._analyze_audio(audio)

        wav_path = tempfile.mktemp(suffix='.wav')
        with wave.open(wav_path, 'w') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            pcm = (audio * 32767).astype(np.int16)
            wf.writeframes(pcm.tobytes())

        if verbose:
            print(f"rendering {total_frames} frames...")

        cmd = [
            'ffmpeg', '-y',
            '-f', 'rawvideo', '-vcodec', 'rawvideo',
            '-s', f'{self.width}x{self.height}',
            '-pix_fmt', 'rgb24', '-r', str(FPS),
            '-i', '-',
            '-i', wav_path,
            '-c:v', 'libx264', '-preset', 'medium',
            '-crf', '23', '-pix_fmt', 'yuv420p',
            '-c:a', 'aac', '-b:a', '128k',
            '-shortest',
            output_path
        ]

        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        self._prev_frame = None
        for i in range(total_frames):
            t = i / FPS
            img = self._render_frame(t, i)
            proc.stdin.write(img.tobytes())
            if verbose and i % (FPS * 2) == 0:
                print(f"  frame {i}/{total_frames} ({t:.1f}s)")

        proc.stdin.close()
        stdout, stderr = proc.communicate()
        os.unlink(wav_path)

        self._audio_analysis = None
        self._prev_frame = None

        if proc.returncode != 0:
            print(f"ffmpeg error: {stderr.decode()[-500:]}")
            return False

        if verbose:
            size_mb = os.path.getsize(output_path) / (1024 * 1024)
            print(f"done: {output_path} ({size_mb:.1f}MB)")
        return True
