#!/usr/bin/env bash
# 테마 프로필 제거 후 원래 프로필을 기본으로 되돌립니다.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
source "$DIR/themes/${1:-thema-night}.conf"
BASE=/org/gnome/terminal/legacy/profiles:
ids=$(gsettings get org.gnome.Terminal.ProfilesList list | tr -d "[]',")
keep=(); target=""
for id in $ids; do
  if [[ "$(dconf read "$BASE/:$id/visible-name")" == "'$NAME'" ]]; then target="$id"; else keep+=("'$id'"); fi
done
[[ -n "$target" ]] || { echo "설치된 '$NAME' 프로필이 없습니다."; exit 0; }
new="[$(IFS=,; echo "${keep[*]}")]"; new="${new//,/, }"
gsettings set org.gnome.Terminal.ProfilesList list "$new"
[[ "$(gsettings get org.gnome.Terminal.ProfilesList default)" == "'$target'" ]] && \
  gsettings set org.gnome.Terminal.ProfilesList default "${keep[0]}"
dconf reset -f "$BASE/:$target/"
echo "제거 완료: $NAME"
