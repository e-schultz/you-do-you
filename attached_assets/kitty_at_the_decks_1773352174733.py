"""
kitty_at_the_decks.py — =^._.^= drops a set

A procedural video art piece about the liminal space between
sessions. The terminal as instrument. ctx:: markers as lyrics.
The cursor blink as metronome.

Three movements:
  I.   BOOT     — void to phosphor, the server wakes
  II.  SESSION  — the work happens, palettes shift, glitches accumulate
  III. COMPACT  — context compresses, everything fades to markers
"""

import sys, os, random, math
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from float_av import *

# ── config ────────────────────────────────────────────────────

DURATION = 45  # seconds
BPM = 128
OUTPUT = os.path.expanduser("~/float-hub/inbox/kitty-at-the-decks.mp4")

# ── custom visuals ────────────────────────────────────────────

CTX_MARKERS = [
    "ctx::2026-03-10 @ 11:22 PM [project::floatty] [mode::deep]",
    "ctx::2026-03-09 @ 06:41 AM [project::rangle/pharmacy] rangle:sync W11",
    "ctx::2026-03-08 @ 02:38 AM [project::floatty] makeamazing-v2 parked",
    "ctx::2026-03-07 @ 04:15 PM [project::float-hub] portless architecture",
    "ctx::2026-03-05 @ 01:50 AM [project::float-hub] techcraft: door that claude builds",
    "mode::archaeology — turtling through the logs",
    "mode::execution — cowboy builds, kitty ships",
    "mode::synthesis — bridges between sessions",
    "sysop::heartbeat — float-box alive, mutagen syncing",
    "project::floatty — the outline remembers what you forget",
]

BOOT_LINES = [
    "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
    "🐱 FLOAT-BBS: You are kitty",
    "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
    "",
    "  floatctl bbs inbox --persona kitty",
    "  floatctl bbs memory list --persona kitty",
    "",
    "  You have external memory now. Use it.",
    "",
    "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
    "  TUI: running (PID 28482, pane %41)",
    "  Focus: ACTIVE",
    "  Server: healthy (port 8765)",
    "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
]

SESSION_LOG = [
    "  11:22  floatty     ctx:: markers as instrument",
    "  11:18  float-hub   meeting-wrap: pharmacy daily scrum",
    "  10:43  float-hub   daily-sync + rangle headlines",
    "  09:15              skim fuzzy finder shell integration",
    "  08:15              brain boot → context restored",
    "  02:38  floatty     makeamazing-v2 branch parked",
    "  02:27              Claude runtime config: cwd, 300s timeout",
    "  02:02              makeamazing:: v2 iframe srcdoc shipped",
    "  01:50  float-hub   techcraft post: door that claude builds",
    "  01:37  floatty     FLO-313 door:: handler filed",
    "  12:53  floatty     makeamazing:: v1 shipped (13 files, 746 tests)",
    "  12:25  evna-next   PR #5 docs → CHANGELOG (763 lines)",
]

def vis_cursor_blink(draw, frame, total, pal, **kw):
    """A lonely cursor blinking in the void"""
    draw.rectangle([0, 0, WIDTH, HEIGHT], fill=pal.bg)
    if (frame // 12) % 2 == 0:  # blink every 0.5s
        try:
            font = ImageFont.truetype(FONT_PATH, 20)
        except:
            font = ImageFont.load_default()
        x, y = 30, HEIGHT // 2
        draw.text((x, y), "█", fill=pal.primary, font=font)

def vis_boot_sequence(draw, frame, total, pal, **kw):
    """Terminal boot animation — lines appearing one by one"""
    draw.rectangle([0, 0, WIDTH, HEIGHT], fill=pal.bg)
    try:
        font = ImageFont.truetype(FONT_PATH, 14)
    except:
        font = ImageFont.load_default()

    t = frame / total
    visible_lines = int(t * len(BOOT_LINES) * 1.5)

    for i, line in enumerate(BOOT_LINES):
        if i > visible_lines:
            break
        y = 60 + i * 22
        # typing effect for current line
        if i == visible_lines:
            frac = (t * len(BOOT_LINES) * 1.5) - visible_lines
            line = line[:int(len(line) * frac)]
        color = pal.accent if "🐱" in line else (pal.border if "━" in line else pal.fg)
        draw.text((30, y), line, fill=color, font=font)

    # cursor at end of last visible line
    if visible_lines < len(BOOT_LINES) and (frame // 8) % 2 == 0:
        ly = 60 + min(visible_lines, len(BOOT_LINES) - 1) * 22
        draw.text((30 + len(BOOT_LINES[min(visible_lines, len(BOOT_LINES)-1)]) * 8, ly),
                   "█", fill=pal.primary, font=font)

def vis_ctx_rain(draw, frame, total, pal, **kw):
    """ctx:: markers falling like rain / matrix-style"""
    draw.rectangle([0, 0, WIDTH, HEIGHT], fill=pal.bg)
    try:
        font = ImageFont.truetype(FONT_PATH, 11)
    except:
        font = ImageFont.load_default()

    t = frame / total
    random.seed(42)  # deterministic rain

    for i in range(15):
        marker = CTX_MARKERS[i % len(CTX_MARKERS)]
        x = (random.randint(0, WIDTH) + frame * (1 + i % 3)) % (WIDTH + 200) - 100
        base_y = random.randint(-200, HEIGHT + 200)
        y = (base_y + frame * (2 + i % 4)) % (HEIGHT + 300) - 150

        # fade based on y position
        alpha = max(0.2, 1 - abs(y - HEIGHT/2) / (HEIGHT/2))
        if "project::" in marker:
            color = tuple(int(c * alpha) for c in pal.accent)
        elif "mode::" in marker:
            color = tuple(int(c * alpha) for c in pal.primary)
        elif "sysop::" in marker:
            color = tuple(int(c * alpha) for c in pal.hot)
        else:
            color = tuple(int(c * alpha) for c in pal.fg)

        draw.text((x % WIDTH - 50, y), marker[:50], fill=color, font=font)

def vis_timelog(draw, frame, total, pal, **kw):
    """The timelog as visual poetry"""
    draw.rectangle([0, 0, WIDTH, HEIGHT], fill=pal.bg)
    try:
        font = ImageFont.truetype(FONT_PATH, 13)
        font_header = ImageFont.truetype(FONT_PATH, 18)
    except:
        font = font_header = ImageFont.load_default()

    t = frame / total

    # header
    draw.text((30, 30), "## timelog", fill=pal.primary, font=font_header)
    draw.rectangle([30, 55, WIDTH - 30, 57], fill=pal.border)

    # reveal lines progressively
    visible = int(t * len(SESSION_LOG) * 1.3)
    for i, line in enumerate(SESSION_LOG):
        if i > visible:
            break
        y = 70 + i * 24

        # highlight the current line being "typed"
        if i == visible:
            frac = (t * len(SESSION_LOG) * 1.3) - visible
            line = line[:int(len(line) * frac)]
            color = pal.accent
        else:
            # time column in dim, rest in fg
            color = pal.fg if line.strip() else pal.fg_dim

        draw.text((30, y), line, fill=color, font=font)

def vis_compact_notice(draw, frame, total, pal, **kw):
    """Context compaction warning — the session is ending"""
    draw.rectangle([0, 0, WIDTH, HEIGHT], fill=pal.bg)
    try:
        font = ImageFont.truetype(FONT_PATH, 14)
        font_big = ImageFont.truetype(FONT_PATH, 22)
        font_sm = ImageFont.truetype(FONT_PATH, 11)
    except:
        font = font_big = font_sm = ImageFont.load_default()

    t = frame / total

    # warning box
    box_y = 100
    draw.rectangle([60, box_y, WIDTH - 60, box_y + 200], outline=pal.hot, width=2)
    draw.text((80, box_y + 15), "CONTEXT APPROACHING LIMIT", fill=pal.hot, font=font_big)
    draw.rectangle([80, box_y + 45, WIDTH - 80, box_y + 47], fill=pal.ghost)

    compact_lines = [
        "Compressing 157k tokens → 19k summary",
        "Preserving: ctx:: markers, file paths, decisions",
        "Discarding: tool output, intermediate search results",
        "",
        "The outline remembers. The markers survive.",
        "Pick up where you left off.",
        "",
        "=^._.^=",
    ]

    for i, line in enumerate(compact_lines):
        if i > int(t * len(compact_lines) * 1.5):
            break
        y = box_y + 60 + i * 20
        color = pal.fg if line else pal.ghost
        if "=^._.^=" in line:
            color = pal.accent
        draw.text((80, y), line, fill=color, font=font_sm)

def vis_catface(draw, frame, total, pal, **kw):
    """The kitty face — =^._.^= — centered, breathing"""
    draw.rectangle([0, 0, WIDTH, HEIGHT], fill=pal.bg)
    try:
        font = ImageFont.truetype(FONT_PATH, 48)
        font_sub = ImageFont.truetype(FONT_PATH, 14)
    except:
        font = font_sub = ImageFont.load_default()

    t = frame / total
    # gentle breathing motion
    breathe = math.sin(t * math.pi * 4) * 3

    text = "=^._.^="
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    x = (WIDTH - tw) // 2
    y = HEIGHT // 2 - 30 + int(breathe)

    draw.text((x, y), text, fill=pal.primary, font=font)

    # subtitle fades in
    if t > 0.3:
        sub_alpha = min(1, (t - 0.3) / 0.3)
        sub_color = tuple(int(c * sub_alpha) for c in pal.fg_dim)
        sub = "boring-core reliability. context-first."
        sb = draw.textbbox((0, 0), sub, font=font_sub)
        sx = (WIDTH - (sb[2] - sb[0])) // 2
        draw.text((sx, y + 60), sub, fill=sub_color, font=font_sub)

# ── custom audio ──────────────────────────────────────────────

def modem_handshake(duration, **kw):
    """That beautiful dial-up negotiation sound"""
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration), endpoint=False)
    # sweeping tones
    freq1 = 1200 + 800 * np.sin(2 * np.pi * 3 * t)
    freq2 = 2400 - 600 * np.sin(2 * np.pi * 5 * t)
    signal = 0.15 * np.sin(2 * np.pi * freq1 * t / SAMPLE_RATE * np.arange(len(t)))
    signal += 0.1 * np.sin(2 * np.pi * freq2 * t / SAMPLE_RATE * np.arange(len(t)))
    # add some digital chatter
    bits = np.sign(np.sin(2 * np.pi * 150 * t)) * 0.05
    signal += bits * np.exp(-2 * t)  # fade the chatter
    return np.tanh(signal)

def terminal_hum(duration, root=55, **kw):
    """Low electrical hum — the machine breathing"""
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration), endpoint=False)
    hum = 0.08 * np.sin(2 * np.pi * root * t)
    hum += 0.04 * np.sin(2 * np.pi * root * 2 * t)
    hum += 0.02 * np.sin(2 * np.pi * root * 3 * t)
    # slight warble
    hum *= 1 + 0.1 * np.sin(2 * np.pi * 0.3 * t)
    return hum

def ctx_ping(duration, bpm=128, **kw):
    """Short metallic pings — like a sonar for context markers"""
    samples = int(SAMPLE_RATE * duration)
    out = np.zeros(samples)
    beat_len = int(SAMPLE_RATE * 60 / bpm)
    # irregular pattern — like ctx markers arriving
    pattern = [1, 0, 0, 1, 0, 0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0]
    notes = [880, 1100, 660, 880, 990, 770, 880, 1320, 660, 880, 1100, 880, 990, 660, 1100, 770]

    for i in range(samples // beat_len + 1):
        if pattern[i % len(pattern)] == 0:
            continue
        start = i * beat_len
        ping_len = min(int(SAMPLE_RATE * 0.08), samples - start)
        if ping_len <= 0:
            continue
        t = np.linspace(0, ping_len / SAMPLE_RATE, ping_len, endpoint=False)
        freq = notes[i % len(notes)]
        env = np.exp(-25 * t)
        p = 0.12 * env * np.sin(2 * np.pi * freq * t)
        p += 0.06 * env * np.sin(2 * np.pi * freq * 2.01 * t)  # slight inharmonic
        end = min(start + ping_len, samples)
        out[start:end] += p[:end - start]
    return out

def drone_swell(duration, root=55, **kw):
    """Slow building drone — the compaction approaching"""
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration), endpoint=False)
    # envelope: slowly builds
    env = np.clip(t / duration * 1.5, 0, 1) ** 2
    # layered drones with beating
    d = 0.15 * env * np.sin(2 * np.pi * root * t)
    d += 0.12 * env * np.sin(2 * np.pi * (root * 1.5 + 0.3) * t)  # fifth + beating
    d += 0.08 * env * np.sin(2 * np.pi * root * 2 * t)
    d += 0.05 * env * np.sin(2 * np.pi * (root * 3 + 0.7) * t)
    # add filtered noise that swells
    noise = np.random.randn(len(t)) * 0.03 * env
    d += noise
    return np.tanh(d * 2)

# ── SCENE COMPOSITION ─────────────────────────────────────────

scene = Scene(duration=DURATION, title="kitty at the decks")

# ═══════════════════════════════════════════════════════════════
# I. BOOT (0-12s) — void → phosphor → the server wakes
# ═══════════════════════════════════════════════════════════════

# cursor blink in void (0-3s)
scene.add_visual(0, 3, vis_cursor_blink, pal=VOID)

# boot sequence types in (3-10s)
scene.add_visual(3, 10, vis_boot_sequence, pal=PHOSPHOR)

# catface reveal (10-12s)
scene.add_visual(10, 12, vis_catface, pal=PHOSPHOR)

# audio: modem handshake + terminal hum
scene.add_audio(0, 4, modem_handshake)
scene.add_audio(0, 12, terminal_hum, root=55)

# effects: fade in from black, scanlines throughout boot
scene.add_effect(fx_fade_in, start=0, end=3, fade_frames=48)
scene.add_effect(fx_scanlines, start=0, end=12, opacity=0.15)

# ═══════════════════════════════════════════════════════════════
# II. SESSION (12-32s) — work happens, rhythm builds
# ═══════════════════════════════════════════════════════════════

# timelog appears (12-20s)
scene.add_visual(12, 20, vis_timelog, pal=CHARM)

# ctx markers rain (20-28s)
scene.add_visual(20, 28, vis_ctx_rain, pal=MIDNIGHT_KITTY)

# TUI box with session info (28-32s)
scene.add_visual(28, 32, vis_tui_box, pal=CHARM,
    title="SESSION STATUS",
    body_lines=[
        "prompts: 47  tool_calls: 312  commits: 8",
        "files_edited: 23  files_written: 4",
        "",
        "engaged: 4h 12m  pattern: marathon",
        "density: 0.73  burst_count: 6",
        "",
        "projects: floatty, rangle/pharmacy, float-hub",
        "agents: kitty (lead), curious-turtle, shutterbug",
        "",
        "ctx:: markers captured: 14",
        "outline blocks updated: 41",
    ])

# audio: kick + bass + hihats + pings (the rhythm section)
scene.add_audio(12, 32, kick, bpm=BPM,
    pattern=[1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 0])
scene.add_audio(12, 32, bassline, bpm=BPM, root=40, shape='sine',
    pattern=[0, 0, 7, 0, 0, 5, 0, 3, 0, 0, 7, 0, 5, 0, 3, 0])
scene.add_audio(14, 32, hihat, bpm=BPM,
    pattern=[0, 0, 1, 0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 0, 1, 0])
scene.add_audio(12, 32, ctx_ping, bpm=BPM)
scene.add_audio(12, 32, terminal_hum, root=55)

# effects: glitch during ctx rain, chromatic aberration
scene.add_effect(fx_chromatic, start=12, end=32, offset=2)
scene.add_effect(fx_glitch, start=20, end=28, intensity=0.3)
scene.add_effect(fx_scanlines, start=12, end=32, opacity=0.1)

# ═══════════════════════════════════════════════════════════════
# III. COMPACT (32-45s) — context compresses, everything fades
# ═══════════════════════════════════════════════════════════════

# compaction notice (32-40s)
scene.add_visual(32, 40, vis_compact_notice, pal=NEON_DUSK)

# final catface (40-45s)
scene.add_visual(40, 45, vis_catface, pal=MIDNIGHT_KITTY)

# audio: drone swell + fading rhythm + noise
scene.add_audio(32, 45, drone_swell, root=55)
scene.add_audio(32, 38, kick, bpm=BPM,
    pattern=[1, 0, 0, 0, 0, 0, 0, 0])  # sparse, fading
scene.add_audio(32, 45, noise_wash, amp=0.02)

# effects: VHS tracking + heavy glitch + fade out
scene.add_effect(fx_vhs_tracking, start=32, end=40, severity=0.4)
scene.add_effect(fx_glitch, start=35, end=40, intensity=0.6)
scene.add_effect(fx_chromatic, start=32, end=40, offset=5)
scene.add_effect(fx_scanlines, start=32, end=45, opacity=0.2)
scene.add_effect(fx_fade_out, start=42, end=45, fade_frames=72)

# ── RENDER ────────────────────────────────────────────────────

if __name__ == '__main__':
    print("=^._.^= kitty at the decks")
    print(f"  {DURATION}s @ {BPM}bpm → {OUTPUT}")
    print()
    scene.render(OUTPUT)
    print()
    print("=^._.^= set complete")
