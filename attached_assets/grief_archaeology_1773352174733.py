#!/usr/bin/env python3
"""
GRIEF ARCHAEOLOGY — walking through the presets chronologically

each preset encodes a life event as synthesis parameters.
1988 (tick-tick-tick) → 1990 (bbs-refuge) → 1992 (ep0ch-login) →
~2003 (stereo-baptism) → Aug 2022 (why-still-here) → Dec 2025 (uncle-handsome)

the audio walks through time. the visuals show years and lore.
"""
import sys, os, math, random
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import numpy as np
from float_av import *

random.seed(2026)
np.random.seed(2026)

DURATION = 60
BPM = 90

# chronological order
PRESET_ORDER = [
    'tick-tick-tick', 'bbs-refuge', 'ep0ch-login',
    'stereo-baptism', 'why-still-here', 'uncle-handsome',
]

PHASE_DUR = DURATION / len(PRESET_ORDER)
PHASE_TIMES = [i * PHASE_DUR for i in range(len(PRESET_ORDER))]

# palette per preset mood
PRESET_PALETTES = [
    PHOSPHOR,      # tick — clinical green
    MIDNIGHT_KITTY, # bbs — warm purple
    CHARM,         # ep0ch — inviting
    NEON_DUSK,     # stereo-baptism — expansive
    EMBER,         # why-still-here — burning
    P_RESOLVE,     # uncle-handsome — tender
]


# ═══════════════════════════════════════
# AUDIO — each preset gets a layer
# ═══════════════════════════════════════

def make_preset_layer(name, phase_idx):
    def layer(d, sr=SAMPLE_RATE):
        audio = preset_audio(name, d)
        env = phase_env(d, PHASE_TIMES[phase_idx], fade_in=3.0, fade_out=2.0, sr=sr)
        return audio * env * 0.6
    return layer


# ═══════════════════════════════════════
# VISUALS
# ═══════════════════════════════════════

def _current_preset(t):
    for i in range(len(PHASE_TIMES)-1, -1, -1):
        if t >= PHASE_TIMES[i]:
            return i
    return 0

# build lore fragments from presets
PRESET_FRAGMENTS = []
for name in PRESET_ORDER:
    p = GRIEF_PRESETS[name]
    PRESET_FRAGMENTS.extend([
        f"{p['year']}",
        p['lore'],
        lore_for_instrument(p.get('type', 'pad')),
    ])

def vis_main(frame_num, total_frames, **kw):
    t = frame_num / FPS
    progress = t / DURATION
    idx = _current_preset(t)
    p = palette_at_time(t, PRESET_PALETTES, PHASE_TIMES)
    pulse = beat_pulse(t, BPM, sharpness=4.0)
    preset = GRIEF_PRESETS[PRESET_ORDER[idx]]

    img = bg_color(p.bg)

    # recursive geometry as constant background
    geo = vis_recursive_geometry(frame_num, total_frames, depth=6, pal=p)
    img = fx_blend(img, geo, 0.2 + pulse * 0.1)

    draw = ImageDraw.Draw(img)

    # year display — large, centered
    year = preset['year']
    year_alpha = min(1.0, (t - PHASE_TIMES[idx]) / 2)
    draw_centered(draw, year, HEIGHT // 2 - 60,
                  serif_bold(72), alpha_color(p.primary, year_alpha * 0.8, p.bg))

    # lore text
    lore = preset['lore']
    lore_alpha = min(1.0, (t - PHASE_TIMES[idx] - 1) / 2)
    if lore_alpha > 0:
        draw_centered(draw, lore, HEIGHT // 2 + 20,
                      mono(16), alpha_color(p.fg, lore_alpha * 0.7, p.bg))

    # preset name
    name_alpha = min(1.0, (t - PHASE_TIMES[idx] - 0.5) / 1.5)
    if name_alpha > 0:
        draw_centered(draw, PRESET_ORDER[idx].upper(), HEIGHT // 2 - 10,
                      mono_bold(14), alpha_color(p.accent, name_alpha * 0.5, p.bg))

    # scrolling lore fragments on sides
    scroll = t * 15
    for i in range(12):
        frag_idx = (int(scroll / 30) + i) % len(PRESET_FRAGMENTS)
        y = int(i * 30 - (scroll % 30)) + 50
        if 40 < y < HEIGHT - 40:
            dist = abs(y - HEIGHT // 2) / (HEIGHT // 2)
            alpha = max(0, 0.3 - dist * 0.4)
            draw.text((15, y), PRESET_FRAGMENTS[frag_idx],
                      fill=alpha_color(p.fg_dim, alpha, p.bg), font=mono(9))

    # progress indicator
    for i in range(len(PRESET_ORDER)):
        x = 30 + i * (WIDTH - 60) // len(PRESET_ORDER)
        active = i <= idx
        dot_r = 5 if active else 3
        color = p.primary if i == idx else (p.accent if active else p.ghost)
        draw.ellipse([x-dot_r, HEIGHT-30-dot_r, x+dot_r, HEIGHT-30+dot_r], fill=color)
        if i < len(PRESET_ORDER) - 1:
            next_x = 30 + (i+1) * (WIDTH - 60) // len(PRESET_ORDER)
            draw.line([(x+dot_r+2, HEIGHT-30), (next_x-dot_r-2, HEIGHT-30)],
                      fill=p.border if not active else p.fg_dim)

    # beat ring
    if pulse > 0.5:
        r = int(pulse * 40 + 10)
        cx, cy = WIDTH // 2, HEIGHT // 2
        draw.ellipse([cx-r, cy-r, cx+r, cy+r],
                     outline=alpha_color(p.primary, pulse * 0.4, p.bg), width=1)

    return fx_scanlines(img, 0.02)


def vis_title(fn, tf, **kw):
    return vis_hero(fn, tf, text="GRIEF ARCHAEOLOGY",
                    subtext="1988 :: 2025", pal=PHOSPHOR)

def vis_fade(fn, tf, **kw):
    progress = fn / max(1, tf)
    p = palette_at(progress, P_RESOLVE, VOID)
    img = bg_color(p.bg)
    draw = ImageDraw.Draw(img)
    if progress > 0.4:
        a = min(1.0, (progress-0.4)*2.5)
        draw_centered(draw, "same thread.", HEIGHT//2, serif_bold(36),
                      alpha_color(GOLD, a * max(0, 1 - (progress-0.8)*5), p.bg))
    return img


# ═══════════════════════════════════════
# BUILD
# ═══════════════════════════════════════

scene = Scene(duration=DURATION, title="GRIEF ARCHAEOLOGY")

scene.add_visual(0, 2, vis_title)
scene.add_visual(2, DURATION-4, vis_main)
scene.add_visual(DURATION-4, DURATION, vis_fade)

for i, name in enumerate(PRESET_ORDER):
    scene.add_audio(0, DURATION, make_preset_layer(name, i))

# gentle bed: minor scale pluck chord cycling
def l_bed(d, sr=SAMPLE_RATE):
    n = int(d * sr)
    sig = np.zeros(n)
    chords = [chord(65.4, 'minor'), chord(87.3, 'minor'),
              chord(55.0, 'minor'), chord(73.4, 'minor')]
    bar = 60.0 / BPM * 4
    for i in range(int(d / bar) + 1):
        ch = chords[i % len(chords)]
        s, e = int(i*bar*sr), min(int((i+1)*bar*sr), n)
        if e > s:
            st = np.linspace(0, (e-s)/sr, e-s)
            env = np.clip(st/1.5, 0, 1) * np.clip((bar-st)/2, 0, 1)
            for f in ch:
                sig[s:e] += 0.04 * np.sin(2*np.pi*f*st) * env
    sig = env_fade_in(sig, 4.0, sr)
    sig = env_fade_out(sig, 4.0, sr)
    return sig

scene.add_audio(0, DURATION, l_bed)

scene.add_effect(fx_scanlines, opacity=0.02)
scene.add_effect(fx_vignette, strength=0.25)

output = output_path('grief_archaeology')
scene.render(output)
