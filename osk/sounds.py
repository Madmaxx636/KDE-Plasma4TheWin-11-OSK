"""Key-tap sound packs, synthesised from scratch (no recorded samples) and cached as small WAV files.

Each pack has five sounds: key, space, back (backspace), enter and mod (modifiers / mode keys),
with three slight variations of each so fast typing doesn't sound like a machine gun.
A "custom" pack plays the user's own WAV files from ~/.config/kde-plasma4thewin-11-osk/sounds/custom/.
"""
import math
import os
import random
import struct
import wave

from . import appinfo

RATE = 44100
VERSION = "v1"
CACHE = os.path.join(appinfo.CACHE_DIR, "sounds", VERSION)
CUSTOM_DIR = os.path.join(appinfo.CONFIG_DIR, "sounds", "custom")
KINDS = ["key", "space", "back", "enter", "mod"]
CUSTOM_NAMES = {"key": "key", "space": "space", "back": "backspace", "enter": "enter", "mod": "modifier"}
VARIANTS = [0.97, 1.0, 1.03]

PACKS = [
    ("soft", "Soft tap"), ("click", "Click"), ("mechanical", "Mechanical"), ("thock", "Thock"),
    ("typewriter", "Typewriter"), ("wood", "Wood block"), ("bubble", "Bubble"), ("drop", "Water drop"),
    ("pop", "Pop"), ("glass", "Glass"), ("retro", "Retro"), ("custom", "Custom"),
]

# How each kind differs from a normal key: (pitch, length, loudness)
KIND_SHAPE = {"key": (1.0, 1.0, 1.0), "space": (0.78, 1.35, 1.0), "back": (1.12, 1.0, 0.95),
              "enter": (0.7, 1.6, 1.1), "mod": (1.25, 0.85, 0.75)}


# ---------- small DSP helpers (pure Python, sounds are only a few thousand samples) ----------
def n(sec):
    return max(1, int(sec * RATE))


def env(i, attack, decay):
    """Exponential decay envelope with a short linear attack (times in samples)."""
    a = min(1.0, i / attack) if attack else 1.0
    return a * math.exp(-i / decay)


def lowpass(x, cutoff):
    a = 1 - math.exp(-2 * math.pi * cutoff / RATE)
    y, out = 0.0, []
    for v in x:
        y += a * (v - y)
        out.append(y)
    return out


def highpass(x, cutoff):
    lp = lowpass(x, cutoff)
    return [v - l for v, l in zip(x, lp)]


def noise(count, rng):
    return [rng.uniform(-1, 1) for _ in range(count)]


def tone(count, freq, decay, attack=0, phase_fn=None, wave_fn=math.sin):
    out, ph = [], 0.0
    for i in range(count):
        f = phase_fn(i) if phase_fn else freq
        ph += 2 * math.pi * f / RATE
        out.append(wave_fn(ph) * env(i, attack, decay))
    return out


def square(ph):
    return 1.0 if math.sin(ph) >= 0 else -1.0


def mix(*parts):
    """Sum (samples, gain, offset) parts into one buffer."""
    length = max(len(p) + offset for p, _, offset in parts)
    out = [0.0] * length
    for p, gain, offset in parts:
        for i, v in enumerate(p):
            out[i + offset] += v * gain
    return out


def burst(count, rng, decay, lp=None, hp=None, attack=8):
    x = noise(count, rng)
    if hp:
        x = highpass(x, hp)
    if lp:
        x = lowpass(x, lp)
    return [v * env(i, attack, decay) for i, v in enumerate(x)]


# ---------- the packs ----------
def synth(pack, kind, pitch_var, seed):
    rng = random.Random(seed)
    p, length, loud = KIND_SHAPE[kind]
    p *= pitch_var
    L = length

    if pack == "soft":            # muted, short tick with a little body (closest to a tablet keyboard)
        s = mix((burst(n(0.03 * L), rng, n(0.006 * L), lp=4200 * p, hp=500), 0.9, 0),
                (tone(n(0.04 * L), 190 * p, n(0.012 * L), attack=20), 0.35, 0))
        if kind == "enter":
            s = mix((s, 1, 0), (tone(n(0.05), 140 * p, n(0.015), attack=20), 0.3, n(0.004)))
        gain = 0.55
    elif pack == "click":         # crisp, bright tick
        s = mix((burst(n(0.02 * L), rng, n(0.0025 * L), hp=2500), 1.0, 0),
                (tone(n(0.03 * L), 2600 * p, n(0.006 * L)), 0.35, 0))
        gain = 0.5
    elif pack == "mechanical":    # switch click, then the key bottoming out
        down = mix((burst(n(0.015), rng, n(0.002), hp=3000), 0.9, 0),
                   (tone(n(0.02), 3400 * p, n(0.003)), 0.25, 0))
        bottom = mix((burst(n(0.05 * L), rng, n(0.009 * L), lp=1600 * p), 1.0, 0),
                     (tone(n(0.06 * L), 150 * p, n(0.016 * L), attack=15), 0.5, 0))
        s = mix((down, 0.8, 0), (bottom, 1.0, n(0.018)))
        gain = 0.6
    elif pack == "thock":         # deep, lubed-switch sound
        s = mix((burst(n(0.07 * L), rng, n(0.014 * L), lp=700 * p), 1.0, 0),
                (tone(n(0.08 * L), 95 * p, n(0.022 * L), attack=30), 0.8, 0))
        gain = 0.9
    elif pack == "typewriter":    # metal clack; Enter rings the carriage bell
        s = mix((burst(n(0.04 * L), rng, n(0.006 * L), hp=900), 1.0, 0),
                (tone(n(0.05 * L), 1150 * p, n(0.01 * L)), 0.45, 0),
                (burst(n(0.03), rng, n(0.005), lp=900), 0.5, n(0.012)))
        if kind == "enter":
            bell = mix((tone(n(0.7), 2093, n(0.2)), 0.5, 0), (tone(n(0.7), 4186, n(0.12)), 0.18, 0))
            s = mix((s, 1, 0), (bell, 0.9, n(0.03)))
        gain = 0.55
    elif pack == "wood":          # damped wood block
        s = mix((tone(n(0.08 * L), 620 * p, n(0.014 * L)), 1.0, 0),
                (tone(n(0.06 * L), 1480 * p, n(0.008 * L)), 0.45, 0),
                (burst(n(0.01), rng, n(0.0015), hp=2000), 0.3, 0))
        gain = 0.6
    elif pack == "bubble":        # rising pop
        f0, f1, cnt = 320 * p, 950 * p, n(0.06 * L)
        s = tone(cnt, 0, n(0.016 * L), attack=40, phase_fn=lambda i: f0 + (f1 - f0) * (i / cnt) ** 0.6)
        gain = 0.55
    elif pack == "drop":          # water droplet chirp
        f0, f1, cnt = 700 * p, 1900 * p, n(0.05 * L)
        s = tone(cnt, 0, n(0.012 * L), attack=10, phase_fn=lambda i: f0 + (f1 - f0) * (i / cnt) ** 2)
        gain = 0.5
    elif pack == "pop":           # falling, very short
        f0, f1, cnt = 1300 * p, 280 * p, n(0.03 * L)
        s = tone(cnt, 0, n(0.007 * L), attack=10, phase_fn=lambda i: f1 + (f0 - f1) * math.exp(-i / n(0.004)))
        gain = 0.6
    elif pack == "glass":         # light ping
        s = mix((tone(n(0.18 * L), 2900 * p, n(0.04 * L)), 0.6, 0),
                (tone(n(0.12 * L), 5800 * p, n(0.02 * L)), 0.25, 0))
        gain = 0.35
    elif pack == "retro":         # 8-bit blip; Enter plays two notes
        notes = {"key": [880], "space": [660], "back": [440], "enter": [988, 1319], "mod": [1175]}[kind]
        s, off = [], 0
        for f in notes:
            part = tone(n(0.045), f * pitch_var, n(0.03), attack=30, wave_fn=square)
            s = mix((s or [0.0], 1, 0), (part, 1, off))
            off += n(0.05)
        gain = 0.18
    else:
        raise ValueError(pack)

    peak = max(1e-9, max(abs(v) for v in s))
    fade = n(0.004)
    out = []
    for i, v in enumerate(s):
        tail = min(1.0, (len(s) - i) / fade)   # avoid a click at the end
        out.append(v / peak * gain * loud * tail)
    return out


def write_wav(path, samples):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, v)) * 32000)) for v in samples))


def pack_files(pack):
    """{kind: [file paths]} for a pack, generating the WAVs the first time."""
    if pack == "custom":
        files = {}
        for kind in KINDS:
            path = os.path.join(CUSTOM_DIR, CUSTOM_NAMES[kind] + ".wav")
            fallback = os.path.join(CUSTOM_DIR, "key.wav")
            chosen = path if os.path.exists(path) else fallback if os.path.exists(fallback) else None
            files[kind] = [chosen] * len(VARIANTS) if chosen else []
        return files
    folder = os.path.join(CACHE, pack)
    os.makedirs(folder, exist_ok=True)
    files = {}
    for kind in KINDS:
        files[kind] = []
        for v, pitch in enumerate(VARIANTS):
            path = os.path.join(folder, f"{kind}{v}.wav")
            if not os.path.exists(path):
                write_wav(path, synth(pack, kind, pitch, seed=f"{pack}/{kind}/{v}"))
            files[kind].append(path)
    return files
