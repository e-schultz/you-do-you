#!/usr/bin/env python3
"""
NOCTURNAL ACCUMULATOR — v3 port

the evening's work in one piece, now using float_av v3 primitives.

phase 0: FIELD — flow field particles, euclidean insects
phase 1: BODY — kick arrives, scanner grid emerges
phase 2: DRIFT — wave interference, palette shifts to charm, pads swell
phase 3: WALL — scanner goes red, pressure bars, waveshaping
phase 4: GATHER — pulse network, full dashboard, polyrhythm
phase 5: RESOLVE — everything softens, feed cards drift, soul circles

the flow field never stops. the kick never leaves. the dashboard builds, breaks, rebuilds.
"""
import sys, os, math, random
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import numpy as np
from float_av import *

random.seed(2026)
np.random.seed(2026)

DURATION = 84
BPM = 122

PHASES = [
    (0, 'field'), (10, 'body'), (22, 'drift'),
    (36, 'wall'), (50, 'gather'), (66, 'resolve'),
]
PHASE_TIMES = [p[0] for p in PHASES]
FADE_OUT = 78

PAL_CHAIN = [PHOSPHOR, PHOSPHOR, CHARM, EMBER, NEON_DUSK, SEQUENCER]


# ═══════════════════════════════════════
# AUDIO — 10 layers, self-enveloped via v3 primitives
# ═══════════════════════════════════════

def l_insects(d, sr=SAMPLE_RATE):
    n = int(d * sr)
    sig = np.zeros(n)
    step = 60.0 / BPM / 4
    freqs = scale_freqs(1047, 'pentatonic', 1)[:4]
    eu = [1, 0, 1, 0, 1, 0, 1, 1]
    gl = random_walk_lfo(d, 2, sr)
    for i in range(int(d / step)):
        if eu[i % len(eu)] == 0:
            continue
        idx = int(i * step * sr)
        cl = min(int(0.012 * sr), n - idx)
        if cl > 0:
            ct = np.linspace(0, cl / sr, cl)
            sig[idx:idx+cl] += (0.06 + gl[min(idx, n-1)] * 0.12) * \
                np.sin(2 * np.pi * freqs[i % len(freqs)] * ct) * np.exp(-ct * 80)
    # hats
    he = [1,1,1,0,1,1,1,1,0,1,1,1,0,1,1,1]
    for i in range(int(d / step)):
        if he[i % len(he)] == 0:
            continue
        idx = int(i * step * sr)
        hl = min(int(0.006 * sr), n - idx)
        if hl > 0:
            sig[idx:idx+hl] += 0.04 * np.diff(
                np.random.randn(hl) * np.exp(-np.linspace(0, hl/sr, hl) * 150), prepend=0)
    return sig * phase_env(d, PHASE_TIMES[0], 3, 6, sr)

def l_kick(d, sr=SAMPLE_RATE):
    return kick(d, bpm=BPM, pattern=[1,0,0,0]*4, pitch_start=150, pitch_end=36,
                punch=0.85, body=0.7, click=0.3, decay_rate=10, sr=sr) * \
        phase_env(d, PHASE_TIMES[1], 2, 3, sr)

def l_sub(d, sr=SAMPLE_RATE):
    n = int(d * sr)
    t = np.linspace(0, d, n)
    bar = 60.0 / BPM * 4
    root = scale_freqs(43.65, 'minor', 1)[0]
    fifth = scale_freqs(43.65, 'minor', 1)[4] if len(scale_freqs(43.65, 'minor', 1)) > 4 else 51.91
    ft = np.full(n, root)
    for i in range(int(d / bar)):
        if i % 4 == 3:
            s, e = int(i*bar*sr), min(int((i+1)*bar*sr), n)
            ft[s:e] = fifth
    ph = 2 * np.pi * np.cumsum(ft) / sr
    saw = 2 * (ph / (2*np.pi) % 1) - 1
    fl = random_walk_lfo(d, 0.4, sr)
    co = 180 + fl * 1200
    filt = lowpass(saw, co.mean())
    return (np.tanh(filt * 1.8) * 0.35) * phase_env(d, PHASE_TIMES[1], 3, 3, sr)

def l_hats(d, sr=SAMPLE_RATE):
    return hihat(d, bpm=BPM,
        pattern=[None,('c',0.35),None,('c',0.25),None,('c',0.4),None,('o',0.35)]*2,
        open_decay=0.12, closed_decay=0.02, sr=sr) * \
        phase_env(d, PHASE_TIMES[1], 4, 3, sr)

def l_drift(d, sr=SAMPLE_RATE):
    n = int(d * sr)
    sig = np.zeros(n)
    chords_data = [chord(174.6, 'minor'), chord(138.6, 'minor'),
                   chord(207.7, 'major'), chord(155.6, 'minor')]
    cd = 60.0 / BPM * 8
    for ci in range(int(d / cd) + 1):
        ch = chords_data[ci % len(chords_data)]
        s, e = int(ci*cd*sr), min(int((ci+1)*cd*sr), n)
        if e <= s:
            continue
        st = np.linspace(0, (e-s)/sr, e-s)
        env = np.clip(st/2, 0, 1) * np.clip((cd-st)/2.5, 0, 1)
        for f in ch:
            sig[s:e] += 0.06 * np.sin(2*np.pi*f*st) * env
            sig[s:e] += 0.04 * np.sin(2*np.pi*(f+0.3)*st) * env
    return sig * phase_env(d, PHASE_TIMES[2], 6, 5, sr)

def l_wall(d, sr=SAMPLE_RATE):
    n = int(d * sr)
    step = 60.0 / BPM / 4
    sig = np.zeros(n)
    for i in range(int(d / step)):
        idx = int(i * step * sr)
        sl = min(int(0.05 * sr), n - idx)
        if sl > 0:
            st = np.linspace(0, sl/sr, sl)
            sig[idx:idx+sl] += 0.45 * np.sign(np.sin(2*np.pi*43.65*st)) * np.exp(-st*18)
    sig = np.tanh(sig * 3.5) * 0.3
    return sig * phase_window(d, PHASE_TIMES[3], PHASE_TIMES[4], 2, 3, sr)

def l_reach(d, sr=SAMPLE_RATE):
    n = int(d * sr)
    freqs = scale_freqs(87.3, 'minor', 1)[:5]
    eu = euclidean_with_accent(11, 16, accent_every=4)
    step = 60.0 / BPM / 4
    sig = np.zeros(n)
    gl = random_walk_lfo(d, 0.4, sr)
    for fi, f in enumerate(freqs):
        ph = 2*np.pi*np.cumsum(np.full(n, f))/sr
        saw = 2*(ph/(2*np.pi)%1)-1
        sig += saw * (0.07-fi*0.008) * (0.4+gl*0.6)
    gs = np.zeros(n)
    for i in range(int(d / step)):
        vel = eu[i % len(eu)]
        if vel == 0:
            continue
        s, e = int(i*step*sr), min(int((i+0.7)*step*sr), n)
        if e > s:
            gs[s:e] = vel * np.exp(-np.linspace(0, (e-s)/sr, e-s)*7)
    sig *= gs
    filt = lowpass(sig, 2000)
    return filt * phase_env(d, PHASE_TIMES[4], 4, 4, sr)

def l_soul(d, sr=SAMPLE_RATE):
    n = int(d * sr)
    t = np.linspace(0, d, n)
    freqs = scale_freqs(65.4, 'minor', 1)[:4]
    bar = 60.0 / BPM * 4
    sig = np.zeros(n)
    for i in range(int(d / bar) + 1):
        f = freqs[i % len(freqs)]
        s, e = int(i*bar*sr), min(int((i+1)*bar*sr), n)
        if e > s:
            st = np.linspace(0, (e-s)/sr, e-s)
            sig[s:e] += 0.18*np.sin(2*np.pi*f*st)*np.clip(st/0.8,0,1)*np.clip((bar-st)/2.5,0,1)
    sig = feedback_delay(sig, delay_ms=0.375*60/BPM*1000, feedback=0.45)
    return sig * phase_env(d, PHASE_TIMES[5], 3, 6, sr)

def l_melody(d, sr=SAMPLE_RATE):
    n = int(d * sr)
    sig = np.zeros(n)
    freqs = scale_freqs(261.6, 'pentatonic', 1)[:4]
    step = 60.0 / BPM / 4
    eu = [1, 0, 0, 1, 0, 0, 1, 0]
    for i in range(int(d / step)):
        if eu[i % len(eu)] == 0:
            continue
        idx = int(i * step * sr)
        f = freqs[i % len(freqs)]
        nl = min(int(0.35 * sr), n - idx)
        if nl > 0:
            nt = np.linspace(0, nl/sr, nl)
            sig[idx:idx+nl] += 0.08*(2*abs(2*(nt*f%1)-1)-1)*np.exp(-nt*2.5)
    sig = feedback_delay(sig, delay_ms=0.375*60/BPM*1000, feedback=0.45)
    return sig * phase_env(d, PHASE_TIMES[5], 2, 6, sr)


# ═══════════════════════════════════════
# VISUALS
# ═══════════════════════════════════════

def _phase_idx(t):
    for i in range(len(PHASE_TIMES)-1, -1, -1):
        if t >= PHASE_TIMES[i]:
            return i
    return 0

def vis_main(frame_num, total_frames, **kw):
    t = frame_num / FPS
    ph = _phase_idx(t)
    progress = t / DURATION
    p = palette_at_time(t, PAL_CHAIN, PHASE_TIMES)
    pulse = beat_pulse(t, BPM)

    img = bg_color(p.bg)

    # PHASE 0+: Flow field (the constant)
    if t >= PHASE_TIMES[0]:
        ff_alpha = min(1.0, (t - PHASE_TIMES[0]) / 3)
        if t > DURATION - 6:
            ff_alpha *= max(0, (DURATION - t) / 6)
        ff_img = vis_flow_field(frame_num, total_frames, pal=p,
                                particle_count=150, speed_mult=1.2)
        img = fx_blend(img, ff_img, ff_alpha * 0.7)

    # PHASE 1+: Scanner grid
    if t >= PHASE_TIMES[1]:
        sg_alpha = min(0.4, (t - PHASE_TIMES[1]) / 8)
        if PHASE_TIMES[3] <= t < PHASE_TIMES[4] + 2:
            sg_alpha = min(0.8, sg_alpha + (t - PHASE_TIMES[3]) / 4 * 0.4)
        if t > DURATION - 4:
            sg_alpha *= max(0, (DURATION - t) / 4)
        sg_pal = Palette(name='sg', bg=p.bg, bg_alt=p.bg_alt, fg=p.fg, fg_dim=p.fg_dim,
            primary=p.primary if ph != 3 else p.hot,
            accent=p.accent, hot=p.hot, cold=p.cold, ghost=p.ghost, border=p.border)
        phase_dur = PHASE_TIMES[min(ph+1, len(PHASE_TIMES)-1)] - PHASE_TIMES[ph] if ph < len(PHASE_TIMES)-1 else 8
        scan_prog = ((t - PHASE_TIMES[ph]) % phase_dur) / phase_dur
        sg_img = vis_scanner_grid(int(scan_prog * total_frames), total_frames, pal=sg_pal, grid_size=50)
        img = fx_blend(img, sg_img, sg_alpha)

    # PHASE 2: Wave interference
    if PHASE_TIMES[2] <= t < PHASE_TIMES[4] + 4:
        wg_alpha = min(0.35, (t - PHASE_TIMES[2]) / 6)
        if t > PHASE_TIMES[3]:
            wg_alpha *= max(0, 1 - (t - PHASE_TIMES[3]) / 8)
        wg_img = vis_wave_grid(frame_num, total_frames, pal=p, amplitude=15 + progress*15)
        img = fx_blend(img, wg_img, wg_alpha)

    # PHASE 4: Pulse network
    if t >= PHASE_TIMES[4]:
        pn_alpha = min(0.5, (t - PHASE_TIMES[4]) / 5)
        if t > DURATION - 5:
            pn_alpha *= max(0, (DURATION - t) / 5)
        pn_img = vis_pulse_network(frame_num, total_frames, pal=p, node_count=20)
        img = fx_blend(img, pn_img, pn_alpha * 0.6)

    # ── TUI chrome ──
    draw = ImageDraw.Draw(img)

    # PHASE 1: Kick ring + first box
    if t >= PHASE_TIMES[1]:
        ba = min(1.0, (t - PHASE_TIMES[1]) / 4)
        if t > DURATION - 4:
            ba *= max(0, (DURATION - t) / 4)
        r = int(pulse * 70 + 15)
        cx, cy = WIDTH // 2, HEIGHT // 2
        rc = tuple(int(c * ba * pulse) for c in p.primary)
        draw.ellipse([cx-r, cy-r, cx+r, cy+r], outline=rc, width=2)
        if ba > 0.3:
            vis_tui_box(draw, 15, HEIGHT-120, 200, 75, p,
                        title="KICK" if ba > 0.5 else None,
                        content_lines=[(f"punch: {pulse:.2f}", None)] if ba > 0.6 else None)

    # PHASE 2: Dashboard boxes
    if t >= PHASE_TIMES[2] and ph >= 2 and ph != 3:
        da = min(1.0, (t - PHASE_TIMES[2]) / 5)
        if t > DURATION - 5:
            da *= max(0, (DURATION - t) / 5)
        if da > 0.4:
            vis_tui_box(draw, 15, 40, 285, 80, p, title="OSCILLATORS",
                content_lines=[("sub: 43.65 Hz (F1)", p.accent),
                               ("drift: Fm>Db>Ab>Eb", p.fg_dim)])
            vis_tui_box(draw, 320, 40, 300, 80, p, title="FILTER",
                content_lines=[("cutoff: perlin(0.4)", p.accent),
                               ("range: 180>1380 Hz", p.fg_dim)])

    # PHASE 3: Wall — pressure
    if PHASE_TIMES[3] <= t < PHASE_TIMES[4] + 3:
        wa = min(1.0, (t - PHASE_TIMES[3]) / 2)
        if t >= PHASE_TIMES[4]:
            wa *= max(0, 1 - (t - PHASE_TIMES[4]) / 3)
        for band in range(10):
            by = int(HEIGHT * band / 10)
            intensity = abs(math.sin(t * 5 + band * 0.8)) * wa
            if intensity > 0.25:
                draw.rectangle([0, by, WIDTH, by + HEIGHT // 10],
                    fill=tuple(int(c * intensity * 0.2) for c in p.hot))
        if wa > 0.3:
            jx, jy = random.randint(-int(wa*10), int(wa*10)), random.randint(-int(wa*6), int(wa*6))
            wp = Palette(name='w', bg=p.bg, bg_alt=p.bg_alt, fg=p.fg, fg_dim=p.fg_dim,
                primary=lerp_color(p.primary, p.hot, wa), accent=lerp_color(p.accent, p.hot, wa*0.7),
                hot=p.hot, cold=p.cold, ghost=p.ghost,
                border=lerp_color(p.border, p.hot, wa))
            vis_tui_box(draw, 100+jx, 180+jy, 440, 90, wp,
                title="SYSTEM PRESSURE",
                content_lines=[(f"waveshape: tanh(x * 3.5)", wp.accent),
                               (f"distort: {wa:.0%}", wp.hot)])

    # PHASE 4: Full dashboard
    if t >= PHASE_TIMES[4] and ph >= 4:
        ca = min(1.0, (t - PHASE_TIMES[4]) / 4)
        if t > DURATION - 5:
            ca *= max(0, (DURATION - t) / 5)
        if ca > 0.3:
            gradient_bar(draw, 0, 0, WIDTH, 3, p.primary, p.hot)
            draw.text((15, 8), "NOCTURNAL ACCUMULATOR", fill=p.primary, font=mono_bold(14))
            layers = sum(1 for ps in PHASE_TIMES[:-1] if t >= ps)
            draw.text((WIDTH-130, 10), f"LAYERS: {layers}/6", fill=p.fg_dim, font=mono(11))
            draw.line([(15, 28), (WIDTH-15, 28)], fill=p.border)
            gradient_bar(draw, 0, HEIGHT-3, WIDTH, 3, p.cold, p.accent)

    # PHASE 5: Feed cards + soul circles
    if t >= PHASE_TIMES[5]:
        ra = min(1.0, (t - PHASE_TIMES[5]) / 3)
        if t > DURATION - 6:
            ra *= max(0, (DURATION - t) / 6)
        scroll = (t - PHASE_TIMES[5]) * 25
        vis_feed_cards(draw, 20, 270, WIDTH-40, HEIGHT-290, FEED_POSTS, p,
                       scroll_offset=scroll, card_height=34)
        # soul circles
        cx, cy = WIDTH // 2, HEIGHT // 2 - 30
        for ring in range(4):
            r_size = 35 + ring * 30 + math.sin(t * 0.25 + ring * 0.8) * 10
            ral = ra * (0.3 - ring * 0.05)
            if ral > 0:
                draw.ellipse([int(cx-r_size), int(cy-r_size), int(cx+r_size), int(cy+r_size)],
                    outline=tuple(int(c * ral) for c in p.primary), width=1)

    # HUD
    phase_names = ["FIELD", "BODY", "DRIFT", "WALL", "GATHER", "RESOLVE"]
    if ph < len(phase_names):
        draw.text((12, HEIGHT-20), f"PHASE {ph}: {phase_names[ph]}", fill=p.fg_dim, font=mono(9))

    # Beat flash
    if pulse > 0.65 and t >= PHASE_TIMES[1]:
        arr = np.array(img, dtype=np.float64)
        arr += 5 * pulse
        img = Image.fromarray(arr.clip(0, 255).astype(np.uint8))

    return fx_scanlines(img, 0.03)


def vis_title(fn, tf, **kw):
    return vis_hero(fn, tf, text="NOCTURNAL ACCUMULATOR",
                    subtext=lore_pair('float'), pal=PHOSPHOR)

def vis_fade(fn, tf, **kw):
    progress = fn / max(1, tf)
    p = palette_at(progress, SEQUENCER, VOID)
    img = bg_color(p.bg)
    draw = ImageDraw.Draw(img)
    if progress > 0.5:
        a = min(1.0, (progress-0.5)*3)
        f = 1 - max(0, (progress-0.85)*7)
        draw_centered(draw, "same thread.", HEIGHT//2-15,
                      serif_bold(36), alpha_color(GOLD, a*max(0,f), p.bg))
    return img


# ═══════════════════════════════════════
# BUILD
# ═══════════════════════════════════════

scene = Scene(duration=DURATION, title="NOCTURNAL ACCUMULATOR — v3")

scene.add_visual(0, 2, vis_title)
scene.add_visual(2, DURATION-4, vis_main)
scene.add_visual(DURATION-4, DURATION, vis_fade)

scene.add_audio(0, DURATION, l_insects)
scene.add_audio(0, DURATION, l_kick)
scene.add_audio(0, DURATION, l_sub)
scene.add_audio(0, DURATION, l_hats)
scene.add_audio(0, DURATION, l_drift)
scene.add_audio(0, DURATION, l_wall)
scene.add_audio(0, DURATION, l_reach)
scene.add_audio(0, DURATION, l_soul)
scene.add_audio(0, DURATION, l_melody)

scene.add_effect(fx_scanlines, opacity=0.02)
scene.add_effect(fx_vignette, strength=0.2)

output = output_path('nocturnal_accumulator_v3')
scene.render(output)
