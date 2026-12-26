#!/usr/bin/env bash
# Fetches the pinned arm repository and builds it in its own workspace, below
# HomeMy's. Nothing is started, and no motor is touched.
#
#   source /opt/ros/jazzy/setup.bash
#   integration/arm/build_arm.sh [workspace]
#   source <workspace>/install/setup.bash
#
# Default workspace: ~/homemy_arm_ws. Missing ROS packages are named, not
# installed.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
workspace="${1:-$HOME/homemy_arm_ws}"
repos="$here/roboterarm-robstride.repos"

url="$(sed -n 's/^ *url: *//p' "$repos")"
version="$(sed -n 's/^ *version: *//p' "$repos")"
if [[ -z "$url" || ! "$version" =~ ^[0-9a-f]{40}$ ]]; then
  echo "Cannot read url and pinned commit from $repos" >&2
  exit 1
fi

source_dir="$workspace/src/roboterarm-robstride"
mkdir -p "$source_dir"
cd "$source_dir"
if [[ ! -d .git ]]; then
  git init -q
fi
if [[ -n "$(git status --porcelain)" ]]; then
  echo "$source_dir holds changes of its own. Changes to the arm belong into its own repository." >&2
  exit 1
fi
git fetch -q --depth 1 "$url" "$version"
git checkout -q --detach FETCH_HEAD
if [[ "$(git rev-parse HEAD)" != "$version" ]]; then
  echo "Fetched commit is not the pinned one." >&2
  exit 1
fi

cd "$workspace"
if command -v rosdep > /dev/null && ! rosdep check --from-paths src --ignore-src > rosdep.log 2>&1; then
  grep -v '^All system' rosdep.log >&2 || true
  echo "Install what is missing with: rosdep install --from-paths $workspace/src --ignore-src" >&2
  exit 1
fi
colcon build --base-paths src
echo "Built the arm at $version in $workspace"
