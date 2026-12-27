import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

/**
 * Joins all the still meshes under `root` that share a material into one, so the graphics card
 * gets a few big pieces instead of hundreds of tiny ones. Whatever is in `moving` is left alone.
 */
export function bake(root: THREE.Object3D, moving: THREE.Object3D[] = []): void {
  root.updateMatrixWorld(true);
  const inverse = root.matrixWorld.clone().invert();
  const skip = new Set(moving);
  const groups = new Map<string, THREE.Mesh[]>();
  const walk = (o: THREE.Object3D) => {
    if (skip.has(o)) return;
    const m = o as THREE.Mesh;
    if (m.isMesh && !Array.isArray(m.material)) {
      const key = `${m.material.uuid}:${m.castShadow}:${m.receiveShadow}`;
      groups.set(key, [...(groups.get(key) ?? []), m]);
    }
    o.children.forEach(walk);
  };
  root.children.forEach(walk);
  for (const list of groups.values()) {
    if (list.length < 2) continue;
    const parts = list.map((m) => {
      const g = m.geometry.index ? m.geometry.toNonIndexed() : m.geometry.clone();
      g.applyMatrix4(new THREE.Matrix4().multiplyMatrices(inverse, m.matrixWorld));
      for (const name of Object.keys(g.attributes)) if (!['position', 'normal', 'uv'].includes(name)) g.deleteAttribute(name);
      return g;
    });
    const joined = mergeGeometries(parts);
    parts.forEach((g) => g.dispose());
    if (!joined) continue;
    const first = list[0]!;
    const mesh = new THREE.Mesh(joined, first.material);
    mesh.castShadow = first.castShadow;
    mesh.receiveShadow = first.receiveShadow;
    for (const m of list) {
      m.geometry.dispose();
      // A mesh may carry others; they stay where they are.
      if (m.children.length === 0) m.removeFromParent();
      else m.visible = false;
    }
    root.add(mesh);
  }
}
