"""The view through the window: evening over the puszta, a little out of focus."""
import numpy as np, os
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter
W = H = 1024; r = np.random.default_rng(5); y, x = np.mgrid[0:H, 0:W] / H
def n(sx, sy, s): q = gaussian_filter(np.random.default_rng(s).standard_normal((H, W)), (sy, sx), mode="wrap"); return q / q.std()
stops = [(0, (92, 116, 158)), (.25, (150, 150, 168)), (.42, (222, 168, 132)), (.55, (250, 196, 128)), (.62, (255, 216, 150))]
sky = np.stack([np.interp(y, [s[0] for s in stops], [s[1][c] for s in stops]) for c in range(3)], -1).astype(float)
cl = np.clip(n(110, 16, 1) + .6 * n(45, 7, 2) + .3 * n(16, 4, 3) - .55 - .6 * np.abs(y - .3), 0, 1.4)[..., None] / 1.4
sky = sky * (1 - .75 * cl) + np.array([250, 170, 132]) * .75 * cl * (1.05 - .35 * y[..., None])
d = np.hypot(x - .70, (y - .575) * 1.05); sky += (np.exp(-(d / .20) ** 2) * 60 + np.exp(-(d / .07) ** 2) * 90)[..., None] * np.array([1, .8, .5]); sky = np.where((d < .036)[..., None], (255, 246, 214), sky)
g = np.clip((y - .62) / .38, 0, 1); grass = np.stack([150 - 80 * g, 120 - 52 * g, 58 - 26 * g], -1) * (1 + .10 * n(30, 2.0, 8) * (.4 + g) + .10 * n(3, 7, 9) * g)[..., None]; grass += np.exp(-((x - .7) / .25) ** 2)[..., None] * (1 - g[..., None]) * np.array([60, 38, 8])
im = np.where((y > .62)[..., None], grass, sky); im = Image.fromarray(np.clip(im, 0, 255).astype("uint8")); D = ImageDraw.Draw(im); K = (52, 38, 30)
for i in range(60):                                       # far trees
    X = r.uniform(0, 1024); q = r.uniform(5, 15); D.ellipse((X - q * 1.6, 634 - q * 1.3, X + q * 1.6, 640), fill=(96 + int(r.uniform(-10, 10)), 78, 62))
D.rectangle((120, 612, 160, 638), fill=(214, 190, 164)); D.polygon([(114, 613), (166, 613), (152, 598), (128, 598)], fill=(110, 70, 52)); D.rectangle((168, 588, 178, 638), fill=(214, 190, 164)); D.polygon([(166, 589), (173, 562), (180, 589)], fill=(96, 56, 44))
D.line([(330, 800), (330, 500)], fill=K, width=15); D.line([(330, 520), (322, 480)], fill=K, width=8); D.line([(330, 520), (340, 480)], fill=K, width=8); D.line([(130, 640), (560, 345)], fill=K, width=10); D.line([(560, 345), (560, 730)], fill=K, width=4); D.rectangle((112, 625, 150, 665), fill=K)
D.polygon([(505, 740), (622, 740), (612, 806), (515, 806)], fill=(84, 62, 46)); D.rectangle((500, 732, 628, 746), fill=(110, 84, 60))
im.filter(ImageFilter.GaussianBlur(2.4)).save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex", "puszta.png"))
