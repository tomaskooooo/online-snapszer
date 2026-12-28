#!/bin/bash
# run.sh "0 1 2 3" [render]   builds the people, two at a time
B="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"; cd "$(dirname "$0")"
for k in $1; do ( "$B" -b -P people.py -- $k $2 > snaps/log$k.txt 2>&1; if [ -z "$2" ]; then (cd ../public/scene && npx -y gltfpack -i person$k.glb -o person$k.glb -cc -kn -ke -vpf && ls -l person$k.glb | cut -c20-60); fi; grep -E "Error|Traceback|line [0-9]+, in|MISSING|EYETEX|HATBASE|SIZE|PALM" snaps/log$k.txt | sed "s/^/[$k] /" ) & [ $(jobs -r | wc -l) -ge 2 ] && wait -n; done; wait
