# The 3D scene

Made with Blender 5.3. The game only needs the results in `public/scene/`; nothing here runs in the build.

1. `python paint.py`, `python puszta.py`: paint the embroidery, the plates and the view (into `tex/`, not in git)
2. `bash run.sh "0 1 2 3"`: the four villagers. Needs the MPFB extension and the MakeHuman assets (CC0)
3. `blender -b -P people.py -- 0 hands`: my own hand
4. `bash room.sh`: the room, its light baked into pictures. Textures from Poly Haven (CC0)
5. `blender -b -P room.py -- props`: bottle, bowl and `env.hdr`, the light that falls on people and cards

After 3 and 5 compress the models: `npx gltfpack -i x.glb -o x.glb -cc -kn -vpf`.
`blender -b -P room.py -- look` renders a quick preview into `snaps/`.
