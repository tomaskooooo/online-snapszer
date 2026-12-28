import * as THREE from 'three';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { model } from './assets';

/** Where the left hand holds the cards, measured on the models (art/people.py). */
const GRIP = new THREE.Vector3(0.035, 0.985, 0.285);
const FACES = new THREE.Vector3(-0.35, 0.1, -0.9).normalize();
const Y = new THREE.Vector3(0, 1, 0);
const AXIS_X = new THREE.Vector3(1, 0, 0);

/** Somebody sitting at the table. The group stands on the floor and looks along +z. */
export class Person {
  readonly group = new THREE.Group();
  /** The cards are put in here by the table; their backs look at the table. */
  readonly fan = new THREE.Group();
  /** It is their turn. */
  active = false;
  look = { yaw: 0, pitch: 0 };
  private now = { yaw: 0, pitch: 0 };
  private mixer: THREE.AnimationMixer | null = null;
  private action: THREE.AnimationAction | null = null;
  /** Bones that turn, with their rest pose in the space of their parent and of the whole person. */
  private joints: { bone: THREE.Object3D; rest: THREE.Quaternion; parent: THREE.Quaternion; back: THREE.Quaternion; part: number }[] = [];
  private morphs: { mesh: THREE.Mesh; blink: number; brow: number; smile: number }[] = [];
  private blink = 1 + Math.random() * 3;
  private phase = Math.random() * 9;
  private mood = 0;

  constructor(seat: number) {
    const y = new THREE.Vector3(-0.12, 1, 0);
    y.addScaledVector(FACES, -y.dot(FACES)).normalize();
    this.fan.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(y.clone().cross(FACES), y, FACES));
    this.fan.position.copy(GRIP).addScaledVector(y, 0.05);
    this.group.add(this.fan);
    void this.load(seat % 4).catch((e) => console.error(e));
  }

  private async load(kind: number): Promise<void> {
    const file = await model(`person${kind}`);
    const body = clone(file.scene);
    body.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh) return;
      m.frustumCulled = false; // the box of a posed body is not known
      m.castShadow = m.receiveShadow = true;
      const d = m.morphTargetDictionary;
      if (d && 'blink' in d) this.morphs.push({ mesh: m, blink: d.blink!, brow: d.brow ?? -1, smile: d.smile ?? -1 });
    });
    this.group.add(body);
    this.group.updateMatrixWorld(true);
    const inv = this.group.getWorldQuaternion(new THREE.Quaternion()).invert();
    for (const [name, part] of [['neck_01', 0.4], ['head', 0.6]] as const) {
      const bone = body.getObjectByName(name);
      if (!bone) continue;
      const parent = inv.clone().multiply(bone.parent!.getWorldQuaternion(new THREE.Quaternion()));
      this.joints.push({ bone, rest: bone.quaternion.clone(), parent, back: parent.clone().invert(), part });
    }
    const clip = file.animations[0]?.clone();
    if (clip) {
      clip.tracks = clip.tracks.filter((t) => !/^(neck_01|head)\./.test(t.name));
      this.mixer = new THREE.AnimationMixer(body);
      this.action = this.mixer.clipAction(clip);
      this.action.setLoop(THREE.LoopOnce, 1);
      this.action.clampWhenFinished = true;
      this.action.play();
      this.mixer.setTime(0);
      this.group.updateMatrixWorld(true);
      this.action.paused = true;
    }
    // From now on the cards follow the hand that holds them.
    body.getObjectByName('hand_l')?.attach(this.fan);
  }

  throwCard(): void {
    if (!this.action) return;
    this.action.reset();
    this.action.paused = false;
    this.action.play();
    this.mood = 1;
  }

  private q = new THREE.Quaternion();
  private r = new THREE.Quaternion();
  update(dt: number, t: number, still: boolean): void {
    this.mixer?.update(dt);
    const k = 1 - Math.exp(-dt * 4);
    this.now.yaw += (this.look.yaw - this.now.yaw) * k;
    this.now.pitch += (this.look.pitch - this.now.pitch) * k;
    const a = still ? 0 : 1;
    const yaw = this.now.yaw + a * 0.025 * Math.sin(t * 0.6 + this.phase);
    const pitch = this.now.pitch + a * 0.015 * Math.sin(t * 0.9 + this.phase * 2);
    for (const j of this.joints) {
      this.r.setFromAxisAngle(Y, yaw * j.part).multiply(this.q.setFromAxisAngle(AXIS_X, pitch * j.part));
      j.bone.quaternion.copy(j.back).multiply(this.r).multiply(j.parent).multiply(j.rest);
    }
    this.blink -= dt;
    if (this.blink < -0.16) this.blink = 2 + Math.random() * 3.5;
    const lid = this.blink < 0 && !still ? Math.sin((-this.blink / 0.16) * Math.PI) : 0;
    this.mood = Math.max(0, this.mood - dt * 0.5);
    for (const m of this.morphs) {
      const w = m.mesh.morphTargetInfluences!;
      w[m.blink] = lid;
      if (m.brow >= 0) w[m.brow] = this.active ? 0.35 + 0.2 * Math.sin(t * 0.8) : 0;
      if (m.smile >= 0) w[m.smile] = 0.15 + this.mood * 0.6;
    }
  }
}

/** My own hand, in the space of the cards it holds: they are in the plane z = 0 and the thumb lies over them. */
export async function ownHand(): Promise<THREE.Group> {
  const file = await model('hand');
  return file.scene.clone();
}
