"""Narrated version: build the voiceover timeline, then mix voice + subtle music.
  python3 voiceover.py timing <clips_dir> <rows.json> <work_dir>
      clips_dir holds 00.wav..19.wav (title, slide1 x9, slide2 x9, closing; see narration.json).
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

def prep(x):
    """Trim leading/trailing silence and level the speech portion to -20 dBFS RMS."""
    w = int(0.02 * SR); r = frame_rms(x, w)
    act = r > r.max() * 10 ** (-38 / 20)
    i0, i1 = np.argmax(act), len(act) - np.argmax(act[::-1])
    x = x[max(0, i0 * w - int(0.04 * SR)): min(len(x), i1 * w + int(0.15 * SR))]
    r = frame_rms(x, w); sp = r[r > r.max() * 10 ** (-30 / 20)]
    x = x * (10 ** (-20 / 20) / np.sqrt((sp ** 2).mean()))
    f = np.ones(len(x)); k = int(0.01 * SR); f[:k] = np.linspace(0, 1, k); f[-k:] = np.linspace(1, 0, k)
    return x * f

def snap(t): return BAR0 + BAR * math.ceil((t - BAR0) / BAR - 1e-9)

if sys.argv[1] == 'timing':
    clips_dir, rows_json, work = sys.argv[2:5]
    clips = [prep(load(os.path.join(clips_dir, f'{i:02d}.wav'))) for i in range(20)]
    dur = [len(c) / SR for c in clips]
    R = json.load(open(rows_json)); words, (G1, G2) = R['words'], R['groups']
    place = []  # (clip index, start time)

    def run(groups, wcount, first_clip, t, gap_fn):
        rows_t, vo = [], []
        for k, g in enumerate(groups):
            ci = first_clip + k; d = dur[ci]
            tot = sum(wcount[i] for i in g); acc = 0
            for i in g:  # each line appears as the narrator reaches it
                rows_t.append((i, max(0.0, t - 0.25 + d * acc / tot) if acc else t - 0.25)); acc += wcount[i]
            place.append((ci, t)); vo.append(t); t += d + gap_fn(k)
        return rows_t, vo, t

    t_title = 9.0; place.append((0, t_title))
    s1_hdr = {0, 3}
    rows1, vo1, t = run(G1, words[0], 1, t_title + dur[0] + 0.45, lambda k: 0.3 if k in s1_hdr else 0.75)
    tr2 = snap(t + 0.8)
    s2_items = {2, 3, 4, 5}
    rows2, vo2, t = run(G2, words[1], 10, tr2 + 1.2, lambda k: 0.35 if k in s2_items else 0.7)
    c0 = t + 0.3; place.append((19, c0)); c1 = c0 + dur[19]
    fin = snap(c1 + 0.3); end = fin + 3.0
    n = int(end * SR); vo = np.zeros(n)
    for ci, ts in place:
        i = int(ts * SR); vo[i:i + len(clips[ci])] += clips[ci][:n - i]
    wavfile.write(os.path.join(work, 'vo.wav'), SR, vo.astype(np.float32))
    json.dump(dict(end=end, tr2=tr2, glint=fin, rows1=rows1, rows2=rows2, closing_start=c0, closing_end=c1),
              open(os.path.join(work, 'timing.json'), 'w'), indent=1)
    json.dump(dict(slide1_start=8.0, slide2_start=tr2, final=fin, end=end, subtle=True,
                   slide1_groups=vo1, slide2_groups=vo2), open(os.path.join(work, 'cues.json'), 'w'), indent=1)
    print(f'title {t_title:.1f}s | slide1 VO {vo1[0]:.1f}-{vo1[-1] + dur[9]:.1f}s | slide change {tr2:.1f}s | '
          f'slide2 VO {vo2[0]:.1f}-{vo2[-1] + dur[18]:.1f}s | closing {c0:.1f}-{c1:.1f}s | final chord {fin:.1f}s | end {end:.1f}s')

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
