"""Synthesised soundtrack for the EPTEX logo animation, cue-synced to anim.py.
Usage: python3 music.py <out.wav> [cues.json]
With cues.json (written by slides.py) the logo cue flows into a reading bed for the two slides.
120 BPM, D major pentatonic; 8.5 s stereo 48 kHz."""
import sys
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve, stft, istft
from scipy.io import wavfile

import json
CUES = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else None
SR = 48000
DUR = CUES['end'] if CUES else 8.5
N = int(SR * DUR)
rng = np.random.default_rng(3)
L = np.zeros(N); Rch = np.zeros(N)

def hz(m): return 440.0 * 2 ** ((m - 69) / 12)
def tt(n): return np.arange(n) / SR

def add(sig, t0, gain=1.0, pan=0.0):
    i = int(t0 * SR)
    if i >= N: return
    sig = sig[:N - i] * gain
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    L[i:i + len(sig)] += sig * l * 1.414; Rch[i:i + len(sig)] += sig * r * 1.414

def env_adsr(n, a=0.005, d=0.1, s=0.6, r=0.2, hold=None):
    t = tt(n); hold = (n / SR - r) if hold is None else hold
    e = np.where(t < a, t / a, s + (1 - s) * np.exp(-(t - a) / d))
    rel = np.clip(1 - (t - hold) / r, 0, 1)
    return e * np.where(t > hold, rel, 1)

def lp(x, f, order=2): return sosfilt(butter(order, f, 'low', fs=SR, output='sos'), x)
def hp(x, f, order=2): return sosfilt(butter(order, f, 'high', fs=SR, output='sos'), x)
def bp(x, lo, hi): return sosfilt(butter(2, [lo, hi], 'band', fs=SR, output='sos'), x)

# ---------- instruments ----------
def pluck(m, dur=0.9, bright=1.0):
    n = int(dur * SR); t = tt(n); f = hz(m)
    s = sum((0.6 ** k) * np.sin(2 * np.pi * f * (k + 1) * t + k) * np.exp(-t * (4 + 3 * k * bright)) for k in range(6))
    return s * np.minimum(1, t / 0.002)

def bell(m, dur=2.0):
    n = int(dur * SR); t = tt(n); f = hz(m)
    parts = [(1, 1, 2.2), (2.76, 0.45, 4), (5.4, 0.25, 7), (8.93, 0.12, 10), (2.0, 0.3, 3)]
    s = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * d) for r, a, d in parts)
    return s * np.minimum(1, t / 0.001)

def blip(m, dur=0.09):
    n = int(dur * SR); t = tt(n); f = hz(m)
    sq = np.sign(np.sin(2 * np.pi * f * t)) * 0.5 + 0.5 * np.sin(2 * np.pi * f * t)
    return lp(sq, 5000) * np.exp(-t * 35)

def pad(notes, dur, a=0.4, r=0.6, cutoff=2400):
    n = int(dur * SR); t = tt(n); s = np.zeros(n)
    for m in notes:
        for det in (-0.08, 0.0, 0.07):
            f = hz(m + det); ph = rng.uniform(0, 1)
            s += 2 * ((f * t + ph) % 1) - 1  # saw
    s = lp(s / (3 * len(notes)), cutoff, 2)
    return s * env_adsr(n, a, 0.6, 0.85, r)

def bass(m, dur):
    n = int(dur * SR); t = tt(n); f = hz(m)
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) + 0.15 * np.tanh(3 * np.sin(2 * np.pi * f * t))
    return s * env_adsr(n, 0.008, 0.25, 0.7, 0.08)

def kick(g=1.0):
    n = int(0.45 * SR); t = tt(n)
    f = 45 + 110 * np.exp(-t * 28)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) * np.exp(-t * 7) + 0.3 * lp(rng.standard_normal(n), 3000) * np.exp(-t * 120)
    return np.tanh(1.6 * s) * g

def hat(open_=False):
    n = int((0.25 if open_ else 0.06) * SR); t = tt(n)
    return hp(rng.standard_normal(n), 7500) * np.exp(-t * (14 if open_ else 70)) * 0.5

def tom(m=45):
    n = int(0.35 * SR); t = tt(n)
    f = hz(m) * (1 + 0.5 * np.exp(-t * 25))
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11)
    return s + 0.25 * bp(rng.standard_normal(n), 200, 1200) * np.exp(-t * 40)

def taiko(g=1.0):
    n = int(2.2 * SR); t = tt(n)
    f = 52 + 70 * np.exp(-t * 18)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.6)
    skin = lp(rng.standard_normal(n), 900) * np.exp(-t * 22) * 0.8
    return np.tanh(1.8 * (body + skin)) * g

def noise_sweep(dur, f0, f1, q=0.35, shape='lin'):
    """Band-passed noise whose centre moves f0->f1 (log), via STFT masking."""
    n = int(dur * SR); x = rng.standard_normal(n)
    f, tseg, Z = stft(x, SR, nperseg=1024)
    pos = np.linspace(0, 1, Z.shape[1])
    fc = np.exp(np.log(f0) + (np.log(f1) - np.log(f0)) * pos)
    logf = np.log(np.maximum(f, 1))[:, None]
    mask = np.exp(-((logf - np.log(fc)[None, :]) / q) ** 2)
    _, y = istft(Z * mask, SR, nperseg=1024)
    y = y[:n]; return y / (np.abs(y).max() + 1e-9)

def shimmer_cym(dur=2.5):
    n = int(dur * SR); t = tt(n)
    return hp(rng.standard_normal(n), 5000) * np.exp(-t * 2.2) * np.minimum(1, t / 0.01)

# ---------- arrangement (cue times from anim.py) ----------
PENT = [62, 64, 66, 69, 71]  # D E F# A B
def pent(i): return PENT[i % 5] + 12 * (i // 5)

# intro riser into the letter pops
add(noise_sweep(0.5, 400, 6000) * np.linspace(0, 1, int(0.5 * SR)) ** 2, 0.0, 0.18)
add(pad([50, 57, 62, 66], 2.1, a=0.6, r=0.3, cutoff=1400), 0.1, 0.22)

# E P T E X pops: rising plucks, each letter 0.13 s apart
for i, m in enumerate([74, 76, 78, 81, 86]):
    t0 = 0.35 + i * 0.13 + 0.12
    add(pluck(m, 1.0), t0, 0.45, pan=-0.6 + 0.3 * i)
    add(bell(m + 12, 1.2), t0, 0.05, pan=-0.6 + 0.3 * i)

# circuit traces + bottom line drawing: digital blips in 16ths (1.0..1.9)
for k, t0 in enumerate(np.arange(1.0, 1.9, 0.0625)):
    m = pent(10 + rng.integers(0, 8))
    add(blip(m), t0, 0.10, pan=rng.uniform(-0.7, 0.7))

# Merlion water: whoosh + splash + droplet pings
add(noise_sweep(0.75, 900, 4500, q=0.5) * env_adsr(int(0.75 * SR), 0.05, 0.3, 0.6, 0.35), 1.42, 0.30, pan=-0.45)
add(noise_sweep(0.6, 5000, 2500, q=0.6) * np.exp(-tt(int(0.6 * SR)) * 6), 1.95, 0.12, pan=-0.3)
for t0 in sorted(rng.uniform(1.9, 5.4, 14)):
    add(np.sin(2 * np.pi * np.cumsum(hz(96) * (1 + 0.6 * np.exp(-tt(2400) * 60))) / SR) * np.exp(-tt(2400) * 45),
        t0, 0.035, pan=rng.uniform(-0.8, -0.2))

# groove 2.0 .. 6.0
chords = [(2.0, 38, [62, 66, 69, 74]), (3.0, 47, [62, 66, 71, 74]), (4.0, 43, [62, 67, 71, 74]), (5.0, 45, [61, 64, 69, 76])]
for t0, b, notes in chords:
    add(pad(notes, 1.05, a=0.08, r=0.25, cutoff=2600), t0, 0.2)
    for j in range(4):  # bass 8ths, octave bounce
        add(bass(b + (12 if j % 2 else 0), 0.24), t0 + j * 0.25, 0.30)
    for j in range(8):  # arpeggio in 8ths
        m = notes[[0, 1, 2, 3, 2, 1, 3, 2][j]] + 12
        add(pluck(m, 0.4, 1.4), t0 + j * 0.125 + (0.0625 if j % 2 else 0) * 0, 0.09, pan=0.5 if j % 2 else -0.5)
for b in np.arange(2.0, 6.0, 0.5):
    if abs(b - 3.5) < 0.01: continue  # leave room for the landing hit
    add(kick(), b, 0.55)
    add(hat(), b + 0.25, 0.18, pan=0.3)
    add(hat(), b + 0.375, 0.08, pan=0.35)
for b in (3.0, 4.0, 5.0):
    add(noise_sweep(0.18, 1500, 900, q=0.5) * np.exp(-tt(int(0.18 * SR)) * 25), b + 0.5, 0.2)  # clap-ish snare
add(shimmer_cym(1.6), 2.0, 0.10, pan=0.2)

# horse leap 2.15..3.35: gallop toms + rising whoosh, big landing at 3.35
for t0 in [2.2, 2.29, 2.42, 2.7, 2.79, 2.92, 3.08, 3.15, 3.22]:
    add(tom(45 if t0 < 2.6 else 48 if t0 < 3.0 else 52), t0, 0.30, pan=0.55)
add(noise_sweep(1.2, 300, 3500, q=0.45) * np.sin(np.linspace(0, np.pi, int(1.2 * SR))) ** 2, 2.15, 0.22, pan=0.6)
add(taiko(1.0), 3.35, 0.75, pan=0.25)
add(shimmer_cym(2.0), 3.35, 0.14, pan=0.4)
add(bell(86, 1.5), 3.35, 0.06, pan=0.5)

# Marina Bay Sands light-up 3.3..4.6: ascending bell run + flash shimmer at 4.5
for i, t0 in enumerate(np.linspace(3.42, 4.42, 13)):
    add(bell(pent(8 + i), 1.4), t0, 0.07, pan=-0.2 + 0.03 * i)
add(noise_sweep(1.1, 2000, 9000, q=0.5) * np.linspace(0, 1, int(1.1 * SR)) ** 2, 3.4, 0.07)
add(shimmer_cym(2.2), 4.5, 0.12)
add(bell(93, 2.2), 4.5, 0.08); add(bell(98, 2.2), 4.5, 0.05)

# ending: resolve to D at 6.0, riser + chime gliss during the shine sweep, final hit at 7.0
add(pad([50, 57, 62, 66, 69], 1.0, a=0.05, r=0.4, cutoff=2200), 6.0, 0.18)
add(bass(38, 0.9), 6.0, 0.3)
add(kick(), 6.0, 0.5)
add(noise_sweep(1.0, 500, 8000, q=0.4) * np.linspace(0, 1, int(1.0 * SR)) ** 3, 6.0, 0.2)
for i, t0 in enumerate(np.linspace(6.4, 6.95, 10)):
    add(bell(pent(10 + i), 1.2), t0, 0.06, pan=-0.6 + 0.13 * i)
add(taiko(1.0), 7.0, 0.7)
add(kick(1.2), 7.0, 0.5)
add(shimmer_cym(3.0), 7.0, 0.16)
add(pad([38, 50, 57, 62, 66, 69, 74, 78], 1.5, a=0.01, r=1.0, cutoff=3200), 7.0, 0.28)
for m, p in [(74, -0.4), (78, 0.0), (81, 0.4), (86, 0.1)]:
    add(bell(m, 1.5), 7.0, 0.09, pan=p)
    add(pluck(m, 1.5, 0.6), 7.0, 0.12, pan=p)

# ---------- slide bed (only with cues): same key & tempo, flows out of the logo cue ----------
if CUES:
    BAR = 2.0
    SUBTLE = CUES.get('subtle', False)  # narration version: no drums, no text chimes
    _add_logo = add
    def add(sig, t0, gain=1.0, pan=0.0): _add_logo(sig, t0, gain * 1.25, pan)  # bed +2 dB
    def bar_section(t_from, t_to, prog, energy):
        k = 0
        for t0 in np.arange(t_from, t_to - 1e-6, BAR):
            b, notes = prog[k % len(prog)]; k += 1
            add(pad(notes, BAR + 0.3, a=0.35, r=0.5, cutoff=1500 + 900 * energy), t0, 0.15 + 0.03 * energy)
            for j in range(4 if energy > 0.5 else 2):  # bass
                step = BAR / (4 if energy > 0.5 else 2)
                add(bass(b + (12 if (energy > 0.5 and j % 2) else 0), step * 0.9), t0 + j * step, 0.20 + 0.05 * energy)
            arp = [0, 1, 2, 3, 2, 1, 2, 3] if energy < 0.5 else [0, 2, 1, 3, 2, 3, 1, 2, 0, 2, 1, 3, 2, 3, 1, 3]
            step = BAR / len(arp)
            for j, idx in enumerate(arp):
                add(pluck(notes[idx] + 12, 0.5, 1.2), t0 + j * step, 0.06 + 0.01 * energy, pan=0.45 if j % 2 else -0.45)
            if t0 >= 10.0 and not SUBTLE:  # shaker 16ths
                for j in range(16):
                    add(hat() * (1.0 if j % 4 == 2 else 0.45), t0 + j * BAR / 16, 0.05 + 0.03 * energy, pan=0.25)
            if t0 >= 12.0 and not SUBTLE:  # kick: half-time while reading, four-on-the-floor on slide 2
                for j in range(4 if energy > 0.5 else 2):
                    add(kick(0.8), t0 + j * BAR / (4 if energy > 0.5 else 2), 0.30 + 0.1 * energy)
            if (t0 >= 24.0 or energy > 0.5) and not SUBTLE:  # soft snare on 2 & 4
                for j in (1, 3):
                    add(noise_sweep(0.15, 1800, 1000, q=0.5) * np.exp(-tt(int(0.15 * SR)) * 28), t0 + j * 0.5, 0.06 + 0.05 * energy, pan=-0.1)

    P1 = [(50, [62, 66, 69, 74]), (49, [61, 64, 69, 73]), (47, [62, 66, 71, 74]), (43, [62, 67, 71, 74])]  # D A/C# Bm G
    P2 = [(43, [62, 67, 71, 74]), (42, [62, 66, 69, 74]), (40, [64, 67, 71, 76]), (45, [61, 64, 69, 76])]  # G D/F# Em A
    s2 = CUES['slide2_start']; fin = CUES['final']
    add(pad([50, 57, 62, 66, 69], 2.6, a=1.0, r=0.5, cutoff=1400), 7.4, 0.12)  # swell bridging the logo tail
    bar_section(8.0, s2, P1, 0.0)
    bar_section(s2, fin, P2, 0.4 if SUBTLE else 1.0)
    # chime as each text group appears (rising pentatonic)
    for k, t0 in enumerate([] if SUBTLE else CUES['slide1_groups']):
        add(bell(pent(10 + k % 6), 1.6), t0, 0.04, pan=-0.3 + 0.08 * k)
    for k, t0 in enumerate([] if SUBTLE else CUES['slide2_groups']):
        add(bell(pent(11 + k % 6), 1.6), t0, 0.04, pan=0.3 - 0.08 * k)
    # EPTC -> EPTEX slide change: a lighter whoosh and bell flourish (no cymbal or drum)
    for tx in CUES.get('transitions', []):
        add(noise_sweep(1.2, 400, 6000, q=0.45) * np.linspace(0, 1, int(1.2 * SR)) ** 2.5, tx - 1.2, 0.10)
        add(noise_sweep(0.7, 5000, 1500, q=0.5) * np.exp(-tt(int(0.7 * SR)) * 4), tx, 0.08, pan=-0.3)
        for i, t0 in enumerate(np.linspace(tx, tx + 0.4, 4)):
            add(bell(pent(12 + i), 1.2), t0, 0.03, pan=0.4 - 0.25 * i)
    # transition into slide 2: riser, banner-sweep whoosh, cymbal
    add(noise_sweep(1.5, 400, 7000, q=0.45) * np.linspace(0, 1, int(1.5 * SR)) ** 2.5, s2 - 1.5, 0.16)
    add(noise_sweep(0.8, 5000, 1500, q=0.5) * np.exp(-tt(int(0.8 * SR)) * 4), s2, 0.12, pan=0.3)
    add(shimmer_cym(2.5), s2, 0.10); add(taiko(0.6), s2, 0.35)
    for i, t0 in enumerate(np.linspace(s2, s2 + 0.5, 6)):
        add(bell(pent(10 + i), 1.2), t0, 0.04, pan=-0.5 + 0.2 * i)
    # finale: the opening five-note letter motif returns, resolving to D with the tagline glint
    for i, m in enumerate([74, 76, 78, 81, 86]):
        add(pluck(m, 1.0), fin - 0.75 + i * 0.13, 0.25, pan=-0.6 + 0.3 * i)
    add(noise_sweep(1.0, 500, 8000, q=0.4) * np.linspace(0, 1, int(1.0 * SR)) ** 3, fin - 1.0, 0.15)
    add(taiko(1.0), fin, 0.5); add(kick(1.1), fin, 0.4); add(shimmer_cym(2.5), fin, 0.13)
    add(pad([38, 50, 57, 62, 66, 69, 74, 78], DUR - fin, a=0.01, r=1.0, cutoff=3000), fin, 0.24)
    for m, p in [(74, -0.4), (78, 0.0), (81, 0.4), (86, 0.1)]:
        add(bell(m, 1.5), fin, 0.07, pan=p); add(pluck(m, 1.5, 0.6), fin, 0.09, pan=p)

# ---------- reverb + master ----------
ir_n = int(1.6 * SR); it = tt(ir_n)
def ir(seed):
    r = np.random.default_rng(seed).standard_normal(ir_n) * np.exp(-it * 4.2)
    r = lp(r, 7000)
    return r / np.sqrt((r ** 2).sum())  # unit energy
dryL, dryR = L.copy(), Rch.copy()
wetL = fftconvolve(hp(dryL, 200), ir(11))[:N]; wetR = fftconvolve(hp(dryR, 200), ir(12))[:N]
L = dryL + 0.35 * wetL; Rch = dryR + 0.35 * wetR
print('pre-master peak', max(np.abs(L).max(), np.abs(Rch).max()))

mix = np.stack([L, Rch], 1)
mix = hp(mix.T, 28).T
mix /= np.abs(mix).max()
mix = np.tanh(mix * 1.5) / np.tanh(1.5)  # gentle saturation / glue
fade = np.ones(N); fn = int(0.7 * SR); fade[-fn:] = np.linspace(1, 0, fn) ** 1.5
fi = int(0.01 * SR); fade[:fi] = np.linspace(0, 1, fi)
mix *= fade[:, None]
mix *= 0.89 / np.abs(mix).max()
wavfile.write(sys.argv[1], SR, (mix * 32767).astype(np.int16))
print('peak', np.abs(mix).max(), 'rms dB', 20 * np.log10(np.sqrt((mix ** 2).mean())))
