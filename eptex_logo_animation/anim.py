"""EPTEX logo animation renderer. Usage: python3 anim.py <logo.jpg> <outdir> [preview]"""
import sys, os, math
from collections import deque
import numpy as np, cv2
from PIL import Image

SRC, OUT = sys.argv[1], sys.argv[2]
PREVIEW = len(sys.argv) > 3
os.makedirs(OUT, exist_ok=True)

W, H, FPS, DUR = 1920, 1080, 30, 8.5
src = np.asarray(Image.open(SRC).convert('RGB')).astype(np.float32) / 255.0
LH, LW = src.shape[:2]
OX, OY = (W - LW) // 2, (H - LH) // 2

def to_canvas(arr):
    """Place a logo-space array onto the full canvas (zeros elsewhere)."""
    shp = (H, W) + arr.shape[2:]
    c = np.zeros(shp, np.float32)
    c[OY:OY + LH, OX:OX + LW] = arr
    return c

def alpha_of(img):
    mx = img.max(2) * 255
    return np.clip((mx - 4) / 66.0, 0, 1)

def poly_mask(pts, shape=(LH, LW)):
    m = np.zeros(shape, np.uint8)
    cv2.fillPoly(m, [np.array(pts, np.int32)], 1)
    return m.astype(bool)

def soft(mask, r=2.0):
    return cv2.GaussianBlur(mask.astype(np.float32), (0, 0), r)

R, G, B = src[..., 0], src[..., 1], src[..., 2]
A0 = alpha_of(src)

# ---------------- masks ----------------
yy, xx = np.mgrid[0:LH, 0:LW]
horse_poly = [(1035, 95), (1345, 95), (1352, 362), (1250, 372), (1165, 398), (1100, 398), (1075, 330), (1032, 300)]
warm = (R - B) > 0.08
hm = poly_mask(horse_poly) & (A0 > 0.03) & ~((B > R + 0.04) & (B > 0.25))
wheel = ((xx - 1045) ** 2 + (yy - 298) ** 2 < 72 ** 2) & ~((R - B) > 0.12) & ~((R > 0.55) & (G > 0.35) & (B < 0.45))
hm = hm & ~wheel
hm = cv2.morphologyEx(hm.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
hm = cv2.dilate(hm, np.ones((3, 3), np.uint8)) & poly_mask(horse_poly)
horse_m = np.clip(soft(hm, 1.2) * 1.15, 0, 1)
horse_m *= 1 - np.clip((xx - 1195) / 60.0, 0, 1) * (1 - np.clip((372 - yy) / 45.0, 0, 1))

water_poly = [(345, 192), (420, 184), (495, 200), (545, 236), (570, 285), (548, 300), (470, 293),
              (440, 286), (418, 276), (392, 262), (368, 238), (345, 222)]
cool = ((B > R + 0.06) & (G >= R)) | (src.min(2) > 0.65)
wm = poly_mask(water_poly) & cool & (A0 > 0.03)
wm = cv2.morphologyEx(wm.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)) & poly_mask(water_poly)
water_m = np.clip(soft(wm, 1.0) * 1.15, 0, 1)

# inpaint holes left by the horse & water so the background is clean while they move
hole = cv2.dilate(((horse_m > 0.02) | (water_m > 0.02)).astype(np.uint8), np.ones((5, 5), np.uint8))
src8 = (src * 255).astype(np.uint8)
inp = cv2.inpaint(src8, hole, 6, cv2.INPAINT_TELEA).astype(np.float32) / 255.0
inp = src * (1 - hole[..., None]) + inp * hole[..., None]
# fade inpainted pixels towards transparent so black fill doesn't read as smudge
A_inp = alpha_of(inp)

Y_LET, Y_SUB, Y_LINE = 533, 818, 884
band_top = (yy < Y_LET)
letters_x = [72, 358, 627, 888, 1138, 1488]
sub_m = (yy >= Y_SUB) & (yy < Y_LINE)
line_m = (yy >= Y_LINE)

def premult(img, A, mask):
    m = mask.astype(np.float32)
    a = A * m
    p = np.minimum(img, A[..., None]) * m[..., None]
    return p, a

# top scene (background behind horse/water filled)
cut = np.clip(1 - np.maximum(horse_m, water_m) * 1.05, 0, 1)
top_P, top_A = premult(src, A0 * cut, band_top)
refP, refA = to_canvas(src), to_canvas(A0)
horse_P, horse_A = premult(src, A0 * horse_m, np.ones_like(band_top))
water_P, water_A = premult(src, A0 * water_m, np.ones_like(band_top))
sub_P, sub_A = premult(src, A0, sub_m)
line_P, line_A = premult(src, A0, line_m)
letters = []
for i in range(5):
    m = (yy >= Y_LET) & (yy < Y_SUB) & (xx >= letters_x[i]) & (xx < letters_x[i + 1])
    letters.append(premult(src, A0, m))

# circuit traces inside letters: thin bright lines (top-hat) with yellow/cyan tint
lum = (0.3 * R + 0.59 * G + 0.11 * B)
th = cv2.morphologyEx((G * 255).astype(np.uint8), cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))) / 255.0
yellow = (R > 0.6) & (G > 0.55) & (B < 0.5)
cyan = (B > 0.7) & (G > 0.6) & (R < 0.55)
let_region = (yy >= Y_LET + 25) & (yy < Y_SUB - 5) & (xx < 1480)
tr = let_region & (th > 0.12) & (yellow | cyan)
tr = cv2.morphologyEx(tr.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
n, lab, stats, _ = cv2.connectedComponentsWithStats(tr, 8)
keep = np.zeros(n, bool)
for k in range(1, n):
    if stats[k, cv2.CC_STAT_AREA] >= 40 and max(stats[k, 2], stats[k, 3]) >= 25:
        keep[k] = True
tr = keep[lab]
trace_m = np.clip(soft(cv2.dilate(tr.astype(np.uint8), np.ones((3, 3), np.uint8)), 0.8) * 1.3, 0, 1)

# geodesic distance along each trace from its lowest pixel -> phase for "current" pulses
trace_d = np.full((LH, LW), -1.0, np.float32)
trd = cv2.dilate(tr.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
n2, lab2 = cv2.connectedComponents(trd.astype(np.uint8), connectivity=8)
for k in range(1, n2):
    ys, xs = np.where(lab2 == k)
    s = np.argmax(ys + 0.001 * xs)
    q = deque([(ys[s], xs[s])]); trace_d[ys[s], xs[s]] = 0
    while q:
        y, x = q.popleft(); d = trace_d[y, x]
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                ny, nx = y + dy, x + dx
                if (dy or dx) and 0 <= ny < LH and 0 <= nx < LW and trd[ny, nx] and trace_d[ny, nx] < 0:
                    trace_d[ny, nx] = d + (1.414 if dy and dx else 1.0); q.append((ny, nx))
trace_d = cv2.dilate(trace_d, np.ones((5, 5), np.uint8))

# MBS / skyline lighting region
mbs_poly = [(585, 152), (915, 152), (992, 228), (992, 448), (612, 448), (612, 330), (632, 300), (632, 200), (585, 186)]
mbs_m = soft(poly_mask(mbs_poly), 3.0)
win = (lum > 0.55) & poly_mask(mbs_poly) & ((R > 0.6) | (B > 0.8))  # light points / windows
rng = np.random.default_rng(7)
win_phase = rng.uniform(0, 2 * np.pi, (LH, LW)).astype(np.float32)
win_phase = cv2.resize(cv2.resize(win_phase, (LW // 4, LH // 4), interpolation=cv2.INTER_NEAREST), (LW, LH), interpolation=cv2.INTER_NEAREST)

# wave ribbon & blue waves region (for shimmer)
ribbon_poly = [(300, 455), (520, 470), (700, 455), (880, 470), (1000, 470), (1150, 480), (1300, 470), (1480, 470),
               (1480, 532), (300, 532)]
waves_poly = [(320, 280), (450, 280), (450, 400), (320, 400)]
ribbon_m = soft(poly_mask(ribbon_poly) | poly_mask(waves_poly), 4.0)

# bottom line geometry
line_x0, line_x1 = 75, 1472
nodes = [(405, 903), (782, 903), (1196, 903)]

# move everything to canvas space
C = lambda a: to_canvas(a)
top_P, top_A = C(top_P), C(top_A)
horse_P, horse_A = C(horse_P), C(horse_A)
water_P, water_A = C(water_P), C(water_A)
sub_P, sub_A = C(sub_P), C(sub_A)
line_P, line_A = C(line_P), C(line_A)
letters = [(C(p), C(a)) for p, a in letters]
trace_m, trace_d = C(trace_m), C(trace_d)
mbs_m, win_c, win_phase = C(mbs_m), C(win.astype(np.float32)), C(win_phase)
ribbon_m = C(ribbon_m)
water_m_c = C(water_m)
X, Y = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
mouth = (OX + 350, OY + 207)
water_dist = np.hypot(X - mouth[0], Y - mouth[1])
final_frame_ref = None

# ---------------- helpers ----------------
def clamp01(v): return max(0.0, min(1.0, v))
def ease_out(t): return 1 - (1 - t) ** 3
def ease_in_out(t): return t * t * (3 - 2 * t)
def back_out(t, s=1.7):
    t -= 1; return t * t * ((s + 1) * t + s) + 1
def seg(t, a, b): return clamp01((t - a) / (b - a))

def over(dstP, dstA, P, A):
    dstP *= (1 - A)[..., None]; dstP += P
    dstA *= (1 - A); dstA += A

def affine(P, A, cx, cy, scale=1.0, rot=0.0, dx=0.0, dy=0.0, sx=None, sy=None):
    sx = scale if sx is None else sx; sy = scale if sy is None else sy
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    M = np.array([[sx * c, -sy * s, 0], [sx * s, sy * c, 0]], np.float32)
    M[:, 2] = np.array([cx + dx, cy + dy]) - M[:, :2] @ np.array([cx, cy])
    Pw = cv2.warpAffine(P, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
    Aw = cv2.warpAffine(A, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
    return Pw, Aw

def lighten(P, A, amount, color=(1, 1, 1)):
    """Push colours toward `color` by per-pixel amount (0..1), only where opaque."""
    a = amount[..., None]
    return P * (1 - a) + np.asarray(color, np.float32) * A[..., None] * a

def hue_shift(P, A, deg, mask):
    if abs(deg) < 0.5: return P
    m = mask > 0.001
    if not m.any(): return P
    ys, xs = np.where(m); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    sub = P[y0:y1, x0:x1]; a = np.maximum(A[y0:y1, x0:x1], 1e-4)[..., None]
    col = np.clip(sub / a, 0, 1)
    hsv = cv2.cvtColor(col, cv2.COLOR_RGB2HSV)
    hsv[..., 0] = (hsv[..., 0] + deg) % 360
    rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB) * a
    mm = mask[y0:y1, x0:x1][..., None]
    out = P.copy(); out[y0:y1, x0:x1] = sub * (1 - mm) + rgb * mm
    return out

def glow_layer(mask_alpha, color, radius, strength):
    g = cv2.GaussianBlur(mask_alpha, (0, 0), radius) * strength
    g = np.clip(g, 0, 1)
    return np.asarray(color, np.float32) * g[..., None], g

# droplets for the splash
drops = []
for i in range(70):
    t0 = rng.uniform(1.75, 5.6)
    drops.append(dict(t0=t0, x=OX + rng.uniform(470, 560), y=OY + rng.uniform(268, 296),
                      vx=rng.uniform(-60, 140), vy=rng.uniform(-260, -60), r=rng.uniform(2.0, 4.5), life=rng.uniform(0.5, 0.9)))
sparks = []
for i in range(40):
    ang = rng.uniform(math.pi * 1.05, math.pi * 1.95); sp = rng.uniform(120, 420)
    sparks.append(dict(vx=math.cos(ang) * sp, vy=math.sin(ang) * sp, r=rng.uniform(2, 4.5), life=rng.uniform(0.4, 0.8)))

HORSE_C = (OX + 1190, OY + 330)  # pivot near hind legs
T_LAND = 3.35

# ---------------- frame ----------------
def frame(t):
    P = np.zeros((H, W, 3), np.float32); A = np.zeros((H, W), np.float32)
    fx = clamp01(seg(t, 1.4, 2.0)) * (1 - seg(t, 6.0, 6.7))  # loop effects envelope

    # --- top scene: rises & fades in
    k = ease_out(seg(t, 0.15, 1.1))
    if k > 0:
        tp, ta = top_P, top_A
        # MBS lights: dark before 3.3s, lights sweep bottom->top 3.3..4.4
        lt = seg(t, 3.3, 4.4)
        front = OY + 452 - (OY + 452 - (OY + 140)) * ease_in_out(lt)
        lit = np.clip((Y - front) / 18.0 + 0.5, 0, 1) if lt < 1 else np.ones_like(Y)
        dark = mbs_m * (1 - lit)
        if dark.max() > 0:
            lum3 = tp.mean(2, keepdims=True)
            dimmed = tp * 0.22 + lum3 * np.array([0.30, 0.36, 0.52], np.float32)
            tp = tp * (1 - dark[..., None]) + dimmed * dark[..., None]
            # glowing golden edge at the lighting front
            edge = np.exp(-((Y - front) / 10.0) ** 2) * mbs_m * (0 < lt < 1)
            tp = lighten(tp, ta, np.clip(edge * 0.85, 0, 1), (1.0, 0.92, 0.55))
        # after-flash and twinkling windows
        flash = math.exp(-((t - 4.5) / 0.28) ** 2)
        tw = fx * seg(t, 4.4, 4.8)
        if flash > 0.01 or tw > 0:
            amt = mbs_m * flash * 0.45 + win_c * tw * 0.6 * np.maximum(0, np.sin(win_phase + t * 7.0))
            tp = lighten(tp, ta, np.clip(amt, 0, 1), (1.0, 0.95, 0.75))
        # ribbon / waves shimmer travelling left->right
        if fx > 0:
            ph = (X - OX) * 0.006 - t * 2.2
            band = np.maximum(0, np.cos(ph * math.pi)) ** 12 * 0.55
            tp = lighten(tp, ta, ribbon_m * band * fx)
            tp = hue_shift(tp, ta, fx * 25 * math.sin(t * 2.0), ribbon_m * 0.9)
        if flash > 0.02:  # warm halo behind skyline
            gP, gA = glow_layer(mbs_m * 0.9, (1.0, 0.82, 0.35), 30, flash * 0.55)
            over(P, A, gP * k, gA * k)
        tP, tA = affine(tp, ta, W / 2, OY + 520, scale=0.94 + 0.06 * k, dy=30 * (1 - k))
        over(P, A, tP * k, tA * k)

    # --- water: spit from mouth 1.45..2.05, then flowing streaks
    wt = seg(t, 1.45, 2.05)
    if wt > 0:
        reach = 30 + 260 * ease_out(wt)
        rev = np.clip((reach - water_dist) / 25.0, 0, 1)
        wp, wa = water_P * rev[..., None], water_A * rev
        if fx > 0:
            streak = np.maximum(0, np.sin(water_dist * 0.09 - t * 14.0)) ** 6 * 0.6 * fx
            wp = lighten(wp, wa, streak * water_m_c)
        over(P, A, wp, wa)
        # spray burst at the leading edge
        if wt < 1:
            sP, sA = glow_layer(np.exp(-((water_dist - reach) / 12.0) ** 2) * (water_m_c > 0.1), (0.55, 0.82, 1.0), 4, 0.9)
            over(P, A, sP, sA)

    # --- horse leaps in 2.15 .. T_LAND, small settle bounce afterwards
    ht = seg(t, 2.15, T_LAND)
    if ht > 0:
        e = ease_in_out(ht)
        dx = 330 * (1 - e)
        dy = 120 * (1 - e) - 120 * math.sin(math.pi * e)
        rot = -18 * math.sin(math.pi * e) + 6 * (1 - e)
        sc = 0.72 + 0.28 * e
        sx = sy = sc
        lt2 = t - T_LAND
        if 0 <= lt2 < 0.45:  # squash & stretch on landing
            b = math.sin(lt2 / 0.45 * math.pi) * math.exp(-lt2 * 4)
            sx, sy = 1 + 0.06 * b, 1 - 0.07 * b
        hP, hA = affine(horse_P, horse_A, HORSE_C[0], HORSE_C[1], rot=rot, dx=dx, dy=dy, sx=sx, sy=sy)
        fade = seg(t, 2.15, 2.4)
        over(P, A, hP * fade, hA * fade)
        if 0 <= lt2 < 0.8:  # golden sparks on landing
            for s in sparks:
                if lt2 < s['life']:
                    x = HORSE_C[0] - 40 + s['vx'] * lt2; y = HORSE_C[1] + 60 + s['vy'] * lt2 + 500 * lt2 ** 2
                    a = 1 - lt2 / s['life']
                    cv2.circle(P, (int(x), int(y)), int(s['r']), (1.0 * a, 0.75 * a, 0.2 * a), -1, cv2.LINE_AA)
                    cv2.circle(A, (int(x), int(y)), int(s['r']), a, -1, cv2.LINE_AA)

    # droplets
    if fx > 0:
        for d in drops:
            lt3 = t - d['t0']
            if 0 <= lt3 < d['life']:
                x = d['x'] + d['vx'] * lt3; y = d['y'] + d['vy'] * lt3 + 700 * lt3 ** 2
                a = (1 - lt3 / d['life']) * fx * 0.9
                cv2.circle(P, (int(x), int(y)), int(d['r']), (0.35 * a, 0.65 * a, 1.0 * a), -1, cv2.LINE_AA)
                cv2.circle(A, (int(x), int(y)), int(d['r']), a, -1, cv2.LINE_AA)

    # --- letters pop in, staggered
    for i, (lp, la) in enumerate(letters):
        lt = seg(t, 0.35 + i * 0.13, 0.35 + i * 0.13 + 0.55)
        if lt <= 0: continue
        s = back_out(lt) if lt < 1 else 1.0
        xs = np.where(la.max(0) > 0.1)[0]
        cx = (xs.min() + xs.max()) / 2 if len(xs) else W / 2
        cy = OY + 675
        if lt < 1:
            lP, lA = affine(lp, la, cx, cy, scale=0.35 + 0.65 * s, dy=40 * (1 - lt))
            f = clamp01(lt * 2.5)
            over(P, A, lP * f, lA * f)
        else:
            over(P, A, lp, la)

    # --- circuit traces: draw-on 1.0..1.8 then current pulses
    tra = seg(t, 1.0, 1.9)
    if tra > 0:
        drawn = (trace_d >= 0) & (trace_d < tra * 260)
        head = 1.3 * np.exp(-((trace_d - tra * 260) / 10.0) ** 2) * (trace_d >= 0) * (tra < 1)
        pulse = np.maximum(0, np.sin(trace_d * 0.06 - t * 8.0)) ** 6 * fx * (trace_d >= 0) * 1.2
        base_on = np.where(drawn, 0.0, 1.0) * (tra < 1)  # hide undrawn trace parts by dimming
        amt_white = np.clip((head + pulse) * trace_m, 0, 1)
        dimmed_m = trace_m * base_on * 0.9
        P[:] = P * (1 - dimmed_m[..., None]) + (P * 0.25) * dimmed_m[..., None]
        P[:] = lighten(P, A, amt_white, (1.0, 1.0, 0.85))
        hcol = 0.5 + 0.5 * math.sin(t * 3.0)
        cP, cA = glow_layer(amt_white, (0.3 + 0.7 * hcol, 0.9, 1.0 - 0.6 * hcol), 4.0, 1.6)
        over(P, A, cP, cA)

    # --- subtitle wipe-in 1.0..1.8
    st = seg(t, 1.0, 1.9)
    if st > 0:
        edge = OX + 60 + (LW - 40) * ease_out(st)
        rev = np.clip((edge - X) / 60.0, 0, 1) if st < 1 else 1.0
        over(P, A, sub_P * (rev[..., None] if st < 1 else 1), sub_A * rev)

    # --- bottom line: draws on 0.9..1.7 with bright head, then pulse + colour cycle
    bt = seg(t, 0.9, 1.7)
    if bt > 0:
        headx = OX + line_x0 + (line_x1 - line_x0 + 30) * ease_in_out(bt)
        rev = np.clip((headx - X) / 10.0, 0, 1) if bt < 1 else np.ones_like(X)
        lp, la = line_P * rev[..., None], line_A * rev
        if fx > 0:
            lp = hue_shift(lp, la, (t - 2.0) * 120 * fx, (Y > OY + Y_LINE).astype(np.float32))
            px = OX + line_x0 + ((t - 1.7) * 520) % (line_x1 - line_x0)
            pul = np.exp(-((X - px) / 28.0) ** 2) * fx
            lp = lighten(lp, la, np.clip(pul, 0, 1) * 0.85)
        over(P, A, lp, la)
        if bt < 1:
            gP, gA = glow_layer(((np.abs(X - headx) < 6) & (np.abs(Y - (OY + 904)) < 6)).astype(np.float32), (1, 0.85, 0.3), 9, 6)
            over(P, A, gP, gA)
        # nodes pulse
        for j, (nx, ny) in enumerate(nodes):
            pj = math.exp(-((t - (2.0 + 1.3 * j + ((t - 2.0) // 4.0) * 4.0) ) / 0.25) ** 2) * fx if t > 1.7 else 0
            if pj > 0.02:
                gP, gA = glow_layer(((X - OX - nx) ** 2 + (Y - OY - ny) ** 2 < 49).astype(np.float32), (1, 1, 1), 8, 3 * pj)
                over(P, A, gP, gA)

    rf = ease_in_out(seg(t, 6.6, 7.0))
    if rf > 0:
        P = P * (1 - rf) + refP * rf; A = A * (1 - rf) + refA * rf

    # --- final shine sweep 6.4..7.2 across the whole logo
    sh = seg(t, 6.35, 7.25)
    if 0 < sh < 1:
        pos = -400 + (W + 800) * ease_in_out(sh)
        band = np.exp(-(((X + 0.45 * Y) - pos) / 55.0) ** 2) * 0.55
        P = lighten(P, A, band)

    out = P + (1 - A)[..., None]  # composite on white
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)

# ---------------- render ----------------
if PREVIEW:
    for t in [0.5, 1.2, 1.7, 2.0, 2.6, 2.9, 3.4, 3.8, 4.2, 4.6, 5.5, 6.8, 8.4]:
        Image.fromarray(frame(t)).save(os.path.join(OUT, f'p_{t:.1f}.png'))
    # also the static reference on white
    ref = to_canvas(src) + (1 - to_canvas(A0))[..., None]
    Image.fromarray((np.clip(ref, 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, 'ref.png'))
else:
    import subprocess
    n = int(DUR * FPS)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '16',
                           '-pix_fmt', 'yuv420p', '-movflags', '+faststart', os.path.join(OUT, 'EPTEX_logo_animation.mp4')],
                          stdin=subprocess.PIPE)
    for i in range(n):
        ff.stdin.write(frame(i / FPS).tobytes())
        if i % 30 == 0: print('frame', i, flush=True)
    ff.stdin.close(); ff.wait()
    print('done')
