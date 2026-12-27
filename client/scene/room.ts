import * as THREE from 'three';
import { bake } from './bake';
import { clothTexture, plateTexture, pusztaTexture, wallTexture, wood } from './textures';

export const TABLE_Y = 0.76;
/** The table top is an ellipse: RX to the sides, RZ front to back. */
export const RX = 1.24;
export const RZ = 0.98;

const std = (o: THREE.MeshStandardMaterialParameters) => new THREE.MeshStandardMaterial({ roughness: 0.8, ...o });

/** A village room: whitewashed walls, beams, a kemence, plates, paprika, and the table in the middle. */
export function buildRoom(): { group: THREE.Group; tick: (t: number) => void } {
  const root = new THREE.Group();
  const add = (g: THREE.BufferGeometry, m: THREE.Material, x: number, y: number, z: number, parent: THREE.Object3D = root) => {
    const o = new THREE.Mesh(g, m);
    o.position.set(x, y, z);
    o.castShadow = o.receiveShadow = true;
    parent.add(o);
    return o;
  };
  const lathe = (pts: [number, number][], m: THREE.Material, x: number, y: number, z: number, parent: THREE.Object3D = root) =>
    add(new THREE.LatheGeometry(pts.map(([a, b]) => new THREE.Vector2(a, b)), 40), m, x, y, z, parent);

  // ---- floor and walls
  const floorTex = wood('#7a4a28', '#2c170a', 10, 3);
  floorTex.repeat.set(1.5, 1.5);
  const floor = add(new THREE.PlaneGeometry(8, 7), std({ map: floorTex, roughness: 0.7 }), 0, 0, 0);
  floor.rotation.x = -Math.PI / 2;
  const wallTex = wallTexture();
  const wallMat = std({ map: wallTex, roughness: 0.95 });
  const back = add(new THREE.PlaneGeometry(6, 3), wallMat, 0, 1.5, -2.55);
  back.castShadow = false;
  for (const s of [-1, 1]) {
    const w = add(new THREE.PlaneGeometry(6, 3), wallMat, s * 3, 1.5, 0.45);
    w.rotation.y = -s * (Math.PI / 2);
    w.castShadow = false;
  }
  const beamTex = wood('#4a2c18', '#1a0d05', 1, 5, 1024, 128);
  const beam = std({ map: beamTex });
  add(new THREE.BoxGeometry(6, 0.2, 0.2), beam, 0, 2.1, -2.4);
  for (const x of [-2.93, 2.93]) add(new THREE.BoxGeometry(0.14, 3, 0.14), beam, x, 1.5, -2.48);

  // ---- window with the puszta behind it
  const win = new THREE.Group();
  win.position.set(0.98, 1.36, -2.53);
  root.add(win);
  const view = add(new THREE.PlaneGeometry(0.84, 0.92), new THREE.MeshBasicMaterial({ map: pusztaTexture(), toneMapped: false }), 0, 0, 0.005, win);
  view.castShadow = false;
  const frame = std({ color: '#3f6b46', roughness: 0.6 });
  for (const [w, h, x, y] of [[0.98, 0.08, 0, 0.49], [1.06, 0.07, 0, -0.49], [0.07, 1, -0.45, 0], [0.07, 1, 0.45, 0], [0.035, 0.94, 0, 0], [0.86, 0.035, 0, 0.12]] as const)
    add(new THREE.BoxGeometry(w, h, 0.07), frame, x, y, 0.03, win);
  const curtain = std({ color: '#f7f0e2', side: THREE.DoubleSide, roughness: 1 });
  for (const s of [-1, 1]) {
    const g = new THREE.PlaneGeometry(0.3, 1.02, 24, 1);
    const p = g.attributes.position!;
    for (let i = 0; i < p.count; i++) p.setZ(i, Math.sin(p.getX(i) * 62) * 0.022);
    add(g, curtain, s * 0.44, 0.02, 0.1, win);
  }
  // Geraniums on the sill.
  const pot = std({ color: '#b5562f' });
  const green = std({ color: '#3f7d3a' });
  const red = std({ color: '#d3202f' });
  for (const x of [-0.24, 0.24]) {
    lathe([[0, 0], [0.05, 0], [0.068, 0.1], [0.074, 0.1], [0.074, 0.12], [0, 0.12]], pot, x, -0.45, 0.14, win);
    for (let i = 0; i < 9; i++) {
      const a = i * 2.4;
      add(new THREE.IcosahedronGeometry(0.036, 1), green, x + Math.cos(a) * 0.055, -0.29 + (i % 3) * 0.022, 0.14 + Math.sin(a) * 0.045, win);
      if (i % 2) add(new THREE.IcosahedronGeometry(0.028, 1), red, x + Math.cos(a) * 0.06, -0.215 + (i % 4) * 0.022, 0.15 + Math.sin(a) * 0.04, win);
    }
  }

  // ---- painted plates
  const plateShape: [number, number][] = [[0, 0.012], [0.085, 0.012], [0.12, 0.028], [0.145, 0.032], [0.147, 0.022], [0.12, 0.012], [0.08, 0], [0, 0]];
  const plate = (x: number, y: number, z: number, kind: number, scale = 1) => {
    const g = new THREE.Group();
    lathe(plateShape, std({ color: '#f3ead6', roughness: 0.3 }), 0, 0, 0, g);
    const pic = add(new THREE.CircleGeometry(0.142, 40), std({ map: plateTexture(kind), roughness: 0.3 }), 0, 0.034, 0, g);
    pic.rotation.x = -Math.PI / 2;
    g.position.set(x, y, z);
    g.rotation.x = Math.PI / 2;
    g.scale.setScalar(scale);
    root.add(g);
  };
  plate(-0.62, 1.58, -2.52, 0);
  plate(-0.98, 1.42, -2.52, 1, 1.1);
  plate(-0.62, 1.22, -2.52, 2);
  plate(0.18, 1.62, -2.52, 1, 0.85);

  // ---- paprika and garlic strings hanging from the beam
  const pap = [std({ color: '#b3121d', roughness: 0.35 }), std({ color: '#d4311f', roughness: 0.35 })];
  const papG = new THREE.ConeGeometry(0.021, 0.115, 9);
  papG.translate(0, -0.05, 0);
  const garlic = std({ color: '#efe4d3', roughness: 0.7 });
  const garG = new THREE.SphereGeometry(0.03, 12, 10);
  for (const [x, kind] of [[-1.42, 0], [-1.24, 0], [0.4, 1], [1.62, 0], [1.8, 0], [1.98, 1]] as const) {
    for (let i = 0; i < 27; i++) {
      const a = i * 2.4;
      const o = add(kind ? garG : papG, kind ? garlic : pap[i % 2]!, x + Math.cos(a) * 0.032, 1.95 - i * 0.026, -2.4 + Math.sin(a) * 0.032);
      o.rotation.set(Math.sin(a) * -0.75, 0, Math.cos(a) * 0.75);
    }
  }

  // ---- kemence: the whitewashed bread oven in the corner
  const clay = std({ color: '#efe6d4', roughness: 0.95 });
  const oven = new THREE.Group();
  oven.position.set(-2.5, 0, -2.1);
  oven.scale.setScalar(0.92);
  oven.rotation.y = 0.62;
  root.add(oven);
  add(new THREE.BoxGeometry(1.35, 0.52, 1.1), std({ color: '#2c4f8f' }), 0, 0.26, 0, oven);
  add(new THREE.BoxGeometry(1.4, 0.06, 1.15), std({ color: '#2c4f8f' }), 0, 0.53, 0, oven);
  lathe([[0.52, 0], [0.52, 0.4], [0.46, 0.68], [0.33, 0.92], [0.2, 1.1], [0.17, 1.9]], clay, 0, 0.55, -0.02, oven);
  const mouthShape = new THREE.Shape();
  mouthShape.moveTo(-0.17, 0);
  mouthShape.lineTo(-0.17, 0.16);
  mouthShape.absarc(0, 0.16, 0.17, Math.PI, 0, true);
  mouthShape.lineTo(0.17, 0);
  const rim = add(new THREE.ExtrudeGeometry(mouthShape, { depth: 0.16, bevelSize: 0.025, bevelThickness: 0.02 }), std({ color: '#b5562f' }), 0, 0.6, 0.38, oven);
  rim.scale.set(1.12, 1.1, 1);
  const fireMat = new THREE.MeshBasicMaterial({ color: '#ff8a2a', toneMapped: false });
  add(new THREE.ShapeGeometry(mouthShape), fireMat, 0, 0.605, 0.571, oven).castShadow = false;
  const log = std({ color: '#2a140a' });
  for (let i = 0; i < 3; i++) add(new THREE.CylinderGeometry(0.026, 0.026, 0.28, 10), log, 0, 0.63 + (i === 2 ? 0.045 : 0), 0.59 + (i % 2) * 0.03, oven).rotation.z = Math.PI / 2 + (i - 1) * 0.12;
  const flames: THREE.Mesh[] = [];
  for (let i = 0; i < 5; i++) {
    const f = add(new THREE.ConeGeometry(0.036, 0.17, 10), new THREE.MeshBasicMaterial({ color: i % 2 ? '#ffd35a' : '#ff6a1c', toneMapped: false }), (i - 2) * 0.052, 0.73, 0.59, oven);
    f.castShadow = false;
    flames.push(f);
  }
  const fire = new THREE.PointLight('#ff8a3c', 3.2, 4, 1.8);
  fire.position.set(0, 0.8, 0.95);
  oven.add(fire);

  // ---- painted dresser (tálas) on the right
  const dresser = new THREE.Group();
  dresser.position.set(2.32, 0, -1.95);
  dresser.rotation.y = -0.62;
  root.add(dresser);
  const paintGreen = std({ color: '#2f5d43', roughness: 0.65 });
  add(new THREE.BoxGeometry(1.15, 0.86, 0.46), paintGreen, 0, 0.43, 0, dresser);
  add(new THREE.BoxGeometry(1.22, 0.05, 0.52), beam, 0, 0.88, 0, dresser);
  add(new THREE.BoxGeometry(1.15, 1.0, 0.04), paintGreen, 0, 1.4, -0.2, dresser);
  for (const y of [1.28, 1.66]) add(new THREE.BoxGeometry(1.15, 0.035, 0.24), beam, 0, y, -0.1, dresser);
  for (const s of [-1, 1]) {
    const door = add(new THREE.CircleGeometry(0.19, 32), std({ map: plateTexture(s + 1), roughness: 0.6 }), s * 0.28, 0.45, 0.236, dresser);
    door.castShadow = false;
  }
  const jugShape: [number, number][] = [[0, 0], [0.06, 0], [0.095, 0.07], [0.09, 0.14], [0.05, 0.2], [0.055, 0.25], [0.048, 0.25], [0.04, 0.2]];
  const glaze = ['#2c4f8f', '#b5562f', '#efe4d3', '#2f7d3a'].map((color) => std({ color, roughness: 0.25, side: THREE.DoubleSide }));
  const handleG = new THREE.TorusGeometry(0.05, 0.011, 8, 20, Math.PI);
  const jug = (x: number, y: number, z: number, k: number, s: number, parent: THREE.Object3D) => {
    const g = new THREE.Group();
    lathe(jugShape, glaze[k % 4]!, 0, 0, 0, g);
    add(handleG, glaze[k % 4]!, 0.075, 0.16, 0, g).rotation.z = -Math.PI / 2;
    g.position.set(x, y, z);
    g.scale.setScalar(s);
    parent.add(g);
  };
  [-0.42, -0.14, 0.14, 0.42].forEach((x, i) => jug(x, 1.3, -0.08, i, 1, dresser));
  [-0.3, 0.05, 0.36].forEach((x, i) => jug(x, 0.905, -0.02, i + 1, 1.25, dresser));

  // ---- the table
  const tableTex = wood('#8a5429', '#2f1707', 6, 9);
  const top = add(new THREE.CylinderGeometry(1, 0.98, 0.055, 80), std({ map: tableTex, roughness: 0.45 }), 0, TABLE_Y - 0.0285, 0);
  top.scale.set(RX, 1, RZ);
  const cloth = add(new THREE.CircleGeometry(1, 96), std({ map: clothTexture(), roughness: 0.92 }), 0, TABLE_Y + 0.001, 0);
  cloth.rotation.x = -Math.PI / 2;
  cloth.scale.set(RX * 0.93, RZ * 0.93, 1);
  cloth.castShadow = false;
  lathe([[0.42, 0], [0.4, 0.06], [0.12, 0.14], [0.1, 0.45], [0.16, 0.6], [0.4, 0.71]], std({ map: beamTex }), 0, 0, 0);

  // ---- pálinka, glasses and pogácsa, placed where they do not cover a card
  const glass = new THREE.MeshPhysicalMaterial({ color: '#dff0e2', roughness: 0.05, transparent: true, opacity: 0.38, side: THREE.DoubleSide, depthWrite: false });
  const drink = new THREE.MeshStandardMaterial({ color: '#e3a23a', roughness: 0.1, transparent: true, opacity: 0.8 });
  const bottle = new THREE.Group();
  lathe([[0, 0], [0.047, 0], [0.05, 0.01], [0.05, 0.13], [0.018, 0.185], [0.017, 0.25], [0.021, 0.255]], glass, 0, 0, 0, bottle);
  lathe([[0, 0.006], [0.044, 0.006], [0.045, 0.115], [0, 0.115]], drink, 0, 0, 0, bottle);
  lathe([[0, 0.245], [0.016, 0.245], [0.018, 0.28], [0, 0.28]], std({ color: '#a8733f' }), 0, 0, 0, bottle);
  const label = add(new THREE.CylinderGeometry(0.0512, 0.0512, 0.07, 32, 1, true, -1, 2), std({ map: plateTexture(1) }), 0, 0.07, 0, bottle);
  label.castShadow = false;
  bottle.name = 'palinka';
  bottle.position.y = TABLE_Y;
  root.add(bottle);
  for (const [x, z] of [[0.1, 0.03], [0.05, 0.1]] as const) {
    lathe([[0, 0.008], [0.017, 0.008], [0.024, 0.06], [0.022, 0.06]], glass, x, 0, z, bottle);
    lathe([[0, 0.01], [0.016, 0.01], [0.02, 0.038], [0, 0.038]], drink, x, 0, z, bottle);
  }
  const bowl = new THREE.Group();
  lathe([[0, 0], [0.05, 0], [0.1, 0.035], [0.118, 0.06], [0.11, 0.06], [0.09, 0.036], [0, 0.016]], glaze[0]!, 0, 0, 0, bowl);
  const crust = std({ color: '#d99a45', roughness: 0.6 });
  const crumb = std({ color: '#f0cf8d', roughness: 0.8 });
  for (let i = 0; i < 7; i++) {
    const a = i * 1.05;
    const r = i === 6 ? 0 : 0.055;
    const y = i === 6 ? 0.075 : 0.045;
    add(new THREE.CylinderGeometry(0.03, 0.03, 0.026, 20), crumb, Math.cos(a) * r, y, Math.sin(a) * r, bowl);
    add(new THREE.SphereGeometry(0.03, 20, 8, 0, Math.PI * 2, 0, Math.PI / 2), crust, Math.cos(a) * r, y + 0.012, Math.sin(a) * r, bowl).scale.y = 0.45;
  }
  bowl.name = 'pogacsa';
  bowl.position.y = TABLE_Y;
  root.add(bowl);
  bake(bowl);
  bake(root, [...flames, bottle, bowl]);

  return {
    group: root,
    tick: (t) => {
      const f = 0.85 + Math.sin(t * 11) * 0.08 + Math.sin(t * 17.3) * 0.07;
      fire.intensity = 3.2 * f;
      flames.forEach((m, i) => m.scale.set(1, 0.75 + 0.45 * Math.abs(Math.sin(t * (6 + i) + i * 2)), 1));
    },
  };
}
