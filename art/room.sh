#!/bin/bash
# room.sh [size] [samples]   bakes the room and puts it into the game
B="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"; cd "$(dirname "$0")"
"$B" -b -P room.py -- bake ${1:-4096} ${2:-128} > snaps/bake.txt 2>&1; grep -E "rror:|TURNED|BAKED|TRIS|SIZE|DONE" snaps/bake.txt
python finish.py 2048 && cd ../public/scene && npx -y gltfpack -i room.glb -o room.glb -cc -kn -vpf -vtf -kv
