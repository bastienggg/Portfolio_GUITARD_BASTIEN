"""
Génère les planètes cartoon et le soleil du portfolio (Blender 4.2+).

Dans Blender : onglet Scripting > ouvrir ce fichier > Exécuter.
Chaque modèle est construit dans sa propre scène puis exporté dans
public/projects/planetes/<nom>.glb. Rayon de la planète = 1.

Propriétés lues par le site (GlbModel.tsx) :
  planetRadius  sur la racine : rayon de référence pour la mise à l'échelle
  spin          rotation continue autour de l'axe vertical local (rad/s)
  billboard     reste face à la caméra (couronne du soleil)
  bob           petite oscillation verticale (amplitude)
"""
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

try:
    ROOT = REPO  # fourni par l'appelant
except NameError:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "public/projects")
OUT = os.path.join(SRC, "planetes")

INK, WHITE, CREAM = "#26222E", "#FFFDF7", "#F6EEDC"


# ---------------------------------------------------------------- Outils
def lin(hexa):
    v = [int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in v) + (1,)


def material():
    m = bpy.data.materials.get("Toon")
    if not m:
        m = bpy.data.materials.new("Toon")
        m.use_nodes = True
        n = m.node_tree
        a = n.nodes.new("ShaderNodeVertexColor")
        a.layer_name = "Color"
        b = next(x for x in n.nodes if x.type == "BSDF_PRINCIPLED")
        b.inputs["Roughness"].default_value = 1
        n.links.new(a.outputs["Color"], b.inputs["Base Color"])
    return m


def T(x=0, y=0, z=0):
    return Matrix.Translation((x, y, z))


def R(x=0, y=0, z=0):
    return Euler([math.radians(a) for a in (x, y, z)]).to_matrix().to_4x4()


def S(x, y=None, z=None):
    y = x if y is None else y
    z = x if z is None else z
    return Matrix.Diagonal((x, y, z, 1))


class Kit:
    """Accumule des pièces colorées, puis les fusionne en un seul maillage."""

    def __init__(self, scene):
        self.scene, self.parts = scene, []

    def _add(self, bm, color, m, bevel=0, seg=2, smooth=True):
        me = bpy.data.meshes.new("p")
        bm.normal_update()
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("p", me)
        self.scene.collection.objects.link(ob)
        for p in me.polygons:
            p.use_smooth = smooth
        if bevel:
            b = ob.modifiers.new("b", "BEVEL")
            b.width, b.segments, b.limit_method, b.angle_limit = bevel, seg, "ANGLE", .6
            b.harden_normals = True
            dg = bpy.context.evaluated_depsgraph_get()
            me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
            ob.modifiers.clear()
            ob.data = me2
            bpy.data.meshes.remove(me)
            me = me2
        ca = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
        ca.data.foreach_set("color", list(lin(color)) * len(me.vertices))
        me.materials.clear()
        me.materials.append(material())
        me.transform(m)
        if m.determinant() < 0:
            me.flip_normals()
        self.parts.append(ob)
        return self

    def box(self, c, size, m=Matrix(), bevel=.012, seg=2):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        return self._add(bm, c, m, bevel, seg)

    def ball(self, c, r, m=Matrix(), sub=2):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
        return self._add(bm, c, m)

    def cyl(self, c, r, h, m=Matrix(), r2=None, seg=20, bevel=.008):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r,
                              radius2=r if r2 is None else r2, depth=h)
        return self._add(bm, c, m, bevel)

    def lathe(self, c, prof, m=Matrix(), seg=20):
        bm = bmesh.new()
        rows = [[bm.verts.new((r * math.cos(t), r * math.sin(t), z)) for t in
                 (k / seg * math.tau for k in range(seg))] for r, z in prof]
        for a, b in zip(rows, rows[1:]):
            for k in range(seg):
                bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self._add(bm, c, m)

    def torus(self, c, r, t, m=Matrix(), arc=1.0, seg=28, sec=10):
        bm = bmesh.new()
        n = seg if arc == 1 else seg + 1
        rows = []
        for k in range(n):
            a = k / seg * math.tau * arc
            d = Vector((math.cos(a), math.sin(a), 0))
            rows.append([bm.verts.new(d * (r + t * math.cos(b)) + Vector((0, 0, t * math.sin(b))))
                         for b in (j / sec * math.tau for j in range(sec))])
        for k in range(seg):
            a, b = rows[k], rows[(k + 1) % n]
            for j in range(sec):
                bm.faces.new((a[j], b[j], b[(j + 1) % sec], a[(j + 1) % sec]))
        if arc != 1:
            bm.faces.new(rows[0])
            bm.faces.new(rows[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self._add(bm, c, m)

    def poly(self, c, pts, h, m=Matrix(), bevel=.01):
        """Polygone 2D (plan XY) extrudé sur h, centré en Z."""
        bm = bmesh.new()
        f = bm.faces.new([bm.verts.new((x, y, -h / 2)) for x, y in pts])
        e = bmesh.ops.extrude_face_region(bm, geom=[f])
        bmesh.ops.translate(bm, vec=(0, 0, h), verts=[v for v in e["geom"] if isinstance(v, bmesh.types.BMVert)])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self._add(bm, c, m, bevel)

    def move(self, m, since=0):
        for o in self.parts[since:]:
            o.data.transform(m)
        return self

    def join(self, name, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), **props):
        vl = self.scene.view_layers[0]
        for o in vl.objects:
            o.select_set(False)
        for o in self.parts:
            o.select_set(True)
        vl.objects.active = self.parts[0]
        if len(self.parts) > 1:
            bpy.ops.object.join()
        ob = vl.objects.active
        ob.name = ob.data.name = name
        ob.parent = parent
        ob.location = loc
        ob.rotation_euler = [math.radians(a) for a in rot]
        for k, v in props.items():
            ob[k] = v
        self.parts = []
        return ob


def direction(lat, lon):
    a, b = math.radians(lat), math.radians(lon)
    return Vector((math.cos(a) * math.cos(b), math.cos(a) * math.sin(b), math.sin(a)))


def on_ground(lat, lon, turn=0, h=1.055):
    """Repère posé sur le sol : Z = vers l'extérieur, -Y = vers le sud."""
    n = direction(lat, lon)
    x = Vector((0, 0, 1)).cross(n).normalized()
    y = n.cross(x)
    m = Matrix((x, y, n)).transposed().to_4x4()
    return T(*(n * h)) @ m @ R(0, 0, turn)


def new_scene(name):
    old = bpy.data.scenes.get(name)
    sc = bpy.data.scenes.new(name + "_tmp")
    bpy.context.window.scene = sc
    if old:
        for o in list(old.collection.all_objects):
            bpy.data.objects.remove(o)
        bpy.data.scenes.remove(old)
    sc.name = name
    root = bpy.data.objects.new(name, None)
    sc.collection.objects.link(root)
    root["planetRadius"] = 1.0
    return sc, root


def old_continents(sc, path):
    """Reprend les continents (2e maillage) d'une ancienne planète low-poly."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, path))
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    me = sorted((o for o in new if o.type == "MESH"), key=lambda o: o.name)[1]
    tree = BVHTree.FromPolygons([me.matrix_world @ v.co for v in me.data.vertices],
                                [tuple(p.vertices) for p in me.data.polygons])
    for o in new:
        bpy.data.objects.remove(o)
    return tree


def planet(sc, root, src, ocean, coast, land, pads=(), clear=()):
    """Océan lisse + deux coques (rivage, terre) dont l'intersection dessine les côtes."""
    tree = old_continents(sc, src)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1)
    bm.verts.ensure_lookup_table()
    dirs = [v.co.normalized() for v in bm.verts]
    near = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()

    def raw(d):
        for lat, lon, a in pads:
            if d.angle(direction(lat, lon)) < math.radians(a):
                return 1.0
        for lat, lon, a in clear:
            if d.angle(direction(lat, lon)) < math.radians(a):
                return 0.0
        hit = tree.ray_cast(d * 3, -d)[0]
        return 1.0 if hit and hit.length > .9 and hit.dot(d) > 0 else 0.0

    m = [raw(d) for d in dirs]
    for _ in range(16):
        m = [(m[i] + sum(m[j] for j in near[i])) / (1 + len(near[i])) for i in range(len(m))]

    def smooth(a, b, x):
        t = max(0, min(1, (x - a) / (b - a)))
        return t * t * (3 - 2 * t)

    k = Kit(sc)
    k.ball(ocean, 1, sub=5)
    for color, base, amp, a, b in ((coast, .965, .055, .12, .42), (land, .965, .092, .32, .74)):
        r = [base + amp * smooth(a, b, x) for x in m]
        keep = [f for f in faces if max(r[i] for i in f) > .985]
        idx = {}
        b2 = bmesh.new()
        for f in keep:
            for i in f:
                if i not in idx:
                    idx[i] = b2.verts.new(dirs[i] * r[i])
        for f in keep:
            b2.faces.new([idx[i] for i in f])
        # Les plateaux n'ont pas besoin d'autant de triangles que les côtes
        k._add(b2, color, Matrix())
        ob = k.parts[-1]
        d = ob.modifiers.new("d", "DECIMATE")
        d.ratio = .3
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        ob.modifiers.clear()
        ob.data = me
    return k.join("planete", root)


def orbit(sc, root, name, tilt=(0, 0, 0), spin=.3):
    p = bpy.data.objects.new("orbite_" + name, None)
    sc.collection.objects.link(p)
    p.parent = root
    p.empty_display_size = .2
    p.rotation_euler = [math.radians(a) for a in tilt]
    p["spin"] = spin
    return p


def at(radius, deg, z=0):
    a = math.radians(deg)
    return (radius * math.cos(a), radius * math.sin(a), z)


def cloud(sc, root, i, lat, lon, spin, scale=1, color=WHITE, r=1.3):
    p = orbit(sc, root, f"nuage{i}", (0, 0, 0), spin)
    k = Kit(sc)
    for x, y, z, s in ((-.17, 0, -.01, .09), (-.05, .02, .05, .13), (.09, -.01, .03, .11), (.2, 0, -.02, .075), (.02, -.07, -.02, .09)):
        k.ball(color, s, T(x, y, z) @ S(1, .8, .85))
    k.move(on_ground(lat, lon, 0, r) @ S(scale))
    k.join(f"nuage{i}", p, bob=.02)


def tree(k, c, m, trunk="#7A4B32"):
    k.cyl(trunk, .012, .07, m @ T(0, 0, .02), seg=8, bevel=0)
    k.ball(c, .05, m @ T(0, 0, .085))
    k.ball(c, .034, m @ T(.03, .012, .062))


def star(r1, r2, n=5):
    return [((r1 if i % 2 == 0 else r2) * math.sin(i * math.pi / n), (r1 if i % 2 == 0 else r2) * math.cos(i * math.pi / n)) for i in range(2 * n)]


def rocket(k, body, accent, s=1):
    a = len(k.parts)
    k.lathe(body, [(0, -.16), (.055, -.16), (.075, -.08), (.078, 0), (.066, .08), (.05, .12)])
    k.lathe(accent, [(.0505, .118), (.03, .165), (.012, .19), (0, .195)])
    k.torus(accent, .076, .009, T(0, 0, -.07))
    k.torus(accent, .034, .009, T(0, -.072, .03) @ R(84, 0, 0), seg=18, sec=8)
    k.ball("#8FD3F4", .031, T(0, -.07, .03) @ S(1, .4, 1))
    for i in range(3):
        k.poly(accent, [(.06, -.05), (.135, -.15), (.135, -.205), (.055, -.15)], .02, R(0, 0, 90 + 120 * i) @ R(90, 0, 0), .006)
    k.lathe("#F9A825", [(0, -.29), (.02, -.25), (.036, -.2), (.03, -.165), (0, -.16)])
    k.lathe("#FFE28A", [(0, -.33), (.008, -.3), (.012, -.27), (0, -.25)])
    return k.move(S(s), a)


def export(sc, name):
    bpy.context.window.scene = sc
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB",
                              use_active_scene=True, export_extras=True, export_animations=False,
                              export_vertex_color="MATERIAL", export_texcoords=False, export_yup=True)


# ---------------------------------------------------------------- Polictic's
def polictics():
    """Continents de Dot TXT en violet, hémicycle, palais ; cartes, booster et jetons en orbite."""
    sc, root = new_scene("polictics")
    V, D, G = "#6B3FD6", "#41219A", "#E8AE3C"
    planet(sc, root, "dottxt2.glb", "#DCD2F7", "#B49AF0", V, pads=[(52, -90, 34), (14, 70, 26), (-8, -170, 20)])

    k = Kit(sc)
    # Hémicycle : gradins + sièges colorés de gauche à droite, comme dans le jeu
    seats = ["#8E1B3A", "#E0405E", "#2F9E62", "#F0A31E", "#2F7DE0", "#2A2C78", "#75678F"]
    k.cyl(CREAM, .36, .1, T(0, 0, .0), seg=40)
    rnd = random.Random(4)
    for row in range(4):
        r = .13 + row * .06
        z = .055 + row * .035
        pts = [(math.cos(math.radians(a)) * (r + .031), math.sin(math.radians(a)) * (r + .031)) for a in range(-4, 185, 8)]
        pts += [(math.cos(math.radians(a)) * (r - .03), math.sin(math.radians(a)) * (r - .03)) for a in range(184, -5, -8)]
        k.poly(["#EFE6D2", CREAM][row % 2], pts, .04 + row * .035, T(0, 0, .04 + z / 2 - .01), .005)
        n = 6 + row * 3
        for i in range(n):
            a = math.pi * (1 - (i + .5) / n)
            c = seats[min(6, int((i + .5) / n * 7))]
            if rnd.random() < .16:
                c = "#D8D1EA"
            k.ball(c, .0225, T(math.cos(a) * r, math.sin(a) * r, .062 + z + row * .0175 - .012), sub=2)
    k.box(D, (.12, .05, .09), T(0, -.04, .09))
    k.box(G, (.14, .06, .02), T(0, -.04, .14), bevel=.006)
    k.cyl(INK, .004, .05, T(.03, -.04, .17), seg=6, bevel=0).ball(INK, .01, T(.03, -.04, .2), sub=1)
    k.move(on_ground(52, -90, 0, 1.05))

    # Palais à colonnes
    a = len(k.parts)
    for i in range(3):
        k.box(CREAM, (.46 - i * .04, .3 - i * .04, .035), T(0, 0, .01 + i * .03), bevel=.006)
    k.box("#E9DDC2", (.3, .16, .17), T(0, .03, .17), bevel=.005)
    for i in range(6):
        k.cyl(WHITE, .017, .17, T(-.15 + i * .06, -.08, .17), seg=12, bevel=.003)
    k.box(CREAM, (.38, .24, .035), T(0, 0, .27), bevel=.006)
    k.poly(WHITE, [(-.2, 0), (.2, 0), (0, .1)], .24, T(0, 0, .285) @ R(90, 0, 0), .006)
    k.poly(G, star(.03, .013), .02, T(0, -.125, .32) @ R(90, 0, 0), .002)
    k.cyl(INK, .005, .16, T(0, 0, .45), seg=8, bevel=0)
    k.poly(D, [(0, 0), (.12, -.035), (0, -.075)], .012, T(.003, 0, .525) @ R(90, 0, 0), .003)
    k.move(on_ground(14, 70, 0, 1.05), a)

    # Urne de vote
    a = len(k.parts)
    k.box("#BFE3F5", (.17, .13, .15), T(0, 0, .09))
    k.box(D, (.19, .15, .025), T(0, 0, .175), bevel=.006)
    k.box(INK, (.09, .014, .008), T(0, 0, .188), bevel=.002)
    k.box(WHITE, (.075, .008, .1), T(0, 0, .22) @ R(0, 10, 0), bevel=.002)
    k.move(on_ground(-8, -170, 20, 1.045), a)
    for lat, lon in ((36, -40), (28, -128), (30, 42), (24, 100), (-2, 88), (8, 48), (-20, -158), (8, -178), (70, 80), (74, 20)):
        tree(k, "#9C7BF0" if lat % 4 else "#F3A6C8", on_ground(lat, lon, lat * 7, 1.03))
    k.join("decor", root)

    def card(k, frame, bg, skin, hair, pill):
        k.box(frame, (.25, .03, .35), bevel=.014)
        for s in (-1, 1):
            k.box(WHITE, (.212, .012, .312), T(0, s * .013, 0), bevel=.005)
        k.box(bg, (.19, .01, .175), T(0, -.02, .055), bevel=.004)
        k.ball(hair, .047, T(0, -.024, .078) @ S(1, .3, 1.05))
        k.ball(skin, .038, T(0, -.031, .068) @ S(1, .35, 1.12))
        k.lathe(INK, [(0, 0), (.075, 0), (.06, .035), (.025, .05), (0, .052)], T(0, -.025, -.03) @ S(1, .2, 1))
        k.box(INK, (.13, .01, .02), T(-.025, -.018, -.06), bevel=.003)
        k.box("#CFC7DE", (.17, .01, .01), T(0, -.018, -.088), bevel=.002)
        k.box(pill, (.06, .01, .022), T(-.06, -.018, -.123), bevel=.004)
        k.poly(frame, star(.05, .022), .01, T(0, .021, 0) @ R(90, 0, 0), .002)
        return k

    p = orbit(sc, root, "cartes", (18, -10, 0), .32)
    for i, c in enumerate([("#8A4DE8", "#CDBEF0", "#F2C6A0", "#5B3A29", "#F0A31E"),
                           (G, "#F7DFA6", "#C98B62", "#26222E", "#E0405E"),
                           ("#2FA7A0", "#BFE8E4", "#F6D3B5", "#C9C3CF", "#2F7DE0")]):
        card(Kit(sc), *c).join(f"carte{i}", p, at(1.62, i * 120), (10, 8, i * 120 + 60), spin=.7, bob=.05)

    p = orbit(sc, root, "booster", (-24, 14, 0), -.24)
    k = Kit(sc)
    K1, K2 = "#DDA75F", "#F0CB92"
    k.box(K1, (.34, .05, .36), bevel=.012)
    k.poly(K2, [(-.165, .175), (.165, .175), (0, .02)], .012, T(0, -.028, 0) @ R(90, 0, 0), .003)
    k.poly(K2, [(-.165, .175), (.165, .175), (0, .02)], .012, T(0, .028, 0) @ R(90, 0, 0), .003)
    for y in (-1, 1):
        k.cyl(CREAM, .062, .014, T(0, y * .036, .03) @ R(90, 0, 0), seg=24, bevel=.003)
        k.cyl(V, .05, .018, T(0, y * .038, .03) @ R(90, 0, 0), seg=24, bevel=.003)
        k.poly(CREAM, star(.034, .015), .024, T(0, y * .038, .03) @ R(90, 0, 0), .002)
    k.box("#8A4DE8", (.2, .02, .12), T(.03, 0, .2) @ R(0, 9, 0), bevel=.006)
    k.box(G, (.2, .015, .12), T(-.04, .012, .19) @ R(0, -10, 0), bevel=.006)
    k.join("booster", p, at(1.6, 200), (0, 10, 20), spin=.6, bob=.05)
    for i, d in enumerate((20, 48, 330)):
        k = Kit(sc)
        k.cyl(G, .06, .022, R(90, 0, 0), seg=24, bevel=.006)
        k.torus("#B97A1E", .043, .006, T(0, -.011, 0) @ R(90, 0, 0), seg=20, sec=6)
        k.torus("#B97A1E", .043, .006, T(0, .011, 0) @ R(90, 0, 0), seg=20, sec=6)
        k.join(f"jeton{i}", p, at(1.5 + .1 * (i % 2), d, .05 * i), spin=2.2, bob=.04)
    cloud(sc, root, 1, 24, 10, .1)
    cloud(sc, root, 2, -22, 140, .14, .85)
    cloud(sc, root, 3, 4, -110, .08, .75)
    export(sc, "polictics")


# ---------------------------------------------------------------- Trois Fois Rien
def trois_fois_rien():
    """Scène, projecteurs et tables d'exposition en bois ; trois « o » du logo et une fusée."""
    sc, root = new_scene("trois-fois-rien")
    Y, RED, WOOD, WOOD2 = "#F7D038", "#E0483B", "#C98A4B", "#A56A35"
    planet(sc, root, "troisfoisrien/tfr.glb", "#3F7FE8", "#8FC1FF", Y, pads=[(50, -90, 33), (12, 50, 24), (6, 165, 26)])
    k = Kit(sc)
    # Scène de théâtre
    k.cyl(WOOD, .33, .09, T(0, 0, .02), seg=36)
    k.cyl("#E3AE6E", .3, .02, T(0, 0, .072), seg=36, bevel=.004)
    for s in (-1, 1):
        k.cyl(WOOD2, .016, .42, T(s * .27, .1, .27), seg=10, bevel=0)
        for i in range(4):
            k.cyl(RED if i % 2 else "#C23A30", .03, .34 - i * .035, T(s * (.235 - i * .042), .105, .27 + i * .0175), seg=12, r2=.024, bevel=.005)
    k.box(WOOD2, (.62, .04, .035), T(0, .1, .475), bevel=.008)
    for i in range(6):
        k.lathe(RED, [(0, 0), (.03, .02), (.05, .06), (.052, .1), (0, .1)], T(-.235 + i * .094, .085, .385) @ S(1, .5, 1), seg=14)
    k.box("#8C2A24", (.5, .02, .36), T(0, .14, .27), bevel=.005)
    # Trois cubes : 1, 2, 3
    k.box(CREAM, (.09, .09, .09), T(-.12, -.06, .125) @ R(0, 0, 14))
    k.box("#3F7FE8", (.09, .09, .13), T(.0, -.03, .145) @ R(0, 0, -8))
    k.box(CREAM, (.09, .09, .07), T(.12, -.07, .115) @ R(0, 0, 24))
    k.ball(RED, .04, T(0, -.03, .245))
    k.torus(Y, .03, .012, T(.12, -.07, .19) @ R(90, 0, 24), seg=18, sec=8)
    k.cyl("#4FA86A", .035, .07, T(-.12, -.06, .2), r2=0, seg=16, bevel=0)
    k.move(on_ground(50, -90, 0, 1.05))

    def table(k, m, art):
        a = len(k.parts)
        for x in (-.09, .09):
            k.cyl(WOOD2, .009, .16, T(x, -.05, .07), seg=8, bevel=0).cyl(WOOD2, .009, .22, T(x, .05, .1), seg=8, bevel=0)
        k.box(WOOD, (.25, .17, .018), T(0, 0, .185) @ R(30, 0, 0), bevel=.005)
        k.box(WHITE, (.21, .13, .012), T(0, -.006, .196) @ R(30, 0, 0), bevel=.003)
        for i, c in enumerate(art):
            k.box(c, (.05, .07 + .02 * (i % 2), .01), T(-.066 + i * .066, -.01, .204) @ R(30, 0, 0), bevel=.003)
        k.move(m, a)

    def spot(k, m):
        a = len(k.parts)
        for i in range(3):
            k.cyl(INK, .008, .2, R(0, 0, 120 * i) @ T(.035, 0, .09) @ R(0, -20, 0), seg=8, bevel=0)
        k.cyl(INK, .009, .1, T(0, 0, .2), seg=8, bevel=0)
        k.cyl(INK, .05, .1, T(0, 0, .28) @ R(70, 0, 0), r2=.035, seg=18)
        k.cyl("#FFF1B8", .043, .012, T(0, -.05, .262) @ R(70, 0, 0), seg=18, bevel=.003)
        k.move(m, a)

    table(k, on_ground(12, 42, 0), ("#E0483B", "#F7A53B", "#4FA86A"))
    table(k, on_ground(8, 62, 15), ("#3F7FE8", "#E0483B", "#F7D038"))
    spot(k, on_ground(26, 52, 0))
    spot(k, on_ground(18, 172, -30))
    # Arche, tabouret et rouleau de papier peint
    a = len(k.parts)
    k.torus(CREAM, .13, .035, T(0, 0, .1) @ R(90, 0, 0), arc=.5).cyl(CREAM, .035, .14, T(.13, 0, .04), seg=14).cyl(CREAM, .035, .14, T(-.13, 0, .04), seg=14)
    k.ball(RED, .035, T(0, 0, .06))
    k.move(on_ground(4, 158, 0), a)
    a = len(k.parts)
    for i in range(4):
        k.cyl(WOOD2, .008, .1, R(0, 0, 45 + 90 * i) @ T(.04, 0, .05), seg=8, bevel=0)
    k.box(WOOD, (.1, .1, .018), T(0, 0, .105), bevel=.005)
    k.move(on_ground(-8, 172, 10), a)
    for lat, lon in ((30, -40), (24, -122), (28, 20), (-4, 50), (22, 145), (-8, 150), (72, 70), (70, 130)):
        tree(k, "#58B368" if lat % 4 else "#2F8F5B", on_ground(lat, lon, lat * 5, 1.035))
    k.join("decor", root)
    # Les « o » pointés du logo, trois fois
    p = orbit(sc, root, "trois", (16, 12, 0), .34)
    for i in range(3):
        k = Kit(sc)
        k.torus([RED, CREAM, Y][i], .09, .036, T(0, 0, .05) @ R(90, 0, 0), sec=12)
        k.ball([RED, CREAM, Y][i], .04, T(0, 0, -.12))
        k.join(f"o{i}", p, at(1.55, i * 120), (0, 8, 0), spin=.9, bob=.06)
    p = orbit(sc, root, "fusee", (-28, 20, 0), .55)
    k = rocket(Kit(sc), CREAM, RED, 1.05)
    k.move(R(-90, 0, 0))
    k.join("fusee", p, at(1.68, 0))
    cloud(sc, root, 1, 18, -10, .1)
    cloud(sc, root, 2, -26, 110, .13, .85)
    cloud(sc, root, 3, 0, -130, .07, .8)
    export(sc, "trois-fois-rien")


# ---------------------------------------------------------------- Dot TXT
def cursor(k, c, m=Matrix(), h=.03):
    pts = [(0, 0), (0, -.2), (.048, -.155), (.082, -.23), (.118, -.213), (.085, -.14), (.145, -.14)]
    k.poly(c, pts, h, m @ T(-.06, .11, 0), .006)


def sheet(k, m, c="#3D4BE0", w=.24, h=.32):
    a = len(k.parts)
    k.box(WHITE, (w, .02, h), bevel=.007)
    for s in (-1, 1):
        for i in range(5):
            l = w * [.45, .75, .7, .75, .4][i]
            k.box(c if i == 0 else "#A9B0D8", (l, .008, .018), T(-(w * .75 - l) / 2, s * .011, h * (.33 - i * .16)), bevel=.003)
    k.move(m, a)


def dot_txt():
    """Bloc-notes, curseur de texte ; crayon-fusée, feuilles et curseurs des collaborateurs."""
    sc, root = new_scene("dot-txt")
    B, D = "#4C5BF0", "#2A349C"
    planet(sc, root, "dottxt2.glb", "#F7F2E4", "#BFC6FF", B, pads=[(52, -90, 32), (8, 60, 22)])
    k = Kit(sc)
    k.box(D, (.46, .56, .05), T(0, 0, .03))
    k.box(WHITE, (.42, .52, .05), T(0, 0, .07), bevel=.008)
    k.box(CREAM, (.42, .52, .012), T(.012, -.01, .1) @ R(0, 0, -3), bevel=.004)
    for i in range(7):
        k.cyl(INK, .008, .1, T(-.18 + i * .06, .25, .1) @ R(90, 0, 0), seg=8, bevel=0)
    for i, l in enumerate((.18, .32, .3, .33, .2)):
        k.box(B if i == 0 else "#8A93C9", (l, .022, .012), T(-.17 + l / 2, .15 - i * .07, .11), bevel=.003)
    k.box(INK, (.018, .018, .16), T(.06, -.13, .18), bevel=.004)
    for z in (.105, .26):
        k.box(INK, (.07, .02, .016), T(.06, -.13, z), bevel=.004)
    k.move(on_ground(52, -90, 0, 1.05))
    for i in range(3):
        sheet(k, on_ground(8, 48 + i * 13, -10 + i * 12) @ T(0, 0, .15) @ R(-8, 0, 0), [B, "#E0483B", "#2F9E62"][i], .2, .28)
    for lat, lon in ((32, -36), (26, -130), (-6, 54), (24, 62), (-6, 74), (72, 90)):
        tree(k, "#8E99FF" if lat % 4 else "#F2C94C", on_ground(lat, lon, lat, 1.03))
    k.join("decor", root)
    p = orbit(sc, root, "crayon", (-22, 16, 0), .5)
    k = Kit(sc)
    k.cyl("#F2C94C", .05, .3, seg=6, bevel=.004)
    k.cyl("#EBC79A", .05, .09, T(0, 0, .195), r2=.016, seg=12, bevel=0).cyl(INK, .017, .03, T(0, 0, .25), r2=0, seg=12, bevel=0)
    k.cyl("#B9B9C6", .053, .04, T(0, 0, -.16), seg=16, bevel=.004).cyl("#F08CA0", .05, .05, T(0, 0, -.2), seg=16)
    k.lathe("#F9A825", [(0, -.36), (.02, -.31), (.034, -.26), (.028, -.23), (0, -.225)])
    k.move(R(-90, 0, 0)).join("crayon", p, at(1.62, 0))
    p = orbit(sc, root, "curseurs", (20, -8, 0), .3)
    for i, c in enumerate(("#E0483B", "#2F9E62", "#8A4DE8")):
        k = Kit(sc)
        cursor(k, c, R(90, 0, 0))
        k.box(c, (.15, .03, .055), T(.1, 0, -.17), bevel=.012)
        k.join(f"curseur{i}", p, at(1.52, i * 120), (0, 0, 0), spin=.5, bob=.06)
    p = orbit(sc, root, "feuilles", (8, 24, 0), -.22)
    for i in range(2):
        k = Kit(sc)
        sheet(k, Matrix())
        k.join(f"feuille{i}", p, at(1.6, 60 + i * 180), (12, 10, 0), spin=.7, bob=.05)
    cloud(sc, root, 1, 12, 0, .1)
    cloud(sc, root, 2, -24, 150, .13, .85)
    export(sc, "dot-txt")


# ---------------------------------------------------------------- Zippy the Mouse
def zippy():
    """Collines vertes, souris-curseur ; virus, mails et fenêtres d'erreur en orbite."""
    sc, root = new_scene("zippy-the-mouse")
    G = "#6DBB4A"
    planet(sc, root, "zippy2.glb", "#62B5F0", "#BFE5FF", G, pads=[(52, -90, 32), (6, 60, 22)])
    k = Kit(sc)
    for x, y, r in ((.2, .14, .16), (-.2, .12, .13), (.02, .22, .15)):
        k.ball("#5AA63B", r, T(x, y, .0) @ S(1, 1, .6), sub=3)
    # Zippy : la flèche de souris avec ses gros yeux
    m = T(0, -.05, .27) @ R(90, 0, 0) @ S(1.55)
    cursor(k, WHITE, m, .06)
    for x in (-.075, .035):
        k.ball(WHITE, .05, T(x, -.105, .355)).ball(INK, .022, T(x + .012, -.148, .358))
    for x in (-.05, .06):
        k.cyl(INK, .009, .1, T(x, -.05, .05), seg=8, bevel=0).ball(INK, .028, T(x, -.065, .015) @ S(1, 1.4, .7))
    k.move(on_ground(52, -90, 0, 1.05))

    def window(k, bar, m=Matrix(), s=1):
        a = len(k.parts)
        k.box(WHITE, (.36, .03, .25), bevel=.008)
        for y in (-1, 1):
            k.box(bar, (.35, .012, .055), T(0, y * .014, .095), bevel=.003)
            k.box("#E0405E", (.05, .012, .045), T(y * -.145, y * .018, .096), bevel=.003)
            k.box("#8B8894", (.25, .01, .016), T(0, y * .014, .03), bevel=.003).box("#8B8894", (.19, .01, .016), T(0, y * .014, -.005), bevel=.003)
            k.box(INK, (.09, .01, .045), T(0, y * .014, -.07), bevel=.004)
        k.move(m @ S(s), a)
    window(k, "#F2C94C", on_ground(6, 60, 10) @ T(0, 0, .13) @ R(-8, 0, 0), 1)
    for lat, lon in ((30, -38), (26, -128), (-8, 48), (22, 50), (24, 72), (-8, 72), (74, 80)):
        tree(k, "#3E9142" if lat % 4 else "#F28CA8", on_ground(lat, lon, lat, 1.035))
    k.join("decor", root)
    p = orbit(sc, root, "virus", (22, 10, 0), .36)
    for i in range(3):
        k = Kit(sc)
        c = ["#46C06A", "#E0405E", "#46C06A"][i]
        k.ball(c, .08, sub=3)
        for d in [Vector(v).normalized() for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1), (1, 1, 1), (-1, 1, 1), (1, -1, 1), (1, 1, -1), (-1, -1, 1), (-1, 1, -1), (1, -1, -1), (-1, -1, -1))]:
            q = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
            k.cyl(INK, .007, .05, q @ T(0, 0, .095), seg=6, bevel=0).ball(c, .018, q @ T(0, 0, .122), sub=1)
        k.join(f"virus{i}", p, at(1.55, i * 120), spin=1, bob=.06)
    p = orbit(sc, root, "fenetres", (-20, 14, 0), -.24)
    for i, c in enumerate(("#F6B8C6", "#B9CBFF")):
        k = Kit(sc)
        window(k, c)
        k.join(f"fenetre{i}", p, at(1.62, i * 180), (0, 8, 0), spin=.5, bob=.05)
    k = Kit(sc)
    k.box(WHITE, (.28, .03, .19), bevel=.008)
    for y in (-1, 1):
        k.poly("#D9E6F7", [(-.135, .09), (.135, .09), (0, -.02)], .01, T(0, y * .016, 0) @ R(90, 0, 0), .003)
        k.ball("#E0405E", .025, T(0, y * .02, -.005) @ S(1, .5, 1))
    k.join("mail", p, at(1.55, 90), (0, -8, 0), spin=.6, bob=.05)
    cloud(sc, root, 1, 16, 0, .1)
    cloud(sc, root, 2, -24, 150, .13, .9)
    cloud(sc, root, 3, 2, -120, .07, .8)
    export(sc, "zippy-the-mouse")


# ---------------------------------------------------------------- Soleil
def soleil():
    """Boule dorée, taches de lave, éruptions en arche et double couronne de rayons."""
    sc, root = new_scene("soleil")
    planet(sc, root, "dottxt2.glb", "#FFD23F", "#FFBE2E", "#FF9F1C")
    k = Kit(sc)
    rnd = random.Random(9)
    for lat, lon, turn, s in ((38, -70, 20, 1), (12, 40, -30, .8), (-20, 160, 60, 1.1), (55, 120, 10, .75), (-30, -20, -40, .8)):
        a = len(k.parts)
        k.torus("#FF7A1A", .16, .032, R(90, 0, 0), arc=.5, seg=18).torus("#FFE27A", .095, .02, T(0, .02, 0) @ R(90, 0, 0), arc=.5, seg=16)
        for x in (-.16, .16):
            k.ball("#FF9F1C", .06, T(x, 0, 0) @ S(1, 1, .5))
        k.move(on_ground(lat, lon, turn, 1.03) @ S(s), a)
    for _ in range(9):
        k.ball("#FFF0A8", rnd.uniform(.03, .07), on_ground(rnd.uniform(-50, 65), rnd.uniform(0, 360), 0, 1.0) @ S(1, 1, .5))
    k.join("decor", root)
    face = bpy.data.objects.new("couronne", None)
    sc.collection.objects.link(face)
    face.parent = root
    face["billboard"] = 1
    for name, n, r, h, w, c, tilt, spin in (("rayons", 12, 1.2, .32, .11, "#FFB627", (0, 0, 0), .12), ("rayons2", 12, 1.2, .16, .07, "#FF8A1F", (0, 0, 15), .12)):
        p = orbit(sc, face, name, tilt, spin)
        k = Kit(sc)
        for i in range(n):
            k.lathe(c, [(0, 0), (w * .75, .015), (w, .06), (w * .8, h * .45), (w * .35, h * .85), (0, h)],
                    R(0, 0, i * 360 / n) @ T(r, 0, 0) @ R(0, 90, 0), seg=14)
        k.join(name, p)
    p = orbit(sc, root, "etincelles", (24, 10, 0), -.35)
    for i in range(5):
        k = Kit(sc)
        k.ball(["#FFE27A", "#FF8A1F"][i % 2], .05 + .015 * (i % 3))
        k.join(f"etincelle{i}", p, at(1.42, i * 72 + 11 * i), bob=.08)
    export(sc, "soleil")


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in (polictics, trois_fois_rien, dot_txt, zippy, soleil):
        f()


if __name__ == "__main__":
    main()
