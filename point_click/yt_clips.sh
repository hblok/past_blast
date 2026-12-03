#!/bin/bash
# Download a short low-res clip of a YouTube longplay and extract frames (private study; output stays untracked).
# usage: yt_clips.sh <key> <video-id> <start hh:mm:ss> <end hh:mm:ss>
set -u
key=$1; id=$2; s=$3; e=$4
D="$(dirname "$0")/sources_raw/yt/$key"; mkdir -p "$D/frames"
timeout 600 ~/.local/bin/yt-dlp --no-playlist --no-warnings -f "bv*[height<=480]/b[height<=480]" \
  --download-sections "*$s-$e" --force-keyframes-at-cuts -o "$D/clip.%(ext)s" "https://www.youtube.com/watch?v=$id" \
  && clip=$(ls "$D"/clip.* | head -1) \
  && timeout 300 ffmpeg -loglevel error -y -i "$clip" -vf fps=1/10 -q:v 3 "$D/frames/f_%03d.jpg" \
  && echo "$key: $(ls "$D/frames" | wc -l) frames" || echo "$key: FAILED"
