"""
VECTOR ARCADE - an attract-mode reel of original, made-up vector games for XY oscilloscopes
(left = X, right = Y). A tribute to the era of XY arcade monitors; every game, craft, enemy and
name here is original.

  INSERT COIN      title screen
  ORBITAL DEFENSE  a turret circling a ringed planet picks off drones spiralling in
  VECTOR HIGHWAY   a hover-craft weaves past pyramids on an endless perspective grid
  RIDGE FLIGHT     low-level flight over rolling wireframe terrain, with a targeting HUD
  SONAR DIVE       a probe descends a winding shaft, pinging sonar and collecting crystals
  VECTOR BREAKER   a brick-breaker played by the attract-mode autopilot (real physics)
  HIGH SCORES      then GAME OVER, and the screen collapses to a dot

Uses the drawing engine and WAV writer in scope_reel.py (same folder), including its Z channel:
the beam is blanked on the jumps between strokes (--no-z for the old stereo file). Things fade by
weight: a low-weight stroke gets less of the beam's time, so it glows dimmer.
"""
import numpy as np, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scope_reel as R
from scope_reel import S, circle, reveal, text, sm, TAU, FS, FPS

R.G.update({':': [[(2, 4), (2, 4.4)], [(2, 1.6), (2, 2.0)]]})


def W(stroke, w):
    P, Wt = stroke
    return (P, Wt * w)


def burst(cx, cy, age, n=10, size=0.35, seed=0):
    """Explosion: radial streaks flying out and fading."""
    if age < 0 or age > 0.7: return []
    rng = np.random.default_rng(seed)
    out, f = [], 1 - age / 0.7
    for k in range(n):
        a = TAU * k / n + rng.uniform(-0.25, 0.25); sp = size * rng.uniform(0.6, 1.0)
        r0, r1 = sp * age * 0.9, sp * age * 0.9 + 0.05 * f + 0.01
        d = np.array([np.cos(a), np.sin(a)])
        out.append(S([(cx, cy) + d * r0, (cx, cy) + d * r1], w=[0.25 + 0.9 * f] * 2))
    return out


def hud(title, t, score, caption_for=2.6):
    """Game name for the first seconds, then the score."""
    if t < caption_for:
        return text(title, 0, 0.88, 0.08)
    return text('%06d' % score, -0.62, 0.88, 0.07)


# ════════════════════════════════════════════════════════════════════
#  INSERT COIN
# ════════════════════════════════════════════════════════════════════
def sc_title(t):
    out = reveal(text('VECTOR', 0, 0.34, 0.3) + text('ARCADE', 0, -0.06, 0.3), sm(t / 2.6))
    out.append(S([(-0.85, -0.3), (0.85, -0.3)], w=[0.6, 0.6]))
    if t > 2.8 and (t * 1.6) % 2 < 1.2:
        out += text('INSERT COIN', 0, -0.52, 0.1)
    out += [W(s, 0.5) for s in text('CREDIT 0', 0, -0.82, 0.06)]
    return out


# ════════════════════════════════════════════════════════════════════
#  ORBITAL DEFENSE
# ════════════════════════════════════════════════════════════════════
OD_N = 9
OD_SPAWN = 0.4 + np.arange(OD_N) * 1.05
OD_ANG = (np.arange(OD_N) * 2.39996) % TAU                  # golden-angle spread of entry points
OD_HIT = 2.25                                               # seconds from spawn to being shot

def od_drone_pos(k, tau):
    r = 0.97 - 0.17 * tau
    a = OD_ANG[k] + 0.55 * tau
    return np.array([r * np.cos(a), r * np.sin(a)])

def sc_orbital(t):
    out = [circle(0, 0, 0.17, 48)]
    ring = circle(0, 0, 0.3, 64, ry=0.07); out += R.xform([ring], rot=-0.35)
    out.append(W(circle(0, 0, 0.42, 72), 0.25))             # faint orbit track
    hits = OD_SPAWN + OD_HIT
    nxt = [k for k in range(OD_N) if hits[k] >= t - 0.6]
    k0 = nxt[0] if nxt else OD_N - 1
    def aim(k): p = od_drone_pos(k, OD_HIT); return np.arctan2(p[1], p[0])
    prev = aim(k0 - 1) if k0 > 0 else 0.0
    a_t = aim(k0); u = sm((t - (hits[k0] - 1.05)) / 0.6)
    da = (a_t - prev + np.pi) % TAU - np.pi
    th = prev + da * u
    c = np.array([0.42 * np.cos(th), 0.42 * np.sin(th)]); d = np.array([np.cos(th), np.sin(th)]); n = np.array([-d[1], d[0]])
    out.append(S([c + d * 0.07, c - d * 0.03 + n * 0.045, c - d * 0.01, c - d * 0.03 - n * 0.045], closed=True))
    score = 0
    for k in range(OD_N):
        tau = t - OD_SPAWN[k]
        if tau < 0: continue
        if tau < OD_HIT:
            p = od_drone_pos(k, tau); s = 0.045; rot = tau * 4
            q = [p + s * np.array([np.cos(rot + j * np.pi / 2), np.sin(rot + j * np.pi / 2)]) for j in range(4)]
            out.append(S(q, closed=True)); out.append(S([q[0], q[2]]))
            if tau > OD_HIT - 0.28:                         # the shot in flight
                f = (tau - (OD_HIT - 0.28)) / 0.28; tgt = od_drone_pos(k, OD_HIT)
                a = c + (tgt - c) * f; b = c + (tgt - c) * min(1, f + 0.18)
                out.append(S([a, b]))
        else:
            score += 150
            p = od_drone_pos(k, OD_HIT); out += burst(p[0], p[1], tau - OD_HIT, seed=k)
    return out + hud('ORBITAL DEFENSE', t, score)


# ════════════════════════════════════════════════════════════════════
#  VECTOR HIGHWAY
# ════════════════════════════════════════════════════════════════════
F, Y0, HCAM = 1.1, 0.12, 0.9                                # focal length, horizon, camera height
VH_OBS = [(-2, 0.3), (1, 1.1), (0, 1.9), (2, 2.6), (-1, 3.3), (1, 4.0), (-2, 4.6), (0, 5.3), (2, 6.0), (-1, 6.6), (1, 7.3)]
VH_SPEED = 4.2

def gp(X, Y, Z):
    return np.stack([X * F / Z, Y0 + Y * F / Z], -1)

def zw(Z): return np.interp(Z, [1.2, 14], [1.0, 0.3])

def sc_highway(t):
    out = []
    for X in np.arange(-4, 4.01, 1.0):                      # lanes running to the horizon
        zmin = max(1.2, abs(X) * F / 0.97 + 1e-3); Z = np.linspace(zmin, 14, 30)
        out.append(S(gp(np.full_like(Z, X), -HCAM, Z), w=zw(Z)))
    ph = (t * VH_SPEED) % 1.0
    for k in range(13):                                     # cross lines rushing toward you
        Z = 1.2 + k + (1 - ph)
        xm = min(4.0, 0.97 * Z / F); X = np.linspace(-xm, xm, 2)
        out.append(S(gp(X, np.full(2, -HCAM), np.full(2, Z)), w=np.full(2, zw(Z))))
    a = np.linspace(0, np.pi, 40)                           # setting sun, banded
    out.append(S(np.stack([0.26 * np.cos(a), Y0 + 0.26 * np.sin(a)], 1), w=np.full(40, 0.7)))
    for hy in (0.05, 0.11, 0.17):
        hx = np.sqrt(max(0.26 ** 2 - hy ** 2, 0)); out.append(S([(-hx, Y0 + hy), (hx, Y0 + hy)], w=[0.6, 0.6]))
    mx = np.linspace(-0.98, 0.98, 25); my = Y0 + 0.02 + 0.09 * np.abs(np.sin(mx * 7.3)) * (0.5 + 0.5 * np.cos(mx * 2.1))
    out.append(S(np.stack([mx, my], 1), w=np.full(25, 0.45)))
    for lane, ts in VH_OBS:                                 # wireframe pyramids
        Z = 14 - VH_SPEED * (t - ts)
        if not 1.5 < Z < 14: continue
        X = lane * 1.0; b = 0.32
        if (abs(X) + b) * F / (Z - b) > 0.96: continue           # leaving the screen edge: stop drawing it
        base = [gp(X + dx, -HCAM, Z + dz) for dx, dz in [(-b, -b), (b, -b), (b, b), (-b, b)]]
        apex = gp(X, -HCAM + 0.75, Z); w = float(zw(Z))
        out.append(S(base, closed=True, w=[w] * 4))
        out.append(S([base[0], apex, base[1]], w=[w] * 3)); out.append(S([base[3], apex, base[2]], w=[w] * 3))
    xc = 0.42 * np.sin(1.25 * t); bank = -0.35 * np.cos(1.25 * t)   # the hover-craft
    craft = [S([(-0.2, -0.06), (0, 0.08), (0.2, -0.06), (0, -0.02)], closed=True), S([(0, -0.02), (0, 0.06)]),
             S([(-0.14, -0.04), (-0.17, 0.02)]), S([(0.14, -0.04), (0.17, 0.02)])]
    out += R.xform(craft, rot=bank, dx=xc, dy=-0.7)
    return out + hud('VECTOR HIGHWAY', t, int(t * 370) * 10)


# ════════════════════════════════════════════════════════════════════
#  RIDGE FLIGHT
# ════════════════════════════════════════════════════════════════════
def ridge_h(x, z):
    return (0.32 * np.sin(0.8 * x + 0.35 * z) * np.cos(0.45 * z - 0.3 * x)
            + 0.16 * np.sin(1.9 * x - 0.6 * z + 1.3) + 0.08 * np.sin(3.1 * x + 1.1 * z))

def sc_ridge(t):
    speed, out = 2.6, []
    ph = (t * speed / 0.55) % 1.0
    bank = 0.16 * np.sin(t * 0.55)
    for k in range(18):                                     # terrain rows, near to far
        Z = 1.3 + 0.55 * (k + 1 - ph)
        xm = min(4.5, 0.9 * Z / F); X = np.linspace(-xm, xm, 48)
        Y = -0.75 + ridge_h(X, Z + t * speed)
        out.append(S(gp(X, Y, np.full_like(X, Z)), w=np.full(48, np.interp(Z, [1.3, 11], [1.0, 0.22]))))
    out = R.xform(out, rot=bank)
    out.append(circle(0, 0.06, 0.07, 32))                   # targeting reticle
    for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        out.append(S([(0.1 * d[0], 0.06 + 0.1 * d[1]), (0.16 * d[0], 0.06 + 0.16 * d[1])]))
    alt = 1200 + 300 * np.sin(t * 0.7)
    for j in range(5):                                      # altitude ladder
        y = -0.35 + 0.18 * j - ((alt / 100) % 1) * 0.18
        out.append(S([(0.8, y), (0.86 if j % 2 else 0.9, y)], w=[0.6, 0.6]))
    lock = (t % 3.0)
    if lock > 1.0:                                          # target acquired, box closing in
        s = 0.12 * (1 + max(0, 2.2 - lock)); tx, ty = 0.32 * np.sin(t * 0.4), 0.22
        out.append(S([(tx - s, ty - s), (tx + s, ty - s), (tx + s, ty + s), (tx - s, ty + s)], closed=True, w=[0.8] * 4))
        if lock > 2.2 and (t * 6) % 2 < 1.3: out += text('LOCK', tx, ty - s - 0.07, 0.05)
    out += [W(s, 0.7) for s in text('ALT %04d' % alt, 0.7, -0.62, 0.05)]
    return out + hud('RIDGE FLIGHT', t, int(t * 220) * 10)


# ════════════════════════════════════════════════════════════════════
#  SONAR DIVE
# ════════════════════════════════════════════════════════════════════
def wall_l(d): return -0.56 + 0.17 * np.sin(1.3 * d) + 0.07 * np.sin(3.7 * d + 0.5)
def wall_r(d): return 0.56 + 0.16 * np.sin(1.1 * d + 2.0) + 0.07 * np.sin(4.1 * d + 1.0)
SD_CRYST = [(1.1, -1), (2.0, 1), (2.9, -1), (3.6, 1), (4.5, -1), (5.3, 1), (6.2, -1), (7.0, 1)]   # (depth, side)

def sc_sonar(t):
    scroll = t * 0.55; py = 0.15; out = []
    y = np.linspace(-0.98, 0.98, 70); d = y - scroll
    out.append(S(np.stack([wall_l(d), y], 1))); out.append(S(np.stack([wall_r(d), y], 1)))
    dp = py - scroll; px = 0.5 * (wall_l(dp) + wall_r(dp)) + 0.05 * np.sin(t * 1.7)
    a = np.linspace(0, TAU, 7)[:-1] + np.pi / 6                 # probe: hexagonal pod, legs, thruster
    out.append(S(np.stack([px + 0.06 * np.cos(a), py + 0.06 * np.sin(a)], 1), closed=True))
    for lx in (-0.045, 0.0, 0.045):
        out.append(S([(px + lx * 0.7, py - 0.05), (px + lx, py - 0.1)]))
    fl = 0.05 + 0.03 * np.sin(t * 37) * np.sin(t * 23)
    out.append(S([(px - 0.025, py + 0.06), (px, py + 0.06 + fl + 0.03), (px + 0.025, py + 0.06)]))
    ping = t % 1.6                                          # sonar ring
    if ping < 1.3:
        out.append(W(circle(px, py, 0.05 + 0.5 * ping, 64), max(0.08, 1 - ping / 1.3)))
    got = 0
    for k, (cd, side) in enumerate(SD_CRYST):              # crystals, collected as the probe passes
        cy = cd + scroll - 1.6
        if cy > py:
            got += 1
            out += burst(px, py, (cy - py) / 0.55, n=8, size=0.25, seed=40 + k)
            continue
        if cy < -1: continue
        wx = (wall_l(cd - 1.6) + 0.1) if side < 0 else (wall_r(cd - 1.6) - 0.1)
        s = 0.04; out.append(S([(wx, cy + s), (wx + s * 0.7, cy), (wx, cy - s), (wx - s * 0.7, cy)], closed=True))
    out += [W(s, 0.7) for s in text('DEPTH %04d' % int(t * 137), 0.55, 0.88, 0.05)]
    return out + hud('SONAR DIVE', t, got * 500 + int(t * 20) * 10)


# ════════════════════════════════════════════════════════════════════
#  VECTOR BREAKER - simulated once, then replayed by time
# ════════════════════════════════════════════════════════════════════
def _breaker_sim(T=9.5, dt=1e-3):
    bricks = [(-0.84 + c * 0.21 + 0.1, 0.38 + r * 0.1) for r in range(4) for c in range(8)]
    alive = [True] * len(bricks); killed = {}
    p, v = np.array([0.05, -0.55]), np.array([1.15, 1.45])
    path = []
    for i in range(int(T / dt)):
        tt = i * dt; p = p + v * dt
        if p[0] < -0.88 or p[0] > 0.88: v[0] = -v[0]; p[0] = np.clip(p[0], -0.88, 0.88)
        if p[1] > 0.86: v[1] = -abs(v[1])
        if p[1] < -0.74 and v[1] < 0:                       # paddle: tracks the ball, adds a little english
            v[1] = abs(v[1]); v[0] += 0.12 * np.sin(tt * 3.1)
        for k, (bx, by) in enumerate(bricks):
            if alive[k] and abs(p[0] - bx) < 0.105 and abs(p[1] - by) < 0.05:
                alive[k] = False; killed[k] = tt; v[1] = -v[1]; break
        path.append(p.copy())
    return bricks, killed, np.array(path), dt
BR_BRICKS, BR_KILLED, BR_PATH, BR_DT = _breaker_sim()

def sc_breaker(t):
    i = min(int(t / BR_DT), len(BR_PATH) - 1); bp = BR_PATH[i]
    out = [S([(-0.92, -0.86), (-0.92, 0.9), (0.92, 0.9), (0.92, -0.86)], w=[0.6] * 4)]
    score = 0
    for k, (bx, by) in enumerate(BR_BRICKS):
        kt = BR_KILLED.get(k)
        if kt is not None and t >= kt:
            score += 100; out += burst(bx, by, t - kt, n=7, size=0.22, seed=80 + k); continue
        out.append(S([(bx - 0.095, by - 0.04), (bx + 0.095, by - 0.04), (bx + 0.095, by + 0.04), (bx - 0.095, by + 0.04)], closed=True))
    px = np.clip(bp[0], -0.78, 0.78)
    out.append(S([(px - 0.13, -0.8), (px + 0.13, -0.8), (px + 0.13, -0.77), (px - 0.13, -0.77)], closed=True))
    out.append(circle(bp[0], bp[1], 0.022, 12))
    return out + [W(s, 0.8) for s in hud('VECTOR BREAKER', t, score, caption_for=2.0)]


# ════════════════════════════════════════════════════════════════════
#  HIGH SCORES, GAME OVER
# ════════════════════════════════════════════════════════════════════
def sc_scores(t):
    rows = [('1', 'VEC', 98250), ('2', 'ORB', 76400), ('3', 'BIT', 61150), ('4', 'ION', 48900), ('5', 'ZAP', 31700)]
    out = text('HIGH SCORES', 0, 0.68, 0.13)
    for j, (n, who, sc) in enumerate(rows):
        if t > 0.3 + 0.35 * j:
            out += text('%s  %s  %06d' % (n, who, sc), 0, 0.36 - 0.17 * j, 0.09)
    if t > 2.4 and (t * 1.6) % 2 < 1.2:
        out += text('PRESS START', 0, -0.62, 0.08)
    return out


def sc_gameover(t):
    out = reveal(text('GAME OVER', 0, 0.08, 0.19), sm(t / 1.6))
    if t > 2.0 and (t * 1.6) % 2 < 1.2:
        out += text('INSERT COIN', 0, -0.4, 0.09)
    if t > 4.2:                                             # power down: everything squeezes to a dot
        k = 1 - sm((t - 4.2) / 1.2)
        out = R.xform(out, s=max(k, 0.004))
    return out


TIMELINE = [(sc_title, 6.0, 1.0), (sc_orbital, 12.0, 1.0), (sc_highway, 10.0, 1.0), (sc_ridge, 10.0, 1.0),
            (sc_sonar, 10.0, 1.0), (sc_breaker, 9.5, 1.0), (sc_scores, 6.0, 1.0), (sc_gameover, 6.0, 0.0)]

if __name__ == '__main__':
    R.TIMELINE = TIMELINE
    R.starts, tc = [], 0.0
    for fn, dur, mo in TIMELINE:
        R.starts.append(tc); tc += dur - mo
    R.TOTAL = R.starts[-1] + TIMELINE[-1][1]
    XYZ = R.render()
    np.save('/tmp/arcade_xy.npy', XYZ.astype(np.float32))
    R.write_wav('vector_arcade.wav', XYZ, 'Vector Arcade', silent=True)
    print('vector_arcade.wav: %.1f s' % R.TOTAL)
    for (fn, dur, mo), s in zip(TIMELINE, R.starts):
        print('  %5.1f s  %s' % (s, fn.__name__[3:]))
