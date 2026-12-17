#!/usr/bin/env bash
# Terminator 단축키 백업/복원: 설정의 [keybindings] 부분만 keybindings.conf 로 저장하거나 되돌립니다.
#
# 사용법: ./keybindings.sh save                      # 현재 단축키 → keybindings.conf
#         ./keybindings.sh restore                   # 목록을 보고 복원할 항목 선택
#         ./keybindings.sh restore split_horiz 'switch_to_tab_*'  # 이름(와일드카드 가능)으로 선택
#         ./keybindings.sh restore --all             # 전체 복원 (백업에 없는 기존 단축키는 제거)
# 일부만 복원하면 선택하지 않은 단축키는 그대로 둡니다.
# 원본 설정은 바꾸기 전에 backup/ 에 저장됩니다. 테마 등 다른 설정은 바꾸지 않습니다.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
usage() { sed -n '2,9p' "$0"; }
case "${1:-}" in
  save|restore) ;;
  -h|--help) usage; exit 0 ;;
  *) usage; exit 1 ;;
esac

# 코드는 fd 3 으로 넘겨 표준 입력을 항목 선택에 쓸 수 있게 함
python3 -I /dev/fd/3 "$DIR" "$HOME/.config/terminator/config" "$@" 3<<'PY'
import fnmatch, os, shutil, sys, time
from configobj import ConfigObj

root, cfg_path, mode, *args = sys.argv[1:]
keys_path = os.path.join(root, "keybindings.conf")


def load(path):
    if not os.path.isfile(path):
        sys.exit(f"파일 없음: {path}")
    keys = ConfigObj(path, encoding="utf-8").get("keybindings")
    if not keys:
        sys.exit(f"저장된 단축키가 없어 중단합니다: {path}")
    return keys.dict()


def parse(text, names):
    """'1 3-5' 같은 번호 입력을 이름 목록으로 바꿈. 잘못된 입력이면 ValueError."""
    picked = set()
    for part in text.replace(",", " ").split():
        lo, sep, hi = part.partition("-")
        lo = int(lo)
        hi = int(hi) if sep else lo
        if not 1 <= lo <= hi <= len(names):
            raise ValueError(part)
        picked.update(range(lo, hi + 1))
    return [names[i - 1] for i in sorted(picked)]


if mode == "save":
    if args:
        sys.exit("save 는 추가 인자를 받지 않습니다.")
    keys = load(cfg_path)
    out = ConfigObj(keys_path, encoding="utf-8")
    out["keybindings"] = keys
    out.write()
    print(f"단축키 {len(keys)}개 저장: {keys_path}")
    sys.exit()

saved = load(keys_path)
names = list(saved)
cfg = ConfigObj(cfg_path, encoding="utf-8")
current = cfg.get("keybindings", {})
extra = [n for n in current if n not in saved]
restore_all = args == ["--all"]

if restore_all:
    chosen = names
elif args:
    chosen = []
    for pattern in args:
        hits = fnmatch.filter(names, pattern)
        if not hits:
            sys.exit(f"백업에 없는 항목: {pattern}\n가능한 항목: {', '.join(names)}")
        chosen += [n for n in hits if n not in chosen]
else:
    print("복원할 수 있는 단축키 (* = 현재 설정과 다름)")
    for i, n in enumerate(names, 1):
        differs = current.get(n) != saved[n]
        note = f"  (현재: {current.get(n, '설정 없음')})" if differs else ""
        print(f"{'*' if differs else ' '}{i:3}) {n:20} {saved[n]}{note}")
    if extra:
        print(f"백업에 없는 현재 단축키 (a 선택 시 제거): {', '.join(extra)}")
    while True:
        try:
            text = input("복원할 번호 (예: 1 3-5, a=전체, Enter=취소): ").strip()
        except (EOFError, KeyboardInterrupt):
            text = ""
            print()
        if not text:
            sys.exit("취소했습니다. 바뀐 것은 없습니다.")
        if text.lower() == "a":
            restore_all, chosen = True, names
            break
        try:
            chosen = parse(text, names)
        except ValueError:
            chosen = []
        if chosen:
            break
        print(f"1~{len(names)} 사이의 번호를 입력하세요.")

changed = [n for n in chosen if current.get(n) != saved[n]]
removed = extra if restore_all else []
if not changed and not removed:
    print("선택한 단축키가 이미 백업과 같습니다. 바뀐 것은 없습니다.")
    sys.exit()

os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
if os.path.isfile(cfg_path):
    os.makedirs(os.path.join(root, "backup"), exist_ok=True)
    shutil.copy2(cfg_path, os.path.join(root, "backup", time.strftime("terminator-%Y%m%d-%H%M%S.config")))
target = cfg.setdefault("keybindings", {})
for n in changed:
    print(f"복원: {n} = {saved[n]}")
    target[n] = saved[n]
for n in removed:
    print(f"제거: {n}")
    del target[n]
cfg.write()
print("Terminator를 완전히 종료한 뒤 다시 실행하세요.")
PY
