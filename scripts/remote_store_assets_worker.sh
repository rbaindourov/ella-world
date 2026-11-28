#!/usr/bin/env bash
# Executed on `water` (`robert@192.168.11.7`) by `scripts/remote_generate_store_assets.sh`.
set -euo pipefail

export PATH="$HOME/.cargo/bin:$HOME/android-build/bin:$PATH"
cd "$HOME/builds/ella-world/godot_client"

mkdir -p build .godot
: > build/.gdignore

echo "  -> Ensuring Godot 4.3 3D GLB & PBR assets are imported..."
godot4 --headless --path "$HOME/builds/ella-world/godot_client" --import < /dev/null

echo "  -> Rendering 5 real 3D Godot 4 scenes via Xvfb + OpenGL3..."
xvfb-run -a -s "-screen 0 2560x1600x24" \
  godot4 --rendering-driver opengl3 --path "$HOME/builds/ella-world/godot_client" \
  --script res://tests/capture_play_store_scenes.gd < /dev/null

echo "  -> Compositing Google Play Store PNG pack & metadata.json..."
python3 "$HOME/builds/ella-world/scripts/generate_play_store_assets.py"
