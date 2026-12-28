# run by room.py: unwraps by how large things look from the chair, bakes the light, writes room.glb + pictures
import time
T0 = time.time(); SIZE = int(ARG[1]) if len(ARG) > 1 else 4096; SAMP = int(ARG[2]) if len(ARG) > 2 else 96
def activate(o): bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
def apply_all(l):
    dg = bpy.context.evaluated_depsgraph_get()
    for o in l: me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me
def export(name, l, **kw):
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in l]; bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), use_selection=True, export_apply=False, export_animations=False, export_yup=True, export_lights=False, **kw); print("SIZE", name, os.path.getsize(os.path.join(OUT, name + ".glb")) // 1024)
def join(l, name):
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in l]; bpy.context.view_layer.objects.active = l[0]; bpy.ops.object.join(); l[0].name = name; return l[0]
if MODE == "props":
    for k in ("palinka", "pogacsa"):
        apply_all(GROUP[k])
        for o in GROUP[k]:
            for m in o.data.materials:
                for n in list(m.node_tree.nodes):
                    if n.type in ("TEX_NOISE", "BUMP"): m.node_tree.nodes.remove(n)
        e = bpy.data.objects.new(k, None); sc.collection.objects.link(e); [setattr(o, "parent", e) for o in GROUP[k]]; GROUP[k].append(e)
    export("props", GROUP["palinka"] + GROUP["pogacsa"], export_image_format="WEBP", export_image_quality=80)
    # what the room looks like from the table: it lights the people and the cards
    lamp.visible_camera = False                                 # the game has this lamp itself, because it throws the shadows
    for o in GROUP["palinka"] + GROUP["pogacsa"]: o.hide_render = True
    c2 = bpy.data.cameras.new("env"); c2.type = "PANO"
    try: c2.panorama_type = "EQUIRECTANGULAR"
    except Exception: c2.cycles.panorama_type = "EQUIRECTANGULAR"
    co = bpy.data.objects.new("env", c2); sc.collection.objects.link(co); co.location = (0, .35, 1.30); co.rotation_euler = (math.pi / 2, 0, -math.pi / 2); sc.camera = co
    sc.render.resolution_x, sc.render.resolution_y = 512, 256; cy.samples = 256; sc.render.image_settings.file_format = "HDR"; sc.render.filepath = os.path.join(OUT, "env.hdr"); bpy.ops.render.render(write_still=True); print("SIZE env", os.path.getsize(os.path.join(OUT, "env.hdr")) // 1024)
else:
    sets = {"room": (GROUP["room"], SIZE // 2 if False else SIZE), "deco": (GROUP["deco"], SIZE), "table": (GROUP["table"], SIZE)}; made = {}
    apply_all([o for l, _ in sets.values() for o in l]); eyes = [EYE + V(q) for q in ((0, 0, 0), (-.12, 0, .05), (.12, 0, -.05), (0, -.3, .2))]
    # every surface must look at the player, or its dark back gets baked
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); turned = 0
    for l, _ in sets.values():
        for o in l:
            M = o.matrix_world; N = M.to_3x3().inverted().transposed(); away = []; ok = 0
            for p in o.data.polygons:
                c = M @ p.center; d = c - EYE; f = (N @ p.normal).dot(d) > 0; L = d.length
                if len(o.data.polygons) > 6000 and p.index % 7 and not f: continue
                h = sc.ray_cast(dg, EYE, d / L, distance=L - 2e-4)
                if h[0]: continue
                if f: away.append(p.index)
                else: ok += 1
            if not away: continue
            turned += 1; bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); bmesh.ops.reverse_faces(bm, faces=bm.faces[:] if len(away) > ok else [bm.faces[i] for i in away]); bm.to_mesh(o.data); bm.free()
    print("TURNED", turned, round(time.time() - T0))
    for name, (l, size) in sets.items():
        for o in l:                                             # unwrap piece by piece, then scale the islands by their size on the screen
            me = o.data
            if "UVMap" not in me.uv_layers: me.uv_layers.new(name="UVMap")
            u = me.uv_layers.new(name="bake"); me.uv_layers.active = u; activate(o); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
            if o.name.startswith(("back", "left", "right", "view", "cloth")): bpy.ops.uv.reset(); bpy.ops.uv.smart_project(angle_limit=math.radians(89), island_margin=0) if not o.name.startswith("cloth") else bpy.ops.uv.unwrap(method="CONFORMAL")
            else: bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0)
            bpy.ops.object.mode_set(mode="OBJECT"); M = o.matrix_world; d2 = min((M @ v.co - EYE).length_squared for v in list(me.vertices)[:: max(1, len(me.vertices) // 200)]); uvl = me.uv_layers["bake"].data; wa = ua = 0
            for p in me.polygons:
                q = [uvl[i].uv for i in p.loop_indices]; ua += abs(sum(q[i - 1].cross(q[i]) for i in range(len(q)))) / 2; c = [M @ me.vertices[i].co for i in p.vertices]; wa += sum(((c[i] - c[0]).cross(c[i + 1] - c[0])).length for i in range(1, len(c) - 1)) / 2
            k = math.sqrt(wa / max(ua, 1e-9) / max(d2, .5)) * .1; [setattr(x, "uv", x.uv * k) for x in uvl]
        o = join(l, name); made[name] = o; me = o.data; me.uv_layers.active = me.uv_layers["bake"]; me.uv_layers["bake"].active_render = False; M = o.matrix_world; N = M.to_3x3().inverted().transposed(); uvl = me.uv_layers["bake"].data; at = me.attributes.new("seen", "BOOLEAN", "FACE")
        # faces that nobody can see get no room in the picture
        for p in me.polygons:
            c = M @ p.center; nn = (N @ p.normal).normalized(); s = any(nn.dot((e - c).normalized()) > -.12 for e in eyes) and c.y > -1.35 and c.z > -.03; at.data[p.index].value = s; p.select = s
            if not s:
                for i in p.loop_indices: uvl[i].uv = (0, 0)
        for x in me.edges: x.select = False
        activate(o); sc.tool_settings.mesh_select_mode = (False, False, True); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=1.6 / size, shape_method="CONVEX"); bpy.ops.object.mode_set(mode="OBJECT"); print("PACK", name, round(time.time() - T0))
    sc.render.bake.view_from = "ACTIVE_CAMERA"; sc.render.bake.margin = 6; sc.render.bake.margin_type = "EXTEND"; cy.samples = SAMP; cy.use_denoising = False; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .02
    s_ = sc.render.image_settings
    for name, o in made.items():
        size = sets[name][1]; im = bpy.data.images.new("b_" + name, size, size, float_buffer=True); im.colorspace_settings.name = "Linear Rec.709"
        for m in o.data.materials: t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = im; uvn = m.node_tree.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "bake"; m.node_tree.links.new(uvn.outputs[0], t.inputs[0]); m.node_tree.nodes.active = t
        activate(o); bpy.ops.object.bake(type="COMBINED", use_clear=True, uv_layer="bake"); a = np.empty(size * size * 4, "f"); im.pixels.foreach_get(a); np.save(os.path.join(SN, name + "_light.npy"), a.reshape(size, size, 4)[..., :3].astype("f2")); print("BAKED", name, round(time.time() - T0))
        cy.samples = 1; sc.render.bake.use_pass_direct = sc.render.bake.use_pass_indirect = False; sc.render.bake.use_pass_color = True; cy.samples = 8; bpy.ops.object.bake(type="DIFFUSE", use_clear=True, uv_layer="bake"); im.pixels.foreach_get(a); np.save(os.path.join(SN, name + "_color.npy"), a.reshape(size, size, 4)[..., :3].astype("f2")); sc.render.bake.use_pass_direct = sc.render.bake.use_pass_indirect = True; cy.samples = SAMP
    for name, o in made.items():                                # geometry only; the game puts the pictures on
        bm = bmesh.new(); bm.from_mesh(o.data); sl = bm.faces.layers.bool.get("seen"); bmesh.ops.delete(bm, geom=[f for f in bm.faces if not f[sl]], context="FACES"); lay = bm.loops.layers.uv["UVMap"]; bm.loops.layers.uv.remove(lay); bm.to_mesh(o.data); bm.free()
        for f in o.data.polygons: f.material_index = 0
        o.data.materials.clear(); o.data.materials.append(bpy.data.materials.new(name))
        for a_ in [x.name for x in o.data.attributes if x.name in ("tone", "seen")]: o.data.attributes.remove(o.data.attributes[a_])
        print("TRIS", name, sum(len(p.vertices) - 2 for p in o.data.polygons))
    export("room", list(made.values()), export_normals=False, export_materials="PLACEHOLDER"); print("DONE", round(time.time() - T0))
