#!/usr/bin/env bash
# GNOME Terminal 테마 설치: 새 프로필을 만들고 기본 프로필로 지정합니다.
# 사용법: ./install.sh [테마이름]   (기본: thema-night)
#         ./install.sh thema-night --no-default   # 기본 프로필로 지정하지 않음
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
THEME="${1:-thema-night}"
SET_DEFAULT=1; [[ "${2:-}" == "--no-default" ]] && SET_DEFAULT=0
CONF="$DIR/themes/$THEME.conf"
[[ -f "$CONF" ]] || { echo "테마 없음: $CONF"; exit 1; }
source "$CONF"

BASE=/org/gnome/terminal/legacy/profiles:
# 백업
mkdir -p "$DIR/backup"
dconf dump "$BASE/" > "$DIR/backup/profiles-$(date +%Y%m%d-%H%M%S).dconf"

# 같은 이름의 프로필이 있으면 재사용
UUID=""
for id in $(gsettings get org.gnome.Terminal.ProfilesList list | tr -d "[]',"); do
  [[ "$(dconf read "$BASE/:$id/visible-name")" == "'$NAME'" ]] && UUID="$id"
done
if [[ -z "$UUID" ]]; then
  UUID="$(uuidgen)"
  LIST="$(gsettings get org.gnome.Terminal.ProfilesList list)"
  gsettings set org.gnome.Terminal.ProfilesList list "${LIST%]*}, '$UUID']"
fi

P="$BASE/:$UUID"
pal="["; for c in "${PALETTE[@]}"; do pal+="'$c', "; done; pal="${pal%, }]"
dconf write "$P/visible-name"            "'$NAME'"
dconf write "$P/use-theme-colors"        false
dconf write "$P/background-color"        "'$BACKGROUND'"
dconf write "$P/foreground-color"        "'$FOREGROUND'"
dconf write "$P/palette"                 "$pal"
dconf write "$P/bold-color-same-as-fg"   false
dconf write "$P/bold-color"              "'$BOLD'"
dconf write "$P/bold-is-bright"          true
dconf write "$P/cursor-colors-set"       true
dconf write "$P/cursor-background-color" "'$CURSOR_BG'"
dconf write "$P/cursor-foreground-color" "'$CURSOR_FG'"
dconf write "$P/cursor-shape"            "'ibeam'"
dconf write "$P/cursor-blink-mode"       "'on'"
dconf write "$P/highlight-colors-set"    true
dconf write "$P/highlight-background-color" "'$HIGHLIGHT_BG'"
dconf write "$P/highlight-foreground-color" "'$HIGHLIGHT_FG'"
dconf write "$P/use-transparent-background" false
dconf write "$P/scrollbar-policy"        "'never'"
dconf write "$P/audible-bell"            false

(( SET_DEFAULT )) && gsettings set org.gnome.Terminal.ProfilesList default "$UUID"
echo "설치 완료: $NAME ($UUID)$( (( SET_DEFAULT )) && echo ' — 기본 프로필로 지정됨')"
echo "새 터미널 창을 열면 적용됩니다."
