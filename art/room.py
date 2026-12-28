"""The village room of the 3D table. Real light is worked out once here (Cycles) and baked into pictures.
blender -b -P room.py -- look | bake [size] | props      Units: metres, x right, y away from the player, z up."""
import bpy, bmesh, math, os, sys, random
import numpy as np
from mathutils import Vector as V, Matrix, noise
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); OUT = os.path.join(HERE, "..", "public", "scene"); os.makedirs(OUT, exist_ok=True); SN = os.path.join(HERE, "snaps")
PH = os.environ.get("PH_TEX", os.path.expanduser("~") + r"\Downloads\one-more-story\assets3d\polyhaven\tex")
ARG = sys.argv[sys.argv.index("--") + 1:]; MODE = ARG[0]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.preferences.addon_enable(module="cycles"); sc = bpy.context.scene; rnd = random.Random(7); TAU = math.tau
RX, RZ, TY = 1.24, .98, .76; EYE = V((0, -1.3, 1.85))
def lin(h): return tuple((x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) for x in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))) + (1,)
IM = {}
def img(p):
    if p not in IM: IM[p] = bpy.data.images.load(p)
    return IM[p]
class Mat:
    """a small node builder"""
    def __init__(s, name, col="#ffffff", rough=.8, metal=0, spec=.5):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.nt = s.m.node_tree; s.b = next(n for n in s.nt.nodes if n.type == "BSDF_PRINCIPLED"); s.set("Roughness", rough); s.set("Metallic", metal); s.set("Base Color", lin(col)); s.set("Specular IOR Level", spec); s.c = None
    def set(s, k, v): s.b.inputs[k].default_value = v
    def n(s, t, **kw):
        x = s.nt.nodes.new("ShaderNode" + t)
        for k, v in kw.items(): setattr(x, k, v)
        return x
    def l(s, a, b): s.nt.links.new(a, b)
    def coord(s, kind="Object", scale=(1, 1, 1), rot=(0, 0, 0), loc=(0, 0, 0)):
        if kind == "UV": t = s.n("UVMap", uv_map="UVMap"); o = t.outputs[0]
        else: t = s.n("TexCoord"); o = t.outputs[kind]
        m = s.n("Mapping"); m.inputs["Scale"].default_value = scale; m.inputs["Rotation"].default_value = rot; m.inputs["Location"].default_value = loc; s.l(o, m.inputs[0]); return m.outputs[0]
    def tex(s, path, vec, box=True, data=False):
        t = s.n("TexImage"); t.image = img(path); s.l(vec, t.inputs[0])
        if box: t.projection = "BOX"; t.projection_blend = .2
        if data: t.image.colorspace_settings.name = "Non-Color"
        return t
    def mix(s, a, b, f, mode="MIX"):
        x = s.n("Mix", data_type="RGBA", blend_type=mode)
        for i, v in ((0, f), (6, a), (7, b)):
            if hasattr(v, "is_output"): s.l(v, x.inputs[i])
            else: x.inputs[i].default_value = lin(v) if isinstance(v, str) else v
        return x.outputs[2]
    def noise(s, vec, scale, lo=.35, hi=.65, detail=6):
        t = s.n("TexNoise"); t.inputs["Scale"].default_value = scale; t.inputs["Detail"].default_value = detail; s.l(vec, t.inputs["Vector"]); r = s.n("MapRange"); r.inputs[1].default_value = lo; r.inputs[2].default_value = hi; s.l(t.outputs[0], r.inputs[0]); return r.outputs[0]
    def col(s, o): s.l(o, s.b.inputs["Base Color"]); return s
    def bump(s, h, strength=.3, dist=.004):
        x = s.n("Bump"); x.inputs["Strength"].default_value = strength; x.inputs["Distance"].default_value = dist; s.l(h, x.inputs["Height"]); s.l(x.outputs[0], s.b.inputs["Normal"]); return s
    def hsv(s, c, h=.5, sa=1, v=1): x = s.n("HueSaturation"); x.inputs[0].default_value = h; x.inputs[1].default_value = sa; x.inputs[2].default_value = v; s.l(c, x.inputs["Color"]); return x.outputs[0]
GROUP = {"room": [], "deco": [], "table": [], "palinka": [], "pogacsa": []}; cur = "deco"
def obj(name, bm, mat, smooth=True, auto=None, M=None, group=None, bevel=0, sub=0, uvfix=True):
    me = bpy.data.meshes.new(name)
    if bm.loops.layers.uv.active is None: bm.loops.layers.uv.new("UVMap")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    for m in (mat if isinstance(mat, (list, tuple)) else [mat]): me.materials.append(m.m if isinstance(m, Mat) else m)
    if M: o.matrix_world = M
    if bevel: x = o.modifiers.new("b", "BEVEL"); x.width = bevel; x.segments = 2; x.limit_method = "ANGLE"
    if sub: x = o.modifiers.new("s", "SUBSURF"); x.levels = x.render_levels = sub
    if smooth: me.shade_smooth() if not auto else me.shade_smooth_by_angle(angle=math.radians(auto)) if hasattr(me, "shade_smooth_by_angle") else me.shade_smooth()
    GROUP[group or cur].append(o); return o
def box(name, size, at, mat, bevel=.004, rot=0, M=None, rough=0, **kw):
    b = bmesh.new(); bmesh.ops.create_cube(b, size=1); [setattr(v, "co", V((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))) for v in b.verts]
    if rough:                                               # hewn by hand
        L = max(size); ax = size.index(L); bmesh.ops.subdivide_edges(b, edges=[e for e in b.edges if abs((e.verts[0].co - e.verts[1].co)[ax]) > L * .9], cuts=max(2, int(L / .12)))
        sd = rnd.random() * 99
        for v in b.verts: v.co += noise.noise_vector(v.co * 3.1 + V((sd, 0, 0))) * rough
    return obj(name, b, mat, bevel=bevel, M=(M or Matrix()) @ Matrix.Translation(V(at)) @ Matrix.Rotation(rot, 4, "Z"), auto=40, **kw)
def rev(pts, seg=48):
    b = bmesh.new(); uv = b.loops.layers.uv.new("UVMap"); R = [[b.verts.new((r * math.sin(a), -r * math.cos(a), z)) for a in (TAU * k / seg for k in range(seg))] if r > 1e-6 else [b.verts.new((0, 0, z))] for r, z in pts]; N = len(pts) - 1
    for i, (p, q) in enumerate(zip(R, R[1:])):
        for k in range(seg):
            j = (k + 1) % seg
            if len(p) == 1 and len(q) == 1: continue
            f = b.faces.new([p[0], q[j], q[k]] if len(p) == 1 else [p[k], p[j], q[0]] if len(q) == 1 else [p[k], p[j], q[j], q[k]])
            for l in f.loops: l[uv].uv = (0, i / N)
    return b
def spl(pts, n=6):
    """a smooth profile through the given points"""
    o = []
    for i in range(len(pts) - 1):
        p0, p1, p2, p3 = pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(len(pts) - 1, i + 2)]
        for j in range(n):
            t = j / n; o.append(tuple(max(0, .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)) if k == 0 else .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for k, (a, b, c, d) in enumerate(zip(p0, p1, p2, p3))))
    return o + [pts[-1]]
def sweep(b, pts, rad, seg=8, mi=0, cap=True):
    R = []; up = V((0, 0, 1))
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(0, i - 1)]).normalized(); x = d.cross(up if abs(d.z) < .95 else V((1, 0, 0))).normalized(); y = d.cross(x); r = rad(i / (len(pts) - 1)) if callable(rad) else rad
        R.append([b.verts.new(p + (x * math.cos(a) + y * math.sin(a)) * r) for a in (TAU * k / seg for k in range(seg))])
    F = [b.faces.new((p[k], p[(k + 1) % seg], q[(k + 1) % seg], q[k])) for p, q in zip(R, R[1:]) for k in range(seg)]
    if cap: F += [b.faces.new(R[0][::-1]), b.faces.new(R[-1])]
    for f in F: f.material_index = mi
    return b
def bez(c, n): return [sum((c[j] * (math.comb(len(c) - 1, j) * t ** j * (1 - t) ** (len(c) - 1 - j)) for j in range(len(c))), V()) for t in (i / n for i in range(n + 1))]
def merge(dst, src, M=None, mi=None):
    me = bpy.data.meshes.new("t"); src.to_mesh(me); src.free()
    if M: me.transform(M)
    k = len(dst.faces); dst.from_mesh(me); bpy.data.meshes.remove(me); dst.faces.ensure_lookup_table()
    if mi is not None:
        for f in dst.faces[k:]: f.material_index = mi

# ================================================================ materials
def wood(name, tint, scale=1.0, axis=(0, 0, 0), dark=1., rough=.55, src="old_wood_floor"):
    m = Mat(name, rough=rough, spec=.35); v = m.coord("Object", (scale,) * 3, axis); t = m.tex(os.path.join(PH, src, "Diffuse.jpg"), v); c = m.mix(m.hsv(t.outputs[0], sa=.6, v=2.3 * dark), tint, 1., "MULTIPLY"); g = m.noise(m.coord("Object"), 2.4); c = m.mix(c, m.hsv(c, v=.62), m.mix("#000000", "#8c8c8c", g)); m.col(c); m.bump(t.outputs[0], .35, .003); return m
def plaster(name, col, dirt=.25):
    m = Mat(name, rough=.95, spec=.15); v = m.coord("Object", (.55,) * 3); t = m.tex(os.path.join(PH, "plastered_wall_04", "Diffuse.jpg"), v); o = m.coord("Object"); c = m.mix(col, m.hsv(t.outputs[0], sa=.2, v=1.25), .16); c = m.mix(c, "#b89b74", m.mix("#000000", (dirt,) * 3 + (1,), m.noise(o, 1.3, .45, .75))); m.col(c); a = m.noise(o, 5, .2, .8); b = m.noise(o, 34, .2, .8, 3); h = m.mix(a, b, .28); m.bump(h, .55, .010); return m
def paint(name, col, wear="#6b4a2c", amt=.6, rough=.45):
    m = Mat(name, rough=rough, spec=.4); o = m.coord("Object"); c = m.mix(col, m.hsv(m.mix(col, col, 0.), v=.7), m.mix("#000000", "#909090", m.noise(o, 3))); st = m.noise(m.coord("Object", (22, 22, 1.6)), 3, .62, .74); c = m.mix(c, wear, m.mix("#000000", (amt,) * 3 + (1,), st)); m.col(c); m.bump(m.noise(m.coord("Object", (30, 30, 2)), 3, .2, .8), .15, .002); return m
def glaze(name, col, rough=.16):
    m = Mat(name, rough=rough, spec=.6); o = m.coord("Object"); m.col(m.mix(col, m.hsv(m.mix(col, col, 0.), v=.55), m.mix("#000000", "#a0a0a0", m.noise(o, 14)))); m.bump(m.noise(o, 30, .2, .8, 2), .12, .002); m.set("Coat Weight", .5); m.set("Coat Roughness", .08); return m
OAK = wood("oak", "#c0884f", .9); DARK = wood("beam", "#7a5538", 1.1, dark=.9, rough=.8); FLOOR = wood("floor", "#b98a5c", .62, (0, 0, math.pi / 2), rough=.6)
WHITE = plaster("wall", "#d9cdb4"); LIME = plaster("lime", "#ddd3bf", .35)
CLAY = Mat("terracotta", rough=.85); CLAY.col(CLAY.mix("#a4532f", "#c98a63", CLAY.noise(CLAY.coord("Object"), 11, .45, .8))); CLAY.bump(CLAY.noise(CLAY.coord("Object"), 60, .2, .8), .2, .002)

# ================================================================ walls, floor, beams
cur = "room"
def wall_mat():
    """whitewash above, a blue footing below, the painted flower band between"""
    m = WHITE; nt = m.nt; base = m.b.inputs["Base Color"].links[0].from_socket; g = m.n("NewGeometry"); sp = m.n("SeparateXYZ"); m.l(g.outputs["Position"], sp.inputs[0]); o = m.coord("Object")
    wob = m.n("Math", operation="MULTIPLY_ADD"); m.l(m.noise(o, 7), wob.inputs[0]); wob.inputs[1].default_value = .010; m.l(sp.outputs[2], wob.inputs[2])
    lt = m.n("MapRange"); lt.inputs[1].default_value = .612; lt.inputs[2].default_value = .606; m.l(wob.outputs[0], lt.inputs[0]); blue = m.mix("#2b4a80", "#4a6b9c", m.noise(o, 6, .4, .8)); c = m.mix(base, blue, lt.outputs[0])
    uv = m.n("CombineXYZ"); s_ = m.n("Math", operation="ADD"); m.l(sp.outputs[0], s_.inputs[0]); m.l(sp.outputs[1], s_.inputs[1]); u = m.n("Math", operation="DIVIDE"); m.l(s_.outputs[0], u.inputs[0]); u.inputs[1].default_value = 2.3; v = m.n("MapRange"); v.clamp = False; v.inputs[1].default_value = .64; v.inputs[2].default_value = .928; m.l(sp.outputs[2], v.inputs[0]); m.l(u.outputs[0], uv.inputs[0]); m.l(v.outputs[0], uv.inputs[1])
    t = m.n("TexImage"); t.image = img(os.path.join(TEX, "frieze.png")); m.l(uv.outputs[0], t.inputs[0]); inside = m.n("Math", operation="COMPARE"); m.l(v.outputs[0], inside.inputs[0]); inside.inputs[1].default_value = .5; inside.inputs[2].default_value = .49
    a = m.n("Math", operation="MULTIPLY"); m.l(t.outputs[1], a.inputs[0]); m.l(inside.outputs[0], a.inputs[1]); a2 = m.n("Math", operation="MULTIPLY"); m.l(a.outputs[0], a2.inputs[0]); q = m.n("MapRange"); q.inputs[3].default_value = .95; q.inputs[4].default_value = .62; m.l(m.noise(o, 16, .4, .75), q.inputs[0]); m.l(q.outputs[0], a2.inputs[1]); m.col(m.mix(c, t.outputs[0], a2.outputs[0])); return m
wall_mat(); WX, WZ, WW, WH = .93, 1.38, .78, .90; BY = 2.55
def slab(p, ux, uy, w, h, hole=None, n=26):
    """an uneven plastered wall, with a hole for the window"""
    b = bmesh.new(); xs = sorted(set([w * i / n for i in range(n + 1)] + ([hole[0], hole[1]] if hole else []))); ys = sorted(set([h * i / (n // 2) for i in range(n // 2 + 1)] + ([hole[2], hole[3]] if hole else []))); g = {}; nn = ux.cross(uy)
    for i, x in enumerate(xs):
        for j, y in enumerate(ys): c = p + ux * x + uy * y; g[i, j] = b.verts.new(c + nn * noise.noise(c * 1.7) * .018 * (0 if hole and hole[0] - .01 <= x <= hole[1] + .01 and hole[2] - .01 <= y <= hole[3] + .01 else 1))
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            if hole and hole[0] <= xs[i] < hole[1] and hole[2] <= ys[j] < hole[3]: continue
            b.faces.new((g[i, j], g[i + 1, j], g[i + 1, j + 1], g[i, j + 1]))
    return b
X, Z = V((1, 0, 0)), V((0, 0, 1)); hx0, hz0 = WX - WW / 2, WZ - WH / 2
obj("back", slab(V((-3, BY, 0)), X, Z, 6, 3, (3 + hx0, 3 + hx0 + WW, hz0, hz0 + WH)), WHITE); obj("left", slab(V((-3, -3, 0)), V((0, 1, 0)), Z, 5.6, 3), WHITE); obj("right", slab(V((3, -3, 0)), V((0, 1, 0)), Z, 5.6, 3), WHITE)
b = bmesh.new()                                               # the deep reveal of the window
for (x0, z0), (x1, z1) in zip([(hx0, hz0), (hx0 + WW, hz0), (hx0 + WW, hz0 + WH), (hx0, hz0 + WH)], [(hx0 + WW, hz0), (hx0 + WW, hz0 + WH), (hx0, hz0 + WH), (hx0, hz0)]): b.faces.new([b.verts.new(c) for c in ((x0, BY, z0), (x1, BY, z1), (x1, BY + .30, z1), (x0, BY + .30, z0))])
obj("reveal", b, LIME, smooth=False)
box("frontwall", (6, .1, 3), (0, -3.0, 1.5), WHITE, 0); box("ceiling", (6.2, 5.8, .05), (0, -.2, 2.62), DARK, 0)
for i in range(22):                                            # floor boards
    w = 6 / 22; box("plank", (w - .005, 5.8, .04), (-3 + w * (i + .5), -.2, -.02 + rnd.uniform(-.002, .002)), FLOOR, .003)
box("sub", (6, 5.8, .02), (0, -.2, -.055), Mat("gap", "#120a05"), 0)
for x in (-2.4, -1.2, 0, 1.2, 2.4): box("beam", (.17, 5.6, .19), (x, -.2, 2.50), DARK, .012, rough=.012)
box("master", (6, .22, .24), (0, 1.75, 2.36), DARK, .016, rough=.014)

# ================================================================ window
cur = "deco"; FR = paint("frame", "#33563d")
v_ = Mat("view", rough=1); e = v_.n("Emission"); t = v_.tex(os.path.join(TEX, "puszta.png"), v_.coord("UV"), box=False); v_.l(t.outputs[0], e.inputs[0]); e.inputs[1].default_value = 1.9; v_.l(e.outputs[0], next(n for n in v_.nt.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
b = bmesh.new(); uv = b.loops.layers.uv.new("UVMap"); f = b.faces.new([b.verts.new((WX + x, BY + .95, WZ - .02 + z)) for x, z in ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))]); [setattr(l[uv], "uv", q) for l, q in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1)))]; view = obj("view", b, v_)
fy = BY + .20
for w, h, x, z in ((WW, .055, 0, WH / 2 - .027), (WW, .06, 0, -WH / 2 + .03), (.055, WH, -WW / 2 + .027, 0), (.055, WH, WW / 2 - .027, 0), (.05, WH, 0, 0)): box("fr", (w, .055, h), (WX + x, fy, WZ + z), FR, .006)
for s in (-1, 1):
    for z in (.14, -.15): box("bar", (WW / 2, .026, .022), (WX + s * WW / 4, fy, WZ + z), FR, .004)
    box("knob", (.014, .03, .05), (WX + s * .012, fy - .04, WZ - .03), Mat("iron", "#2a2622", .5, .8), .004)
box("sill", (WW + .14, .40, .04), (WX, BY + .10, hz0 - .005), wood("sillw", "#d8c09a", .9), .008)
LIN = Mat("linen", rough=.95, spec=.1); LIN.col(LIN.tex(os.path.join(TEX, "linen.png"), LIN.coord("Object", (2, 2, 2))).outputs[0]); LIN.set("Subsurface Weight", .0)
RED = Mat("redtrim", "#9c1c26", .9)
for s in (-1, 1):                                              # short linen curtains, tied back by their own folds
    b = bmesh.new(); N, Mh = 70, 26; g = {}
    for i in range(N + 1):
        for j in range(Mh + 1):
            u, t = i / N, j / Mh; wd = .20 - .055 * math.sin(math.pi * min(1, t * 1.25)) ** 2; x = s * (WW / 2 + .07 - wd * u); fold = math.sin(u * 31 + t * 1.2 + s) * (.010 + .012 * t) + noise.noise(V((u * 5, t * 3, s))) * .012
            g[i, j] = b.verts.new((WX + x, BY - .045 + fold, WZ + WH / 2 + .075 - 1.03 * t))
    for i in range(N):
        for j in range(Mh): f = b.faces.new((g[i, j], g[i + 1, j], g[i + 1, j + 1], g[i, j + 1])); f.material_index = 1 if j in (Mh - 3, Mh - 5) else 0
    o = obj("curtain", b, [LIN, RED]); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .002
b = sweep(bmesh.new(), [V((WX - .53, BY - .045, WZ + WH / 2 + .085)), V((WX + .53, BY - .045, WZ + WH / 2 + .085))], .011, 12); obj("rod", b, OAK)
# geraniums
LEAF = Mat("leaf", rough=.6); LEAF.col(LEAF.mix("#2f5a26", "#5f8a3c", LEAF.noise(LEAF.coord("Object"), 24))); PET = Mat("petal", rough=.65); PET.col(PET.mix("#b3121f", "#d8323a", PET.noise(PET.coord("Object"), 40)))
def geranium(x, y, z, sd):
    R = random.Random(sd); obj("pot", rev(spl([(.036, 0), (.052, .004), (.062, .085), (.066, .088)]) + [(.072, .088), (.073, .108), (.064, .108), (.060, .09), (0, .088)]), CLAY, auto=40, M=Matrix.Translation((x, y, z)))
    b = bmesh.new()
    for i in range(30):
        a = R.uniform(0, TAU); el = R.uniform(.1, 1.3); L = R.uniform(.06, .135); d = V((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el) * .8, math.sin(el) * .9)); c = V((0, 0, .09)) + d * L; sweep(b, [V((0, 0, .085)), V((0, 0, .10)) + d * L * .5, c], .0014, 5, 0)
        nn = (d + V((R.uniform(-.4, .4), -.7, .5))).normalized(); q = nn.to_track_quat("Z", "Y").to_matrix(); r = R.uniform(.018, .030); ring = []; m = b.verts.new(c - nn * r * .22)
        for k in range(20): t = TAU * k / 20; rr = r * (.88 + .12 * math.cos(t * 5)) * (.35 if k == 0 else 1); ring.append(b.verts.new(c + q @ V((math.cos(t) * rr, math.sin(t) * rr, .15 * r * math.cos(t * 5)))))
        for k in range(20): b.faces.new((m, ring[k], ring[(k + 1) % 20]))
    for i in range(5):
        a = i * 1.3 + R.random(); c = V((math.cos(a) * .06, math.sin(a) * .035 - .01, R.uniform(.20, .27))); sweep(b, [V((0, 0, .09)), c * .6 + V((0, 0, .03)), c], .0017, 5, 0)
        for k in range(26):
            d = V((R.gauss(0, 1), R.gauss(0, 1), R.gauss(.4, .8))).normalized(); p = c + d * .023; q = d.to_track_quat("Z", "Y").to_matrix(); m = b.verts.new(p); ring = [b.verts.new(p + q @ V((math.cos(t) * .0125 * (.72 + .28 * math.cos(t * 5)), math.sin(t) * .0125 * (.72 + .28 * math.cos(t * 5)), .004))) for t in (TAU * j / 15 for j in range(15))]
            for j in range(15): b.faces.new((m, ring[j], ring[(j + 1) % 15])).material_index = 1
    obj("geranium", b, [LEAF, PET], M=Matrix.Translation((x, y, z)))
geranium(WX - .21, BY + .02, hz0 + .015, 1); geranium(WX + .19, BY + .02, hz0 + .015, 2)

# ================================================================ painted plates, jugs, peg rail
CER = Mat("ceramic", "#ded3bc", .2)
def pmat(k):
    m = Mat(f"plate{k}", rough=.17, spec=.55); m.col(m.tex(os.path.join(TEX, f"plate{k}.png"), m.coord("UV"), box=False).outputs[0]); m.set("Coat Weight", .6); m.set("Coat Roughness", .07); return m
PM = [pmat(k) for k in range(3)]
def plate(M, k, r=.15):
    b = rev([(0, .010), (.55, .010)] + spl([(.60, .012), (.68, .05), (.98, .115), (1.0, .125)], 4) + [(1.0, .105), (.68, .03), (.6, -.012), (.5, -.012), (0, 0)], 56); uv = b.loops.layers.uv.active; b.faces.ensure_lookup_table()
    for f in b.faces:
        for l in f.loops: l[uv].uv = (.5 + l.vert.co.x * .5, .5 + l.vert.co.y * .5)
    obj("plate", b, PM[k], M=M @ Matrix.Scale(r, 4), auto=50)
face = Matrix.Rotation(math.pi / 2, 4, "X")
for x, z, k, r in ((-.62, 1.64, 0, .145), (-1.0, 1.52, 1, .165), (-.66, 1.27, 2, .14), (.06, 1.60, 1, .125)): plate(Matrix.Translation((x, BY - .035, z)) @ Matrix.Rotation(-.10, 4, "X") @ face, k, r)
GL = [glaze("g_blue", "#23427c"), glaze("g_brown", "#8c4322"), glaze("g_cream", "#d8c9a8"), glaze("g_green", "#2c5a35")]
def jug(M, k, s=1., style=0):
    body = spl([(.046, 0), (.058, .006), (.088, .06), (.092, .105), (.066, .165), (.046, .195), (.047, .225), (.056, .245)], 5); b = rev(body + [(.052, .245), (.043, .225), (.041, .195), (.06, .16), (.084, .10), (0, .02)], 44)
    for v in b.verts:                                          # the lip
        if v.co.z > .215: k_ = (v.co.z - .215) / .03; a = math.atan2(v.co.x, -v.co.y); v.co += V((-1, 0, .25)) * .020 * k_ * math.exp(-((a + math.pi / 2) / .5) ** 2)
    sweep(b, bez([V((.044, 0, .222)), V((.12, 0, .245)), V((.135, 0, .11)), V((.086, 0, .085))], 14), lambda t: .0085 + .002 * math.cos(t * TAU), 10)
    if style:                                                  # white slip rings and dots
        for z_, r_ in ((.075, .0905), (.135, .083)): b2 = bmesh.new(); sweep(b2, [V((math.sin(a) * r_, -math.cos(a) * r_, z_)) for a in (TAU * i / 48 for i in range(49))], .0022, 6); merge(b, b2, None, 1)
        for i in range(14): a = TAU * i / 14; b2 = bmesh.new(); bmesh.ops.create_icosphere(b2, subdivisions=1, radius=.0055, matrix=Matrix.Translation((math.sin(a) * .0905, -math.cos(a) * .0905, .105))); merge(b, b2, None, 1)
    obj("jug", b, [GL[k], CER], M=M @ Matrix.Scale(s, 4), auto=50)

# ================================================================ strings of paprika and garlic
PAP = Mat("paprika", rough=.22, spec=.55); at = PAP.n("Attribute", attribute_name="tone"); PAP.col(PAP.mix(PAP.mix("#7a0d12", "#c0231a", at.outputs["Fac"]), "#4a0808", PAP.mix("#000000", "#8c8c8c", PAP.noise(PAP.coord("Object"), 30, .5, .8)))); PAP.set("Coat Weight", .35); PAP.set("Coat Roughness", .12)
STEM = Mat("stem", rough=.8); STEM.col(STEM.mix("#6b6a35", "#8f7a48", STEM.noise(STEM.coord("Object"), 50))); TWINE = Mat("twine", "#a58a5c", .95)
def pepper(b, M, R, lay):
    """a dried paprika: shouldered, curved, a little wrinkled, with its green cap and stalk"""
    L = R.uniform(.085, .125); r0 = R.uniform(.0145, .0185); bend = R.uniform(.12, .42); az = R.uniform(0, TAU); tone = R.random(); seg, N = 14, 16; rows = []; ph = R.uniform(0, TAU); tw = R.uniform(-1.5, 1.5)
    for i in range(N + 1):
        t = i / N; r = r0 * (min(1, (t / .09)) ** .5 if t < .09 else 1) * (1 - max(0, t - .09) / .91) ** .62 * (1 + .05 * math.sin(t * 9 + ph)); r = max(r, .0008); ang = bend * t * 1.6; cx = L * bend * .8 * t * t
        c = V((math.cos(az) * cx, math.sin(az) * cx, -L * t * (1 - .12 * bend * t))); rows.append([b.verts.new(M @ (c + V((math.cos(a), math.sin(a), 0)) * r * (1 + .10 * math.cos(3 * a + ph + tw * t) * (1 - t * .5) + .045 * math.sin(7 * a + 11 * t + ph)))) for a in (TAU * k / seg for k in range(seg))])
    F = [b.faces.new((p[k], p[(k + 1) % seg], q[(k + 1) % seg], q[k])) for p, q in zip(rows, rows[1:]) for k in range(seg)] + [b.faces.new(rows[-1]), b.faces.new(rows[0][::-1])]
    for row in rows:
        for v in row: v[lay] = tone
    cap = []
    for r_, z in ((.0028, .008), (.006, .004), (r0 * .82, -.0015), (r0 * .98, -.007)): cap.append([b.verts.new(M @ V((math.cos(a) * r_ * (1 + (.16 * math.cos(5 * a) if z < 0 else 0)), math.sin(a) * r_ * (1 + (.16 * math.cos(5 * a) if z < 0 else 0)), z))) for a in (TAU * k / 15 for k in range(15))])
    for p, q in zip(cap, cap[1:]):
        for k in range(15): b.faces.new((p[k], p[(k + 1) % 15], q[(k + 1) % 15], q[k])).material_index = 1
    sweep(b, [M @ V((0, 0, .006)), M @ V((.002, .001, .016)), M @ V((.005, .002, .030))], .0022, 7, 1)
def paprika(x, y, ztop, n, sd):
    R = random.Random(sd); b = bmesh.new(); lay = b.verts.layers.float.new("tone"); L = n * .0125
    for i in range(n):
        a = i * 2.39996 + R.uniform(-.2, .2); z = -.05 - L * i / n; rr = .016 + .010 * math.sin(math.pi * (i + 1) / (n + 1)); tilt = R.uniform(.55, .95) * (1 - .5 * (i / n) ** 3)
        M = Matrix.Translation(V((math.cos(a) * rr, math.sin(a) * rr, z))) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(-tilt, 4, "Y") @ Matrix.Translation((0, 0, -.016)); pepper(b, M, R, lay)
    sweep(b, [V((0, 0, .09)), V((0, 0, -.05 - L))], .0028, 7, 2); obj("paprika", b, [PAP, STEM, TWINE], M=Matrix.Translation((x, y, ztop)))
GAR = Mat("garlic", rough=.55, spec=.35); GAR.col(GAR.mix("#ded2bd", "#b99aa0", GAR.noise(GAR.coord("Object", (1, 1, .3)), 42, .52, .8))); STRAW = Mat("straw", rough=.9); STRAW.col(STRAW.mix("#a98d58", "#cdb581", STRAW.noise(STRAW.coord("Object", (1, 1, .2)), 70)))
def garlic(x, y, ztop, n, sd):
    R = random.Random(sd); b = bmesh.new()
    for i in range(n):
        s = (-1, 1, 0)[i % 3]; z = -.07 - i * .031; r = R.uniform(.024, .029); g = rev(spl([(.004, 1.75), (.10, 1.45), (.22, 1.12), (.72, .72), (1.0, .12), (.82, -.46), (.30, -.72), (0, -.70)], 4), 32)
        for v in g.verts: a = math.atan2(v.co.x, -v.co.y); k = 1 + .075 * abs(math.cos(4 * a)) ** .6 * max(0, 1 - abs(v.co.z)); v.co.x *= k; v.co.y *= k
        M = Matrix.Translation((s * .026 + R.uniform(-.004, .004), -.018 if s else -.034, z)) @ Matrix.Rotation(-s * .75 + R.uniform(-.15, .15), 4, "Y") @ Matrix.Rotation(R.uniform(.25, .6), 4, "X") @ Matrix.Rotation(R.uniform(0, 3), 4, "Z") @ Matrix.Scale(r, 4); merge(b, g, M, 0)
    for k in range(3): sweep(b, [V((math.sin(t * .35 + k * TAU / 3) * .009, math.cos(t * .35 + k * TAU / 3) * .007, .08 - t * .011)) for t in range(int((n * .031 + .13) / .011))], .006, 7, 1)
    obj("garlic", b, [GAR, STRAW], M=Matrix.Translation((x, y, ztop)))
py = 1.75 - .03; 
box("fogas", (1.0, .03, .10), (-1.30, BY - .02, 2.02), paint("rail", "#6e1f22"), .006)
for i, x in enumerate((-1.70, -1.46, -1.22, -.95)): obj("peg", sweep(bmesh.new(), [V((x, BY - .03, 2.0)), V((x, BY - .10, 2.012)), V((x, BY - .125, 2.03))], lambda t: .010 - .002 * t, 10), OAK)
paprika(-1.70, BY - .115, 1.98, 46, 1); paprika(-1.46, BY - .115, 1.98, 38, 2); garlic(-1.22, BY - .105, 1.98, 17, 3)
for i, x in enumerate((.36, 1.50)): obj("nail", sweep(bmesh.new(), [V((x, BY + .02, 2.0)), V((x, BY - .10, 2.02))], .006, 8), Mat("nail", "#221c18", .5, .9))
garlic(.36, BY - .07, 1.98, 13, 5); paprika(1.52, BY - .10, 1.98, 40, 6)

# ================================================================ kemence, the whitewashed bread oven
O = Matrix.Translation((-2.42, 2.02, 0)) @ Matrix.Rotation(-.62 + math.pi * 0, 4, "Z").inverted() if False else Matrix.Translation((-2.42, 2.02, 0)) @ Matrix.Rotation(.62, 4, "Z")
FOOT = plaster("foot", "#35588c", .2); AW, AH = .165, .17          # the mouth: half width, height of the straight part
def lump(b, a=.012, f=3.): [setattr(v, "co", v.co + noise.noise_vector(v.co * f) * a) for v in b.verts]; return b
def rbox(w, d, h, r=.07, n=8, seg=12):
    """a clay bench with soft edges"""
    b = bmesh.new(); bmesh.ops.create_cube(b, size=1); bmesh.ops.subdivide_edges(b, edges=b.edges[:], cuts=seg, use_grid_fill=True)
    for v in b.verts:
        p = V((v.co.x * w, v.co.y * d, v.co.z * h)); q = V((max(-w / 2 + r, min(w / 2 - r, p.x)), max(-d / 2 + r, min(d / 2 - r, p.y)), max(-h / 2, min(h / 2 - r, p.z)))); dd = p - q; v.co = q + dd.normalized() * min(r, dd.length) if dd.length > 1e-6 else p
    return b
obj("bench", lump(rbox(1.42, 1.20, .50)), FOOT, M=O @ Matrix.Translation((0, 0, .25))); obj("benchtop", lump(rbox(1.46, 1.24, .06, .028)), LIME, M=O @ Matrix.Translation((0, 0, .515)))
b = lump(rev(spl([(.53, .50), (.545, .62), (.535, .82), (.49, 1.02), (.39, 1.22), (.27, 1.38), (.205, 1.50), (.19, 1.75), (.19, 2.60)], 6), 72), .014, 2.6); od = obj("dome", b, LIME, M=O)
bmain = bmesh.new()
def arch(w, h, n=14): return [(-w, 0), (-w, h)] + [(-math.cos(math.pi * i / n) * w, h + math.sin(math.pi * i / n) * w) for i in range(1, n)] + [(w, h), (w, 0)]
def prism(pts, y0, y1):
    b = bmesh.new(); A = [b.verts.new((x, y0, z)) for x, z in pts]; B_ = [b.verts.new((x, y1, z)) for x, z in pts]; b.faces.new(A); b.faces.new(B_[::-1])
    for i in range(len(pts)): j = (i + 1) % len(pts); b.faces.new((A[i], B_[i], B_[j], A[j]))
    return b
cutter = obj("cut", prism(arch(AW, AH), -.9, .15), LIME, M=O @ Matrix.Translation((0, 0, .56)), smooth=False); GROUP["deco"].remove(cutter); cutter.hide_render = True
front = obj("front", prism(arch(AW + .085, AH + .02), -.60, -.2), LIME, M=O @ Matrix.Translation((0, 0, .545)), bevel=.02, auto=50)
for o in (od, front): x = o.modifiers.new("cut", "BOOLEAN"); x.object = cutter; x.operation = "DIFFERENCE"
BRICK = Mat("brick", rough=.9); BRICK.col(BRICK.mix("#7c3a24", "#a8603f", BRICK.noise(BRICK.coord("Object"), 9))); SOOT = Mat("soot", "#0c0807", 1)
for i in range(13):                                            # brick arch round the mouth
    a = math.pi * (i + .5) / 13; box("brick", (.062, .06, .036), (0, 0, 0), BRICK, .005, M=O @ Matrix.Translation((-math.cos(a) * (AW + .032), -.605, .56 + AH + math.sin(a) * (AW + .032))) @ Matrix.Rotation(-(math.pi / 2 - a) + math.pi / 2 * 0, 4, "Y") @ Matrix.Rotation(math.pi / 2, 4, "Y"))
for s in (-1, 1):
    for i in range(4): box("brick", (.062, .06, .040), (s * (AW + .032), -.605, .582 + i * .0435), BRICK, .005, M=O)
b = rev(spl([(.42, 0), (.44, .12), (.38, .27), (.2, .36), (0, .38)], 5), 40); obj("cave", b, SOOT, M=O @ Matrix.Translation((0, 0, .565))); obj("hearth", prism([(-.16, 0), (-.16, .012), (.16, .012), (.16, 0)], -.58, .4), Mat("ash", "#3a322c", 1), M=O @ Matrix.Translation((0, 0, .558)))
BARK = Mat("bark", rough=1); BARK.col(BARK.mix("#1c100a", "#5a3a22", BARK.noise(BARK.coord("Object", (1, 1, 1)), 24))); EMB = Mat("ember", "#120604", 1); em = EMB.noise(EMB.coord("Object"), 28, .46, .72); EMB.l(EMB.mix("#000000", "#ff5a14", em), EMB.b.inputs["Emission Color"]); EMB.set("Emission Strength", 9.)
for i, (x, y, z, a, l) in enumerate(((-.05, -.36, .60, .15, .27), (.05, -.30, .60, -.2, .28), (0, -.34, .648, .75, .25))): b = sweep(bmesh.new(), [V((math.cos(a) * l * (t - .5), math.sin(a) * l * (t - .5), .004 * math.sin(t * 9))) for t in (k / 8 for k in range(9))], .026, 14); obj("log", lump(b, .005, 22), BARK if i == 2 else EMB, M=O @ Matrix.Translation((x, y, z)))
b = bmesh.new(); [bmesh.ops.create_icosphere(b, subdivisions=1, radius=rnd.uniform(.010, .021), matrix=Matrix.Translation((rnd.gauss(0, .06), -.36 + rnd.gauss(0, .035), .575 + rnd.uniform(0, .012)))) for _ in range(46)]; obj("coals", lump(b, .004, 60), EMB, M=O)
# things on the bench of the oven
jug(O @ Matrix.Translation((.56, -.40, .545)) @ Matrix.Rotation(.5, 4, "Z"), 1, 1.0, 1); obj("panak", rev(spl([(.05, 0), (.10, .01), (.125, .07), (.118, .10)], 5) + [(.110, .10), (.112, .07), (0, .02)]), GL[3], M=O @ Matrix.Translation((-.55, -.40, .545)), auto=50)
b = bmesh.new(); [sweep(b, [V((x * .3, 0, 0)), V((x, .01, -.14))], .0022, 5, 1) for x in (rnd.uniform(-.045, .045) for _ in range(60))]; sweep(b, [V((0, 0, .62)), V((0, 0, -.02))], .010, 9, 0); obj("broom", b, [OAK, STRAW], M=O @ Matrix.Translation((.79, -.40, .145)) @ Matrix.Rotation(-.10, 4, "X"))

# ================================================================ the dresser with its plates and jugs
D = Matrix.Translation((2.34, 1.90, 0)) @ Matrix.Rotation(-.62, 4, "Z"); GREEN = paint("green", "#2b5640"); GREEN2 = paint("green2", "#234735"); CREAM = paint("cream", "#c9b98f", "#8a6a42", .4)
def d(name, size, at, m, bv=.005): return box(name, size, at, m, bv, M=D)
W2 = 1.16
d("carc", (W2, .44, .80), (0, 0, .45), GREEN2); d("plinth", (W2 + .03, .46, .10), (0, 0, .05), GREEN, .008); d("top", (W2 + .08, .52, .035), (0, -.01, .87), OAK, .008)
for s in (-1, 1):
    x = s * W2 / 4; d("doorframe", (W2 / 2 - .03, .022, .50), (x, -.228, .39), GREEN, .006); d("panel", (W2 / 2 - .17, .02, .36), (x, -.238, .39), CREAM, .010); d("drawer", (W2 / 2 - .03, .022, .135), (x, -.228, .735), GREEN, .006)
    m = Mat("posy", rough=.5); t = m.tex(os.path.join(TEX, "plate1.png" if s > 0 else "plate0.png"), m.coord("UV"), box=False); m.col(t.outputs[0]); m2 = m
    b = bmesh.new(); uv = b.loops.layers.uv.new("UVMap"); c0 = b.verts.new((0, 0, 0)); rg = [b.verts.new((math.cos(a) * .105, 0, math.sin(a) * .135)) for a in (TAU * k / 48 for k in range(48))]
    for k in range(48):
        f = b.faces.new((c0, rg[k], rg[(k + 1) % 48]))
        for l in f.loops: l[uv].uv = (.5 + l.vert.co.x / .105 * .33, .5 + l.vert.co.z / .135 * .33)
    obj("posy", b, m, M=D @ Matrix.Translation((x, -.2495, .39)))
    for z, xx in ((.735, x), (.42, s * .045)): bmesh.ops.create_uvsphere(k_ := bmesh.new(), u_segments=20, v_segments=12, radius=.016); obj("knob", k_, OAK, M=D @ Matrix.Translation((xx, -.258, z)))
b = bmesh.new()
for i in range(8): x = -W2 / 2 + W2 * (i + .5) / 8; q = bmesh.new(); bmesh.ops.create_cube(q, size=1); merge(b, q, Matrix.Translation((x, .185, 1.47)) @ Matrix.Diagonal((W2 / 8 - .004, .018, 1.16, 1)))
obj("backboards", b, GREEN, M=D, bevel=.003, auto=30)
for s in (-1, 1): d("side", (.028, .25, 1.16), (s * (W2 / 2 - .014), .07, 1.47), GREEN2)
for z in (1.27, 1.66): d("shelf", (W2 - .05, .24, .024), (0, .07, z), OAK); d("lip", (W2 - .05, .012, .034), (0, -.052, z + .015), GREEN, .004)
b = prism([(-W2 / 2 - .03, 0)] + [(-W2 / 2 - .03 + (W2 + .06) * i / 48, .075 + .045 * abs(math.sin(math.pi * 4 * i / 48))) for i in range(49)] + [(W2 / 2 + .03, 0)], -.07, -.045); obj("crown", b, GREEN, M=D @ Matrix.Translation((0, 0, 2.03)), bevel=.004, auto=30)
st = lambda x, z: D @ Matrix.Translation((x, .135, z)) @ Matrix.Rotation(-.17, 4, "X") @ face
for i, x in enumerate((-.38, -.03, .33)): plate(st(x, 1.285 + .135), (1, 0, 2)[i], .135); plate(st(x + .02, 1.675 + .125), (2, 1, 0)[i], .125)
for i, x in enumerate((-.21, .15, .47)): jug(D @ Matrix.Translation((x, .03, 1.284)) @ Matrix.Rotation(.3 * i, 4, "Z"), (0, 3, 1)[i], .78, i % 2)
for i, x in enumerate((-.45, -.20, .16, .43)): jug(D @ Matrix.Translation((x, -.02, .888)) @ Matrix.Rotation(-.4 + .5 * i, 4, "Z"), (1, 2, 0, 3)[i], (1.12, .95, 1.2, .9)[i], (i + 1) % 2)

# ================================================================ table
cur = "table"
b = rev([(0, -.052), (.955, -.052), (.985, -.046)] + spl([(.997, -.036), (1.0, -.024), (.996, -.010), (.985, -.002)], 4) + [(.97, 0), (0, 0)], 128); obj("top", b, wood("tabletop", "#a8713e", .8, rough=.35), M=Matrix.Translation((0, 0, TY - .002)) @ Matrix.Diagonal((RX, RZ, 1, 1)), auto=40)
CL = Mat("cloth", rough=.95, spec=.12); ct = CL.tex(os.path.join(TEX, "cloth.png"), CL.coord("UV"), box=False); CL.col(ct.outputs[0]); CL.bump(CL.noise(CL.coord("Object"), 3.2, .2, .8, 3), .35, .010); b = bmesh.new(); uv = b.loops.layers.uv.new("UVMap"); NR, NA = 24, 192; rows = [[b.verts.new((0, 0, .0016))]] + [[b.verts.new((math.sin(a) * i / NR, -math.cos(a) * i / NR, .0016)) for a in (TAU * k / NA for k in range(NA))] for i in range(1, NR + 1)]
for k in range(NA): b.faces.new((rows[0][0], rows[1][(k + 1) % NA], rows[1][k]))
for p, q in zip(rows[1:], rows[2:]):
    for k in range(NA): b.faces.new((p[k], p[(k + 1) % NA], q[(k + 1) % NA], q[k]))
for f in b.faces:
    for l in f.loops: l[uv].uv = (.5 + l.vert.co.x / 2, .5 + l.vert.co.y / 2)
cloth = obj("cloth", b, CL, M=Matrix.Translation((0, 0, TY)) @ Matrix.Diagonal((RX * .93, RZ * .93, 1, 1)))
b = bmesh.new()                                               # crocheted edge
for i in range(132):
    a = TAU * i / 132; c = V((math.sin(a) * RX * .93, -math.cos(a) * RZ * .93, TY + .0022)); o_ = V((math.sin(a) / RX, -math.cos(a) / RZ, 0)).normalized(); s_ = V((-o_.y, o_.x, 0)); sweep(b, [c + s_ * math.cos(t) * .024 * -1 + o_ * abs(math.sin(t)) * .021 for t in (math.pi * k / 9 for k in range(10))], .0017, 5); sweep(b, [c + s_ * math.cos(t) * .012 * -1 + o_ * abs(math.sin(t)) * .011 for t in (math.pi * k / 6 for k in range(7))], .0013, 5)
obj("crochet", b, LIN)
obj("pedestal", rev(spl([(.45, 0), (.44, .05), (.16, .12), (.10, .30), (.15, .52), (.12, .60), (.42, .70)], 5), 48), DARK)

# ================================================================ things that move with the seating: lit in the game
cur = "palinka"
GLASS = Mat("glass", "#e6efe0", .06, spec=.6); GLASS.set("Alpha", .22); GLASS.m.surface_render_method = "BLENDED"; DR = Mat("drink", "#c98a2c", .08); DR.set("Alpha", .82); DR.m.surface_render_method = "BLENDED"
obj("bottle", rev(spl([(.030, .001), (.043, .002), (.046, .012), (.046, .12), (.038, .152), (.018, .180), (.0145, .20), (.0145, .236)], 5) + [(.018, .237), (.0185, .249), (.014, .250)], 40), GLASS); obj("juice", rev([(0, .006), (.040, .006), (.043, .014), (.043, .104), (0, .104)], 36), DR)
obj("cork", rev([(0, .232), (.0125, .232), (.0135, .262), (.011, .266), (0, .266)], 20), Mat("corkm", "#a5794a", .95), auto=40)
lb = bmesh.new(); uv = lb.loops.layers.uv.new("UVMap"); A = [[lb.verts.new((math.sin(a) * .0468, -math.cos(a) * .0468, z)) for a in (-1.0 + 2 * k / 20 for k in range(21))] for z in (.030, .100)]
for k in range(20):
    f = lb.faces.new((A[0][k], A[0][k + 1], A[1][k + 1], A[1][k])); [setattr(l[uv], "uv", q) for l, q in zip(f.loops, ((.12 + .76 * k / 20, .08), (.12 + .76 * (k + 1) / 20, .08), (.12 + .76 * (k + 1) / 20, .92), (.12 + .76 * k / 20, .92)))]
lm = Mat("label", rough=.8); t = lm.n("TexImage"); t.image = img(os.path.join(TEX, "plate1.png")); lm.col(t.outputs[0]); obj("label", lb, lm)
for i, (x, y) in enumerate(((.105, -.03), (.055, -.105))): obj("shot", rev(spl([(.015, .001), (.0175, .003), (.0125, .012), (.018, .034), (.0235, .062)], 5) + [(.0220, .062), (.0165, .034), (.010, .016), (0, .014)], 28), GLASS, M=Matrix.Translation((x, y, 0))); obj("sip", rev([(0, .0155), (.0098, .0165), (.0162, .034), (.0185, .045), (0, .045)], 24), DR, M=Matrix.Translation((x, y, 0)))
cur = "pogacsa"
obj("bowl", rev(spl([(.05, 0), (.056, .003), (.10, .030), (.130, .058), (.134, .064)], 5) + [(.128, .064), (.096, .036), (0, .014)], 56), Mat("bowlg", "#23427c", .18), auto=50)
bun = Mat("bun", rough=.6); at = bun.n("VertexColor"); at.layer_name = "Color"; bun.col(at.outputs[0]); b = bmesh.new(); cl = b.loops.layers.color.new("Color")
for i in range(9):
    a = i * TAU / 6; r = (.062 if i < 6 else .026); z = .030 if i < 6 else .052; a += .5 if i >= 6 else 0
    if i >= 6: a = (i - 6) * TAU / 3 + .3
    g = rev(spl([(.024, 0), (.029, .006), (.030, .020), (.026, .030), (.013, .034), (0, .0345)], 5), 40)
    for v in g.verts:                                          # the knife marks on top
        if v.co.z > .024: v.co.z -= .0016 * max(0, math.cos(v.co.x * 900)) ** 4 + .0016 * max(0, math.cos(v.co.y * 900)) ** 4
    k0 = len(b.faces); merge(b, g, Matrix.Translation((math.cos(a) * r, math.sin(a) * r, z)) @ Matrix.Rotation(rnd.uniform(-.25, .25), 4, "X") @ Matrix.Rotation(rnd.uniform(-.25, .25) + (.25 if i < 6 else 0) * 0, 4, "Y") @ Matrix.Rotation(rnd.random() * 3, 4, "Z")); b.faces.ensure_lookup_table(); f0 = b.faces[k0:]; zz = [v.co.z for f in f0 for v in f.verts]; lo, hi = min(zz), max(zz)
    for f in f0:
        for l in f.loops: t = (l.vert.co.z - lo) / (hi - lo); q = min(1, max(0, (t - .55) / .35)); q *= .75 + .5 * noise.noise(l.vert.co * 90); c = [p * (1 - q) + w * q for p, w in zip(lin("#d9ad64"), lin("#8f4a16"))]; l[cl] = (*c[:3], 1)
obj("buns", b, bun, M=Matrix.Translation((0, 0, 0)))

# ================================================================ light
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.5, .42, .36, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .03
def light(kind, at, to, e, size, c):
    l = bpy.data.lights.new("l", kind); l.energy = e; l.color = c; o = bpy.data.objects.new("l", l); o.location = at; o.rotation_euler = (V(to) - V(at)).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(o)
    if kind == "AREA": l.shape = "DISK"; l.size = size
    else: l.shadow_soft_size = size
    return o
lamp = light("AREA", (.15, -.35, 2.30), (0, .25, .8), 72, .42, (1, .80, .56)); light("AREA", (0, -2.3, 2.1), (0, 1.2, 1.1), 30, 1.6, (1, .84, .68)).visible_glossy = False; light("AREA", (WX + .1, BY + .55, WZ + .35), (WX - .9, 0, .5), 26, .7, (1, .62, .36))
light("POINT", O @ V((0, -.42, .74)), (0, 0, 0), 9, .06, (1, .42, .13)); light("POINT", O @ V((0, -.72, .80)), (0, 0, 0), 4.5, .10, (1, .45, .16))
for o in GROUP["palinka"] + GROUP["pogacsa"]: o.hide_render = MODE != "props"
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.location = EYE; cam.rotation_euler = (V((0, .42, .97)) - EYE).to_track_quat("-Z", "Y").to_euler(); cam.data.sensor_fit = "VERTICAL"; cam.data.angle = math.radians(60)
sc.render.engine = "CYCLES"; cy = sc.cycles; cy.use_denoising = True; cy.max_bounces = 8; cy.sample_clamp_indirect = 4; cy.caustics_reflective = cy.caustics_refractive = False
try: p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "OPTIX"; p.get_devices(); [setattr(x, "use", x.type == "OPTIX") for x in p.devices]; cy.device = "GPU"
except Exception as ex: print("CPU", ex)
sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = float(os.environ.get("EXPO", "0"))
def shot(name, res, samples): sc.render.resolution_x, sc.render.resolution_y = res; cy.samples = samples; sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 92; sc.render.filepath = os.path.join(SN, name + ".jpg"); bpy.ops.render.render(write_still=True)
if MODE == "look": shot("room", (1600, 900), 48)
exec(open(os.path.join(HERE, "bake.py"), encoding="utf-8").read()) if MODE in ("bake", "props") else None
