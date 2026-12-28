import * as THREE from 'three';
import { cardId, RANKS, SUITS, type Card } from '../../src';
import { cardImage } from '../Card';
import { cardBackTexture } from './textures';

export const RATIO = 1.62;
const THICK = 0.012;

/** One card is 1 wide and 1.62 high, face towards +z; the owner scales it. */
function rounded(w: number, h: number, r: number): THREE.Shape {
  const s = new THREE.Shape();
  const x = -w / 2;
  const y = -h / 2;
  s.moveTo(x + r, y);
  s.lineTo(x + w - r, y);
  s.absarc(x + w - r, y + r, r, -Math.PI / 2, 0, false);
  s.lineTo(x + w, y + h - r);
  s.absarc(x + w - r, y + h - r, r, 0, Math.PI / 2, false);
  s.lineTo(x + r, y + h);
  s.absarc(x + r, y + h - r, r, Math.PI / 2, Math.PI, false);
  s.lineTo(x, y + r);
  s.absarc(x + r, y + r, r, Math.PI, Math.PI * 1.5, false);
  return s;
}

/** A blurred rectangle, the shadow one card throws on the card behind it. */
function softShadow(): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 130;
  c.height = 192;
  const x = c.getContext('2d')!;
  // Rings instead of a blur filter, which some phones do not know.
  for (let i = 0; i < 26; i++) {
    x.fillStyle = `rgba(255,255,255,${0.012 + i * 0.0045})`;
    x.beginPath();
    x.roundRect(i, i, 130 - 2 * i, 192 - 2 * i, 22);
    x.fill();
  }
  return new THREE.CanvasTexture(c);
}

/** Shared geometry and pictures of the whole deck. */
export class CardKit {
  private face: THREE.ShapeGeometry;
  private edge: THREE.ExtrudeGeometry;
  private halo: THREE.ShapeGeometry;
  private backTex = cardBackTexture();
  readonly backMat = new THREE.MeshStandardMaterial({ map: this.backTex, roughness: 0.6 });
  private edgeMat = new THREE.MeshStandardMaterial({ color: '#efe6d0', roughness: 0.8 });
  private shade = new THREE.MeshBasicMaterial({ map: softShadow(), color: '#000000', transparent: true, opacity: 0.55, depthWrite: false });
  private shadeShape = new THREE.PlaneGeometry(1.3, RATIO + 0.3);
  private faces = new Map<string, THREE.CanvasTexture>();

  constructor() {
    const shape = rounded(1, RATIO, 0.07);
    this.face = new THREE.ShapeGeometry(shape, 5);
    const pos = this.face.attributes.position!;
    const uv = this.face.attributes.uv!;
    for (let i = 0; i < pos.count; i++) uv.setXY(i, pos.getX(i) + 0.5, pos.getY(i) / RATIO + 0.5);
    this.edge = new THREE.ExtrudeGeometry(shape, { depth: THICK, bevelEnabled: false, curveSegments: 5 });
    this.edge.translate(0, 0, -THICK / 2);
    this.halo = new THREE.ShapeGeometry(rounded(1.045, RATIO + 0.045, 0.09), 5);
    // The whole deck at once, so no card lands on the table still blank.
    for (const suit of SUITS) for (const rank of RANKS) this.texture({ suit, rank });
  }

  /** The scan drawn on an ivory card, twice as big so it stays smooth. */
  private texture(card: Card): THREE.CanvasTexture {
    const id = cardId(card);
    let tex = this.faces.get(id);
    if (tex) return tex;
    const canvas = document.createElement('canvas');
    canvas.width = 362;
    canvas.height = 586;
    const ctx = canvas.getContext('2d')!;
    ctx.fillStyle = '#fdfbf4';
    ctx.fillRect(0, 0, 362, 586);
    tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 8;
    const img = new Image();
    const target = tex;
    img.onload = () => {
      ctx.imageSmoothingQuality = 'high';
      ctx.drawImage(img, 0, 0, 362, 586);
      target.needsUpdate = true;
    };
    let tries = 0;
    img.onerror = () => {
      if (tries++ < 3) setTimeout(() => (img.src = `${cardImage(card)}?${tries}`), 800 * tries);
    };
    img.src = cardImage(card);
    this.faces.set(id, tex);
    return tex;
  }

  /** A card; without `card` both sides show the back. */
  make(card: Card | null): CardObj {
    const group = new THREE.Group();
    const front = card ? new THREE.MeshStandardMaterial({ map: this.texture(card), roughness: 0.62 }) : this.backMat;
    const a = new THREE.Mesh(this.face, front);
    a.position.z = THICK / 2 + 0.002;
    const b = new THREE.Mesh(this.face, this.backMat);
    b.rotation.y = Math.PI;
    b.position.z = -THICK / 2 - 0.002;
    const e = new THREE.Mesh(this.edge, this.edgeMat);
    e.castShadow = true;
    a.receiveShadow = b.receiveShadow = true;
    const haloMat = new THREE.MeshBasicMaterial({ color: '#d9a13a', toneMapped: false });
    const halo = new THREE.Mesh(this.halo, haloMat);
    halo.position.z = -THICK / 2 - 0.006;
    halo.visible = false;
    const shade = new THREE.Mesh(this.shadeShape, this.shade);
    shade.position.set(-0.03, -0.02, -THICK / 2 - 0.009);
    shade.visible = false;
    group.add(a, b, e, halo, shade);
    return new CardObj(card, group, front, halo, haloMat, shade);
  }

  dispose(): void {
    for (const t of this.faces.values()) t.dispose();
    this.backTex.dispose();
    this.shade.map?.dispose();
    for (const x of [this.face, this.edge, this.halo, this.backMat, this.edgeMat, this.shade, this.shadeShape]) x.dispose();
  }
}

export interface Pose {
  p: THREE.Vector3;
  q: THREE.Quaternion;
  s: number;
}
export const pose = (p: THREE.Vector3, e: THREE.Euler, s: number): Pose => ({ p, q: new THREE.Quaternion().setFromEuler(e), s });

interface Flight {
  from: Pose;
  to: Pose;
  t: number;
  dur: number;
  arc: number;
  spin: number;
  delay: number;
  done?: () => void;
}

const Z = new THREE.Vector3(0, 0, 1);
const spinQ = new THREE.Quaternion();

export class CardObj {
  readonly id: string;
  /** Where the card rests when it is not flying; it glides there. */
  target: Pose | null = null;
  private flight: Flight | null = null;

  constructor(
    readonly card: Card | null,
    readonly group: THREE.Group,
    private front: THREE.MeshStandardMaterial,
    private halo: THREE.Mesh,
    private haloMat: THREE.MeshBasicMaterial,
    private shade: THREE.Mesh,
  ) {
    this.id = card ? cardId(card) : '';
  }

  get flying(): boolean {
    return this.flight !== null;
  }

  set(p: Pose): void {
    this.group.position.copy(p.p);
    this.group.quaternion.copy(p.q);
    this.group.scale.setScalar(p.s);
  }

  /** Flies from where it is now, in the space of its parent. */
  fly(to: Pose, dur: number, opts: { arc?: number; spin?: number; delay?: number; done?: () => void } = {}): void {
    const from = { p: this.group.position.clone(), q: this.group.quaternion.clone(), s: this.group.scale.x };
    this.target = to;
    this.flight = { from, to, t: 0, dur, arc: opts.arc ?? 0, spin: opts.spin ?? 0, delay: opts.delay ?? 0, done: opts.done };
  }

  /** `held`: in my hand, where each card throws a soft shadow on the next one. */
  tint(dim: boolean, halo: string | null, held = false): void {
    this.shade.visible = held;
    if (this.card) this.front.color.set(dim ? '#9c958b' : '#ffffff');
    this.halo.visible = halo !== null;
    if (halo) this.haloMat.color.set(halo);
  }

  /** True while the card still moves. */
  step(dt: number, rate = 14): boolean {
    const g = this.group;
    const f = this.flight;
    if (f) {
      if (f.delay > 0) {
        f.delay -= dt;
        return true;
      }
      f.t = Math.min(1, f.t + dt / f.dur);
      const k = 1 - (1 - f.t) ** 2.4;
      // A re-aimed target (the hand moves with the window) is honoured on the way.
      const to = this.target ?? f.to;
      g.position.lerpVectors(f.from.p, to.p, k);
      g.position.y += Math.sin(Math.PI * k) * f.arc;
      g.quaternion.slerpQuaternions(f.from.q, to.q, k);
      if (f.spin) g.quaternion.multiply(spinQ.setFromAxisAngle(Z, (1 - k) * f.spin));
      g.scale.setScalar(f.from.s + (to.s - f.from.s) * k);
      if (f.t >= 1) {
        this.flight = null;
        f.done?.();
      }
      return true;
    }
    if (!this.target) return false;
    const k = 1 - Math.exp(-rate * dt);
    const far = g.position.distanceToSquared(this.target.p) > 1e-7;
    g.position.lerp(this.target.p, k);
    g.quaternion.slerp(this.target.q, k);
    g.scale.setScalar(g.scale.x + (this.target.s - g.scale.x) * k);
    return far;
  }

  dispose(): void {
    this.group.removeFromParent();
    this.haloMat.dispose();
    if (this.card) this.front.dispose();
  }
}
