"""Turns the baked light into the pictures of the game: film curve, no black seams, WEBP.   python finish.py [size]"""
import numpy as np, os, sys
from PIL import Image
from scipy.ndimage import distance_transform_edt
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(H, "..", "public", "scene"); SIZE = int(sys.argv[1]) if len(sys.argv) > 1 else 2048
# the same AgX curve three.js uses for the cards and the people, so both halves of the picture agree
A = np.array([[.6274, .0691, .0164], [.3293, .9195, .0880], [.0433, .0113, .8956]]); IN = np.array([[.856627153315983, .137318972929847, .11189821299995], [.0951212405381588, .761241990602591, .0767994186031903], [.0482516061458583, .101439036467562, .811302368396859]])
OT = np.array([[1.1271005818144368, -.1413297634984383, -.14132976349843826], [-.11060664309660323, 1.157823702216272, -.11060664309660294], [-.016493938717834573, -.016493938717834257, 1.2519364065950405]]); BK = np.array([[1.6605, -.1246, -.0182], [-.5876, 1.1329, -.1006], [-.0728, -.0083, 1.1187]])
def agx(c):
    c = np.log2(np.maximum(c @ A @ IN, 1e-10)); x = np.clip((c + 12.47393) / 16.499999, 0, 1); x = 15.5 * x ** 6 - 40.14 * x ** 5 + 31.96 * x ** 4 - 6.868 * x ** 3 + .4298 * x ** 2 + .1191 * x - .00232
    x = np.clip(np.maximum(x @ OT, 0) ** 2.2 @ BK, 0, 1); return np.where(x < .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)
for n in (sys.argv[2:] or ("room", "deco", "table")):
    a = np.load(os.path.join(H, "snaps", n + "_light.npy")).astype("f4"); k = 1 if n == "table" else max(1, a.shape[0] // SIZE); m = a.sum(-1) > 1e-6; S = a.shape[0] // k
    q = lambda v: v.reshape(S, k, S, k, -1).mean((1, 3)); w = q(m[..., None].astype("f4"))[..., 0]; b = q(np.minimum(a, 12)) / np.maximum(w, 1e-6)[..., None]; i = distance_transform_edt(w == 0, return_distances=False, return_indices=True); b = b[i[0], i[1]]
    im = Image.fromarray((agx(b)[::-1] * 255 + .5).astype("uint8")); im = im.resize((3072, 3072), Image.LANCZOS) if n == "table" and S > 3072 else im; p = os.path.join(OUT, n + ".webp"); im.save(p, quality=84, method=5); im.resize((1024, 1024)).save(os.path.join(H, "snaps", n + "_atlas.jpg")); print(n, S, os.path.getsize(p) // 1024, "KB")
