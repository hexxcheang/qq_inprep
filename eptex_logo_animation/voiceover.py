"""Narrated version: build the voiceover timeline, then mix voice + subtle music.
  python3 voiceover.py timing <clips_dir> <rows.json> <work_dir> <narration.json>
      clips_dir holds <clip>.wav for every clip named in narration.json.
      Writes work_dir/vo.wav, timing.json (for slides.py via TIMING=) and cues.json (for music.py).
  python3 voiceover.py mix <work_dir> <music.wav> <out.wav>
"""
import sys, os, json, math
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

SR = 48000
BAR0, BAR = 8.0, 2.0  # music bar grid (120 BPM, bars start at 8.0 s)

def load(p):
    sr, x = wavfile.read(p); x = x.astype(np.float64)
    if x.dtype != np.float64 or np.abs(x).max() > 2: x /= 32768.0
    if x.ndim > 1: x = x.mean(1)
    assert sr == SR, (p, sr)
    return x

def frame_rms(x, w):
    n = len(x) // w
    return np.sqrt((x[:n * w].reshape(n, w) ** 2).mean(1) + 1e-12)

TEMPO = float(os.environ.get('VO_TEMPO', '1.12'))      # pitch-preserving speed-up applied to the voice
MAXPAUSE = float(os.environ.get('VO_MAXPAUSE', '0.30'))  # longest pause kept inside a line (s)

def tighten(x):
    """Shorten silent gaps inside a line to MAXPAUSE (10 ms crossfades)."""
    w = int(0.02 * SR); r = frame_rms(x, w); sil = r < r.max() * 10 ** (-40 / 20)
    keep, i, out, last = int(MAXPAUSE / 0.02), 0, [], 0
    while i < len(sil):
        if sil[i]:
            j = i
            while j < len(sil) and sil[j]: j += 1
            if j - i > keep and i > 0 and j < len(sil):
                cut0 = (i + keep // 2) * w; cut1 = (j - keep // 2) * w
                out.append(x[last:cut0]); last = cut1
            i = j
        else: i += 1
    out.append(x[last:])
    y = out[0]; k = int(0.01 * SR)
    for seg_ in out[1:]:
        if len(y) > k and len(seg_) > k:
            y = np.concatenate([y[:-k], y[-k:] * np.linspace(1, 0, k) + seg_[:k] * np.linspace(0, 1, k), seg_[k:]])
        else: y = np.concatenate([y, seg_])
    return y

def stretch(x):
    if abs(TEMPO - 1) < 1e-3: return x
    import subprocess, tempfile
    with tempfile.TemporaryDirectory() as d:
        wavfile.write(f'{d}/a.wav', SR, x.astype(np.float32))
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', f'{d}/a.wav', '-af', f'atempo={TEMPO}', f'{d}/b.wav'], check=True)
        return wavfile.read(f'{d}/b.wav')[1].astype(np.float64)

def segments(x, bridge=0.03, floor=-35):
    """Sound segments (start, end) in seconds at 10 ms resolution, gaps shorter than `bridge` merged."""
    w = int(0.01 * SR); e = frame_rms(x, w); act = e > e.max() * 10 ** (floor / 20)
    segs, i, b = [], 0, int(bridge / 0.01)
    while i < len(act):
        if act[i]:
            j = i
            while j < len(act) and (act[j] or act[j:j + b + 1].any()): j += 1
            segs.append((i * 0.01, j * 0.01)); i = j
        else: i += 1
    return segs

def voicing(x):
    """Mean normalised autocorrelation peak (80-400 Hz) over 30 ms frames: ~0.7 for vowels, <0.45 for noise."""
    w = int(0.03 * SR); v = []
    for i in range(0, len(x) - w, w // 2):
        f = x[i:i + w] * np.hanning(w)
        if np.sqrt((f ** 2).mean()) < 1e-4: continue
        ac = np.correlate(f, f, 'full')[w - 1:]; ac /= ac[0] + 1e-12
        v.append(ac[int(SR / 400):int(SR / 80)].max())
    return float(np.mean(v)) if v else 0.0

def declick(x, log=None):
    """Silence isolated clicks: a 5-10 ms spike >=18 dB above its surroundings, inside a pause
    (no speech in the 150 ms before it, so word-final consonant releases are left alone)."""
    w = int(0.005 * SR); e = 20 * np.log10(frame_rms(x, w)); top = e.max(); x = x.copy()
    for i in range(30, len(e) - 10):
        pre, post = np.median(e[i - 8:i]), np.median(e[i + 2:i + 10])
        if e[i] > max(pre, post) + 18 and e[i - 30:i].max() < top - 25 and post < top - 30:
            a, b = (i - 1) * w, (i + 2) * w
            x[a:b] = 0
            if log is not None: log.append(round(i * 0.005, 3))
    return x

def clean_edges(x, log=None):
    """Drop generator artifacts at the edges: noise or murmur before the first word, a burst after the last."""
    segs = segments(x); top = 20 * np.log10(np.abs(x).max())
    def junk(a, b):
        s = x[int(a * SR):int(b * SR)]
        loud = 20 * np.log10(np.abs(s).max() + 1e-9) >= top - 10
        return not (loud and voicing(s) >= 0.62)
    # leading junk followed by a long pause (up to 1 s of it)
    for k in range(len(segs) - 1):
        if segs[k + 1][0] - segs[k][1] >= 0.5 and segs[k][1] <= 1.0:
            if log is not None: log.append(f'lead-in {segs[0][0]:.2f}-{segs[k][1]:.2f}s')
            segs = segs[k + 1:]; break
    def head_junk():
        a, b = segs[0]; gap = segs[1][0] - b
        return b - a <= 0.25 and (gap >= 0.10 and junk(a, b) or gap >= 0.03 and voicing(x[int(a * SR):int(b * SR)]) < 0.45)
    while len(segs) > 1 and head_junk():
        if log is not None: log.append(f'head {segs[0][0]:.2f}-{segs[0][1]:.2f}s')
        segs.pop(0)
    def tail_junk():  # a burst after a real pause, or a leftover click fragment (keeps final 's'/'k' sounds)
        a, b = segs[-1]; gap = a - segs[-2][1]
        return (b - a <= 0.25 and gap >= 0.25 and junk(a, b)) or (b - a <= 0.04 and gap >= 0.12)
    while len(segs) > 1 and tail_junk():
        if log is not None: log.append(f'tail {segs[-1][0]:.2f}-{segs[-1][1]:.2f}s')
        segs.pop()
    a, b = segs[0][0], segs[-1][1]
    return x[int(a * SR): int(b * SR)]

def prep(x):
    """Trim leading/trailing silence, tighten pauses, speed up, level speech to -20 dBFS RMS."""
    x = np.concatenate([np.zeros(int(0.05 * SR)), clean_edges(declick(x)), np.zeros(int(0.05 * SR))])
    w = int(0.02 * SR); r = frame_rms(x, w)
    act = r > r.max() * 10 ** (-38 / 20)
    i0, i1 = np.argmax(act), len(act) - np.argmax(act[::-1])
    x = x[max(0, i0 * w - int(0.04 * SR)): min(len(x), i1 * w + int(0.15 * SR))]
    x = stretch(tighten(x))
    r = frame_rms(x, w); sp = r[r > r.max() * 10 ** (-30 / 20)]
    x = x * (10 ** (-20 / 20) / np.sqrt((sp ** 2).mean()))
    f = np.ones(len(x)); k = int(0.01 * SR); f[:k] = np.linspace(0, 1, k); f[-k:] = np.linspace(1, 0, k)
    return x * f

def snap(t, step=0.5): return BAR0 + step * math.ceil((t - BAR0) / step - 1e-9)  # next beat

if sys.argv[1] == 'timing':
    clips_dir, rows_json, work, narr_json = sys.argv[2:6]
    N = json.load(open(narr_json))
    cache = {}
    def clip(name):
        if name not in cache: cache[name] = prep(load(os.path.join(clips_dir, f'{name}.wav')))
        return cache[name]
    R = json.load(open(rows_json)); words, groups = R['words'], R['groups']
    place = []  # (clip name, start time)

    def run(groups, entries, wcount, t, gap_fn):
        rows_t, vo = [], []
        for k, (g, e) in enumerate(zip(groups, entries)):
            if not e['clip']:  # shown on screen, not narrated
                for i in g: rows_t.append((i, t - 0.1))
                vo.append(t); t += 0.6; continue
            d = len(clip(e['clip'])) / SR
            tot = sum(wcount[i] for i in g); acc = 0
            for i in g:  # each line appears as the narrator reaches it
                rows_t.append((i, t - 0.25 + d * acc / tot)); acc += wcount[i]
            place.append((e['clip'], t)); vo.append(t); t += d + gap_fn(k)
        return rows_t, vo, t

    # slides: EPTC, EPTEX (both from the PPT's slide 1), summary; the next slide arrives on the beat after the last line
    gaps = [lambda k: 0.2 if k == 0 else 0.5, lambda k: 0.5, lambda k: 0.25 if k in (2, 3, 4, 5) else 0.45]
    t_title = 9.0; place.append((N['title']['clip'], t_title))
    t = t_title + len(clip(N['title']['clip'])) / SR + 0.35
    rows, vos, tr = [], [], []
    for k, entries in enumerate(N['slides']):
        if k: tr.append(snap(t + 0.4)); t = tr[-1] + (0.6 if k == 1 else 1.1)  # EPTEX heading is not narrated
        r, v, t = run(groups[k], entries, words[k], t, gaps[k]); rows.append(r); vos.append(v)
    fin = snap(t + 0.2); end = fin + 2.5
    n = int(end * SR); vo = np.zeros(n)
    for name, ts in place:
        c = clip(name); i = int(ts * SR); vo[i:i + len(c)] += c[:n - i]
    wavfile.write(os.path.join(work, 'vo.wav'), SR, vo.astype(np.float32))
    json.dump(dict(end=end, tr=tr, glint=fin, rows=rows, closing_start=None, closing_end=None),
              open(os.path.join(work, 'timing.json'), 'w'), indent=1)
    json.dump(dict(slide1_start=8.0, transitions=tr[:-1], slide2_start=tr[-1], final=fin, end=end, subtle=True,
                   slide1_groups=vos[0] + vos[1], slide2_groups=vos[2]), open(os.path.join(work, 'cues.json'), 'w'), indent=1)
    print(f'title {t_title:.1f}s | EPTC VO {vos[0][0]:.1f}s.. | EPTEX slide {tr[0]:.1f}s | summary slide {tr[1]:.1f}s | '
          f'last line ends {t:.1f}s | final chord {fin:.1f}s | end {end:.1f}s')

elif sys.argv[1] == 'mix':
    work, music_p, out = sys.argv[2:5]
    vo = load(os.path.join(work, 'vo.wav'))
    sr, m = wavfile.read(music_p); m = m.astype(np.float64) / 32768.0
    n = len(vo); m = m[:n]
    if len(m) < n: m = np.pad(m, ((0, n - len(m)), (0, 0)))
    t = np.arange(n) / SR
    # music: full level for the logo, then a subtle bed (-9 dB) with extra -5 dB ducking under the voice
    base = 10 ** (np.interp(t, [0, 8.0, 9.2, 1e9], [-3, -3, -12, -12]) / 20)
    w = int(0.01 * SR); env = np.repeat(frame_rms(vo, w) > 10 ** (-45 / 20), w).astype(float)
    env = np.pad(env, (0, n - len(env)))
    # smooth: fast attack, slow release
    a = np.exp(-1 / (0.08 * SR)); rl = np.exp(-1 / (0.5 * SR))
    sm = sosfilt(butter(1, 2.0, 'low', fs=SR, output='sos'), env)
    duck = 10 ** (-5 * np.clip(sm * 1.4, 0, 1) / 20)
    mix = m * (base * duck)[:, None] + vo[:, None] * np.array([1.0, 1.0])
    mix *= 0.9 / np.abs(mix).max()
    wavfile.write(out, SR, mix.astype(np.float32))
    sp = vo != 0
    print('done; voice vs bed level check:',
          f"voice {20 * np.log10(np.sqrt((vo[sp] ** 2).mean())):.1f} dB,",
          f"bed {20 * np.log10(np.sqrt(((m * (base * duck)[:, None])[int(12 * SR):] ** 2).mean())):.1f} dB")
