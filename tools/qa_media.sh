#!/bin/sh
# Generate lossless Resolve QA sources independently of the FilmLab renderer.
set -eu
cd "$(dirname "$0")/.."
out=build/qa-media
mkdir -p "$out"
test -s "$out/kodim23.png" || curl -fsSL https://r0k.us/graphics/kodak/kodak/kodim23.png -o "$out/kodim23.png"
# Checker, radial frequency sweep, 5-degree edge and low/full/high ramps.
ffmpeg -v error -y -f lavfi -i "colorchart=patch_size=160x180,format=gbrp16le[a];nullsrc=s=960x720,format=gray16le,geq=lum='if(lt(X,720),32767*(1+sin(PI*((X-360)^2+(Y-360)^2)/720)),if(gt(X,840+0.08749*(Y-360)),58982,6553))',format=gbrp16le[b];[a][b]hstack[top];nullsrc=s=1920x360,format=gray16le,geq=lum='65535*if(lt(Y,120),X/1919,if(lt(Y,240),X/19190,0.9+X/19190))',format=gbrp16le[ramps];[top][ramps]vstack,format=rgb48be" -frames:v 1 "$out/FilmLab-target.png"
for bits in 8 10 12 14 16; do
  fmt=gbrp${bits}le
  if [ "$bits" = 8 ]; then fmt=bgr0; fi
  ffmpeg -v error -y -loop 1 -framerate 24 -i "$out/FilmLab-target.png" -frames:v 4 -pix_fmt "$fmt" -c:v ffv1 -level 3 "$out/target-${bits}bit.mov"
done
