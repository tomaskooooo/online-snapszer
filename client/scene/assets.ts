import * as THREE from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

/** The models are made in Blender, see art/. Every file is fetched once and kept for the next game. */
const files = new Map<string, Promise<unknown>>();
const gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);

function once<T>(name: string, load: (url: string) => Promise<T>): Promise<T> {
  let p = files.get(name) as Promise<T> | undefined;
  if (!p) {
    const url = `/scene/${name}`;
    const wait = (ms: number) => new Promise((ok) => setTimeout(ok, ms));
    // A phone may lose the connection for a moment.
    p = load(url).catch(() => wait(1200).then(() => load(url)));
    p.catch(() => files.delete(name));
    files.set(name, p);
  }
  return p;
}

export const model = (name: string): Promise<GLTF> => once(`${name}.glb`, (u) => gltf.loadAsync(u));
export const light = (): Promise<THREE.DataTexture> => once('env.hdr', (u) => new HDRLoader().loadAsync(u));
export const picture = (name: string): Promise<THREE.Texture> =>
  once(`${name}.webp`, async (u) => {
    const t = await new THREE.TextureLoader().loadAsync(u);
    t.colorSpace = THREE.SRGBColorSpace;
    t.flipY = false;
    t.anisotropy = 8;
    return t;
  });
