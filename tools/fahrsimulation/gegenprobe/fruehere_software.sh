#!/usr/bin/env bash
# fruehere_software.sh <Commit>: Setzt die Software des Roboters auf einen früheren Stand, für einen Vergleich im heutigen Prüfstand.
# Zum Prüfstand gehören die Simulation (src/homemy_simulation) und alles unter tools/, das bleibt, wie es ist. Verändert die Arbeitskopie.
set -euo pipefail
cd "$(dirname "$0")/../../.."
git config --global --add safe.directory "$PWD"
git cat-file -e "$1^{commit}" 2>/dev/null || git fetch -q --depth=1 origin "$1"
find src -mindepth 1 -maxdepth 1 -type d ! -name homemy_simulation -exec rm -rf {} +
git ls-tree -d --name-only "$1" src/ | grep -v '^src/homemy_simulation$' | xargs git checkout -q "$1" --
echo "Software des Roboters von $1: $(git diff --cached --shortstat HEAD -- src)"
