#!/bin/sh
# Holt three.js 0.147.0 (MIT) für die App. Die Dateien liegen absichtlich nicht im Repo.
set -e
cd "$(dirname "$0")"
t=$(mktemp -d)
(cd "$t" && npm pack -s three@0.147.0 && tar xzf three-0.147.0.tgz)
cp "$t/package/build/three.min.js" "$t/package/examples/js/controls/OrbitControls.js" .
rm -r "$t"
sha256sum -c <<EOF
b4c6e53f98538535b11fd6655627d47fb5877b3ad972568bff0a7026c4b6d5c4  OrbitControls.js
f34446bf875b5fb0dcd93819ffe1d9e182d46634ee855f5d904c6c4ac7cdbc95  three.min.js
EOF
