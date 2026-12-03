"""
SCOPE SHOWCASE REEL - a test file for XY oscilloscopes (left = X, right = Y).

Every frame the beam traces the whole picture once (50 frames per second). Samples are spread by
arc length, so the beam moves at constant speed and lines are evenly bright; pen-up jumps between
strokes get only a few samples, so they flash past faintly, as on a real vector display. 3D scenes
slow the beam on near-side lines and speed it on far-side lines, so depth shows as brightness.
Consecutive scenes morph point-for-point.

Z channel (beam blanking): a third channel is 1 while the beam draws and 0 on the pen-up jumps, so
a display with a Z input (or the Phosphor Scope) switches the beam off between strokes. A segment is
drawn at the lower Z of its two ends, so one blanked sample hides a jump. While scenes morph, Z
crossfades too, dimming the jumps out rather than snapping. Pass --no-z for the old stereo file.

Scenes: power-on and title, beating heart, star polygons, spirograph, 4D tesseract, spinning globe,
torus knot, DNA helix, a cat, a symbol carousel, a time-lapse clock, an ECG monitor, and a finale.
"""
import numpy as np, wave, struct, json, sys

FS, FPS = 48000, 50
ZCH = '--no-z' not in sys.argv      # write the Z (blanking) channel
FR = FS // FPS                       # samples per traced frame
J = 1                                # samples per pen-up jump (fast = faint)
TAU = 2 * np.pi
sm = lambda u: (lambda v: v * v * (3 - 2 * v))(np.clip(u, 0, 1))


# ════════════════════════════════════════════════════════════════════
#  primitives
# ════════════════════════════════════════════════════════════════════
def S(pts, closed=False, w=None):
    """A stroke: points (k x 2) plus per-point brightness weights."""
    P = np.asarray(pts, float)
    W = np.ones(len(P)) if w is None else np.asarray(w, float)
    if closed:
        P = np.vstack([P, P[:1]]); W = np.append(W, W[0])
    return (P, W)


def circle(cx, cy, r, n=72, ry=None, a0=0.0):
    a = a0 + np.linspace(0, TAU, n, endpoint=False)
    return S(np.stack([cx + r * np.cos(a), cy + (ry or r) * np.sin(a)], 1), closed=True)


def arc(cx, cy, r, a0, a1, n=40):
    a = np.linspace(a0, a1, n)
    return S(np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1))


def seglen(P, W):
    if len(P) < 2: return 0.0
    return float((np.linalg.norm(np.diff(P, axis=0), axis=1) * 0.5 * (W[1:] + W[:-1])).sum())


ORDER = False                       # nearest-first chaining: off, as routes can flip frame to frame and make retraces hop
JUMP_STATS = [0.0, 0]                # total jump length, frames (for measuring)


def order_strokes(strokes):
    """Greedy route: after each stroke, go to the nearest remaining one. Open strokes may be drawn
    backwards; closed loops are entered at their nearest vertex. The first stroke stays first so
    frame-to-frame morphs keep their anchor."""
    if len(strokes) < 3: return strokes
    rest = list(strokes[1:]); out = [strokes[0]]; pen = strokes[0][0][-1]
    while rest:
        heads = np.array([s[0][0] for s in rest]); tails = np.array([s[0][-1] for s in rest])
        dh = np.linalg.norm(heads - pen, axis=1); dt = np.linalg.norm(tails - pen, axis=1)
        k = int(np.argmin(np.minimum(dh, dt))); P, Wt = rest.pop(k)
        closed = len(P) > 3 and np.allclose(P[0], P[-1])
        if closed:                                      # enter the loop at its nearest vertex
            j = int(np.argmin(np.linalg.norm(P[:-1] - pen, axis=1)))
            P = np.vstack([P[j:-1], P[:j], P[j:j + 1]]); Wt = np.concatenate([Wt[j:-1], Wt[:j], Wt[j:j + 1]])
        elif dt[k] < dh[k]:                             # cheaper to draw this one backwards
            P, Wt = P[::-1], Wt[::-1]
        out.append((P, Wt)); pen = P[-1]
    return out


def resample(strokes, N=FR):
    """Turn strokes into exactly N beam samples, constant (weighted) speed, quick jumps between.
    Returns (N, 3): x, y and z, where z is 1 on the strokes and 0 on the jump samples."""
    strokes = [s for s in strokes if len(s[0]) > 0] or [S([[0, 0], [0, 0]])]
    if ORDER: strokes = order_strokes(strokes)
    lens = [seglen(*s) for s in strokes]
    nj = len(strokes)
    avail = N - J * nj
    tot = sum(lens) or 1.0
    ns = [max(2, int(round(avail * l / tot))) for l in lens]
    ns[int(np.argmax(ns))] += avail - sum(ns)
    out = []
    for k, ((P, W), n) in enumerate(zip(strokes, ns)):
        if len(P) < 2 or lens[k] <= 0:
            seg = np.repeat(P[:1], n, 0)
        else:
            d = np.linalg.norm(np.diff(P, axis=0), axis=1) * 0.5 * (W[1:] + W[:-1])
            c = np.concatenate([[0], np.cumsum(d)])
            tt = np.linspace(0, c[-1], n)
            seg = np.stack([np.interp(tt, c, P[:, 0]), np.interp(tt, c, P[:, 1])], 1)
        out.append(np.column_stack([seg, np.ones(len(seg))]))
        a, b = seg[-1], strokes[(k + 1) % nj][0][0]
        JUMP_STATS[0] += float(np.linalg.norm(b - a))
        u = (np.arange(1, J + 1) / (J + 1))[:, None]
        out.append(np.column_stack([a + (b - a) * u, np.zeros(J)]))        # pen up: beam off
    JUMP_STATS[1] += 1
    return np.vstack(out)[:N]


def reveal(strokes, frac):
    """Write-on: keep only the first `frac` of the total path length."""
    lens = [float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum()) if len(P) > 1 else 0 for P, _ in strokes]
    target, acc, out = max(frac, 0) * sum(lens), 0.0, []
    for (P, W), L in zip(strokes, lens):
        if acc + L <= target:
            out.append((P, W)); acc += L; continue
        rem = target - acc
        if rem > 0 and len(P) > 1:
            d = np.linalg.norm(np.diff(P, axis=0), axis=1); c = np.concatenate([[0], np.cumsum(d)])
            i = int(np.searchsorted(c, rem)) - 1; f = (rem - c[i]) / max(d[i], 1e-9)
            out.append((np.vstack([P[:i + 1], P[i] + (P[i + 1] - P[i]) * f]), np.append(W[:i + 1], W[i])))
        break
    return out or [S([strokes[0][0][0], strokes[0][0][0]])]


def xform(strokes, s=1.0, dx=0.0, dy=0.0, rot=0.0):
    c, n = np.cos(rot), np.sin(rot)
    M = np.array([[c, -n], [n, c]]) * s
    return [((P @ M.T) + [dx, dy], W) for P, W in strokes]


# ---- 3D --------------------------------------------------------------------------------------
def rotm(ax, ay, az):
    cx, sx, cy, sy, cz, sz = np.cos(ax), np.sin(ax), np.cos(ay), np.sin(ay), np.cos(az), np.sin(az)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def proj(P3, f=3.2, scale=1.0, zr=1.0):
    """Perspective-project 3D points; weight near-side brighter (beam slows), far-side dimmer."""
    z = P3[:, 2]
    k = f / (f + z) * scale
    W = np.interp(z, [-zr, zr], [1.0, 0.28])
    return S(P3[:, :2] * k[:, None], w=W)


def dense(a, b, n=10):
    u = np.linspace(0, 1, n)[:, None]
    return a + (b - a) * u


# ════════════════════════════════════════════════════════════════════
#  a single-stroke vector font (arcade style), glyphs on a 4 x 6 grid
# ════════════════════════════════════════════════════════════════════
G = {
 'A': [[(0,0),(0,4),(2,6),(4,4),(4,0)], [(0,3),(4,3)]],
 'B': [[(0,0),(0,6),(3,6),(4,5),(4,4),(3,3),(0,3)], [(3,3),(4,2),(4,1),(3,0),(0,0)]],
 'C': [[(4,0),(0,0),(0,6),(4,6)]],
 'D': [[(0,0),(0,6),(2,6),(4,4),(4,2),(2,0),(0,0)]],
 'E': [[(4,0),(0,0),(0,6),(4,6)], [(0,3),(3,3)]],
 'F': [[(0,0),(0,6),(4,6)], [(0,3),(3,3)]],
 'G': [[(2,2),(4,2),(4,0),(0,0),(0,6),(4,6),(4,4)]],
 'H': [[(0,0),(0,6)], [(4,0),(4,6)], [(0,3),(4,3)]],
 'I': [[(0,0),(4,0)], [(2,0),(2,6)], [(0,6),(4,6)]],
 'J': [[(0,2),(2,0),(4,0),(4,6)]],
 'K': [[(0,0),(0,6)], [(4,6),(0,3),(4,0)]],
 'L': [[(0,6),(0,0),(4,0)]],
 'M': [[(0,0),(0,6),(2,4),(4,6),(4,0)]],
 'N': [[(0,0),(0,6),(4,0),(4,6)]],
 'O': [[(0,0),(0,6),(4,6),(4,0),(0,0)]],
 'P': [[(0,0),(0,6),(4,6),(4,3),(0,3)]],
 'Q': [[(0,0),(0,6),(4,6),(4,2),(2,0),(0,0)], [(2,2),(4,0)]],
 'R': [[(0,0),(0,6),(4,6),(4,3),(0,3),(4,0)]],
 'S': [[(4,6),(0,6),(0,3),(4,3),(4,0),(0,0)]],
 'T': [[(0,6),(4,6)], [(2,6),(2,0)]],
 'U': [[(0,6),(0,0),(4,0),(4,6)]],
 'V': [[(0,6),(2,0),(4,6)]],
 'W': [[(0,6),(0,0),(2,2),(4,0),(4,6)]],
 'X': [[(0,0),(4,6)], [(0,6),(4,0)]],
 'Y': [[(0,6),(2,4),(4,6)], [(2,4),(2,0)]],
 'Z': [[(0,6),(4,6),(0,0),(4,0)]],
 '0': [[(0,0),(0,6),(4,6),(4,0),(0,0),(4,6)]],
 '1': [[(1,5),(2,6),(2,0)]],
 '2': [[(0,6),(4,6),(4,3),(0,3),(0,0),(4,0)]],
 '3': [[(0,6),(4,6),(4,0),(0,0)], [(0,3),(4,3)]],
 '4': [[(0,6),(0,3),(4,3)], [(4,6),(4,0)]],
 '5': [[(4,6),(0,6),(0,3),(4,3),(4,0),(0,0)]],
 '6': [[(4,6),(0,6),(0,0),(4,0),(4,3),(0,3)]],
 '7': [[(0,6),(4,6),(4,0)]],
 '8': [[(0,0),(4,0),(4,6),(0,6),(0,0)], [(0,3),(4,3)]],
 '9': [[(4,3),(0,3),(0,6),(4,6),(4,0)]],
 '!': [[(2,6),(2,2)], [(2,0.3),(2,0)]],
 '.': [[(2,0),(2,0.3)]],
 '-': [[(1,3),(3,3)]],
 ' ': [],
}


def text(s, cx=0.0, cy=0.0, h=0.2):
    k = h / 6.0
    width = (len(s) * 6 - 2) * k
    x0, y0, out = cx - width / 2, cy - h / 2, []
    for i, ch in enumerate(s):
        for st in G[ch]:
            out.append(S([(x0 + (6 * i + x) * k, y0 + y * k) for x, y in st]))
    return out


# ════════════════════════════════════════════════════════════════════
#  scenes: each takes local time t (s) and returns strokes, or a ready frame
# ════════════════════════════════════════════════════════════════════
def sc_title(t):
    if t < 0.5:                                                      # power-on dot
        return [S([[0, 0], [0, 0.001]])]
    if t < 1.4:                                                      # dot opens into a line
        w = 0.85 * sm((t - 0.5) / 0.9)
        return [S([[-w, -0.42], [w, -0.42]])]
    words = text('PHOSPHOR', 0, 0.3, 0.27) + text('SCOPE', 0, -0.08, 0.27)
    sub = text('TEST REEL', 0, -0.62, 0.11)
    out = [S([[-0.85, -0.42], [0.85, -0.42]])]
    out += reveal(words, sm((t - 1.4) / 4.2))
    if t > 5.8: out += reveal(sub, sm((t - 5.8) / 1.4))
    return out


def sc_heart(t):
    a = np.linspace(0, TAU, 220, endpoint=False)
    x = 16 * np.sin(a) ** 3
    y = 13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a)
    ph = (t % 0.83)
    beat = 0.09 * np.exp(-ph * 14) + 0.05 * np.exp(-max(ph - 0.22, 0) * 14) * (ph > 0.22)
    s = 0.05 * (1 + beat)
    return [S(np.stack([x * s, y * s + 0.08], 1), closed=True)]


def star(n, k, r=0.82, rot=0.0):
    i = np.arange(n + 1) * k
    a = rot + np.pi / 2 + i * TAU / n
    return [S(np.stack([r * np.cos(a), r * np.sin(a)], 1))]


def sc_stars(t):
    seq = [(5, 2), (7, 3), (9, 4), (8, 3), (5, 2)]
    i = min(int(t // 2.0), len(seq) - 2); u = sm((t - i * 2.0 - 1.4) / 0.6)
    rot = t * 0.6
    A = resample(star(*seq[i], rot=rot)); B = resample(star(*seq[i + 1], rot=rot))
    return A + (B - A) * u


def sc_spiro(t):
    R, r = 8.0, 5.0
    d = 1.5 + 3.5 * (0.5 - 0.5 * np.cos(t * 0.8))
    a = np.linspace(0, 10 * np.pi, 900)
    x = (R - r) * np.cos(a) + d * np.cos((R - r) / r * a)
    y = (R - r) * np.sin(a) - d * np.sin((R - r) / r * a)
    s = 0.9 / (R - r + d)
    return xform([S(np.stack([x * s, y * s], 1))], rot=t * 0.35)


# ---- 4D tesseract: one Euler circuit through all 32 edges, so the beam never lifts -----------
TV = np.array([[(i >> b & 1) * 2 - 1 for b in range(4)] for i in range(16)], float)
adj = {i: [i ^ (1 << b) for b in range(4)] for i in range(16)}
def euler(adj):
    g = {k: list(v) for k, v in adj.items()}; stack, path = [0], []
    while stack:
        v = stack[-1]
        if g[v]:
            u = g[v].pop(); g[u].remove(v); stack.append(u)
        else:
            path.append(stack.pop())
    return path
TPATH = euler(adj)

def sc_tesseract(t):
    a, b = t * 0.7, t * 0.45
    V = TV.copy()
    for (i, j, ang) in [(0, 3, a), (1, 3, b), (0, 1, t * 0.2)]:              # XW, YW, XY rotations
        c, s = np.cos(ang), np.sin(ang); vi, vj = V[:, i].copy(), V[:, j].copy()
        V[:, i], V[:, j] = c * vi - s * vj, s * vi + c * vj
    P3 = V[:, :3] * (1.0 / (2.6 - V[:, 3]))[:, None]                          # 4D -> 3D
    P3 = P3 @ rotm(0.5, t * 0.3, 0).T
    pts = np.vstack([dense(P3[p], P3[q], 8)[:-1] for p, q in zip(TPATH[:-1], TPATH[1:])] + [P3[TPATH[-1]][None]])
    return [proj(pts * 0.82, scale=1.0, zr=0.6)]


def sc_globe(t):
    M = rotm(np.radians(-23.4), t * 0.6, 0) @ rotm(np.radians(-18), 0, 0)
    out = []
    u = np.linspace(0, TAU, 90)
    for lon in np.arange(0, 180, 22.5):                                      # meridians
        L = np.radians(lon)
        P = np.stack([np.cos(u) * np.cos(L), np.sin(u), np.cos(u) * np.sin(L)], 1)
        out.append(proj((P @ M.T) * 0.78, zr=0.78))
    for lat in (-60, -30, 0, 30, 60):                                        # parallels
        la = np.radians(lat)
        P = np.stack([np.cos(u) * np.cos(la), np.full_like(u, np.sin(la)), np.sin(u) * np.cos(la)], 1)
        out.append(proj((P @ M.T) * 0.78, zr=0.78))
    return out


def sc_knot(t):
    u = np.linspace(0, TAU, 500)                                            # trefoil knot
    P = np.stack([np.sin(u) + 2 * np.sin(2 * u), np.cos(u) - 2 * np.cos(2 * u), -np.sin(3 * u)], 1) * 0.27
    P = P @ rotm(0.35 * np.sin(t * 0.4), t * 0.55, 0).T
    return [proj(P, zr=0.35)]


def sc_dna(t):
    out = []
    s = np.linspace(-1, 1, 160)
    s = np.linspace(-1, 1, 240)
    M = rotm(0.2, 0, 0.12).T
    for ph in (0, np.pi):
        a = 3 * np.pi * s + t * 1.3 + ph
        P = np.stack([0.36 * np.cos(a), s * 0.86, 0.36 * np.sin(a)], 1) @ M
        out.append(proj(P, zr=0.36))
    for sr in np.linspace(-0.95, 0.95, 18):                                  # base-pair rungs
        a = 3 * np.pi * sr + t * 1.3
        A = np.array([0.36 * np.cos(a), sr * 0.86, 0.36 * np.sin(a)])
        out.append(proj(dense(A, A * [-1, 1, -1], 6) @ M, zr=0.36))
    return out


# ---- an original cat: blinks, glances, flicks an ear, twitches its whiskers, says hello -------
def sc_cat(t):
    blink = 1.0
    for tb in (2.0, 5.4, 5.75, 9.2):
        if tb <= t < tb + 0.22: blink = min(blink, abs(np.cos(np.pi * (t - tb) / 0.22)) * 0.95 + 0.05)
    glance = 0.035 * np.sin(t * 0.9) * (t > 3)
    flick = np.exp(-((t - 4.2) / 0.12) ** 2) + np.exp(-((t - 8.0) / 0.12) ** 2)
    twitch = 0.07 * np.sin(t * 22) * np.exp(-((t - 7.0) / 0.25) ** 2) + 0.015 * np.sin(t * 2.1)
    cx, cy, rx, ry = 0.0, 0.0, 0.62, 0.5
    def head_pt(a): return np.array([cx + rx * np.cos(np.radians(a)), cy + ry * np.sin(np.radians(a))])
    seg = lambda a0, a1, n=24: [head_pt(a) for a in np.linspace(a0, a1, n)]
    tipR = np.array([0.53, 0.76]) + flick * np.array([0.07, -0.09])
    tipL = np.array([-0.53, 0.76])
    outline = seg(-90, 38) + [tipR] + seg(76, 104) + [tipL] + seg(142, 270)
    out = [S(outline)]
    out.append(S([[0.39, 0.36], tipR * 0.84 + [0.02, 0.04], [0.21, 0.47]]))       # inner ears
    out.append(S([[-0.39, 0.36], tipL * 0.84 + [-0.02, 0.04], [-0.21, 0.47]]))
    for ex in (-0.24, 0.24):                                                       # almond eyes
        x = np.linspace(-0.11, 0.11, 21)
        hh = 0.085 * blink * (1 - (x / 0.11) ** 2)
        out.append(S(np.concatenate([np.stack([ex + x, 0.08 + hh], 1), np.stack([ex + x[::-1], 0.08 - hh[::-1]], 1)])))
        if blink > 0.4:
            out.append(S([[ex + glance, 0.08 - 0.06 * blink], [ex + glance, 0.08 + 0.06 * blink]]))   # slit pupils
    out.append(S([[-0.05, -0.08], [0.05, -0.08], [0, -0.14]], closed=True))          # nose
    out.append(S([[0, -0.14], [0, -0.18]]))
    m = np.linspace(0, np.pi, 16)
    out.append(S(np.concatenate([np.stack([-0.07 - 0.07 * np.cos(m), -0.18 - 0.045 * np.sin(m)], 1)[::-1],
                                 np.stack([0.07 - 0.07 * np.cos(m), -0.18 - 0.045 * np.sin(m)], 1)])))  # w-mouth
    for side in (-1, 1):                                                           # whiskers
        for k, dy in enumerate((-0.035, 0.0, 0.035)):
            ang = (k - 1) * 0.17 + twitch * side
            a = np.array([side * 0.18, -0.12 + dy])
            out.append(S([a, a + side * 0.62 * np.array([np.cos(ang), np.sin(ang) * side])]))
    out = xform(out, s=0.92, dy=0.1)
    if t > 6.0:
        out += reveal(text('MEOW', 0, -0.72, 0.13), sm((t - 6.0) / 1.2))
    return out


# ---- symbol carousel ---------------------------------------------------------------------------
def sym_smiley(t):
    return [circle(0, 0, 0.78), circle(-0.27, 0.22, 0.07, 20), circle(0.27, 0.22, 0.07, 20), arc(0, 0.02, 0.48, np.radians(200), np.radians(340))]
def sym_bolt(t):
    return [S([(0.12, 0.88), (-0.42, -0.02), (-0.02, -0.02), (-0.16, -0.88), (0.46, 0.12), (0.06, 0.12), (0.26, 0.88)], closed=True)]
def sym_peace(t):
    return [circle(0, 0, 0.8), S([(0, 0.8), (0, -0.8)]), S([(-0.566, -0.566), (0, 0), (0.566, -0.566)])]
def sym_radiation(t):
    out = [circle(0, 0, 0.12, 24)]
    for k in range(3):
        a0 = np.radians(30 + 120 * k + t * 40); a = np.linspace(a0, a0 + np.radians(60), 18)
        out.append(S(np.concatenate([np.stack([0.2 * np.cos(a), 0.2 * np.sin(a)], 1), np.stack([0.78 * np.cos(a[::-1]), 0.78 * np.sin(a[::-1])], 1)]), closed=True))
    return out
def sym_notes(t):
    def head(cx, cy):
        a = np.linspace(0, TAU, 30); x, y = 0.15 * np.cos(a), 0.1 * np.sin(a); c, s = np.cos(0.45), np.sin(0.45)
        return S(np.stack([cx + c * x - s * y, cy + s * x + c * y], 1), closed=True)
    return [head(-0.42, -0.5), head(0.38, -0.36), S([(-0.29, -0.45), (-0.29, 0.55), (0.51, 0.69), (0.51, -0.31)]), S([(-0.29, 0.38), (0.51, 0.52)])]
def sym_gear(t):
    a = np.linspace(0, TAU, 400, endpoint=False) + t * 0.8
    teeth = np.clip(np.sin(10 * (a - t * 0.8)) * 3, -1, 1)
    r = 0.66 + 0.13 * teeth
    return [S(np.stack([r * np.cos(a), r * np.sin(a)], 1), closed=True), circle(0, 0, 0.24, 40)]
def sym_yinyang(t):
    R = 0.8; rot = t * 0.9
    s = [circle(0, 0, R, 90), S(np.concatenate([arc(0, R / 2, R / 2, np.pi / 2, -np.pi / 2, 30)[0], arc(0, -R / 2, R / 2, np.pi / 2, 3 * np.pi / 2, 30)[0]])),
         circle(0, R / 2, 0.1, 18), circle(0, -R / 2, 0.1, 18)]
    return xform(s, rot=rot)
def sym_atom(t):
    out = []
    for k in range(3):
        out += xform([circle(0, 0, 0.82, 80, ry=0.28)], rot=np.radians(60 * k) + t * 0.3)
    out.append(circle(0, 0, 0.07, 16))
    return out
SYMS = [sym_smiley, sym_bolt, sym_peace, sym_radiation, sym_notes, sym_gear, sym_yinyang, sym_atom]

def sc_symbols(t):
    D = 1.7; i = min(int(t // D), len(SYMS) - 1); j = min(i + 1, len(SYMS) - 1)
    u = sm((t - i * D - (D - 0.5)) / 0.5) if j != i else 0.0
    A = resample(SYMS[i](t)); B = resample(SYMS[j](t))
    return A + (B - A) * u


def sc_clock(t):
    out = [circle(0, 0, 0.85, 96)]
    for k in range(12):
        a = np.pi / 2 - k * TAU / 12; r0 = 0.68 if k % 3 == 0 else 0.75
        out.append(S([(r0 * np.cos(a), r0 * np.sin(a)), (0.82 * np.cos(a), 0.82 * np.sin(a))]))
    minutes = 10 * 60 + 8 + t * 90                       # time-lapse from 10:08
    hand = lambda frac, L: S([(0, 0), (L * np.cos(np.pi / 2 - frac * TAU), L * np.sin(np.pi / 2 - frac * TAU))])
    out += [hand((minutes / 60 % 12) / 12, 0.42), hand((minutes % 60) / 60, 0.64)]
    sec = np.floor(t * 4) / 4 * 6                          # stepped second hand, 4 ticks per second
    out.append(hand((sec % 60) / 60, 0.74))
    out.append(circle(0, 0, 0.03, 10))
    return out


def ecg(ph):
    ph = ph % 1.0
    return (0.10 * np.exp(-((ph - 0.12) / 0.03) ** 2) - 0.12 * np.exp(-((ph - 0.30) / 0.012) ** 2)
            + 0.85 * np.exp(-((ph - 0.33) / 0.012) ** 2) - 0.25 * np.exp(-((ph - 0.36) / 0.014) ** 2)
            + 0.22 * np.exp(-((ph - 0.58) / 0.05) ** 2))

def sc_ecg(t):
    x = np.linspace(-0.92, 0.92, 500)
    sweep = t * 0.62 / 1.84; k = np.floor(sweep)
    head = -0.92 + 1.84 * (sweep - k)
    beats = (x + 0.92) / 1.84 * 2.2
    y = np.where(x <= head, -0.12 + 0.5 * ecg(beats + 0.15 + 0.37 * k),      # this sweep, new trace
                            -0.12 + 0.5 * ecg(beats + 0.15 + 0.37 * (k - 1)))  # last sweep, still on screen
    gap = (x > head) & (x < head + 0.14)                  # erase bar just ahead of the sweep
    out, cur = [], []
    for xi, yi, g in zip(x, y, gap):
        if g:
            if len(cur) > 1: out.append(S(cur))
            cur = []
        else:
            cur.append((xi, yi))
    if len(cur) > 1: out.append(S(cur))
    hb = 1 + 0.12 * np.exp(-((t * 1.2) % 1.0) * 12)
    hs = sc_heart(0)[0]; out.append(((hs[0] - [0, 0.08]) * 0.18 * hb + [0.7, 0.68], hs[1]))
    out += text('72 BPM', -0.5, 0.68, 0.12)
    return out


def sc_end(t):
    return reveal(text('THE END', 0, 0.05, 0.3), sm(t / 2.6))


def sc_collapse(t):
    u = np.linspace(0, 1, 500)
    R = 0.9 * (1 - sm(t / 3.0))
    a = 7 * TAU * u + t * 3
    r = R * (1 - u)
    return [S(np.stack([r * np.cos(a), r * np.sin(a)], 1))]


# ════════════════════════════════════════════════════════════════════
#  timeline: (scene, duration, morph into next)
# ════════════════════════════════════════════════════════════════════
TIMELINE = [
    (sc_title, 10.0, 1.2), (sc_heart, 7.0, 1.0), (sc_stars, 9.0, 1.0), (sc_spiro, 8.0, 1.2),
    (sc_tesseract, 10.0, 1.2), (sc_globe, 9.0, 1.2), (sc_knot, 8.0, 1.2), (sc_dna, 8.0, 1.2),
    (sc_cat, 12.0, 1.2), (sc_symbols, 8 * 1.7, 0.8), (sc_clock, 8.0, 1.0), (sc_ecg, 9.0, 1.0),
    (sc_end, 6.0, 1.2), (sc_collapse, 3.6, 0.0),
]
starts, tcur = [], 0.0
for fn, dur, mo in TIMELINE:
    starts.append(tcur); tcur += dur - mo
TOTAL = starts[-1] + TIMELINE[-1][1]


def frame_of(i, t):
    r = TIMELINE[i][0](t)
    return r if isinstance(r, np.ndarray) else resample(r)


def render():
    """The whole reel as (samples, 3): x, y, z. Morphs blend all three, so Z crossfades too."""
    nfr = int(TOTAL * FPS)
    out = np.zeros((nfr * FR, 3))
    for f in range(nfr):
        t = f / FPS
        i = max(k for k, s in enumerate(starts) if s <= t)
        F = frame_of(i, t - starts[i])
        if i > 0:                                                             # still morphing in?
            prev_end = starts[i - 1] + TIMELINE[i - 1][1]
            if t < prev_end:
                A = frame_of(i - 1, t - starts[i - 1])
                m = sm((t - starts[i]) / TIMELINE[i - 1][2])
                F = A + (F - A) * m
        out[f * FR:(f + 1) * FR] = F
    fade = np.ones(len(out)); n = int(0.4 * FS)
    fade[:int(0.05 * FS)] = np.linspace(0, 1, int(0.05 * FS)); fade[-n:] = np.linspace(1, 0, n)
    out[:, :2] = np.clip(out[:, :2] * 0.94 * fade[:, None], -1, 1)
    out[:, 2] = np.clip(out[:, 2], 0, 1)
    return out


# ════════════════════════════════════════════════════════════════════
#  WAV writer with metadata
#   LIST/INFO: title (INAM), artist (IART), comment (ICMT) - visible in ordinary audio software
#   'scop' chunk: JSON settings for the Phosphor Scope page, e.g. {"sound": "off"} = picture only,
#   "channels": "x,y,z" = the third channel is Z (beam on = 1, off = 0).
#   Other players skip chunks they don't know, so the file stays a normal WAV everywhere else.
#   XYZ is the rendered (samples, 3) array; with --no-z only x and y are written.
# ════════════════════════════════════════════════════════════════════
def write_wav(path, XYZ, title, silent=True, artist='Claude', z=None):
    z = ZCH if z is None else z
    data = XYZ if z else XYZ[:, :2]
    nch = data.shape[1]
    pcm = np.round(np.clip(data, -1, 1) * 32767).astype('<i2').tobytes()
    def chunk(cid, data):
        return cid + struct.pack('<I', len(data)) + data + (b'\0' if len(data) % 2 else b'')
    zs = lambda txt: txt.encode('utf-8') + b'\0'
    comment = ('scope:silent - picture only. ' if silent else '') + \
              'Made for an XY oscilloscope: left channel = X, right channel = Y' + \
              ('; third channel = Z, beam blanking (1 = on, 0 = off). channels=x,y,z; z=1=on' if z else '.')
    info = b'INFO' + chunk(b'INAM', zs(title)) + chunk(b'IART', zs(artist)) + chunk(b'ICMT', zs(comment))
    body = b'WAVE' + chunk(b'fmt ', struct.pack('<HHIIHH', 1, nch, FS, FS * 2 * nch, 2 * nch, 16))
    scop = {**({'sound': 'off'} if silent else {}), **({'channels': 'x,y,z', 'z': '1=on'} if z else {})}
    if scop:
        body += chunk(b'scop', json.dumps(scop).encode())
    body += chunk(b'LIST', info) + chunk(b'data', pcm)
    with open(path, 'wb') as fh:
        fh.write(b'RIFF' + struct.pack('<I', len(body)) + body)


if __name__ == '__main__':
    XYZ = render()
    np.save('/tmp/reel_xy.npy', XYZ.astype(np.float32))
    write_wav('scope_showcase.wav', XYZ, 'Scope Showcase Reel', silent=True)
    print('scope_showcase.wav: %.1f s' % TOTAL)
    for (fn, dur, mo), s in zip(TIMELINE, starts):
        print('  %5.1f s  %s' % (s, fn.__name__[3:]))
