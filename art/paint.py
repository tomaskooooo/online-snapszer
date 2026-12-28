"""Paints the embroidered cloth of the 3D table: waistcoats, sleeves, kerchief, tablecloth, plates.
Shapes are drawn flat, then thread(): satin-stitch grain and a raised edge make them look sewn."""
import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex")
TAU = math.tau
RED, PINK, YEL, BLUE, LBLUE, GRN, LGRN, PUR = "#a81c26", "#d8687a", "#dba032", "#2c4f93", "#7f9fcf", "#2f6b35", "#5c9150", "#6d3a86"

class Art:
    def __init__(s, w, h, ss=2):
        s.w, s.h, s.ss = w, h, ss
        s.im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0)); s.d = ImageDraw.Draw(s.im)
    def poly(s, pts, c): s.d.polygon([(x * s.ss, y * s.ss) for x, y in pts], fill=c)
    def disc(s, x, y, r, c): r *= s.ss; x *= s.ss; y *= s.ss; s.d.ellipse((x - r, y - r, x + r, y + r), fill=c)
    def line(s, pts, w, c):
        s.d.line([(x * s.ss, y * s.ss) for x, y in pts], fill=c, width=max(1, int(w * s.ss)), joint="curve")
    def shape(s, x, y, rot, fn, c, n=40):
        ca, sa = math.cos(rot), math.sin(rot)
        s.poly([(x + u * ca - v * sa, y + u * sa + v * ca) for u, v in (fn(i / n) for i in range(n + 1))], c)
    def petal(s, x, y, L, W, rot, c): s.shape(x, y, rot, lambda t: (L * (1 - math.cos(TAU * t)) / 2, W * math.sin(TAU * t) * (0.55 + 0.45 * (1 - math.cos(TAU * t)) / 2)), c)
    def leaf(s, x, y, L, rot, c=GRN):
        s.shape(x, y, rot, lambda t: (L * (1 - math.cos(TAU * t)) / 2, L * .23 * math.sin(TAU * t) * math.sin(math.pi * (1 - math.cos(TAU * t)) / 2) ** .6), c)
        s.line([(x + math.cos(rot) * L * .12, y + math.sin(rot) * L * .12), (x + math.cos(rot) * L * .85, y + math.sin(rot) * L * .85)], L * .045, LGRN if c == GRN else GRN)
    def flower(s, x, y, r, c=RED, inner=PINK, n=9):
        for k, (R, W, col) in enumerate(((1, .36, c), (.72, .25, inner), (.45, .17, c))):
            for i in range(n): s.petal(x, y, r * R, r * W, TAU * (i + k * .5) / n, col)
        s.disc(x, y, r * .24, YEL)
        for i in range(7): s.disc(x + math.cos(i * .9) * r * .14, y + math.sin(i * .9) * r * .14, r * .035, "#6b3012")
    def tulip(s, x, y, L, rot, c=RED, c2=YEL):
        for a in (-.42, .42, 0): s.petal(x, y, L * (1 if a else .92), L * .25, rot + a, c if a else c2)
        s.petal(x, y, L * .55, L * .16, rot, c)
    def posy(s, x, y, r, rot=0, main=RED, inner=PINK):
        up = rot - math.pi / 2; P = lambda a, d: (x + math.cos(up + a) * d * r, y + math.sin(up + a) * d * r)
        for sd in (-1, 1):
            for a, L in ((1.15, 1.35), (1.75, 1.2), (2.4, .95)): s.leaf(*P(sd * a, .35), r * L, up + sd * a, GRN if a != 1.75 else LGRN)
            s.line([P(0, .2), P(sd * .62, 1.15)], r * .07, GRN)
            s.tulip(*P(sd * .62, 1.02), r * .62, up + sd * .75, BLUE if sd < 0 else PUR, LBLUE if sd < 0 else "#b48ac6")
            s.disc(*P(sd * 1.5, 1.45), r * .1, YEL); s.disc(*P(sd * 1.2, 1.62), r * .08, RED)
        s.tulip(*P(0, .7), r * .75, up, main, YEL); s.flower(x, y, r * .72, main, inner)

def noise(h, w, seed, *sig):
    r = np.random.default_rng(seed); o = np.zeros((h, w))
    for sg in sig: n = gaussian_filter(r.standard_normal((h, w)), sg, mode="wrap"); o += n / n.std()
    return o / len(sig)
def rgb(c): return np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], float)
def weave(w, h, col, seed=1, amount=.05, period=3, blotch=.05):
    y, x = np.mgrid[0:h, 0:w]
    t = np.sin(x * TAU / period) * .5 + np.sin(y * TAU / period) * .5
    k = 1 + amount * t + amount * .7 * noise(h, w, seed, .7) + blotch * noise(h, w, seed + 1, 40, 12)
    return rgb(col)[None, None] * k[..., None]
def thread(bg, art, stitch=3.2, relief=1.0, sat=.92):
    """lays the drawing on the cloth as embroidery"""
    im = np.asarray(art.im.resize((art.w, art.h), Image.LANCZOS), float); a = im[..., 3:] / 255; c = im[..., :3] / np.maximum(a, 1e-3) * np.minimum(a, 1) if False else im[..., :3]
    g = c.mean(-1, keepdims=True); c = g + (c - g) * sat
    # the thread runs along the colour patches: direction from a low-passed gradient
    f = gaussian_filter(c.mean(-1) + a[..., 0] * 90, 2.2); gy, gx = np.gradient(f); ang = np.arctan2(gy, gx); ang = np.where(np.hypot(gx, gy) < .15, .7, ang)
    y, x = np.mgrid[0:art.h, 0:art.w]; q = np.round(ang / (math.pi / 6)) * (math.pi / 6)
    st = np.sin((-x * np.sin(q) + y * np.cos(q)) * TAU / stitch)
    hgt = gaussian_filter(a[..., 0], 1.6) * 2 + gaussian_filter(c.mean(-1) / 255, 1.3) * a[..., 0]
    ey, ex = np.gradient(hgt); lit = np.clip(-(ex + ey) * 1.5 * relief, -.35, .35)
    sh = gaussian_filter(np.roll(a[..., 0], (2, 2), (0, 1)), 1.6) * (1 - a[..., 0]) * .35
    c = c * (1 + .13 * st[..., None] + lit[..., None] + .06 * noise(art.h, art.w, 5, 1.1)[..., None])
    return bg * (1 - sh[..., None]) * (1 - a) + c * a
def save(name, arr, size=None, q=88):
    im = Image.fromarray(np.clip(arr, 0, 255).astype("uint8")); im = im.resize(size, Image.LANCZOS) if size else im
    im.save(os.path.join(OUT, name + ".png")); print(name, im.size)

def vest(name, base, main, inner, trim, dense):
    """1024 wide = once around the body, the front opening in the middle (u=.5); v up"""
    W, H = 2048, 1024; A = Art(W, H); mid = W / 2
    for sd in (-1, 1):
        X = lambda d: mid + sd * d
        # flower garland along the front edge
        for i, (d, y, r) in enumerate([(165, 250, 40), (150, 400, 50), (135, 560, 56), (130, 730, 60), (135, 900, 52)]):
            if i % 2 or dense: A.posy(X(d), y, r, sd * (.25 - .1 * i), main if i % 2 else BLUE, inner if i % 2 else LBLUE)
            else: A.posy(X(d), y, r, sd * .2, main, inner)
        for i in range(5): A.leaf(X(230 + (i % 2) * 20), 330 + i * 150, 50, (-.6 if sd > 0 else math.pi + .6), LGRN); A.disc(X(255 + (i % 2) * 20), 300 + i * 150, 9, YEL)
        for d, r in ((430, 58), (680, 50), (900, 58)): A.posy(X(d), 860, r, 0, main, inner)
        if dense:
            for d, y, r in ((330, 480, 44), (330, 690, 48)): A.posy(X(d), y, r, sd * .4, PUR, "#b48ac6")
    bg = weave(W, H, base, 3, .045, 4, .06)
    save(name, thread(bg, A))

def linen(name="linen"):
    W = H = 1024; bg = weave(W, H, "#e4dccb", 9, .035, 4, .025); save(name, bg)
def sleeve():
    """v up the arm; bands near the cuff. tiles in u"""
    W, H = 2048, 512; A = Art(W, H); n = 10
    for i in range(n):
        x = (i + .5) * W / n
        (A.posy if i % 2 else A.flower)(x, 300, 52 if i % 2 else 46)
        A.tulip(x + W / n / 2, 330, 44, -math.pi / 2, BLUE, LBLUE)
        A.leaf(x + W / n / 2, 335, 34, .5); A.leaf(x + W / n / 2, 335, 34, math.pi - .5)
    for y, w in ((205, 6), (218, 3), (400, 8), (414, 3), (470, 5)): A.line([(0, y), (W, y)], w, RED)
    for i in range(64): A.disc((i + .5) * W / 64, 436, 6, BLUE if i % 2 else RED)
    save("sleeve", thread(weave(W, H, "#e4dccb", 9, .035, 4, .025), A))
def kerchief():
    W = 1024; A = Art(W, W); rnd = random.Random(4)
    for j in range(5):
        for i in range(5):
            x = (i + (.5 if j % 2 else 0) + .25) * W / 5; y = (j + .5) * W / 5
            A.posy(x, y, 36, rnd.uniform(-.6, .6), "#e8dcc4", YEL)
            A.flower(x + W / 10, y + W / 10 * .2, 15, YEL, "#f0d488", 6)
    save("kerchief", thread(weave(W, W, "#8e1a22", 6, .04, 4, .05), A, relief=.4))
def cloth():
    """round tablecloth: indigo-dyed kekfesto middle, embroidered linen border"""
    S = 3072; m = S / 2; A = Art(S, S, 1); n = 24
    y, x = np.mgrid[0:S, 0:S]; r = np.hypot(x - m, y - m) / m; th = np.arctan2(y - m, x - m)
    lin = weave(S, S, "#ddd3be", 21, .03, 4, .03); ind = weave(S, S, "#22335f", 22, .05, 4, .10)
    P = Art(S, S, 2) if False else Art(S, S, 1); st = 84
    for j in range(S // st + 1):
        for i in range(S // st + 1):
            px, py = i * st + (st / 2 if j % 2 else 0), j * st
            for k in range(6): P.petal(px, py, 11, 3.2, k * TAU / 6 + (i * 7 + j) % 3 * .3, "#aebbd8")
            for k in range(3): P.disc(px + st / 2 + math.cos(k * TAU / 3) * 5, py + math.sin(k * TAU / 3) * 5, 2, "#8fa0c8")
    pa = np.asarray(P.im, float); a = gaussian_filter(pa[..., 3], .7)[..., None] / 255 * .62; ind = ind * (1 - a) + pa[..., :3] * a
    e = np.clip((r - .74 - .008 * np.cos(th * 48)) * 400, 0, 1)[..., None]; bg = ind * (1 - e) + lin * e
    sh = np.exp(-((r - .737) / .006) ** 2) * .3; bg *= (1 - sh)[..., None]
    for i in range(n):
        a0 = i / n * TAU; A.posy(m + math.cos(a0) * m * .862, m + math.sin(a0) * m * .862, 72, a0 + math.pi / 2)
        b = a0 + TAU / n / 2
        A.flower(m + math.cos(b) * m * .925, m + math.sin(b) * m * .925, 36, YEL, "#efd28a", 8); A.flower(m + math.cos(b) * m * .80, m + math.sin(b) * m * .80, 26, BLUE, LBLUE, 8)
    def ring(R, w, c): A.line([(m + math.cos(t * TAU / 400) * m * R, m + math.sin(t * TAU / 400) * m * R) for t in range(401)], w, c)
    ring(.762, 9, RED); ring(.977, 12, RED); ring(.964, 4, RED)
    for i in range(170): t = i * TAU / 170; A.disc(m + math.cos(t) * m * .715, m + math.sin(t) * m * .715, 5, "#d9d3c4")
    save("cloth", thread(bg, A))
def plate(k):
    S = 512; m = S / 2; A = Art(S, S, 3); rim = (BLUE, RED, GRN)[k]
    for R, w in ((.95, 9), (.66, 4), (.70, 2)): A.line([(m + math.cos(t * TAU / 200) * m * R, m + math.sin(t * TAU / 200) * m * R) for t in range(201)], w, rim)
    for i in range(12):
        t = i / 12 * TAU; A.flower(m + math.cos(t) * m * .82, m + math.sin(t) * m * .82, 20, RED if i % 2 else BLUE, YEL, 6)
        t += TAU / 24; A.leaf(m + math.cos(t) * m * .82, m + math.sin(t) * m * .82, 24, t + 1.2)
    A.posy(m, m + 24, 84, 0, (RED, BLUE, RED)[k], (PINK, LBLUE, PINK)[k])
    im = np.asarray(A.im.resize((S, S), Image.LANCZOS), float); a = im[..., 3:] / 255
    bg = rgb("#e6dcc6")[None, None] * (1 + .02 * noise(S, S, k, 30)[..., None]); save(f"plate{k}", bg * (1 - a) + im[..., :3] * a * (1 + .05 * noise(S, S, 8, 3)[..., None]))
def frieze():
    W, H = 2048, 256; A = Art(W, H); n = 8
    for i in range(n):
        x = (i + .5) * W / n; A.posy(x, 145, 56, 0, RED if i % 2 else BLUE, PINK if i % 2 else LBLUE); A.flower(x + W / n / 2, 135, 24, YEL, "#efd28a", 7)
        for sd in (-1, 1): A.leaf(x + W / n / 2 + sd * 20, 140, 44, 0 if sd > 0 else math.pi, LGRN)
    for y, w in ((22, 6), (36, 2), (234, 6), (220, 2)): A.line([(0, y), (W, y)], w, RED)
    A.im.resize((W, H), Image.LANCZOS).save(os.path.join(OUT, "frieze.png"))
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(5) as ex:
        fs = [ex.submit(vest, "vest0", "#1b1a1d", RED, PINK, YEL, False), ex.submit(vest, "vest1", "#7c1620", "#e0c9a0", YEL, YEL, True), ex.submit(vest, "vest2", "#4a3423", RED, PINK, RED, False), ex.submit(vest, "vest3", "#1d2a3d", RED, PINK, YEL, False),
              ex.submit(linen), ex.submit(sleeve), ex.submit(kerchief), ex.submit(cloth), ex.submit(frieze)] + [ex.submit(plate, k) for k in range(3)]
        for f in fs: f.result()
