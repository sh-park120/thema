#!/usr/bin/env bash
# Terminator 단축키 백업/복원: 설정의 [keybindings] 부분만 keybindings.conf 로 저장하거나 되돌립니다.
#
# 사용법: ./keybindings.sh save      # 현재 단축키 → keybindings.conf
#         ./keybindings.sh restore   # keybindings.conf → Terminator 설정 (기존 단축키는 교체)
# restore 전 원본 설정은 backup/ 에 저장됩니다. 테마 등 다른 설정은 바꾸지 않습니다.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
CFG="$HOME/.config/terminator/config"
KEYS="$DIR/keybindings.conf"

case "${1:-}" in
  save)
    [[ -f "$CFG" ]] || { echo "Terminator 설정 없음: $CFG"; exit 1; } ;;
  restore)
    [[ -f "$KEYS" ]] || { echo "단축키 백업 없음: $KEYS"; exit 1; }
    mkdir -p "$(dirname "$CFG")" "$DIR/backup"
    if [[ -f "$CFG" ]]; then cp "$CFG" "$DIR/backup/terminator-$(date +%Y%m%d-%H%M%S).config"; fi ;;
  -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
  *) sed -n '2,6p' "$0"; exit 1 ;;
esac

python3 -I - "$1" "$CFG" "$KEYS" <<'PY'
import sys
from configobj import ConfigObj
mode, cfg_path, keys_path = sys.argv[1:]
src, dst = (cfg_path, keys_path) if mode == "save" else (keys_path, cfg_path)
keys = ConfigObj(src, encoding="utf-8", file_error=True).get("keybindings")
if not keys:
    sys.exit(f"저장된 단축키가 없어 중단합니다: {src}")
out = ConfigObj(dst, encoding="utf-8")
out["keybindings"] = keys.dict()
out.write()
print(f"단축키 {len(keys)}개: {src} → {dst}")
PY
if [[ "$1" == restore ]]; then echo "Terminator를 완전히 종료한 뒤 다시 실행하세요."; fi
