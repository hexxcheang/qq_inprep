"""Slide segment of the EPTEX video: logo -> slide 1 -> slide 2, text revealed line by line.
Usage: python3 slides.py <assets_dir> <logo_static.png> <out.mp4|preview_dir> [preview]
assets_dir must hold full1_1080.png .. full3_1080.png, chrome-1_1080.png (slides rendered at 1920x1080
by split_slides.py, theme-only render) and bbox.html (pdftotext -bbox-layout of the PDF).
Slides: 1 = EPTC, 2 = EPTEX (split from the PPT's slide 1), 3 = the PPT's slide 2 summary.
Writes cues.json (group reveal times) next to the output for music.py."""
import sys, os, re, json, math, subprocess
import numpy as np
from PIL import Image

AS, LOGO, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
PREVIEW = len(sys.argv) > 4
if PREVIEW: os.makedirs(OUT, exist_ok=True)
W, H, FPS = 1920, 1080, 30
T0, T_END = 8.0, 57.5           # global time span of this segment (logo part is 0..8 s)
BANNER_H, FOOTER_Y = 114, 984

ld = lambda f: np.asarray(Image.open(os.path.join(AS, f)).convert('RGB')).astype(np.float32) / 255
NS = 3
full = [ld(f'full{k + 1}_1080.png') for k in range(NS)]
chrome = ld('chrome-1_1080.png')
logo = np.asarray(Image.open(LOGO).convert('RGB')).astype(np.float32) / 255

# ---------- line boxes from the PDF (pt -> px x2), merged into rows ----------
html = open(os.path.join(AS, 'bbox.html'), encoding='utf-8').read()
pages = re.findall(r'<page.*?</page>', html, re.S)
def rows_of(pg):
    ls = []
    for attrs, body in re.findall(r'<line (.*?)>(.*?)</line>', pg, re.S):
        a = {k: float(v) * 2 for k, v in re.findall(r'(\w+)="([\d.]+)"', attrs)}
        words = re.findall(r'>([^<]*)</word>', body)
        if a['yMin'] < BANNER_H or a['yMin'] >= FOOTER_Y - 30 and a['yMax'] > FOOTER_Y + 10: continue
        ls.append(dict(x0=a['xMin'], x1=a['xMax'], y0=a['yMin'], y1=a['yMax'], words=[w for w in words if w.strip()]))
    ls.sort(key=lambda r: (r['y0'], r['x0']))
    rows = []
    for l in ls:  # bullets are separate "lines" on the same row
        if rows and min(rows[-1]['y1'], l['y1']) - max(rows[-1]['y0'], l['y0']) > 0.5 * (l['y1'] - l['y0']):
            r = rows[-1]; r.update(x0=min(r['x0'], l['x0']), x1=max(r['x1'], l['x1']), y0=min(r['y0'], l['y0']),
                                   y1=max(r['y1'], l['y1'])); r['words'] += l['words']
        else: rows.append(dict(l))
    for i, r in enumerate(rows):  # band edges = midpoints between rows
        r['b0'] = int(round((rows[i - 1]['y1'] + r['y0']) / 2)) if i else int(r['y0'] - 8)
        r['b1'] = int(round((r['y1'] + rows[i + 1]['y0']) / 2)) if i + 1 < len(rows) else FOOTER_Y
    return rows
rows = [rows_of(pg) for pg in pages[:NS]]
for k, rr in enumerate(rows):
    print(f'slide {k + 1}:'); [print(f"  {i:2d} {r['b0']:4d}-{r['b1']:4d}  {' '.join(r['words'])[:70]}") for i, r in enumerate(rr)]

# reading groups (row indices). The footnote (last row of the EPTEX slide) stays on into the summary slide,
# whose own copy of it (row 10, same position) is therefore not in its groups.
GROUPS = [[[0], [1, 2, 3, 4, 5], [6, 7, 8]],
          [[0], [1, 2, 3], [4, 5, 6], [7, 8, 9, 10], [11, 12], [13]],
          [[0], [1], [2], [3], [4], [5], [6], [7], [8, 9]]]
FOOT = (1, len(rows[1]) - 1)
if os.environ.get('DUMP_ROWS'):  # row word counts + groups, for voiceover.py
    json.dump(dict(words=[[len(r['words']) for r in rr] for rr in rows], groups=GROUPS), open(os.environ['DUMP_ROWS'], 'w'))
    sys.exit(0)

def schedule(groups, rr, t_start, t_end, base=0.9):
    """Spread groups over [t_start, t_end] in proportion to reading load (words)."""
    wts = [base + sum(len(rr[i]['words']) for i in g) for g in groups]
    scale = (t_end - t_start) / sum(wts); out, t = [], t_start
    for g, w in zip(groups, wts):
        for j, i in enumerate(g): out.append((i, t + 0.32 * j))
        t += w * scale
    return out, [t_start + sum(wts[:k]) * scale for k in range(len(groups))]

# default (music-only) timeline: slide k is read during SPANS[k], slide k+1 arrives at TR[k]
SPANS, TR = [(9.4, 21.0), (23.2, 41.2), (45.0, 54.0)], [22.2, 44.0]
sched, cues = zip(*[schedule(g, rr, a, b) for g, rr, (a, b) in zip(GROUPS, rows, SPANS)])
sched = [list(x) for x in sched]
GLINT, FOOTER_GLOW = 56.0, None
TIMING = os.environ.get('TIMING')  # voiceover-driven timeline (see voiceover.py) overrides the word-count schedule
if TIMING:
    tm = json.load(open(TIMING))
    T_END, TR, GLINT = tm['end'], tm['tr'], tm['glint']
    sched = [[tuple(x) for x in r] for r in tm['rows']]
    FOOTER_GLOW = (tm['closing_start'], tm['closing_end']) if tm.get('closing_start') is not None else None
if not TIMING: json.dump(dict(slide1_start=T0, slide1_groups=list(cues[0]) + list(cues[1]), transitions=TR[:-1],
                              slide2_start=TR[-1], slide2_groups=list(cues[2]), end=T_END, final=56.0),
          open(os.path.join(os.path.dirname(OUT) if not PREVIEW else OUT, 'cues.json'), 'w'), indent=1)
for k, (rr, gs) in enumerate(zip(rows, GROUPS)):
    for g, t in zip(gs, cues[k]): print(f'  slide{k + 1} {t:6.2f}s  words={sum(len(rr[i]["words"]) for i in g):3d}  {" ".join(rr[g[0]]["words"])[:50]}')

# ---------- helpers ----------
def clamp(v): return max(0.0, min(1.0, v))
def seg(t, a, b): return clamp((t - a) / (b - a))
def ease(t): return t * t * (3 - 2 * t)
def ease_out(t): return 1 - (1 - t) ** 3
X = np.arange(W, dtype=np.float32)

def draw_row(frame, src, r, a, dy=0.0, wipe=1.0):
    """Multiply-blend one text band of `src` onto frame with opacity a, vertical offset dy, L->R wipe."""
    if a <= 0: return
    y0, y1 = r['b0'], min(r['b1'], FOOTER_Y)
    crop = src[y0:y1]
    if wipe < 1:
        front = (r['x0'] - 60) + (r['x1'] - r['x0'] + 200) * wipe
        crop = 1 - (1 - crop) * np.clip((front - X) / 120.0, 0, 1)[None, :, None]
    oy = int(round(dy)); ty0, ty1 = max(y0 + oy, BANNER_H), min(y1 + oy, FOOTER_Y)
    if ty1 <= ty0: return
    c = crop[ty0 - (y0 + oy): ty1 - (y0 + oy)]
    frame[ty0:ty1] *= 1 - a * (1 - c)

def reveal(t, ts):
    p = seg(t, ts, ts + 0.75)
    return ease(clamp(p * 1.6)), 16 * (1 - ease_out(p)), ease_out(p)

# ---------- frame ----------
def frame(t):
    f = np.ones((H, W, 3), np.float32)
    # logo recedes 8.0..8.8
    lt = seg(t, 8.0, 8.85)
    if lt < 1:
        e = ease(lt); s = 1 - 0.12 * e; a = 1 - e
        im = Image.fromarray((logo * 255).astype(np.uint8)).resize((int(W * s), int(H * s)), Image.LANCZOS)
        L = np.asarray(im).astype(np.float32) / 255; x0, y0 = (W - L.shape[1]) // 2, (H - L.shape[0]) // 2 + int(20 * e)
        f[y0:y0 + L.shape[0], x0:x0 + L.shape[1]] *= 1 - a * (1 - L)
    # banner slides down, footer slides up 8.2..9.0
    bt = ease_out(seg(t, 8.25, 9.05))
    if bt > 0:
        top = chrome[:BANNER_H].copy()
        ta = ease(seg(t, 8.8, 9.4))  # title fades in
        if ta > 0: top = top * (1 - ta) + full[0][:BANNER_H] * ta
        sh = max([seg(t, tr, tr + 0.75) for tr in TR if t < tr + 0.75] or [0])  # light sweep across banner at each slide change
        if 0 < sh < 1:
            pos = -300 + (W + 600) * ease(sh)
            band = np.exp(-(((X[None, :] + 0.6 * np.arange(BANNER_H)[:, None]) - pos) / 90.0) ** 2) * 0.45
            top = top + (1 - top) * band[..., None]
        oy = int(-BANNER_H * (1 - bt)); f[max(0, oy):BANNER_H + oy] = top[-oy if oy < 0 else 0:]
        foot = chrome[FOOTER_Y:]; fh = H - FOOTER_Y; oy = int(fh * (1 - bt))
        if FOOTER_GLOW and FOOTER_GLOW[0] < t < FOOTER_GLOW[1] + 0.8:  # soft sweep over the footer while it is read
            g = seg(t, FOOTER_GLOW[0], FOOTER_GLOW[1] + 0.8)
            pos = -200 + (W + 400) * ease(g)
            band = np.exp(-(((X[None, :] - 0.6 * np.arange(fh)[:, None]) - pos) / 160.0) ** 2) * 0.28 * math.sin(math.pi * g)
            foot = foot + (1 - foot) * band[..., None]
        if fh - oy > 0: f[FOOTER_Y + oy:] = foot[:fh - oy]
    # earlier slides' rows fade out (staggered, drifting up) at the next slide change
    for k in range(NS - 1):
        out = seg(t, TR[k], TR[k] + 0.7)
        if out >= 1 and k != FOOT[0]: continue  # gone (the EPTEX slide still holds the footnote)
        for i, ts in sched[k]:
            if t < ts: continue
            a, dy, w = reveal(t, ts)
            if (k, i) == FOOT:  # footnote persists into the summary slide
                draw_row(f, full[k], rows[k][i], a, dy, w); continue
            if out > 0:
                o = clamp(out * 1.8 - i * 0.04); a *= 1 - ease(o); dy -= 14 * o
            draw_row(f, full[k], rows[k][i], a, dy, w)
    # summary slide rows
    for i, ts in sched[-1]:
        if t < ts: continue
        a, dy, w = reveal(t, ts)
        src = full[-1]
        if i in (8, 9):  # glint across the closing tagline on the final chord
            g = seg(t, GLINT, GLINT + 0.9)
            if 0 < g < 1:
                pos = 300 + 1300 * ease(g)
                band = np.exp(-((X - pos) / 70.0) ** 2)[None, :, None] * 0.55
                src = src.copy(); r = rows[-1][i]; sl = src[r['b0']:r['b1']]
                src[r['b0']:r['b1']] = sl + (np.array([1.0, 0.75, 0.3]) - sl) * band * (sl.min(2, keepdims=True) < 0.8)
        draw_row(f, src, rows[-1][i], a, dy, w)
    return (np.clip(f, 0, 1) * 255 + 0.5).astype(np.uint8)

if PREVIEW:
    os.makedirs(OUT, exist_ok=True)
    for t in [float(x) for x in os.environ.get('PREVIEW_T', '8.7 20.9 22.5 23.5 40.0 43.9 44.4 45.6 56.4 57.4').split()]:
        Image.fromarray(frame(t)).save(os.path.join(OUT, f's_{t:05.1f}.png'))
else:
    n = int(round((T_END - T0) * FPS))
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', OUT],
                          stdin=subprocess.PIPE)
    for k in range(n):
        ff.stdin.write(frame(T0 + k / FPS).tobytes())
        if k % 150 == 0: print('frame', k, '/', n, flush=True)
    ff.stdin.close(); ff.wait(); print('done')
