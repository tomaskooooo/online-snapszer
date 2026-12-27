import * as THREE from 'three';
import { bake } from './bake';
import { kerchiefTexture, sleeveTexture, vestTexture } from './textures';

/**
 * The people around the table: stylised villagers in folk costume, built from simple shapes.
 * A person sits at the origin, looks towards +z (the table) and holds the cards in front.
 */
interface Look {
  skin: string;
  hair: string;
  shirt: string;
  vest: [base: string, trim: string, open: number];
  hat: 'kalap' | 'kendo' | 'kucsma' | 'csikos';
  moustache?: 'curled' | 'bushy';
  beard?: boolean;
  scarf?: string;
}

const LOOKS: Look[] = [
  { skin: '#dfa27c', hair: '#2a1a12', shirt: '#f6f1e4', vest: ['#1c1a20', '#c8202f', 120], hat: 'kalap', moustache: 'curled' },
  { skin: '#f0bd9c', hair: '#8a4a22', shirt: '#fbf7ee', vest: ['#a81e2c', '#f3b92f', 150], hat: 'kendo' },
  { skin: '#d79a78', hair: '#cfc8bd', shirt: '#efe7d3', vest: ['#5a3a22', '#c8202f', 110], hat: 'kucsma', moustache: 'bushy', beard: true },
  { skin: '#e2a883', hair: '#4a2c17', shirt: '#2f58a8', vest: ['#20242e', '#f3b92f', 130], hat: 'csikos', moustache: 'bushy', scarf: '#c8202f' },
];

const Y = new THREE.Vector3(0, 1, 0);
const tmp = new THREE.Vector3();

/** One material per colour within a person, so the pieces can be joined. */
let palette = new Map<string, THREE.MeshStandardMaterial>();
const mat = (color: string, roughness = 0.75) => {
  const key = color + roughness;
  let m = palette.get(key);
  if (!m) palette.set(key, (m = new THREE.MeshStandardMaterial({ color, roughness })));
  return m;
};
const mesh = (g: THREE.BufferGeometry, m: THREE.Material, x = 0, y = 0, z = 0) => {
  const o = new THREE.Mesh(g, m);
  o.position.set(x, y, z);
  o.castShadow = true;
  return o;
};
const ball = (r: number, m: THREE.Material, x = 0, y = 0, z = 0, sx = 1, sy = 1, sz = 1) => {
  const o = mesh(new THREE.SphereGeometry(r, r > 0.05 ? 28 : 12, r > 0.05 ? 20 : 9), m, x, y, z);
  o.scale.set(sx, sy, sz);
  return o;
};
const lathe = (pts: [number, number][], m: THREE.Material, start = 0) =>
  mesh(new THREE.LatheGeometry(pts.map(([x, y]) => new THREE.Vector2(x, y)), 36, start), m);

/** A tube that gets thinner along its way: moustache tips, plaits, feathers. */
function taper(points: [number, number, number][], r0: number, r1: number, m: THREE.Material): THREE.Mesh {
  const curve = new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p)));
  const seg = 20;
  const radial = 8;
  const g = new THREE.TubeGeometry(curve, seg, 1, radial, false);
  const pos = g.attributes.position!;
  const v = new THREE.Vector3();
  for (let i = 0; i <= seg; i++) {
    const c = curve.getPointAt(i / seg);
    const r = r0 + (r1 - r0) * (i / seg);
    for (let j = 0; j <= radial; j++) {
      const n = i * (radial + 1) + j;
      v.fromBufferAttribute(pos, n).sub(c).multiplyScalar(r).add(c);
      pos.setXYZ(n, v.x, v.y, v.z);
    }
  }
  return mesh(g, m);
}

/** A limb of length 1 along +y that is stretched between two points every frame. */
class Limb {
  readonly obj: THREE.Mesh;
  constructor(r0: number, r1: number, m: THREE.Material) {
    const g = new THREE.CylinderGeometry(r1, r0, 1, 18, 1);
    g.translate(0, 0.5, 0);
    this.obj = mesh(g, m);
  }
  place(a: THREE.Vector3, b: THREE.Vector3): void {
    tmp.subVectors(b, a);
    this.obj.position.copy(a);
    this.obj.scale.y = tmp.length();
    this.obj.quaternion.setFromUnitVectors(Y, tmp.normalize());
  }
}

function makeHand(skin: THREE.Material, side: number): THREE.Group {
  const g = new THREE.Group();
  g.add(ball(0.034, skin, 0, 0, 0, 0.8, 1.15, 0.9));
  for (let i = 0; i < 4; i++) {
    const f = mesh(new THREE.CapsuleGeometry(0.0095, 0.036, 4, 8), skin, -side * 0.014, 0.026 - i * 0.018, 0.026);
    f.rotation.set(0, 0, Math.PI / 2 + side * 0.25);
    g.add(f);
  }
  const thumb = mesh(new THREE.CapsuleGeometry(0.011, 0.034, 4, 8), skin, -side * 0.02, 0.034, -0.012);
  thumb.rotation.z = side * 0.7;
  g.add(thumb);
  bake(g);
  return g;
}

export class Person {
  readonly group = new THREE.Group();
  /** The cards are put in here by the table; their backs look at the table. */
  readonly fan = new THREE.Group();
  private body = new THREE.Group();
  private head = new THREE.Group();
  private lids: THREE.Mesh[] = [];
  private brows: THREE.Mesh[] = [];
  private arms: { side: number; upper: Limb; fore: Limb; elbow: THREE.Mesh; hand: THREE.Group }[] = [];
  private reach = 1;
  private blink = 2;
  private phase: number;
  private yaw = 0;
  private pitch = 0;
  private lean = 0;
  /** Direction the person looks in, relative to straight ahead. */
  look = { yaw: 0, pitch: 0.12 };
  active = false;

  constructor(variant: number) {
    palette = new Map();
    const L = LOOKS[variant % LOOKS.length]!;
    this.phase = variant * 1.7;
    const skin = mat(L.skin, 0.62);
    const hair = mat(L.hair, 0.9);
    const shirt = new THREE.MeshStandardMaterial({ map: sleeveTexture(L.shirt, L.hat !== 'csikos'), roughness: 0.85 });
    const vest = new THREE.MeshStandardMaterial({ map: vestTexture(...L.vest), roughness: 0.8 });

    // ---- body
    const torso = lathe([[0.17, 0.42], [0.2, 0.55], [0.195, 0.7], [0.225, 0.88], [0.235, 1.0], [0.215, 1.09], [0.14, 1.155], [0.065, 1.18]], vest, Math.PI);
    torso.scale.z = 0.74;
    this.body.add(torso);
    for (const s of [-1, 1]) this.body.add(ball(0.088, shirt, s * 0.2, 1.065, 0, 1, 0.95, 0.95));
    this.body.add(lathe([[0.062, 1.14], [0.056, 1.24], [0.06, 1.3]], skin));
    const collar = mesh(new THREE.TorusGeometry(0.068, 0.015, 10, 28), L.scarf ? mat(L.scarf) : shirt, 0, 1.185, 0.004);
    collar.rotation.x = Math.PI / 2 - 0.15;
    this.body.add(collar);
    if (L.scarf) {
      const knot = mat(L.scarf);
      this.body.add(ball(0.022, knot, 0, 1.165, 0.075));
      for (const s of [-1, 1]) this.body.add(taper([[0, 1.165, 0.078], [s * 0.03, 1.12, 0.115], [s * 0.045, 1.07, 0.15]], 0.017, 0.006, knot));
    }
    if (L.hat === 'kendo') {
      const bead = mat('#d3202f', 0.25);
      for (const r of [0.09, 0.108]) {
        for (let i = 0; i < 17; i++) {
          const a = (i / 16 - 0.5) * 2.5;
          this.body.add(ball(0.0095, bead, Math.sin(a) * r, 1.165 - (r - 0.06) * 0.9 - Math.cos(a) * 0.02, Math.cos(a) * r * 1.02 + 0.012));
        }
      }
    } else {
      // Cockade on the waistcoat.
      ['#2f7d3a', '#f7f2e6', '#c8202f'].forEach((c, i) => {
        const ring = mesh(new THREE.CylinderGeometry(0.025 - i * 0.008, 0.025 - i * 0.008, 0.006, 20), mat(c), 0.115, 1.0, 0.158 + i * 0.004);
        ring.rotation.set(Math.PI / 2 - 0.1, 0, -0.45);
        this.body.add(ring);
      });
    }

    // ---- head, centred on its own origin
    const h = this.head;
    h.position.set(0, 1.405, 0.012);
    h.add(ball(0.13, skin, 0, 0, 0, 0.93, 1.14, 0.98));
    h.add(ball(0.088, skin, 0, -0.075, 0.03, 1, 0.85, 0.95));
    for (const s of [-1, 1]) {
      h.add(ball(0.027, skin, s * 0.122, -0.012, -0.004, 0.55, 1.15, 0.8));
      h.add(ball(0.0225, mat('#fbf8f2', 0.25), s * 0.046, 0.022, 0.108, 1, 0.92, 0.8));
      h.add(ball(0.0118, mat(L.hat === 'kendo' ? '#2f6b3f' : '#3b2415', 0.2), s * 0.044, 0.02, 0.1215, 1, 1, 0.6));
      h.add(ball(0.0056, mat('#0b0705', 0.1), s * 0.0435, 0.02, 0.1275, 1, 1, 0.6));
      const lid = mesh(new THREE.SphereGeometry(0.0248, 18, 10, 0, Math.PI * 2, 0, Math.PI / 2), skin, s * 0.046, 0.022, 0.107);
      this.lids.push(lid);
      h.add(lid);
      const brow = taper([[s * 0.016, 0.06, 0.125], [s * 0.046, 0.072, 0.121], [s * 0.08, 0.058, 0.099]], L.hat === 'kendo' ? 0.005 : 0.0095, 0.003, hair);
      this.brows.push(brow);
      h.add(brow);
      const cheek = ball(0.03, new THREE.MeshStandardMaterial({ color: '#d8604c', transparent: true, opacity: L.hat === 'kendo' ? 0.4 : 0.24, roughness: 0.8 }), s * 0.066, -0.032, 0.088, 1, 0.75, 0.5);
      cheek.castShadow = false;
      h.add(cheek);
      if (L.moustache) {
        const up = L.moustache === 'curled';
        h.add(
          up
            ? taper([[s * 0.002, -0.05, 0.128], [s * 0.04, -0.066, 0.127], [s * 0.082, -0.058, 0.104], [s * 0.108, -0.028, 0.094], [s * 0.1, -0.008, 0.1]], 0.0165, 0.003, hair)
            : taper([[s * 0.002, -0.048, 0.128], [s * 0.034, -0.062, 0.127], [s * 0.066, -0.085, 0.108]], 0.021, 0.008, hair),
        );
      }
    }
    h.add(ball(0.021, skin, 0, -0.018, 0.132, 0.92, 1.05, 1));
    h.add(ball(0.014, skin, 0, 0.012, 0.127, 0.75, 1.6, 0.9));
    const lips = mesh(new THREE.TorusGeometry(0.026, 0.0062, 8, 18, Math.PI * 0.8), mat(L.hat === 'kendo' ? '#c43a44' : '#a8584a', 0.5), 0, -0.058, 0.112);
    lips.rotation.z = Math.PI * 1.1;
    lips.rotation.x = 0.1;
    h.add(lips);
    if (L.beard) h.add(ball(0.082, hair, 0, -0.108, 0.043, 1.02, 0.78, 0.86));
    this.dress(L, hair);
    bake(h, [...this.lids, ...this.brows]);
    bake(this.body);
    this.body.add(h);

    // ---- arms
    for (const side of [-1, 1]) {
      const upper = new Limb(0.074, 0.062, shirt);
      const fore = new Limb(0.056, 0.078, shirt); // wide linen sleeves
      const elbow = ball(0.062, shirt);
      const hand = makeHand(skin, side);
      this.body.add(upper.obj, fore.obj, elbow, hand);
      this.arms.push({ side, upper, fore, elbow, hand });
    }
    this.fan.position.set(0, 1.0, 0.4);
    this.fan.rotation.set(0.32, Math.PI, 0);
    this.body.add(this.fan);
    this.group.add(this.body);
    this.pose(0);
  }

  private dress(L: Look, hair: THREE.Material): void {
    const h = this.head;
    const cap = (r: number, theta: number, m: THREE.Material, tilt: number, sx = 0.97, sy = 1.12, sz = 1.04) => {
      const o = mesh(new THREE.SphereGeometry(r, 32, 20, 0, Math.PI * 2, 0, theta), m);
      o.rotation.x = tilt;
      o.scale.set(sx, sy, sz);
      if (m instanceof THREE.MeshStandardMaterial) m.side = THREE.DoubleSide;
      return o;
    };
    if (L.hat === 'kendo') {
      const cloth = new THREE.MeshStandardMaterial({ map: kerchiefTexture(), roughness: 0.8, side: THREE.DoubleSide });
      h.add(cap(0.137, 1.35, hair, -0.42));
      h.add(cap(0.148, 1.75, cloth, -0.72, 0.99, 1.12, 1.03));
      for (const s of [-1, 1]) h.add(taper([[s * 0.137, -0.01, 0.01], [s * 0.115, -0.095, 0.045], [0, -0.158, 0.075]], 0.026, 0.014, cloth));
      h.add(ball(0.021, cloth, 0, -0.16, 0.082));
      for (const s of [-1, 1]) h.add(taper([[0, -0.16, 0.085], [s * 0.028, -0.195, 0.105], [s * 0.04, -0.235, 0.115]], 0.016, 0.005, cloth));
      const plait = taper([[0.1, -0.08, -0.05], [0.135, -0.2, 0.03], [0.12, -0.33, 0.13]], 0.024, 0.015, hair);
      h.add(plait, ball(0.024, mat('#f3b92f'), 0.12, -0.335, 0.132));
      return;
    }
    h.add(cap(0.136, 1.75, hair, -0.5));
    if (L.hat === 'kucsma') {
      const fur = mat('#2a221d', 1);
      const hat = new THREE.Group();
      hat.add(lathe([[0.138, 0], [0.15, 0.03], [0.146, 0.08], [0.13, 0.15], [0.09, 0.185], [0, 0.19]], fur));
      for (let i = 0; i < 70; i++) {
        const a = i * 2.4;
        const y = 0.015 + ((i * 0.618) % 1) * 0.145;
        const r = 0.148 - Math.max(0, y - 0.08) * 0.24;
        hat.add(ball(0.017, fur, Math.cos(a) * r, y, Math.sin(a) * r));
      }
      hat.position.set(0, 0.062, -0.012);
      hat.rotation.x = -0.12;
      h.add(hat);
      return;
    }
    const felt = mat(L.hat === 'kalap' ? '#17151a' : '#1d2b26', 0.9);
    felt.side = THREE.DoubleSide;
    const wide = L.hat === 'csikos' ? 0.235 : 0.215;
    const hat = new THREE.Group();
    hat.add(lathe([[wide, 0.032], [wide - 0.02, 0.012], [0.16, 0], [0.134, 0.006], [0.13, 0.06], [0.118, 0.11], [0.085, 0.135], [0, 0.128]], felt));
    hat.add(lathe([[0.137, 0.008], [0.1345, 0.036]], mat('#c8202f', 0.6)));
    hat.add(lathe([[0.1352, 0.036], [0.1335, 0.046]], mat('#f3e9d2', 0.6)));
    if (L.hat === 'csikos') hat.add(taper([[-0.12, 0.03, 0.05], [-0.16, 0.13, 0.02], [-0.2, 0.2, -0.06]], 0.016, 0.002, mat('#efe9dc', 1)));
    else {
      hat.add(ball(0.017, mat('#f3b92f'), 0.118, 0.03, 0.068), ball(0.014, mat('#c8202f'), 0.128, 0.045, 0.05));
      hat.add(taper([[0.125, 0.03, 0.05], [0.15, 0.12, 0.01], [0.14, 0.21, -0.05]], 0.013, 0.002, mat('#3f7d4a', 0.8)));
    }
    hat.position.set(0, 0.076, -0.008);
    hat.rotation.set(-0.1, 0, L.hat === 'kalap' ? 0.06 : -0.06);
    h.add(hat);
  }

  /** Throws a card: the right hand (seen from the table: the left one) swings forward. */
  throwCard(): void {
    this.reach = 0;
  }

  private pose(w: number): void {
    const S = new THREE.Vector3();
    const E = new THREE.Vector3();
    const H = new THREE.Vector3();
    for (const a of this.arms) {
      const k = a.side < 0 ? w : 0;
      S.set(a.side * 0.215, 1.06, 0.01);
      H.set(a.side * (0.082 - k * 0.05), 0.955 - k * 0.06, 0.385 + k * 0.34);
      E.set(a.side * (0.3 - k * 0.07), 0.845 + k * 0.03, 0.17 + k * 0.2);
      a.upper.place(S, E);
      a.elbow.position.copy(E);
      // The sleeve ends just before the wrist.
      const wrist = H.clone().lerp(E, 0.13);
      a.fore.place(wrist, E);
      a.hand.position.copy(H);
      a.hand.rotation.x = -k * 0.8;
    }
  }

  update(dt: number, t: number, still: boolean): void {
    if (this.reach < 1) {
      this.reach = Math.min(1, this.reach + dt / 0.62);
      this.pose(Math.sin(Math.PI * this.reach ** 0.75));
    }
    const p = this.phase;
    const idle = still ? 0 : 1;
    const k = 1 - Math.exp(-dt * 4);
    this.yaw += (this.look.yaw + idle * Math.sin(t * 0.43 + p) * 0.07 - this.yaw) * k;
    this.pitch += (this.look.pitch + idle * Math.sin(t * 0.61 + p * 2) * 0.03 - this.pitch) * k;
    this.lean += ((this.active ? 0.09 : 0) - this.lean) * k;
    this.head.rotation.set(this.pitch, this.yaw, idle * Math.sin(t * 0.37 + p) * 0.03);
    this.body.rotation.x = this.lean * 0.6 + idle * Math.sin(t * 1.25 + p) * 0.006;
    this.body.position.y = idle * Math.sin(t * 1.25 + p) * 0.003;
    this.brows.forEach((b) => (b.position.y = (this.active ? 0.007 : 0) + idle * Math.max(0, Math.sin(t * 0.5 + p) - 0.92) * 0.07));
    this.blink -= dt;
    if (this.blink < -0.14) this.blink = 1.8 + ((t * 7.3 + p) % 3);
    const shut = this.blink < 0 ? Math.sin((-this.blink / 0.14) * Math.PI) : 0;
    // Looking down lowers the lids a little too.
    this.lids.forEach((l) => (l.rotation.x = -0.35 + Math.max(0, this.pitch) * 0.5 + shut * 1.5));
  }
}

/** The player's own hand around the bottom of the cards. One unit is the width of a card. */
export function ownHand(mirror: boolean): THREE.Group {
  palette = new Map();
  const g = new THREE.Group();
  const skin = mat('#e2ab88', 0.6);
  const cuff = new THREE.MeshStandardMaterial({ map: sleeveTexture('#f6f1e4', true), roughness: 0.85 });
  // Fingers and palm behind the cards, the thumb in front.
  g.add(ball(0.42, skin, 0.05, -0.42, -0.3, 1, 0.95, 0.55));
  g.add(ball(0.26, skin, 0.3, -0.42, 0.0, 0.9, 1.15, 0.9));
  const seg = (r: number, len: number, x: number, y: number, z: number, rx: number, rz: number) => {
    const o = mesh(new THREE.CapsuleGeometry(r, len, 8, 16), skin, x, y, z);
    o.rotation.set(rx, 0, rz);
    return o;
  };
  g.add(seg(0.135, 0.3, 0.22, -0.18, 0.17, 0, 0.35), seg(0.118, 0.24, 0.09, 0.1, 0.17, 0.05, 0.5));
  const nail = ball(0.075, mat('#f3cdb8', 0.35), 0.035, 0.21, 0.255, 0.85, 1.15, 0.45);
  nail.rotation.z = 0.5;
  g.add(nail);
  const sleeve = lathe([[0.62, -2.6], [0.6, -1.5], [0.52, -0.86], [0.44, -0.8]], cuff);
  sleeve.position.z = -0.15;
  sleeve.scale.z = 0.8;
  g.add(sleeve);
  if (mirror) g.scale.x = -1;
  g.traverse((o) => (o.castShadow = false));
  return g;
}
