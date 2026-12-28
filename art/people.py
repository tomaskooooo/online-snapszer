"""Builds one villager of the 3D table on the MakeHuman base mesh (MPFB, CC0) and exports it as GLB.
blender -b --factory-startup? no: needs the mpfb extension.  blender -b -P people.py -- <0..3> [render]"""
import bpy, bmesh, math, os, sys, random, addon_utils
from mathutils import Vector as V, Matrix, Quaternion, noise
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService
from bl_ext.user_default.mpfb.services.locationservice import LocationService
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex")
MH = os.environ.get("MH_ASSETS", os.path.expanduser("~") + r"\Downloads\AlmiBoost-reels\jano-01\mh")
OUT = os.path.join(HERE, "..", "public", "scene"); os.makedirs(OUT, exist_ok=True)
TARGETS = LocationService.get_mpfb_data("targets")
ARG = sys.argv[sys.argv.index("--") + 1:]; K = int(ARG[0]); RENDER = "render" in ARG
CAST = [
 dict(macro=dict(gender=1., age=.60, muscle=.6, weight=.55, proportions=.55, height=.5), skin="middleage_caucasian_male", hair="short02", hcol="#2a1a10", brow="eyebrow009",
      face={"head/head-rectangular": .4, "nose/nose-hump-incr": .4, "chin/chin-width-incr": .3, "cheek/l-cheek-bones-incr": .4, "cheek/r-cheek-bones-incr": .4}, tache="curled", hat="kalap", vest="vest0"),
 dict(macro=dict(gender=0., age=.55, muscle=.42, weight=.52, proportions=.6, height=.5, cupsize=.5, firmness=.6), skin="young_caucasian_female", hair=None, hcol="#5a3018", brow="eyebrow006",
      face={"head/head-oval": .5, "mouth/mouth-upperlip-volume-incr": .3, "cheek/l-cheek-volume-incr": .3, "cheek/r-cheek-volume-incr": .3}, tache=None, hat="kendo", vest="vest1"),
 dict(macro=dict(gender=1., age=.93, muscle=.45, weight=.62, proportions=.4, height=.42), skin="old_caucasian_male", hair="short02", hcol="#c4bfb5", brow="eyebrow009",
      face={"head/head-square": .3, "nose/nose-volume-incr": .6, "nose/nose-scale-horiz-incr": .5}, tache="beard", hat="kucsma", vest="vest2"),
 dict(macro=dict(gender=1., age=.52, muscle=.68, weight=.5, proportions=.6, height=.55), skin="young_caucasian_male", hair="short04", hcol="#3a2415", brow="eyebrow012",
      face={"head/head-square": .4, "nose/nose-scale-vert-incr": .3, "chin/chin-width-incr": .4}, tache="bushy", hat="csikos", vest="vest3"),
]
C = CAST[K]; rnd = random.Random(K + 3)
bpy.ops.wm.read_factory_settings(use_empty=True); addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
sc = bpy.context.scene
def lin(h): return tuple((x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) for x in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))) + (1,)
def sm(a, b, x): t = min(1, max(0, (x - a) / (b - a))) if a != b else float(x > a); return t * t * (3 - 2 * t)

# ---------------------------------------------------------------- the human
macro = TargetService.get_default_macro_info_dict(); macro.update(C["macro"]); macro["race"] = {"caucasian": 1., "asian": 0., "african": 0.}
base = HumanService.create_human(macro_detail_dict=macro, feet_on_ground=True)
for rel, w in C["face"].items():
    p = os.path.join(TARGETS, rel + ".target.gz")
    if os.path.exists(p): TargetService.load_target(base, p, weight=w, name=os.path.basename(rel))
    else: print("MISSING", rel)
TargetService.load_target(base, os.path.join(TARGETS, "expression/units/caucasian/mouth-corner-puller.target.gz"), weight=.28, name="grin")
UN = {"blink": ["eye-left-closure", "eye-right-closure"], "brow": ["eyebrows-left-up", "eyebrows-right-up"], "smile": ["mouth-corner-puller"]}
for k, l in UN.items():
    for u in l: TargetService.load_target(base, os.path.join(TARGETS, "expression/units/caucasian", u + ".target.gz"), weight=0., name=k + "_" + u)
rig = HumanService.add_builtin_rig(base, "game_engine")
parts = {}
def add(k, kind, *p):
    b4 = set(bpy.data.objects)
    HumanService.add_mhclo_asset(os.path.join(MH, *p), base, asset_type=kind, subdiv_levels=0, material_type="MAKESKIN")
    parts[k] = [o for o in bpy.data.objects if o not in b4 and o.type == "MESH"][0]
add("eyes", "Eyes", "eyes", "high-poly", "high-poly.mhclo"); add("brow", "Eyebrows", "eyebrows", C["brow"], C["brow"] + ".mhclo")
add("lashes", "Eyelashes", "eyelashes", "eyelashes01", "eyelashes01.mhclo")
if C["hair"]: add("hair", "Hair", "hair", C["hair"], C["hair"] + ".mhclo")
bpy.context.view_layer.update()

# ---------------------------------------------------------------- freeze the shape, keep the three expressions
kb = base.data.shape_keys.key_blocks; units = [k for k in kb if k.name.split("_")[0] in UN]
n = len(base.data.vertices); rest = [V((0, 0, 0)) for _ in range(n)]
for i in range(n):
    c = kb[0].data[i].co.copy(); rest[i] = c
for k in kb[1:]:
    if k.value and k not in units:
        for i in range(n): rest[i] += (k.data[i].co - k.relative_key.data[i].co) * k.value
delta = {u: {} for u in UN}
for k in units:
    u = k.name.split("_")[0]
    for i in range(n):
        d = k.data[i].co - k.relative_key.data[i].co
        if d.length > 1e-5: delta[u][i] = delta[u].get(i, V((0, 0, 0))) + d
base.shape_key_clear()
for v, c in zip(base.data.vertices, rest): v.co = c
for o in list(parts.values()) + [base]:
    if o.data.shape_keys: o.shape_key_clear()
    for m in [m for m in o.modifiers if m.type != "ARMATURE"]: o.modifiers.remove(m)
bg = base.vertex_groups["body"].index
bm = bmesh.new(); bm.from_mesh(base.data); dl = bm.verts.layers.deform.active; oid = bm.verts.layers.int.new("oid")
for v in bm.verts: v[oid] = v.index
bmesh.ops.delete(bm, geom=[v for v in bm.verts if bg not in v[dl]], context="VERTS")
B = rig.data.bones; H = lambda b: B[b].head_local.copy(); T = lambda b: B[b].tail_local.copy()
body = bpy.data.meshes.new("body"); bm.to_mesh(body); names = [g.name for g in base.vertex_groups]
SHO, ELB, WRI = H("upperarm_l"), H("lowerarm_l"), H("hand_l"); NECK = H("neck_01"); HEAD = H("head"); print("JOINTS", SHO[:], ELB[:], WRI[:], NECK[:], HEAD[:])
eye = sum((v.co for v in parts["eyes"].data.vertices), V()) / len(parts["eyes"].data.vertices)
eyL = [v.co for v in parts["eyes"].data.vertices if v.co.x > 0]; EYE = sum(eyL, V()) / len(eyL)
BV = BVHTree.FromPolygons([v.co.copy() for v in body.vertices], [tuple(p.vertices) for p in body.polygons])
def surf(x, z, back=False):
    h = BV.ray_cast(V((x, 1 if back else -1, z)), V((0, -1 if back else 1, 0))); return h[0], h[1]
top = max(v.co.z for v in body.vertices); hx = max(abs(v.co.x) for v in body.vertices if v.co.z > EYE.z + .05)
print("EYE", EYE[:], "TOP", top, "HX", hx)

def material(name, img=None, col="#ffffff", rough=.8, tint=None, alpha=False, normal=None, metal=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = rough; b.inputs["Base Color"].default_value = lin(col); b.inputs["Metallic"].default_value = metal
    if img:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = img; nt.links.new(t.outputs[0], b.inputs["Base Color"])
        if alpha: nt.links.new(t.outputs[1], b.inputs["Alpha"]); m.surface_render_method = "DITHERED"
    return m
def image(path, size=None, tint=None, gain=1.):
    im = bpy.data.images.load(path)
    if size and im.size[0] > size: im.scale(size, size * im.size[1] // im.size[0])
    if tint:
        import numpy as np
        a = np.empty(len(im.pixels), "f"); im.pixels.foreach_get(a); a = a.reshape(-1, 4); g = a[:, :3].mean(1, keepdims=True)
        ref = np.average(g[:, 0], weights=a[:, 3] + 1e-6); a[:, :3] = np.clip(g / max(ref, .02) * np.array([int(tint[i:i + 2], 16) / 255 for i in (1, 3, 5)]) * gain, 0, 1)
        im.pixels.foreach_set(a.ravel()); im.update()
    im.pack(); return im
def texof(o):
    for m in o.data.materials:
        for x in m.node_tree.nodes:
            if x.type == "TEX_IMAGE" and x.image and "normal" not in x.image.filepath.lower(): return bpy.path.abspath(x.image.filepath)
objs = []
def finish(name, bm_, mat, vg=True, smooth=True, bone=None):
    me = bpy.data.meshes.new(name); bm_.to_mesh(me); bm_.free(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); me.materials.clear(); me.materials.append(mat)
    if vg and not bone:
        for g in names: o.vertex_groups.new(name=g)
    if bone:
        g = o.vertex_groups.new(name=bone); g.add(range(len(me.vertices)), 1, "REPLACE")
    if smooth: me.shade_smooth()
    o.modifiers.new("arm", "ARMATURE").object = rig; o.parent = rig; objs.append(o); return o
def copy_body():
    b = bmesh.new(); b.from_mesh(body); return b
AX = (WRI - SHO)
def arm_t(co):
    """0 at the shoulder, 1 at the elbow, 2 at the wrist; and the distance from the arm axis"""
    c = V((abs(co.x), co.y, co.z)); d1 = ELB - SHO; t = (c - SHO).dot(d1) / d1.length_squared
    if t < 1: return t, (c - SHO - d1 * t).length
    d2 = WRI - ELB; t = max(0, (c - ELB).dot(d2) / d2.length_squared); return 1 + t, (c - ELB - d2 * t).length
def uvs(bm_, fn):
    uv = bm_.loops.layers.uv.verify()
    for f in bm_.faces:
        l = [fn(x.vert.co, f) for x in f.loops]; us = [q[0] for q in l]
        if max(us) - min(us) > .5: l = [(q[0] + (1 if q[0] < .5 else 0), q[1]) for q in l]
        for x, q in zip(f.loops, l): x[uv].uv = q
def smooth_v(vs, n, f=.5):
    for _ in range(n): bmesh.ops.smooth_vert(bm_cur, verts=vs, factor=f, use_axis_x=True, use_axis_y=True, use_axis_z=True)

WAIST = SHO.z - .52
# ---------------------------------------------------------------- shirt with wide linen sleeves
b = copy_body(); bm_cur = b
bmesh.ops.delete(b, geom=[f for f in b.faces if (lambda c: c.z < WAIST - .05 or c.z > NECK.z + .075 or (arm_t(c)[0] > 1.97 and abs(c.x) > SHO.x + .1))(f.calc_center_median())], context="FACES")
bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=V((0, NECK.y - .03, NECK.z + (.004 if C["hat"] != "kendo" else -.022))), plane_no=V((0, -.42 if C["hat"] != "kendo" else -.9, 1)), clear_outer=True)
bmesh.ops.subdivide_edges(b, edges=b.edges[:], cuts=1, use_grid_fill=True, smooth=.0)
b.normal_update(); inarm = lambda c: abs(c.x) > SHO.x - .01 and c.z < SHO.z + .09
smooth_v([v for v in b.verts if not v.is_boundary], 6)
b.normal_update()
puff = 1.25 if C["hat"] == "kendo" else 1.
for v in b.verts:
    c = v.co.copy(); t, _ = arm_t(c); w = sm(SHO.x - .03, SHO.x + .05, abs(c.x))
    ax = (ELB - SHO) if t < 1 else (WRI - ELB); ax = V((math.copysign(ax.x, c.x), ax.y, ax.z)).normalized()
    ctr = SHO.lerp(ELB, t) if t < 1 else ELB.lerp(WRI, t - 1); ctr = V((math.copysign(ctr.x, c.x), ctr.y, ctr.z))
    r = c - ctr; r -= ax * r.dot(ax); e1 = ax.cross(V((0, 1, 0))).normalized(); e2 = ax.cross(e1); an = math.atan2(r.dot(e2), r.dot(e1))
    prof = .012 + puff * (.020 * sm(.1, .8, t) + .026 * sm(.9, 1.55, t)) * (1 - sm(1.80, 1.93, t)) - .004 * sm(1.8, 1.93, t)
    if t > 1.95: prof += .004
    fold = math.sin(an * 9 + 3 * noise.noise(c * 9)) * (.0035 + .006 * sm(1.35, 1.85, t) * (1 - sm(1.9, 1.96, t))) + noise.noise(V((c.x * 9, c.y * 9, c.z * 22))) * .008 + math.sin(t * 17 + 2.5 * noise.noise(c * 7) + an) * .0035
    tor = .009 + .004 * noise.noise(c * 11) + .003 * math.sin(c.x * 95 + noise.noise(c * 6) * 4)
    v.co = c + v.normal * (tor * (1 - w) + (prof + fold * sm(.05, .4, t)) * w)
smooth_v([v for v in b.verts if not v.is_boundary], 1, .35)
def shirt_uv(c, f):
    t, _ = arm_t(c)
    if abs(f.calc_center_median().x) > SHO.x + .02:
        ax = V((math.copysign(1, c.x) * (WRI - SHO).x, (WRI - SHO).y, (WRI - SHO).z)).normalized(); r = c - V((math.copysign(SHO.x, c.x), SHO.y, SHO.z)); r -= ax * r.dot(ax); 
        ctr = SHO.lerp(ELB, t) if t < 1 else ELB.lerp(WRI, t - 1); r = c - V((math.copysign(ctr.x, c.x), ctr.y, ctr.z)); e1 = ax.cross(V((0, 1, 0))).normalized(); e2 = ax.cross(e1)
        return (math.atan2(r.dot(e2), r.dot(e1)) / math.tau + .5) * .8, .5 + min(.499, max(-.499, (1.62 - t) * .95))
    return (math.atan2(c.x, -(c.y - .02)) / math.tau + .5, .80 + .19 * sm(WAIST, SHO.z, c.z))
uvs(b, shirt_uv)
shirt = finish("shirt", b, material("shirt", image(os.path.join(TEX, "sleeve.png"), 1024), rough=.92))
sol = shirt.modifiers.new("s", "SOLIDIFY"); sol.thickness = .003; sol.offset = -1

# ---------------------------------------------------------------- waistcoat
b = copy_body(); bm_cur = b; ARMH = SHO.x - .004
bmesh.ops.delete(b, geom=[f for f in b.faces if (lambda c: c.z < WAIST - .04 or c.z > NECK.z + .06 or abs(c.x) > SHO.x + .05)(f.calc_center_median())], context="FACES")
bmesh.ops.subdivide_edges(b, edges=b.edges[:], cuts=1, use_grid_fill=True)
def cut(co, no):
    bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=co, plane_no=no, clear_outer=True)
for s in (-1, 1): cut(V((s * ARMH, 0, SHO.z)), V((s, 0, .10)))
cut(V((0, NECK.y, NECK.z + .004)), V((0, -.35, 1)))
# the front opens in a V: split the front faces along two leaning lines, then drop what is between
VB = SHO.z - (.36 if C["hat"] != "kendo" else .30); SL = .20
cut(V((0, 0, WAIST - .02)), V((0, 0, -1)))
for s in (-1, 1): bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=V((s * .008, 0, VB)), plane_no=V((s, 0, -SL)).normalized())
def opened(c): return c.y < NECK.y + .012 and abs(c.x) < .008 + max(0, c.z - VB) * SL - 1e-4 or (c.y < NECK.y - .01 and abs(c.x) < .006)
bmesh.ops.delete(b, geom=[f for f in b.faces if opened(f.calc_center_median())], context="FACES")
for _ in range(6):
    ear = [f for f in b.faces if sum(e.is_boundary for e in f.edges) >= 2 and len(f.edges) <= 4 and not all(abs(v.co.x) > ARMH - .02 for v in f.verts)]
    if not ear: break
    bmesh.ops.delete(b, geom=ear, context="FACES")
smooth_v([v for v in b.verts if not v.is_boundary], 14)
for _ in range(14):
    new = {}
    for v in b.verts:
        be = [e for e in v.link_edges if e.is_boundary]
        if len(be) == 2: new[v] = (be[0].other_vert(v).co + be[1].other_vert(v).co) / 2
    for v, c in new.items(): v.co = v.co.lerp(c, .5)
b.normal_update()
for v in b.verts: v.co += v.normal * (.019 + .003 * noise.noise(v.co * 8))
uvs(b, lambda c, f: (math.atan2(c.x, -(c.y - .02)) / math.tau * .92 + .5, min(.99, max(.01, 1 - (SHO.z + .10 - c.z) / .62))))
vmat = material("vest", image(os.path.join(TEX, C["vest"] + ".png"), 1024), rough=.95); trim = material("trim", col={"kendo": "#c9983a", "kucsma": "#8a2a22"}.get(C["hat"], "#b8882e"), rough=.6, metal=.2)
edges = [[(e.verts[0].co.copy(), e.verts[1].co.copy())] for e in b.edges if e.is_boundary and e.calc_length() > 1e-5]
cord = [tuple(x[0]) for x in edges]
vest = finish("vest", b, vmat); s_ = vest.modifiers.new("s", "SOLIDIFY"); s_.thickness = .006; s_.offset = 1

def tube(pts, rad, mat, bone=None, seg=8, name="tube", kd=None):
    """a swept cord; radius may change along the way"""
    b = bmesh.new(); rings = []; up = V((0, 0, 1))
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized(); x = d.cross(up if abs(d.dot(up)) < .95 else V((1, 0, 0))).normalized(); y = d.cross(x)
        r = rad(i / (len(pts) - 1)) if callable(rad) else rad
        rings.append([b.verts.new(p + (x * math.cos(a) + y * math.sin(a)) * r) for a in (math.tau * k / seg for k in range(seg))])
    for a, c in zip(rings, rings[1:]):
        for k in range(seg): b.faces.new((a[k], a[(k + 1) % seg], c[(k + 1) % seg], c[k]))
    for r in (rings[0][::-1], rings[-1]): b.faces.new(r)
    bmesh.ops.recalc_face_normals(b, faces=b.faces[:]); return b
def balls(ps, mat, name, bone=None, sub=2):
    b = bmesh.new()
    for p, r in ps: bmesh.ops.create_icosphere(b, subdivisions=sub, radius=r, matrix=Matrix.Translation(p))
    return finish(name, b, mat, bone=bone)
def join_bm(l):
    out = bmesh.new()
    for x in l:
        me = bpy.data.meshes.new("t"); x.to_mesh(me); x.free(); out.from_mesh(me); bpy.data.meshes.remove(me)
    return out
# gold cord along every edge of the waistcoat
b = bmesh.new()
for p, q in cord:
    d = (q - p); m = d.to_track_quat("Z", "Y").to_matrix().to_4x4(); m.translation = (p + q) / 2
    bmesh.ops.create_cone(b, segments=6, radius1=.0036, radius2=.0036, depth=d.length * 1.25, matrix=m, cap_ends=False)
cordo = finish("cord", b, trim)
# buttons
SV = BVHTree.FromPolygons([v.co.copy() for v in shirt.data.vertices], [tuple(p.vertices) for p in shirt.data.polygons]); ssurf = lambda x, z: SV.ray_cast(V((x, -1, z)), V((0, 1, 0)))[:2]
sb = []
for i in range(6):
    p, nn = ssurf(0, NECK.z - .045 - i * .045)
    if p and C["hat"] != "kendo": sb.append((p + nn * .001, .0044))
if sb:
    balls(sb, material("bone", col="#cfc4ac", rough=.4), "shirtbuttons", sub=1)
bt = []
for i in range(6):
    z = VB - .005 - i * .034 + (.10 if i > 9 else 0); p, nn = surf(.026, z)
    if p: bt.append((p + nn * .029, .0068))
silver = material("silver", col="#c9c2b0", rough=.35, metal=.85)
buttons = balls(bt, silver, "buttons")
if C["hat"] == "kendo":                                             # coral beads
    red = material("beads", col="#9c1420", rough=.22); ps = []
    for k, (dz, rr) in enumerate(((.0, .0062), (-.020, .0068), (-.042, .0074))):
        for i in range(34):
            a = (i / 33 - .5) * 2.7; x = math.sin(a) * (.062 + .012 * k); zz = NECK.z + .012 + dz - (.050 + .012 * k) * math.cos(a) + .045 * (1 - math.cos(a))
            p, nn = surf(x, zz)
            if p: ps.append((p + nn * (.0135 if zz < NECK.z - .012 else .007), rr))
    balls(ps, red, "beads", sub=1)
if C["hat"] == "csikos":                                            # neckerchief
    nm = material("scarf", image(os.path.join(TEX, "kerchief.png"), 512), rough=.9); L = []
    pts = []
    for i in range(41):
        a = i / 40 * math.tau; p, nn, *_ = BV.ray_cast(V((math.sin(a) * .3, NECK.y - math.cos(a) * .3, NECK.z + .028 - .022 * math.cos(a) * 1.2)), V((-math.sin(a), math.cos(a), 0))); pts.append(p + nn * .013)
    L.append(tube(pts, lambda t: .0125 + .002 * math.sin(t * 60), nm)); fr, _ = surf(0, NECK.z - .012); fr = pts[0]
    for s in (-1, 1): L.append(tube([fr + V((s * .004, -.008, 0)), fr + V((s * .022, -.022, -.022)), fr + V((s * .036, -.024, -.052)), fr + V((s * .042, -.026, -.082))], lambda t: .012 + .006 * math.sin(t * 3) - .008 * t, nm))
    x = bmesh.new(); bmesh.ops.create_icosphere(x, subdivisions=2, radius=.0165, matrix=Matrix.Translation(fr + V((0, -.012, -.002)))); L.append(x)
    b = join_bm(L); uvs(b, lambda c, f: (c.x * 4 % 1, c.z * 4 % 1)); finish("scarf", b, nm)

# ---------------------------------------------------------------- skin: only what shows
b = copy_body()
bmesh.ops.delete(b, geom=[f for f in b.faces if (lambda c: not (c.z > NECK.z - .075 and abs(c.x) < SHO.x - .03 or arm_t(c)[0] > 1.86 and abs(c.x) > SHO.x + .1))(f.calc_center_median())], context="FACES")
sk = os.path.join(MH, "skins", C["skin"]); si = image(os.path.join(sk, next(f for f in os.listdir(sk) if "diffuse" in f)), 2048)
if K == 1:
    import numpy as np
    a = np.empty(len(si.pixels), "f"); si.pixels.foreach_get(a); a = a.reshape(-1, 4); a[:, :3] = a[:, :3] ** 1.25 * np.array([1.0, .90, .82]); si.pixels.foreach_set(a.ravel()); si.update(); si.pack()
skm = material("skin", si, rough=.58); b.verts.ensure_lookup_table(); ids = [v[b.verts.layers.int["oid"]] for v in b.verts]
skin = finish("skin", b, skm); skin.shape_key_add(name="Basis")
for u, d in delta.items():
    k = skin.shape_key_add(name=u); k.value = 0
    for i, o in enumerate(ids):
        if o in d: k.data[i].co = skin.data.vertices[i].co + d[o]
kd = KDTree(len(ids)); [kd.insert(rest[o], i) for i, o in enumerate(ids)]; kd.balance()
def take(k, mat, follow=False):
    o = parts[k]; o.name = k; o.data.materials.clear(); o.data.materials.append(mat); o.data.shade_smooth()
    if follow:
        o.shape_key_add(name="Basis")
        near = [ids[kd.find(v.co)[1]] for v in o.data.vertices]
        for u, d in delta.items():
            q = o.shape_key_add(name=u); q.value = 0
            for i, j in enumerate(near):
                if j in d: q.data[i].co = o.data.vertices[i].co + d[j]
    objs.append(o); return o
em = material("eye", image(os.path.join(MH, "eyes", "materials", ("brown_eye.png", "green_eye.png", "blue_eye.png", "brownlight_eye.png")[K]), 512), rough=.12, alpha=True); print("EYETEX", texof(parts["eyes"]))
take("eyes", em)
take("brow", material("brow", image(texof(parts["brow"]), 512, C["hcol"], .8), rough=.9, alpha=True), True)
take("lashes", material("lash", image(texof(parts["lashes"]), 512), rough=.9, alpha=True), True)
if C["hair"]: take("hair", material("hair", image(texof(parts["hair"]), 1024, C["hcol"], 1.0), rough=.62, alpha=True))

# ---------------------------------------------------------------- hair on the face: ribbons, thin enough to read as strands
def strands(name, seeds, L, w, col, comb, seg=3, lift=.25, curl=None):
    b = bmesh.new(); uv = b.loops.layers.uv.verify(); lay = b.loops.layers.color.new("Color"); c0 = lin(col)
    for p, nn, x in seeds:
        d = comb(p, x) + V([rnd.uniform(-.22, .22) for _ in range(3)]); d.normalize(); ln = L(x) * rnd.uniform(.7, 1.12); sd = nn.cross(d).normalized(); q = rnd.uniform(.55, 1.35); prev = None
        for j in range(seg + 1):
            t = j / seg; c = p - nn * .0008 + d * ln * t + nn * lift * ln * math.sin(t * 2.3); c += curl(x, t, ln) if curl else V()
            ww = w * (1 - .8 * t); a, e = b.verts.new(c - sd * ww), b.verts.new(c + sd * ww)
            if prev:
                f = b.faces.new((prev[0], prev[1], e, a))
                for l in f.loops: l[lay] = (c0[0] * q, c0[1] * q, c0[2] * q, 1)
            prev = (a, e)
    m = material(name, rough=.7); nt = m.node_tree; at = nt.nodes.new("ShaderNodeVertexColor"); at.layer_name = "Color"; nt.links.new(at.outputs[0], next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"]); m.use_backface_culling = False
    return finish(name, b, m, bone="head")
def face_ray(x, z):
    h = BV.ray_cast(V((x * 2.2, -.35, z)), V((-x * 1.2, .35 + EYE.y + .02, 0)).normalized()); return h
# lips: the profile notch between nose and chin, taken from the lips' own weights is not in this rig, so scan the profile
prof = [(z, surf(0, z)[0].y) for z in [EYE.z - .035 - i * .0008 for i in range(110)] if surf(0, z)[0]]
nose = min(prof, key=lambda q: q[1]); below = [q for q in prof if nose[0] - .05 < q[0] < nose[0] - .012]
sub = max((q for q in prof if nose[0] - .03 < q[0] < nose[0] - .004), key=lambda q: q[1]); lips = [q for q in prof if sub[0] - .032 < q[0] < sub[0] - .008]
ul = min((q for q in lips if q[0] > sub[0] - .02), key=lambda q: q[1]); MOUTH = max((q for q in prof if ul[0] - .013 < q[0] < ul[0]), key=lambda q: q[1])[0]; print("NOSE", nose, "SUBNASAL", sub, "MOUTH", MOUTH)
if C["tache"]:
    S = []
    while len(S) < 1500:
        x = rnd.uniform(-1, 1) * .027; z = (MOUTH + .0045 + rnd.random() * (sub[0] - MOUTH - .004) * (1 - (abs(x) / .029) ** 2 * .8) if K == 2 else sub[0] - .0005 - rnd.random() * .0065 * (1 - (abs(x) / .029) ** 2 * .7)) - abs(x) * .16
        h = face_ray(x, z)
        if h[0] and abs(x) > .0006: S.append((h[0], h[1], x))
    if C["tache"] == "curled":
        cb = lambda p, x: V((math.copysign(1, x) * (.35 + 26 * abs(x)), -.05 + 8 * abs(x) * .3, -.55 + abs(x) * 6)); cu = lambda x, t, ln: V((-x * .25 * t ** 3, .004 * t, .024 * (abs(x) / .027) ** 2 * t ** 2.4))
        strands("tache", S, lambda x: .010 + .85 * abs(x), .00040, C["hcol"], cb, 5, .22, cu)
    else: strands("tache", S, lambda x: (.013 if K == 2 else .0085) + .24 * abs(x), .00045, "#d6d1c7" if K == 2 else C["hcol"], lambda p, x: V((x * (26 if K == 2 else 75), -.1, -1)), 4, .34)
if C["tache"] == "beard":
    S = []
    while len(S) < 4200:
        x = rnd.uniform(-1, 1) * .078; z = MOUTH + rnd.uniform(-.075, .05); ax = abs(x); up = z - MOUTH
        if (x / .029) ** 2 + ((up + .001) / .010) ** 2 < 1 or up > .004 + max(0, ax - .036) * 1.25 + rnd.uniform(-.004, .004): continue
        a = V((x * 2.6, EYE.y - .2 + ax * 1.6, z)); h = BV.ray_cast(a, (V((x * .5, EYE.y + .09, z)) - a).normalized())
        if h[0]: S.append((h[0], h[1], x))
    strands("beard", S, lambda x: .030 - .26 * abs(x), .0008, "#d6d1c7", lambda p, x: V((x * -3, -.25, -1)), 4, .32)

# ---------------------------------------------------------------- headwear, rigid on the head
def ring_lathe(prof, seg=64, bend=None):
    b = bmesh.new(); rows = [[b.verts.new(V((r * math.sin(a), -r * math.cos(a), z)) if r > 1e-6 else V((0, 0, z))) for a in (math.tau * k / seg for k in range(seg))] for r, z in prof]
    for r0, r1 in zip(rows, rows[1:]):
        for k in range(seg): b.faces.new((r0[k], r0[(k + 1) % seg], r1[(k + 1) % seg], r1[k]))
    if bend:
        for v in b.verts: v.co = bend(v.co)
    bmesh.ops.remove_doubles(b, verts=b.verts[:], dist=1e-6); bmesh.ops.recalc_face_normals(b, faces=b.faces[:]); return b
hv = [v.co for v in body.vertices if v.co.z > EYE.z + .045 and abs(v.co.x) < .12]
if C["hair"]: hv += [v.co for v in parts["hair"].data.vertices if v.co.z > EYE.z + .06]
cy = (min(c.y for c in hv) + max(c.y for c in hv)) / 2; rx = max(abs(c.x) for c in hv) + .004; ry = (max(c.y for c in hv) - min(c.y for c in hv)) / 2 + .004; print("HATBASE", rx, ry, cy)
def seat(tilt, z, lean=0): return Matrix.Translation(V((0, cy, z))) @ Matrix.Rotation(tilt, 4, "X") @ Matrix.Rotation(lean, 4, "Y") @ Matrix.Diagonal((rx, ry, 1, 1))
if C["hat"] in ("kalap", "csikos"):
    wide = 1.78 if C["hat"] == "csikos" else 1.55; M = seat(.10, EYE.z + .058, .05 if C["hat"] == "kalap" else -.05); hh = .118 if C["hat"] == "kalap" else .105
    def bend(c):
        r = math.hypot(c.x, c.y); a = math.atan2(c.x, -c.y); k = max(0, r - 1.05)
        c.z += k * k * (.10 * math.sin(a) ** 2 * 1.6 - .02) * (1 if C["hat"] == "kalap" else 1.3) * (r > 1.05)
        if c.z > hh * .72 and C["hat"] == "kalap": c.z -= .030 * math.exp(-(c.x / .22) ** 2) * sm(hh * .72, hh, c.z); c.x *= 1 - .20 * sm(hh * .4, hh, c.z) * sm(.2, -.9, c.y)
        return c
    P = [(1.02, .002), (wide * .75, -.002), (wide - .02, .004), (wide, .008), (wide + .006, .012), (wide - .004, .0145), (wide * .75, .006), (1.10, .006), (1.06, .010)] + [(1.055 - .10 * (t / 10) ** 2, .010 + (hh - .032) * t / 10) for t in range(1, 11)] + [(.92, hh - .012), (.84, hh - .004), (.70, hh), (.45, hh + .001), (0, hh + .001)]
    felt = material("felt", col="#17140f" if C["hat"] == "kalap" else "#1c1f1c", rough=.96); b = ring_lathe(P, 72, bend); b.transform(M); finish("hat", b, felt, bone="head")
    b = ring_lathe([(1.068, .008), (1.072, .010), (1.062, .034), (1.056, .036)], 72); b.transform(M); finish("band", b, material("band", col="#7d1620" if C["hat"] == "kalap" else "#5c2f1a", rough=.55), bone="head")
    # feather or a spray of grass
    L = []; s = 1 if C["hat"] == "kalap" else -1
    for i in range(1 if s > 0 else 1):
        ctl = [V((s * .98, -.42, .018)), V((s * 1.14, -.20, .09)), V((s * 1.17, .12, .16)), V((s * 1.02, .50, .205))]
        f = bmesh.new(); N = 26; prev = None
        pt = lambda t: sum((ctl[j] * (math.comb(3, j) * t ** j * (1 - t) ** (3 - j)) for j in range(4)), V())
        for j in range(N):                                   # barbs, slightly ragged
            for sd in (-1, 1):
                t = .12 + .86 * j / N; p = pt(t); d = (pt(t + .02) - p); wd = .017 * math.sin(math.pi * min(1, t * .98 + .05)) ** .6 * rnd.uniform(.86, 1.05)
                p, q, e = (M @ p, M @ pt(min(1, t + .045)), (M @ pt(min(1, t + .09)))); dd = (e - p).normalized(); o_ = dd.cross(V((s, 0, 0))).normalized() * sd * wd
                vs = [f.verts.new(x) for x in (p, q, e + o_ * .95 + dd * .004, p + (q - p) * .6 + o_)]
                try: f.faces.new(vs)
                except ValueError: pass
        L.append(f); L.append(tube([M @ pt(t / 12) for t in range(13)], lambda t: .0016 * (1 - .7 * t), None, seg=5))
    m = material("feather", col="#d8d0bd" if s < 0 else "#355b3c", rough=.85); m.use_backface_culling = False; finish("feather", join_bm(L), m, bone="head")
if C["hat"] == "kucsma":
    M = seat(.12, EYE.z + .044); P = [(1.0, .004), (1.06, .0), (1.16, .010), (1.20, .030), (1.19, .046), (1.13, .052), (1.15, .060), (1.13, .082), (1.05, .104), (.86, .119), (.5, .126), (0, .127)]
    b = ring_lathe(P, 56); b.transform(M); b.normal_update(); fcol = "#1d1713"; S = []
    for f in b.faces:
        c = f.calc_center_median(); 
        for _ in range(max(1, int(f.calc_area() * 52000))):
            w = [rnd.random() for _ in f.verts]; tt = sum(w); p = sum((v.co * (q / tt) for v, q in zip(f.verts, w)), V()); S.append((p, f.normal.copy(), p.x))
    finish("hat", b, material("fur", col=fcol, rough=1), bone="head"); print("FUR", len(S))
    strands("furs", S, lambda x: .013, .0014, "#2c231c", lambda p, x: V((noise.noise(p * 38) * 2.2, noise.noise(p * 38 + V((9, 1, 4))) * 2.2, noise.noise(p * 38 + V((3, 7, 2))) * 2.2)), 2, .8)
if C["hat"] == "kendo":
    # the head wrapped: every point is the outermost of head and hair in its direction, smoothed, open at the face
    ctr = V((0, cy + .004, EYE.z + .012)); src = [v.co for v in body.vertices if v.co.z > NECK.z + .02 and abs(v.co.x) < .13]
    NU, NV = 72, 44; b = bmesh.new(); grid = []
    chinz = min(q[0] for q in prof if q[1] < NECK.y - .03) if prof else MOUTH - .05
    R = []
    for i in range(NV):
        ph = -1.18 + (math.pi / 2 + 1.18) * i / (NV - 1); row = []
        for j in range(NU):
            a = math.tau * j / NU; d = V((math.sin(a) * math.cos(ph), -math.cos(a) * math.cos(ph), math.sin(ph))); best = .06
            h = BV.ray_cast(ctr + d * .5, -d, .5); best = max(best, .5 - h[3]) if h[0] else best
            row.append(min(best, .150))
        R.append(row)
    for _ in range(7): R = [[(R[i][j] * 2 + R[i][j - 1] + R[i][(j + 1) % NU] + R[max(0, i - 1)][j] + R[min(NV - 1, i + 1)][j]) / 6 for j in range(NU)] for i in range(NV)]
    for i in range(NV):
        ph = -1.18 + (math.pi / 2 + 1.18) * i / (NV - 1)
        grid.append([b.verts.new(ctr + V((math.sin(a) * math.cos(ph), -math.cos(a) * math.cos(ph), math.sin(ph))) * (R[i][j] + .011 + .0035 * math.sin(ph * 26 + 5 * noise.noise(V((a * 2, ph, 1)))) * sm(.6, -.6, math.cos(a)) + .003 * noise.noise(V((a * 3, ph * 4, 3)))) ) for j, a in ((j, math.tau * j / NU) for j in range(NU))])
    for i in range(NV - 1):
        for j in range(NU): b.faces.new((grid[i][j], grid[i][(j + 1) % NU], grid[i + 1][(j + 1) % NU], grid[i + 1][j]))
    # face opening: an ellipse on the front, from the hairline to under the chin
    top_o = EYE.z + .060; bot_o = chinz - .004; cz = (top_o + bot_o) / 2; hzz = (top_o - bot_o) / 2; wx = .0665
    def opened2(c): return c.y < ctr.y + .005 and (c.x / wx) ** 2 + ((c.z - cz) / hzz) ** 2 < 1
    # bring the nearest grid points onto the ellipse so the hem is clean
    bmesh.ops.subdivide_edges(b, edges=[e for e in b.edges if e.verts[0].co.y < ctr.y and .5 < (e.verts[0].co.x / wx) ** 2 + ((e.verts[0].co.z - cz) / hzz) ** 2 < 1.8], cuts=1, use_grid_fill=True)
    bmesh.ops.delete(b, geom=[f for f in b.faces if opened2(f.calc_center_median())], context="FACES")
    for v in b.verts:
        if v.is_boundary and v.co.y < ctr.y + .02 and v.co.z > NECK.z:
            q = math.hypot(v.co.x / wx, (v.co.z - cz) / hzz)
            if .7 < q < 1.5: v.co.x /= q; v.co.z = cz + (v.co.z - cz) / q
    bmesh.ops.triangulate(b, faces=[f for f in b.faces if len(f.verts) > 4]); bm_cur = b
    for _ in range(5):
        bv = [v for v in b.verts if v.is_boundary and v.co.y < ctr.y + .02]; new = {v: sum((e.other_vert(v).co for e in v.link_edges if e.is_boundary), V()) / 2 for v in bv if sum(e.is_boundary for e in v.link_edges) == 2}
        for v, c in new.items(): v.co = v.co.lerp(c, .5)
    S = []
    for _ in range(2300):
        sd = rnd.choice((-1, 1)); a0 = rnd.uniform(.0, 1.); z = EYE.z + .046 + .040 * a0; h = face_ray(sd * .0015, z)
        if h[0]: S.append((h[0] + h[1] * .0012, h[1], sd * (.001 + a0 * .001)))
    hb = bmesh.new(); lay = hb.loops.layers.color.new("Color"); c0 = lin(C["hcol"])
    for p, nn, x in S:
        sd = math.copysign(1, x); prev = None; q = rnd.uniform(.5, 1.5); z0 = p.z; dz = rnd.uniform(.030, .040); w = rnd.uniform(.0006, .0012); lf = rnd.uniform(.0015, .0055)
        for j in range(7):
            t = j / 6; xx = sd * (.0015 + .074 * t); h = BV.ray_cast(V((xx * 1.8, -.4, z0 - dz * t ** 1.7)), (V((xx * .35, .1, z0 - dz * t ** 1.7)) - V((xx * 1.8, -.4, z0 - dz * t ** 1.7))).normalized())
            if not h[0]: break
            c = h[0] + h[1] * lf * (.4 + .6 * math.sin(min(1, t * 3) * math.pi / 2)); a, e = hb.verts.new(c + V((0, 0, w))), hb.verts.new(c - V((0, 0, w)))
            if prev:
                f = hb.faces.new((prev[0], prev[1], e, a))
                for l in f.loops: l[lay] = (c0[0] * q, c0[1] * q, c0[2] * q, 1)
            prev = (a, e)
    hm = material("parted", rough=.5); nt = hm.node_tree; at = nt.nodes.new("ShaderNodeVertexColor"); at.layer_name = "Color"; nt.links.new(at.outputs[0], next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"]); finish("parted", hb, hm, bone="head")
    kt = material("kerchief", image(os.path.join(TEX, "kerchief.png"), 1024), rough=.9); hem = [(e.verts[0].co.copy(), e.verts[1].co.copy()) for e in b.edges if e.is_boundary and e.verts[0].co.y < ctr.y + .02]
    uvs(b, lambda c, f: (c.x * 2.6 + .5, (c.z - ctr.z) * 2.6 - c.y * 1.2 + .5) if abs(f.normal.x) < .75 else (c.y * 2.6 + .5, (c.z - ctr.z) * 2.6 + .5))
    k_ = finish("kerchief", b, kt, bone="head"); q = k_.modifiers.new("s", "SOLIDIFY"); q.thickness = .004; q.offset = 1
    # knot and tails under the chin, and the point on the back
    p0 = V((0, surf(0, chinz + .004)[0].y - .012, chinz - .012)); L = []
    for s in (-1, 1):
        L.append(tube([p0 + V((s * .062, .055, .062)), p0 + V((s * .045, .022, .028)), p0 + V((s * .02, .0, .008)), p0], lambda t: .013 - .003 * t, None, seg=10))
        f = bmesh.new(); rows = []
        for i in range(10):
            t = i / 9; c = p0 + V((s * (.006 + .040 * t), -.010 - .016 * math.sin(t * 2.6), -.004 - .088 * t)); w = .007 + .022 * math.sin(min(1, t * 1.15) * math.pi * .62)
            rows.append([f.verts.new(c + V((w * (u - .5) * 2 * .9, -.006 * math.sin(u * math.pi * 3 + s) * (1 - t * .3), .012 * (abs(u - .5)) * t))) for u in (x / 8 for x in range(9))])
        for a, c in zip(rows, rows[1:]):
            for j in range(8): f.faces.new((a[j], a[j + 1], c[j + 1], c[j]))
        L.append(f)
    f = bmesh.new(); bmesh.ops.create_icosphere(f, subdivisions=3, radius=.0155, matrix=Matrix.Translation(p0) @ Matrix.Diagonal((1.1, .85, .95, 1))); L.append(f)
    b = join_bm(L); uvs(b, lambda c, f: (c.x * 2.6 + .5, c.z * 2.6)); kt2 = kt.copy(); kt2.use_backface_culling = False; o = finish("knot", b, kt2, bone="head"); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .0025

# ---------------------------------------------------------------- pose: left hand holds the fan, the right one rests on the table and can throw
for o in objs:
    for g in list(o.vertex_groups):
        if g.name not in B: o.vertex_groups.remove(g)
DROP = (EYE.z - .01) - 1.415; print("DROP", DROP)     # seated: the eyes are 1.42 m above the floor
W = lambda x, y, z: V((x, -y, z + DROP))               # game coordinates (forward, up) to rest space
bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="POSE"); PB = rig.pose.bones; up_ = lambda: bpy.context.view_layer.update()
for p in PB: p.rotation_mode = "QUATERNION"
def turn(b, q):
    """rotate a bone about its own head by q, given in armature space"""
    p = PB[b]; h = p.head.copy(); p.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ p.matrix; up_()
def aim_(b, child, to): p = PB[b]; turn(b, (PB[child].head - p.head).rotation_difference(to - p.head))
def reach(s, wrist, pole):
    S = PB["upperarm_" + s].head.copy(); a = (H("lowerarm_l") - H("upperarm_l")).length; c = (H("hand_l") - H("lowerarm_l")).length; d = wrist - S; L = min(d.length, (a + c) * .995); d.normalize(); wrist = S + d * L
    x = (a * a - c * c + L * L) / (2 * L); h = math.sqrt(max(0, a * a - x * x)); q = pole - S; q -= d * q.dot(d); E = S + d * x + q.normalized() * h
    aim_("upperarm_" + s, "lowerarm_" + s, E); aim_("lowerarm_" + s, "hand_" + s, wrist)
def hand_frame(s):
    w = PB["hand_" + s].head; i, p, m = (PB[f"{f}_01_{s}"].head for f in ("index", "pinky", "middle")); d = (m - w).normalized(); nrm = (i - w).cross(p - w); nrm = nrm if s == "l" else -nrm; nrm -= d * nrm.dot(d); return d, nrm.normalized()
def palm_sign():
    """which way the palm looks: the thumb tip hangs to that side in the relaxed hand"""
    d, nn = hand_frame("l"); return 1 if (PB["middle_03_l"].tail - PB["middle_01_l"].head).dot(nn) > 0 else -1
up_(); PS = palm_sign(); print("PALM", PS)
def orient(s, d1, n1):
    d0, n0 = hand_frame(s); n0 *= PS; n1 = (n1 - d1 * n1.dot(d1)).normalized(); A = Matrix((d0, n0, d0.cross(n0))).transposed(); Bm = Matrix((d1, n1, d1.cross(n1))).transposed(); q = (Bm @ A.transposed()).to_quaternion()
    # the forearm takes half of the twist, or the wrist looks wrung
    ax = (PB["hand_" + s].head - PB["lowerarm_" + s].head).normalized(); tw = 2 * math.atan2(V((q.x, q.y, q.z)).dot(ax), q.w); tw = (tw + math.pi) % math.tau - math.pi; turn("lowerarm_" + s, Quaternion(ax, tw * .55))
    d0, n0 = hand_frame(s); n0 *= PS; A = Matrix((d0, n0, d0.cross(n0))).transposed(); turn("hand_" + s, (Bm @ A.transposed()).to_quaternion())
def curl(s, f, angs, spread=0):
    d, nn = hand_frame(s); nn *= PS
    for i, a in enumerate(angs):
        b = f"{f}_0{i + 1}_{s}"; v = (PB[b].tail - PB[b].head).normalized(); ax = v.cross(nn).normalized() if i == 0 else ax; turn(b, Quaternion(ax, a))
    if spread: turn(f"{f}_01_{s}", Quaternion(nn, spread))
def thumb(s, angs, ax): [turn(f"thumb_0{i + 1}_{s}", Quaternion(ax, a)) for i, a in enumerate(angs)]
def pose(k):
    for p in PB: p.matrix_basis.identity()
    up_()
    for s in "lr": turn("clavicle_" + s, Quaternion(V((0, 1, 0)), (.10 if s == "l" else -.10)))
    # left hand and its fan
    reach("l", W(.075, .335, .905), W(.55, .05, .55)); orient("l", V((-.50, -.10, .82)).normalized(), V((-.35, .90, .10)))
    curl("l", "index", (.25, .55, .35)); curl("l", "middle", (.45, .75, .45)); curl("l", "ring", (.75, .9, .5)); curl("l", "pinky", (.95, .95, .5))
    d, nn = hand_frame("l"); nn *= PS; thumb("l", (.35, .25, .15), d.cross(nn).normalized() * 1)
    # right hand: on the table, or out over it with a card
    e = math.sin(math.pi * k ** .8) if k else 0; r0, r1 = V((-.235, .315, .822)), V((-.03, .60, .93)); w = r0.lerp(r1, e)
    reach("r", W(*w), W(-.60, .05, .55 + .25 * e)); orient("r", V((.42 - .3 * e, -.88, -.10 + .05 * e)).normalized(), V((.10, -.02, -1)))
    o = 1 - e * .3
    for f, a in (("index", (.22, .35, .22)), ("middle", (.26, .42, .25)), ("ring", (.32, .48, .28)), ("pinky", (.36, .5, .3))): curl("r", f, [q * o for q in a])
    turn("spine_03", Quaternion(V((1, 0, 0)), .05 + .10 * e)); turn("head", Quaternion(V((1, 0, 0)), -.10 - .05 * e))
used = [p.name for p in PB if any(p.name.startswith(q) for q in ("clavicle", "upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "spine_03"))]
def key(fr):
    for q in used: PB[q].keyframe_insert("rotation_quaternion", frame=fr)
rig.animation_data_create(); act = bpy.data.actions.new("throw"); rig.animation_data.action = act; sc.render.fps = 30
for i in range(0, 20, 1): pose(i / 19); key(i)
if "hands" in ARG:
    pose(0); rig.animation_data.action = None
    reach("l", W(.06, .30, 1.10), W(.30, .28, .0)); orient("l", V((-.38, -.12, .92)).normalized(), V((-.10, 1, .12)))
    d, nn = hand_frame("l"); nn *= PS; side = d.cross(nn).normalized(); I = PB["index_01_l"].head; side = side if (I - PB["pinky_01_l"].head).dot(side) > 0 else -side
    for f, sp in (("index", .10), ("middle", .02), ("ring", -.06), ("pinky", -.16)):
        for i, a in enumerate((.02, .10, .16)):          # nearly straight, behind the cards
            q = PB[f"{f}_0{i + 1}_l"]; turn(q.name, (q.tail - q.head).rotation_difference(d + side * sp + nn * a))
    mid = PB["middle_01_l"].head.copy(); T0_ = PB["thumb_01_l"].head.copy()
    for b, to in (("thumb_01_l", mid + side * .040 + nn * .046 - d * .030), ("thumb_02_l", mid + side * .030 + nn * .050 + d * .008), ("thumb_03_l", mid + side * .012 + nn * .046 + d * .040)): q = PB[b]; turn(b, (q.tail - q.head).rotation_difference(to - q.head))
    up_()
    HF = dict(z=nn.copy(), o=PB["middle_01_l"].head + nn * .031, t=PB["thumb_03_l"].tail.copy()); print("THUMB", round((HF["t"] - HF["o"]).dot(nn), 3))
sc.frame_start, sc.frame_end = 0, 19; sc.frame_set(0) if "hands" not in ARG else None; up_()
bpy.ops.object.mode_set(mode="OBJECT"); rig.location.z = -DROP; up_(); print("HANDL", [round(x, 3) for x in (rig.matrix_world @ PB["hand_l"].head)], [round(x, 3) for x in (rig.matrix_world @ PB["middle_02_l"].head)], "thumb", [round(x, 3) for x in (rig.matrix_world @ PB["thumb_03_l"].tail)])
for o in list(bpy.data.objects):
    if o.type == "MESH" and o not in objs: bpy.data.objects.remove(o)
print("TRIS", {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs})

if "hands" in sys.argv:                                 # my own hand: the same grip, cut off at the forearm, in the space of the fan
    dz = V((0, 0, -DROP)); fz = HF["z"].normalized(); fy = V((0, 0, 1)); fy = (fy - fz * fy.dot(fz)).normalized(); fx = fy.cross(fz); F = Matrix((fx, fy, fz)).transposed().to_4x4(); F.translation = HF["o"] + dz; Fi = F.inverted(); dg = bpy.context.evaluated_depsgraph_get(); keep = []
    for o in [q for q in objs if q.name in ("skin", "shirt")]:
        ev = o.evaluated_get(dg); me = bpy.data.meshes.new_from_object(ev); names = [g.name for g in o.vertex_groups]; me.transform(Fi @ o.matrix_world); bm = bmesh.new(); bm.from_mesh(me); dl = bm.verts.layers.deform.active; bad = []
        for v in bm.verts:
            g = max(v[dl].items(), key=lambda t: t[1], default=(0, 0))[0]; n = names[g] if names else ""
            if not (n.endswith("_l") and n.split("_")[0] in ("hand", "lowerarm", "thumb", "index", "middle", "ring", "pinky")): bad.append(v)
        bmesh.ops.delete(bm, geom=bad, context="VERTS"); bm.verts.layers.deform.remove(dl); bm.to_mesh(me); bm.free(); q = bpy.data.objects.new("own_" + o.name, me); sc.collection.objects.link(q); q.matrix_world = Matrix.Rotation(math.pi / 2, 4, "X"); keep.append(q); print("OWN", q.name, len(me.polygons), [round(c, 3) for c in me.vertices[0].co])
    for m in {m for q in keep for m in q.data.materials}:
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image and n.image.size[0] > 1024: n.image.scale(1024, 1024)
    if RENDER:                                          # as I see it, with one card
        for o in objs: o.hide_render = True
        c = bpy.data.meshes.new("card"); c.from_pydata([(x, y, 0) for x, y in ((-.05, -.05), (.05, -.05), (.05, .12), (-.05, .12))], [], [(0, 1, 2, 3)]); c = bpy.data.objects.new("card", c); sc.collection.objects.link(c); c.matrix_world = Matrix.Rotation(math.pi / 2, 4, "X"); cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.location = (0, -.6, .02); cam.rotation_euler = (math.pi / 2, 0, 0); cam.data.lens = 40
        sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "TEXTURE"; sc.render.resolution_x = sc.render.resolution_y = 600; sc.render.image_settings.file_format = "JPEG"; sc.render.filepath = os.path.join(HERE, "snaps", "hand.jpg"); bpy.ops.render.render(write_still=True); bpy.data.objects.remove(c)
    bpy.ops.object.select_all(action="DESELECT"); [q.select_set(True) for q in keep]; bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "hand.glb"), use_selection=True, export_animations=False, export_morph=False, export_skins=False, export_image_format="WEBP", export_image_quality=82, export_yup=True); print("SIZE", os.path.getsize(os.path.join(OUT, "hand.glb")) // 1024); sys.exit(0)
if RENDER:
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.32, .25, .19, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .9
    def area(p, e, s, c): l = bpy.data.lights.new("a", "AREA"); l.energy = e; l.size = s; l.color = c; o = bpy.data.objects.new("a", l); o.location = p; o.rotation_euler = (V((0, -.1, 1.25)) - V(p)).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(o)
    area((.5, -1.3, 2.5), 38, .5, (1, .86, .68)); area((1.6, -.2, 1.7), 14, .8, (1, .62, .38))
    sc.render.engine = "CYCLES"; sc.cycles.samples = 40; sc.cycles.use_denoising = True
    try:
        p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "OPTIX"; p.get_devices(); [setattr(d, "use", d.type == "OPTIX") for d in p.devices]; sc.cycles.device = "GPU"
    except Exception as e: print("CPU", e)
    sc.view_settings.view_transform = "AgX"; os.makedirs(os.path.join(HERE, "snaps"), exist_ok=True)
    for nm, loc, at, lens, res in (("a", (0, -1.75, 1.62), (0, -.05, 1.18), 46, (760, 860)), ("b", (.42, -.95, 1.5), (0, -.05, 1.40), 62, (640, 760))):
        cam.location = loc; cam.rotation_euler = (V(at) - V(loc)).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = lens; sc.render.resolution_x, sc.render.resolution_y = res; sc.render.image_settings.file_format = "JPEG"; sc.render.filepath = os.path.join(HERE, "snaps", f"p{K}{nm}.jpg"); bpy.ops.render.render(write_still=True)
else:
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in objs + [rig]]
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, f"person{K}.glb"), use_selection=True, export_apply=False, export_animations=True, export_image_format="WEBP", export_image_quality=82, export_morph=True, export_morph_normal=False, export_skins=True, export_def_bones=False, export_yup=True, export_optimize_animation_size=True, export_force_sampling=True)
    print("SIZE", os.path.getsize(os.path.join(OUT, f"person{K}.glb")) // 1024)
