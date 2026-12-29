#!/bin/bash
# arm_holen.sh <Arbeitsordner>: holt die Beschreibung der Arme in der festgelegten Fassung (integration/arm) und baut sie dort. Der L2 blendet die
# Arme danach aus und schützt sie, auch wenn sie nur hängen. Danach: source <Arbeitsordner>/install/setup.bash
set -euo pipefail
hier="$(cd "$(dirname "$0")/../.." && pwd)"
liste="$hier/integration/arm/roboterarm-robstride.repos"
git init -q "$1/src/arm"
cd "$1/src/arm"
git fetch -q --depth 1 "$(sed -n 's/^ *url: *//p' "$liste")" "$(sed -n 's/^ *version: *//p' "$liste")"
git checkout -q --detach FETCH_HEAD
cd "$1"
colcon build --base-paths src --packages-select roboterarm_description
