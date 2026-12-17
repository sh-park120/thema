#!/usr/bin/env bash
# Terminator 테마 설치: themes/*.conf 를 Terminator 프로필로 등록(같은 이름이면 갱신)합니다.
# [[default]] 프로필은 --default 를 줄 때만 바꿉니다. 원본 설정은 backup/ 에 저장됩니다.
#
# 사용법: ./install-terminator.sh thema-deepforest          # 프로필로만 추가
#         ./install-terminator.sh --all                     # themes/ 의 모든 테마를 프로필로 추가
#         ./install-terminator.sh thema-deepforest --default # 프로필 추가 + 기본(default) 색도 변경
# 테마 이름은 짧게(Deepsea) 또는 표시 이름("Thema Deepsea")으로 써도 됩니다.
# 새 프로필은 default 프로필의 색 이외 설정(글꼴, 커서 깜빡임 등)을 이어받습니다.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
SET_DEFAULT=0; THEMES=()
for a in "$@"; do
  case "$a" in
    --default) SET_DEFAULT=1 ;;
    --all) for f in "$DIR"/themes/*.conf; do THEMES+=("$(basename "$f" .conf)"); done ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) THEMES+=("$a") ;;
  esac
done
(( ${#THEMES[@]} )) || { sed -n '2,9p' "$0"; exit 1; }
(( SET_DEFAULT && ${#THEMES[@]} > 1 )) && { echo "--default 는 테마 하나와 함께만 쓸 수 있습니다."; exit 1; }
# 테마 이름 해석: 파일명(thema-deepsea), 짧은 이름(Deepsea), 표시 이름("Thema Deepsea") 모두 허용
for i in "${!THEMES[@]}"; do
  t="${THEMES[$i]}"
  [[ -f "$DIR/themes/$t.conf" ]] && continue
  n="${t,,}"; n="${n// /-}"; n="thema-${n#thema-}"
  [[ -f "$DIR/themes/$n.conf" ]] || {
    { echo "테마 없음: $t"; echo "사용 가능한 테마:"
      for f in "$DIR"/themes/*.conf; do echo "  $(basename "$f" .conf)"; done; } >&2
    exit 1
  }
  THEMES[i]="$n"
done

CFG="$HOME/.config/terminator/config"
mkdir -p "$(dirname "$CFG")" "$DIR/backup"
[[ -f "$CFG" ]] && cp "$CFG" "$DIR/backup/terminator-$(date +%Y%m%d-%H%M%S).config"

for t in "${THEMES[@]}"; do
  ( # 서브셸: 테마마다 변수를 새로 읽음
  source "$DIR/themes/$t.conf"
  export T_NAME="$NAME" T_BG="$BACKGROUND" T_FG="$FOREGROUND" T_CBG="$CURSOR_BG" T_CFG="$CURSOR_FG" \
         T_PAL="$(IFS=:; echo "${PALETTE[*]}")" T_PATH="$CFG" T_DEFAULT="$SET_DEFAULT"
  python3 -I - <<'PY'
import os
from configobj import ConfigObj
e = os.environ
cfg = ConfigObj(e["T_PATH"], encoding="utf-8")
profiles = cfg.setdefault("profiles", {})
base = profiles.setdefault("default", {})
theme = {
    "background_color": e["T_BG"], "foreground_color": e["T_FG"],
    "cursor_color_default": "False", "cursor_bg_color": e["T_CBG"], "cursor_fg_color": e["T_CFG"],
    "palette": e["T_PAL"], "background_type": "solid", "background_darkness": "1.0",
    "use_theme_colors": "False", "bold_is_bright": "True",
}
name = e["T_NAME"]
if name not in profiles:  # 새 프로필: default 의 색 이외 설정을 이어받음
    profiles[name] = {k: v for k, v in base.items() if k not in theme}
profiles[name].update(theme)
if e["T_DEFAULT"] == "1":
    base.update(theme)
cfg.write()
PY
  echo "프로필 등록: $NAME$( (( SET_DEFAULT )) && echo ' (+ default 색 변경)')"
  )
done
echo "Terminator를 완전히 종료한 뒤 다시 실행하세요. 프로필 전환: 터미널 우클릭 → 프로필 / 새 창 기본으로 쓰려면: ./install-terminator.sh <테마> --default"
