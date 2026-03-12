#!/usr/bin/env python3
"""
NOCTURNAL ACCUMULATOR

layers arrive and stay.
nothing replaces. everything stacks.

phase 0: insects — euclidean clicks, perlin-driven gain, field recording energy
phase 1: the body — kick and sub arrive, never leave
phase 2: the wall — distortion layer stacks on top
phase 3: the reach — wide voicings, polyrhythm, the crescendo
phase 4: the resolve — dembow sweetness, everything still underneath

inspired by a strudel.cc composition:
  setcps(125/240)
  phase.gte(1) — the wobble bass stays for every subsequent phase

the float_av evolution: audio layers that persist across phases.
"""
import sys
import os
import math
import random
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from float_av import *

random.seed(2400)
np.random.seed(2400)

DURATION = 56  # seconds — 5 phases need room to breathe
BPM = 126

# Phase boundaries (seconds) — each phase ADDS, previous layers continue
PHASE = [0, 8, 18, 30, 40, 50]  # 0:insects, 1:body, 2:wall, 3:reach, 4:resolve, 5:fade

# ═══════════════════════════════════════════════
# AUDIO: accumulative layers
# each function generates for FULL duration
# but applies its own amplitude envelope based on phase
# ═══════════════════════════════════════════════

def _phase_env(duration, phase_start, fade_in=2.0, fade_out=None, sr=SAMPLE_RATE):
    """Generate amplitude envelope: silent before phase_start, fade in, then sustain.
    If fade_out is None, layer persists to the end."""
    n = int(duration * sr)
    t = np.linspace(0, duration, n)
    env = np.zeros(n)
    # Fade in after phase_start
    active = t >= phase_start
    age = np.where(active, t - phase_start, 0)
    env = np.where(active, np.clip(age / fade_in, 0, 1), 0)
    # Optional fade out at end
    if fade_out is not None:
        end_fade = np.clip((duration - t) / fade_out, 0, 1)
        env *= end_fade
    return env


def _perlin_lfo(duration, speed=1.0, sr=SAMPLE_RATE):
    """Cheap perlin-like noise LFO: smoothed random walk. 0-1 range."""
    n = int(duration * sr)
    # Generate at low rate, interpolate
    control_rate = int(speed * 20)  # ~20 control points per second at speed=1
    num_points = max(2, int(duration * control_rate))
    raw = np.cumsum(np.random.randn(num_points) * 0.3)
    # Normalize to 0-1
    raw = (raw - raw.min()) / (raw.max() - raw.min() + 1e-10)
    # Interpolate to sample rate
    x_raw = np.linspace(0, 1, num_points)
    x_out = np.linspace(0, 1, n)
    return np.interp(x_out, x_raw, raw)


# ─── PHASE 0: Insects ───
# Euclidean sine clicks at high register, perlin gain, stereo drift

def layer_insects(duration, sr=SAMPLE_RATE):
    """Electronic insects at dusk. Euclidean clicks, breathing gain."""
    n = int(duration * sr)
    t = np.linspace(0, duration, n)
    sig = np.zeros(n)

    # C minor high voicing: C6 Eb6 G6 C7 as sine clicks
    freqs = [1047, 1245, 1568, 2093]
    beat_dur = 60.0 / BPM
    step = beat_dur / 4  # 16th notes

    # Euclidean rhythm: 5 hits in 8 slots = [1,0,1,0,1,0,1,1] (Bjorklund)
    euclidean_5_8 = [1, 0, 1, 0, 1, 0, 1, 1]

    # Perlin-like gain modulation
    gain_lfo = _perlin_lfo(duration, speed=2.0, sr=sr)

    total_steps = int(duration / step)
    for i in range(total_steps):
        if euclidean_5_8[i % 8] == 0:
            continue
        idx = int(i * step * sr)
        freq = freqs[i % len(freqs)]
        click_len = min(int(0.012 * sr), n - idx)  # 12ms click
        if click_len > 0:
            ct = np.linspace(0, click_len / sr, click_len)
            click = np.sin(2 * np.pi * freq * ct) * np.exp(-ct * 80)
            # Perlin gain at this moment
            gain_val = 0.08 + gain_lfo[min(idx, n - 1)] * 0.15
            sig[idx:idx + click_len] += gain_val * click

    # Hihat texture layer — dense euclidean 13/16
    euclidean_13_16 = [1,1,1,0,1,1,1,1,0,1,1,1,0,1,1,1]
    hat_lfo = _perlin_lfo(duration, speed=3.0, sr=sr)
    for i in range(total_steps):
        if euclidean_13_16[i % 16] == 0:
            continue
        idx = int(i * step * sr)
        hat_len = min(int(0.008 * sr), n - idx)
        if hat_len > 0:
            ht = np.linspace(0, hat_len / sr, hat_len)
            # Noise burst, HPF feel via differentiation
            hat = np.random.randn(hat_len) * np.exp(-ht * 120)
            hat = np.diff(hat, prepend=0)  # high-pass character
            speed_val = 2 + hat_lfo[min(idx, n - 1)] * 2
            hat *= speed_val / 3  # scale
            gain_val = 0.05 + hat_lfo[min(idx, n - 1)] * 0.08
            sig[idx:idx + hat_len] += gain_val * hat

    # Phase envelope: starts at phase 0, persists forever, fades at very end
    env = _phase_env(duration, PHASE[0], fade_in=3.0, fade_out=4.0, sr=sr)
    return sig * env


# ─── PHASE 1: The Body ───
# Kick + sub bass arrive. phase.gte(1) — they NEVER LEAVE.

def layer_kick(duration, sr=SAMPLE_RATE):
    """Four-on-the-floor. Arrives at phase 1, stays forever."""
    sig = kick(duration, bpm=BPM,
               pattern=[1.0, 0, 0, 0] * 4,
               pitch_start=150, pitch_end=38, punch=0.8, body=0.65,
               click=0.3, decay_rate=11, sr=sr)
    env = _phase_env(duration, PHASE[1], fade_in=2.0, fade_out=3.0, sr=sr)
    return sig * env


def layer_sub(duration, sr=SAMPLE_RATE):
    """Wobble sub. Sawtooth with resonant filter sweep. Persists."""
    n = int(duration * sr)
    t = np.linspace(0, duration, n)

    # F1 / Ab1 alternating per bar
    beat_dur = 60.0 / BPM
    bar_dur = beat_dur * 4
    freq_timeline = np.zeros(n)
    for i in range(int(duration / bar_dur) + 1):
        s = int(i * bar_dur * sr)
        e = min(int((i + 1) * bar_dur * sr), n)
        freq_timeline[s:e] = 43.65 if i % 4 < 3 else 51.91  # F1 / Ab1

    # Sawtooth via phase accumulation
    phase = 2 * np.pi * np.cumsum(freq_timeline) / sr
    saw = 2 * (phase / (2 * np.pi) % 1) - 1

    # Resonant filter sweep driven by perlin
    filter_lfo = _perlin_lfo(duration, speed=0.5, sr=sr)
    cutoff_hz = 200 + filter_lfo * 1000  # 200-1200 Hz

    # Simple smoothing as lowpass (kernel size from cutoff)
    # Apply in chunks for varying cutoff
    chunk_size = sr // 10  # 100ms chunks
    filtered = np.zeros(n)
    for chunk_start in range(0, n, chunk_size):
        chunk_end = min(chunk_start + chunk_size, n)
        mid = (chunk_start + chunk_end) // 2
        cutoff = cutoff_hz[min(mid, n - 1)]
        ks = max(1, int(sr / cutoff / 2))
        if ks > 1:
            kernel = np.ones(ks) / ks
            # Pad chunk for convolution
            pad = ks
            cs = max(0, chunk_start - pad)
            ce = min(n, chunk_end + pad)
            chunk = np.convolve(saw[cs:ce], kernel, mode='same')
            # Extract the right portion
            offset = chunk_start - cs
            length = chunk_end - chunk_start
            filtered[chunk_start:chunk_end] = chunk[offset:offset + length]
        else:
            filtered[chunk_start:chunk_end] = saw[chunk_start:chunk_end]

    # Soft distortion
    sig = np.tanh(filtered * 1.5) * 0.35

    env = _phase_env(duration, PHASE[1], fade_in=3.0, fade_out=3.0, sr=sr)
    return sig * env


def layer_hats(duration, sr=SAMPLE_RATE):
    """Open hats — arrive with the body, stay."""
    sig = hihat(duration, bpm=BPM,
                pattern=[None, ('c', 0.4), None, ('c', 0.3),
                         None, ('c', 0.5), None, ('o', 0.4)] * 2,
                open_decay=0.1, closed_decay=0.02, sr=sr)
    env = _phase_env(duration, PHASE[1], fade_in=4.0, fade_out=3.0, sr=sr)
    return sig * env


# ─── PHASE 2: The Wall ───
# Distortion layer. Kick becomes texture. Shape 0.9 territory.

def layer_wall(duration, sr=SAMPLE_RATE):
    """Industrial pressure wall. Pan Sonic register."""
    n = int(duration * sr)
    t = np.linspace(0, duration, n)

    # F1 square wave, very short release — percussive bass stabs
    beat_dur = 60.0 / BPM
    step = beat_dur / 4
    sig = np.zeros(n)
    for i in range(int(duration / step)):
        idx = int(i * step * sr)
        stab_len = min(int(0.05 * sr), n - idx)
        if stab_len > 0:
            st = np.linspace(0, stab_len / sr, stab_len)
            sig[idx:idx + stab_len] += 0.4 * np.sign(np.sin(2 * np.pi * 43.65 * st)) * np.exp(-st * 20)

    # Heavy distortion — waveshaping near clipping
    sig = np.tanh(sig * 3.0) * 0.3

    # Metal pulse layer — perlin-driven speed
    metal_lfo = _perlin_lfo(duration, speed=0.8, sr=sr)
    for i in range(int(duration / (step / 2))):  # 32nd notes
        idx = int(i * step / 2 * sr)
        ml = min(int(0.015 * sr), n - idx)
        if ml > 0:
            mt = np.linspace(0, ml / sr, ml)
            speed_val = 0.8 + metal_lfo[min(idx, n - 1)] * 0.4
            sig[idx:idx + ml] += 0.08 * np.sin(2 * np.pi * 3000 * speed_val * mt) * np.exp(-mt * 100)

    env = _phase_env(duration, PHASE[2], fade_in=2.0, sr=sr)
    # Wall only active during phase 2 — fades out when phase 3 starts
    # It's the pressure that enables the release
    exit_env = np.ones(n)
    phase3_start = int(PHASE[3] * sr)
    fade_len = int(3.0 * sr)
    if phase3_start + fade_len <= n:
        exit_env[phase3_start:phase3_start + fade_len] = np.linspace(1, 0, fade_len)
        exit_env[phase3_start + fade_len:] = 0
    elif phase3_start < n:
        remaining = n - phase3_start
        exit_env[phase3_start:] = np.linspace(1, 0, remaining)

    return sig * env * exit_env


# ─── PHASE 3: The Reach ───
# Wide voicings, polyrhythmic, organic drums enter electronic space

def layer_reach(duration, sr=SAMPLE_RATE):
    """Wide sawtooth stacks, euclidean rhythm, perlin filter sweep."""
    n = int(duration * sr)
    t = np.linspace(0, duration, n)

    # F minor voiced wide: F2 C3 F3 Ab3 C4
    freqs = [87.3, 130.8, 174.6, 207.7, 261.6]
    beat_dur = 60.0 / BPM
    step = beat_dur / 4

    # Euclidean 11/16 — dense but not maximal
    euclidean_11_16 = [1,1,0,1,1,1,0,1,1,0,1,1,1,0,1,1]

    sig = np.zeros(n)
    gain_lfo = _perlin_lfo(duration, speed=0.5, sr=sr)
    filter_lfo = _perlin_lfo(duration, speed=0.3, sr=sr)

    for freq_idx, freq in enumerate(freqs):
        phase = 2 * np.pi * np.cumsum(np.full(n, freq)) / sr
        saw = 2 * (phase / (2 * np.pi) % 1) - 1
        # Each voice has slightly different amplitude envelope
        voice_gain = (0.08 - freq_idx * 0.01) * (0.5 + gain_lfo * 0.5)
        sig += saw * voice_gain

    # Apply euclidean gating
    gate_sig = np.zeros(n)
    for i in range(int(duration / step)):
        if euclidean_11_16[i % 16] == 0:
            continue
        s = int(i * step * sr)
        e = min(int((i + 0.7) * step * sr), n)  # 70% duty
        if e > s:
            seg_t = np.linspace(0, (e - s) / sr, e - s)
            gate_sig[s:e] = np.exp(-seg_t * 8)  # percussive envelope per hit
    sig *= gate_sig

    # Filter sweep
    cutoff_timeline = 500 + filter_lfo * 4500  # 500-5000 Hz
    # Smooth in larger chunks for this layer
    chunk_size = sr // 5
    filtered = np.zeros(n)
    for cs in range(0, n, chunk_size):
        ce = min(cs + chunk_size, n)
        mid = (cs + ce) // 2
        cutoff = cutoff_timeline[min(mid, n - 1)]
        ks = max(1, int(sr / cutoff / 2))
        if ks > 1:
            kernel = np.ones(ks) / ks
            pad = ks
            ps = max(0, cs - pad)
            pe = min(n, ce + pad)
            chunk = np.convolve(sig[ps:pe], kernel, mode='same')
            offset = cs - ps
            length = ce - cs
            filtered[cs:ce] = chunk[offset:offset + length]
        else:
            filtered[cs:ce] = sig[cs:ce]

    env = _phase_env(duration, PHASE[3], fade_in=4.0, fade_out=4.0, sr=sr)
    return filtered * env


def layer_tabla(duration, sr=SAMPLE_RATE):
    """Polyrhythmic percussion — organic against electronic. t(5,8) rhythm."""
    n = int(duration * sr)
    sig = np.zeros(n)
    beat_dur = 60.0 / BPM
    step = beat_dur / 4

    # Euclidean 5/8 — sparser, polyrhythmic against the 11/16 reach
    euclidean_5_8 = [1, 0, 1, 0, 1, 0, 1, 1]

    # Three "tabla-like" tuned clicks at different pitches
    tabla_freqs = [180, 240, 320]
    for i in range(int(duration / step)):
        if euclidean_5_8[i % 8] == 0:
            continue
        idx = int(i * step * sr)
        freq = tabla_freqs[i % 3]
        tl = min(int(0.06 * sr), n - idx)
        if tl > 0:
            tt = np.linspace(0, tl / sr, tl)
            # Tabla: sine body + noise transient + pitch bend
            body = 0.2 * np.sin(2 * np.pi * freq * (1 + 0.5 * np.exp(-tt * 30)) * tt)
            body *= np.exp(-tt * 15)
            transient = 0.1 * np.random.randn(tl) * np.exp(-tt * 80)
            sig[idx:idx + tl] += body + transient

    env = _phase_env(duration, PHASE[3], fade_in=3.0, fade_out=3.0, sr=sr)
    return sig * env


# ─── PHASE 4: The Resolve ───
# Dembow sweetness. Long sine tones. Delay trails. Tenderness after pressure.

def layer_dembow(duration, sr=SAMPLE_RATE):
    """Dembow kick pattern — reggaeton bones."""
    # bd ~ bd [~ bd] pattern = [1,0,1,0, 0,1,0,0] per 8 steps
    sig = kick(duration, bpm=BPM,
               pattern=[1.0, 0, 0, 0, 1.0, 0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 0],
               pitch_start=100, pitch_end=40, punch=0.6, body=0.5,
               decay_rate=12, sr=sr)
    env = _phase_env(duration, PHASE[4], fade_in=2.0, fade_out=4.0, sr=sr)
    return sig * env


def layer_soul(duration, sr=SAMPLE_RATE):
    """Long warm sine tones. C minor. Release = 2s. The tenderness."""
    n = int(duration * sr)
    t = np.linspace(0, duration, n)

    # C2 G2 C3 Eb3 — cycling slowly
    freqs = [65.4, 98.0, 130.8, 155.6]
    bar_dur = 60.0 / BPM * 4
    sig = np.zeros(n)
    for i in range(int(duration / bar_dur) + 1):
        freq = freqs[i % len(freqs)]
        s = int(i * bar_dur * sr)
        e = min(int((i + 1) * bar_dur * sr), n)
        if e > s:
            seg_t = np.linspace(0, (e - s) / sr, e - s)
            # Long attack, long release
            attack = np.clip(seg_t / 0.5, 0, 1)
            release = np.clip((bar_dur - seg_t) / 2.0, 0, 1)
            sig[s:e] += 0.2 * np.sin(2 * np.pi * freq * seg_t) * attack * release

    # Room/delay feel — add delayed copy
    delay_samples = int(0.375 * 60 / BPM * sr)  # dotted 8th
    if delay_samples < n:
        delayed = np.zeros(n)
        delayed[delay_samples:] = sig[:-delay_samples] * 0.4
        sig += delayed
        # Second delay tap
        delay2 = delay_samples * 2
        if delay2 < n:
            delayed2 = np.zeros(n)
            delayed2[delay2:] = sig[:-delay2] * 0.2
            sig += delayed2

    env = _phase_env(duration, PHASE[4], fade_in=3.0, fade_out=5.0, sr=sr)
    return sig * env


def layer_melody(duration, sr=SAMPLE_RATE):
    """Triangle wave melody. t(3,8) euclidean. Delay feedback. Glacial pan drift."""
    n = int(duration * sr)
    t = np.linspace(0, duration, n)
    sig = np.zeros(n)

    # C4 Eb4 G4 C5
    freqs = [261.6, 311.1, 392.0, 523.3]
    beat_dur = 60.0 / BPM
    step = beat_dur / 4
    euclidean_3_8 = [1, 0, 0, 1, 0, 0, 1, 0]  # very sparse

    for i in range(int(duration / step)):
        if euclidean_3_8[i % 8] == 0:
            continue
        idx = int(i * step * sr)
        freq = freqs[i % len(freqs)]
        note_len = min(int(0.3 * sr), n - idx)
        if note_len > 0:
            nt = np.linspace(0, note_len / sr, note_len)
            # Triangle wave
            tri = 2 * abs(2 * (nt * freq % 1) - 1) - 1
            sig[idx:idx + note_len] += 0.1 * tri * np.exp(-nt * 3)

    # Delay feedback — melody echoes into itself becoming harmony
    delay_samples = int(0.375 * 60 / BPM * sr)
    feedback = 0.5
    for tap in range(1, 6):
        d = delay_samples * tap
        if d < n:
            delayed = np.zeros(n)
            amp = feedback ** tap
            delayed[d:] = sig[:-d] * amp
            sig += delayed

    env = _phase_env(duration, PHASE[4], fade_in=2.0, fade_out=5.0, sr=sr)
    return sig * env


# ═══════════════════════════════════════════════
# VISUALS: phases accumulate visually too
# ═══════════════════════════════════════════════

# Phase palettes
P_INSECTS = Palette(name='insects', bg=(2, 5, 8), bg_alt=(5, 10, 15),
    fg=(80, 200, 120), fg_dim=(30, 80, 50), primary=(0, 180, 80),
    accent=(100, 255, 180), hot=(200, 255, 150), cold=(40, 120, 80),
    ghost=(5, 15, 10), border=(20, 60, 30))

P_BODY = Palette(name='body', bg=(5, 3, 10), bg_alt=(12, 8, 20),
    fg=(200, 180, 220), fg_dim=(80, 60, 100), primary=hex_color('#7D56F4'),
    accent=(0, 200, 100), hot=hex_color('#FF6AC1'), cold=(80, 160, 255),
    ghost=(15, 10, 25), border=(50, 35, 70))

P_WALL = Palette(name='wall', bg=(15, 3, 3), bg_alt=(30, 8, 8),
    fg=(255, 200, 180), fg_dim=(150, 80, 60), primary=(255, 60, 30),
    accent=(255, 120, 0), hot=(255, 20, 20), cold=(200, 50, 0),
    ghost=(30, 8, 5), border=(100, 30, 20))

P_REACH = Palette(name='reach', bg=(3, 5, 15), bg_alt=(8, 12, 30),
    fg=(180, 200, 255), fg_dim=(80, 100, 150), primary=(100, 180, 255),
    accent=hex_color('#C792EA'), hot=(255, 160, 200), cold=(60, 140, 255),
    ghost=(10, 15, 35), border=(50, 70, 120))

P_RESOLVE = Palette(name='resolve', bg=(8, 5, 12), bg_alt=(15, 10, 22),
    fg=(220, 200, 240), fg_dim=(120, 100, 140), primary=hex_color('#FF6AC1'),
    accent=(200, 160, 255), hot=(255, 120, 160), cold=(100, 180, 220),
    ghost=(18, 12, 28), border=(60, 45, 80))


def _current_phase(t):
    """Which phase are we in at time t?"""
    for i in range(len(PHASE) - 1, -1, -1):
        if t >= PHASE[i]:
            return i
    return 0


def vis_accumulator(frame_num, total_frames):
    """Main visual — layers accumulate visually as audio layers stack."""
    t = frame_num / FPS
    progress = t / DURATION
    phase = _current_phase(t)

    # Palette interpolates based on current phase
    palettes = [P_INSECTS, P_BODY, P_WALL, P_REACH, P_RESOLVE]
    if phase < len(palettes) - 1:
        phase_progress = (t - PHASE[phase]) / max(1, PHASE[phase + 1] - PHASE[phase])
        p = palettes[phase].lerp(palettes[min(phase + 1, len(palettes) - 1)], phase_progress * 0.5)
    else:
        p = palettes[-1]

    img = bg_color(p.bg)
    draw = ImageDraw.Draw(img)

    # ── persistent visual layers ──
    # Each layer adds visual elements that stay

    beat_dur = 60.0 / BPM
    beat_phase_val = (t % beat_dur) / beat_dur
    pulse = math.exp(-beat_phase_val * 6)

    # LAYER: insect particles (phase >= 0)
    if t >= PHASE[0]:
        insect_alpha = min(1.0, (t - PHASE[0]) / 3.0)
        if t > DURATION - 4:
            insect_alpha *= max(0, (DURATION - t) / 4)
        for i in range(15):
            ix = int((math.sin(t * 0.3 + i * 1.7) * 0.4 + 0.5) * WIDTH)
            iy = int((math.cos(t * 0.2 + i * 2.3) * 0.4 + 0.5) * HEIGHT)
            # Euclidean flicker
            visible = ((frame_num + i * 3) % 8) < 5  # 5/8
            if visible and 0 < ix < WIDTH and 0 < iy < HEIGHT:
                brightness = int(insect_alpha * (40 + 30 * math.sin(t * 2 + i)))
                c = (0, brightness, int(brightness * 0.6))
                draw.ellipse([ix - 1, iy - 1, ix + 1, iy + 1], fill=c)

    # LAYER: kick pulse ring (phase >= 1)
    if t >= PHASE[1]:
        body_alpha = min(1.0, (t - PHASE[1]) / 2.0)
        if t > DURATION - 3:
            body_alpha *= max(0, (DURATION - t) / 3)
        ring_r = int(pulse * 80 + 20)
        cx, cy = WIDTH // 2, HEIGHT // 2
        ring_color = tuple(int(c * body_alpha * pulse) for c in p.primary)
        draw.ellipse([cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r],
                     outline=ring_color, width=2)
        # Sub wobble line
        sub_y = HEIGHT // 2 + 60
        pts = []
        for x in range(20, WIDTH - 20, 3):
            wobble = math.sin(x * 0.02 + t * 3) * 15 * body_alpha
            wobble += math.sin(x * 0.05 + t * 1.5) * 8 * body_alpha
            pts.append((x, int(sub_y + wobble)))
        if len(pts) > 1:
            sub_color = tuple(int(c * body_alpha * 0.6) for c in p.accent)
            draw.line(pts, fill=sub_color, width=1)

    # LAYER: wall pressure bars (phase >= 2, fades at phase 3)
    if PHASE[2] <= t < PHASE[3] + 3:
        wall_alpha = min(1.0, (t - PHASE[2]) / 2.0)
        if t > PHASE[3]:
            wall_alpha *= max(0, 1 - (t - PHASE[3]) / 3)
        # Horizontal pressure bands
        for band in range(8):
            by = int(HEIGHT * band / 8)
            bh = int(HEIGHT / 8)
            bar_intensity = abs(math.sin(t * 4 + band * 0.7)) * wall_alpha
            if bar_intensity > 0.3:
                bc = tuple(int(c * bar_intensity * 0.3) for c in p.hot)
                draw.rectangle([0, by, WIDTH, by + bh], fill=bc)

    # LAYER: reach voicing arcs (phase >= 3)
    if t >= PHASE[3]:
        reach_alpha = min(1.0, (t - PHASE[3]) / 4.0)
        if t > DURATION - 4:
            reach_alpha *= max(0, (DURATION - t) / 4)
        # Wide arcs representing the sawtooth voices
        voicing_heights = [0.3, 0.4, 0.5, 0.6, 0.7]
        for vi, vh in enumerate(voicing_heights):
            arc_y = int(HEIGHT * vh)
            arc_amp = 30 + vi * 10
            pts = []
            for x in range(0, WIDTH, 4):
                y_val = arc_y + math.sin(x * 0.01 + t * (0.5 + vi * 0.1)) * arc_amp * reach_alpha
                pts.append((x, int(y_val)))
            if len(pts) > 1:
                vc = tuple(int(c * reach_alpha * (0.3 + vi * 0.1)) for c in p.accent)
                draw.line(pts, fill=vc, width=1)

    # LAYER: soul circles (phase >= 4)
    if t >= PHASE[4]:
        soul_alpha = min(1.0, (t - PHASE[4]) / 3.0)
        if t > DURATION - 5:
            soul_alpha *= max(0, (DURATION - t) / 5)
        # Concentric circles pulsing slowly — tenderness
        cx, cy = WIDTH // 2, HEIGHT // 2
        for ring in range(4):
            r = 50 + ring * 40 + math.sin(t * 0.3 + ring) * 10
            alpha_val = soul_alpha * (0.4 - ring * 0.08)
            if alpha_val > 0:
                rc = tuple(int(c * alpha_val) for c in p.primary)
                draw.ellipse([int(cx - r), int(cy - r), int(cx + r), int(cy + r)],
                             outline=rc, width=1)

    # ── HUD: phase indicator ──
    phase_names = ["INSECTS", "BODY", "WALL", "REACH", "RESOLVE"]
    if phase < len(phase_names):
        draw.text((15, HEIGHT - 30), f"PHASE {phase}: {phase_names[phase]}",
                  fill=p.fg_dim, font=mono(10))

    # Layer count
    active_layers = min(phase + 1, 5)
    draw.text((WIDTH - 100, HEIGHT - 30), f"LAYERS: {active_layers}",
              fill=p.fg_dim, font=mono(10))

    # Beat flash
    if pulse > 0.7 and t >= PHASE[1]:
        arr = np.array(img, dtype=np.float64)
        arr += 8 * pulse
        img = Image.fromarray(arr.clip(0, 255).astype(np.uint8))

    return fx_scanlines(img, 0.04)


def vis_title(frame_num, total_frames):
    """Opening."""
    return vis_hero(frame_num, total_frames,
                    text="NOCTURNAL ACCUMULATOR",
                    subtext="layers arrive and stay",
                    pal=P_INSECTS)


def vis_fade(frame_num, total_frames):
    """Final fade."""
    progress = frame_num / max(1, total_frames)
    p = palette_at(progress, P_RESOLVE, VOID)
    img = bg_color(p.bg)
    draw = ImageDraw.Draw(img)

    if progress < 0.5:
        breath = 0.5 + 0.5 * math.sin(frame_num * 0.1)
        if breath > 0.3:
            draw.text((WIDTH // 2 - 5, HEIGHT // 2), "█",
                      fill=alpha_color(p.primary, breath, p.bg), font=mono(20))
    else:
        alpha = min(1.0, (progress - 0.5) * 3)
        fade_val = 1 - max(0, (progress - 0.85) * 7)
        draw_centered(draw, "same thread.", HEIGHT // 2 - 15, serif_bold(36),
                      alpha_color(GOLD, alpha * max(0, fade_val), p.bg))
    return img


# ═══════════════════════════════════════════════
# BUILD: accumulative architecture
# ═══════════════════════════════════════════════

scene = Scene(duration=DURATION, title="NOCTURNAL ACCUMULATOR")

# Visuals
scene.add_visual(0, 2, vis_title)
scene.add_visual(2, DURATION - 4, vis_accumulator)
scene.add_visual(DURATION - 4, DURATION, vis_fade)

# Audio: ALL layers run for FULL duration
# Each layer handles its own phase envelope internally
# This is the key evolution: not sequential segments, but persistent layers

scene.add_audio(0, DURATION, layer_insects)    # phase 0+
scene.add_audio(0, DURATION, layer_kick)       # phase 1+ (silent until PHASE[1])
scene.add_audio(0, DURATION, layer_sub)        # phase 1+
scene.add_audio(0, DURATION, layer_hats)       # phase 1+
scene.add_audio(0, DURATION, layer_wall)       # phase 2 only
scene.add_audio(0, DURATION, layer_reach)      # phase 3+
scene.add_audio(0, DURATION, layer_tabla)      # phase 3+
scene.add_audio(0, DURATION, layer_dembow)     # phase 4+
scene.add_audio(0, DURATION, layer_soul)       # phase 4+
scene.add_audio(0, DURATION, layer_melody)     # phase 4+

# Effects
scene.add_effect(fx_scanlines, opacity=0.03)
scene.add_effect(fx_vignette, strength=0.25)

# Render
output = output_path('nocturnal_accumulator_v1')
scene.render(output)
