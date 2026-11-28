#!/usr/bin/env bash
# Offloads real 3D Godot 4.3 scene rendering (`capture_play_store_scenes.gd` under `xvfb-run` +
# OpenGL3) and Play Store graphic compositing (`generate_play_store_assets.py`) onto
# `water` (`robert@192.168.11.7`), then syncs `store_listing/` back into the local repository.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

HOST="${ELLA_BUILD_HOST:-robert@192.168.11.7}"
REMOTE_DIR="~/builds/ella-world"

echo "🔄 [1/4] Syncing shared GLB/PBR assets & scripts to ${HOST}:${REMOTE_DIR}..."
./scripts/sync_godot_assets.sh
ssh -o BatchMode=yes "${HOST}" "mkdir -p ${REMOTE_DIR}"
rsync -az \
  --exclude '.git/' \
  --exclude '/target/' \
  --exclude '/data/' \
  --exclude '/scratch/' \
  --exclude '/godot_client/.godot/' \
  --exclude '/godot_client/android/' \
  --exclude '/godot_client/android_gradle/' \
  --exclude '/godot_client/build/' \
  --exclude '/godot_client/bin/*.so' \
  --exclude '/godot_client/rust_opus/target/' \
  --exclude '/public/download/*.apk' \
  --exclude '/public/download/*.aab' \
  "${REPO_ROOT}/" "${HOST}:${REMOTE_DIR}/"

echo "🎨 [2/4] Rendering 5 high-resolution 3D Godot 4 scenes & Play Store assets on ${HOST}..."
ssh -o BatchMode=yes "${HOST}" "bash ${REMOTE_DIR}/scripts/remote_store_assets_worker.sh"

echo "📥 [3/4] Pulling generated store_listing/ pack back from ${HOST}..."
mkdir -p "${REPO_ROOT}/store_listing"
rsync -az "${HOST}:${REMOTE_DIR}/store_listing/" "${REPO_ROOT}/store_listing/"

echo "✅ [4/4] Play Store assets ready in ${REPO_ROOT}/store_listing/"
ls -lh "${REPO_ROOT}/store_listing/"
