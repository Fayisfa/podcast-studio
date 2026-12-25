#!/usr/bin/env bash
# One command to install everything. Safe to run again: finished parts are skipped.
#   ./setup.sh               English episodes
#   ./setup.sh --translate   also get the larger model that turns other languages into English captions
#   ./setup.sh --no-models   skip the speech/face models and the public skills (small, offline-friendly install)
set -euo pipefail
cd "$(dirname "$0")"
TRANSLATE=0; MODELS=1
for a in "$@"; do case "$a" in
  --translate) TRANSLATE=1;; --no-models) MODELS=0;;
  *) echo "Unknown option: $a"; exit 2;; esac; done
say() { printf '\n== %s\n' "$*"; }

say "1/5 Programs"
need=()
command -v ffmpeg >/dev/null || need+=(ffmpeg)
command -v whisper-cli >/dev/null || need+=(whisper-cpp)
command -v node >/dev/null || need+=(node)
command -v uv >/dev/null || need+=(uv)
if [ ${#need[@]} -gt 0 ]; then
  if command -v brew >/dev/null; then brew install "${need[@]}"
  else echo "Please install these first: ${need[*]}  (on a Mac, get Homebrew from https://brew.sh)"; exit 1; fi
fi
echo "ok"

say "2/5 Python packages"
[ -x .venv/bin/python ] || uv venv -q .venv
uv pip install -q --python .venv/bin/python -r requirements.txt
echo "ok"

say "3/5 Animation engine"
if [ -f package-lock.json ]; then npm ci --silent --no-audit --no-fund; else npm install --silent --no-audit --no-fund; fi
echo "ok"

fetch() { # url file minimum-bytes
  if [ -s "$2" ]; then echo "already here: $2"; return; fi
  echo "downloading $2"
  curl -fL --retry 3 -C - --progress-bar -o "$2.part" "$1"
  [ "$(wc -c < "$2.part")" -ge "$3" ] || { echo "Download of $2 looks incomplete. Run ./setup.sh again."; exit 1; }
  mv "$2.part" "$2"
}
clone() { # repo folder commit
  if [ -d "$2" ]; then echo "already here: $2"; return; fi
  git clone -q "https://github.com/$1.git" "$2.part"
  git -C "$2.part" checkout -q "$3"
  mv "$2.part" "$2"; echo "added $2"
}
guides() { # folder tag commit: only the drawing guides /animate reads, without the rest of that big project
  if [ -d "$1" ]; then echo "already here: $1"; return; fi
  rm -rf "$1.part"; mkdir -p "$(dirname "$1")"
  git -c advice.detachedHead=false clone -q --depth 1 --branch "$2" --filter=blob:none --no-checkout https://github.com/heygen-com/hyperframes.git "$1.part" ||
    { echo "The drawing guides could not be downloaded. Run ./setup.sh again later."; return 0; }
  [ "$(git -C "$1.part" rev-parse HEAD)" = "$3" ] || { echo "The drawing guides changed at their source, so they were not installed."; rm -rf "$1.part"; return; }
  git -C "$1.part" sparse-checkout set --no-cone /LICENSE /skills/{faceless-explainer,hyperframes,hyperframes-core,hyperframes-animation,hyperframes-creative,media-use}/ /registry/components/{torn-paper-rip,paper-collage-reveal}/
  git -C "$1.part" checkout -q "$3"
  rm -rf "$1.part/.git"; echo "skills $2 ($3)" > "$1.part/VERSION"
  mv "$1.part" "$1"; echo "added $1"
}
say "4/5 Speech and face models"
if [ $MODELS = 1 ]; then
  mkdir -p models
  W=https://huggingface.co/ggerganov/whisper.cpp/resolve/main
  fetch $W/ggml-large-v3-turbo.bin models/ggml-large-v3-turbo.bin 1500000000
  [ $TRANSLATE = 0 ] || fetch $W/ggml-large-v3.bin models/ggml-large-v3.bin 3000000000
  fetch https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx models/yunet.onnx 200000
else echo "skipped"; fi

say "5/5 Public skills (pinned versions)"
if [ $MODELS = 1 ]; then
  clone kurbaitaev/ghost-editor .claude/skills/ghost-editor ce172726c36293722b08eb57b5b307d4f06389e8
  clone louisedesadeleer/clipify .claude/skills/clipify 4cf39e798693c1e4c810f942ad7d2d6d019c4bd7
  guides vendor/hyperframes v0.8.159 f35b05fba0e8562b44a1edcf46ac2c1b79c1bca7
else echo "skipped"; fi

# Start from the neutral look; never overwrite branding that is already there
for f in brand.yaml logo.png; do [ -e "brand/$f" ] || cp "brand/starter/$f" "brand/$f"; done

say "Check"
./bin/studio doctor
