import * as THREE from 'three';
import { model, picture } from './assets';

export const TABLE_Y = 0.76;
/** Half axes of the oval table. */
export const RX = 1.24;
export const RZ = 0.98;

/** The village room. Its light was worked out in Blender and is painted on, so it costs nothing to draw. */
export class Room {
  readonly group = new THREE.Group();
  private glow: THREE.Sprite;
  private gone = false;

  constructor() {
    const c = document.createElement('canvas');
    c.width = c.height = 64;
    const x = c.getContext('2d')!;
    const g = x.createRadialGradient(32, 32, 0, 32, 32, 32);
    g.addColorStop(0, 'rgba(255,150,60,1)');
    g.addColorStop(0.4, 'rgba(255,100,25,.4)');
    g.addColorStop(1, 'rgba(255,80,10,0)');
    x.fillStyle = g;
    x.fillRect(0, 0, 64, 64);
    this.glow = new THREE.Sprite(
      new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(c), blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, opacity: 0 }),
    );
    this.glow.position.set(-2.16, 0.68, -1.65);
    this.glow.scale.set(0.62, 0.5, 1);

    // Only the shadows of the cards and the people fall on the painted table while playing.
    const shade = new THREE.Mesh(new THREE.CircleGeometry(1, 72), new THREE.ShadowMaterial({ color: '#0a0503', opacity: 0.5, depthWrite: false }));
    shade.rotation.x = -Math.PI / 2;
    shade.scale.set(RX, RZ, 1);
    shade.position.y = TABLE_Y + 0.0032;
    shade.receiveShadow = true;
    this.group.add(shade);
  }

  async load(): Promise<void> {
    const [room, props, ...maps] = await Promise.all([model('room'), model('props'), ...['room', 'deco', 'table'].map(picture)]);
    if (this.gone) return;
    const still = room.scene.clone();
    still.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh) return;
      const name = o.name;
      const map = maps[['room', 'deco', 'table'].indexOf(name)];
      m.material = new THREE.MeshBasicMaterial({ map, toneMapped: false, side: THREE.DoubleSide });
    });
    const loose = props.scene.clone();
    loose.traverse((o) => {
      o.castShadow = (o as THREE.Mesh).isMesh;
    });
    this.group.add(still, this.glow);
    for (const n of ['palinka', 'pogacsa']) {
      const o = loose.getObjectByName(n);
      if (o) this.group.add(o);
    }
    this.place(...this.spots);
  }

  private spots: [number, number, number, number] = [-0.62, -0.46, 0.62, -0.44];
  /** Where the bottle and the bowl stand: x and z of each. */
  place(a: number, b: number, c: number, d: number): void {
    this.spots = [a, b, c, d];
    this.group.getObjectByName('palinka')?.position.set(a, TABLE_Y + 0.002, b);
    this.group.getObjectByName('pogacsa')?.position.set(c, TABLE_Y + 0.002, d);
  }

  /** The fire in the oven breathes. */
  tick(t: number): void {
    this.glow.material.opacity = 0.2 + 0.05 * Math.sin(t * 7.3) + 0.04 * Math.sin(t * 12.7 + 1) + 0.03 * Math.sin(t * 3.1);
  }

  dispose(): void {
    this.gone = true;
  }
}
