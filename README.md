# Thema

[Terminator](https://gnome-terminator.org/)용 색 테마 모음입니다. 테마 생성기, 단축키 백업/복원 스크립트, 셸 뒤로 바다 생물이 헤엄치는 터미널 수족관이 함께 들어 있습니다.

## 테마

| 이름 | 분위기 | 배경 | 글자 | 커서 |
|---|---|---|---|---|
| `thema-deepsea` | 심해 남색 + 별빛 아이보리 | `#010C1F` | `#F6EFD5` | `#55E3E3` |
| `thema-abyss` | 깊은 바다 + 노르스름한 별빛 | `#030A14` | `#FFF4D6` | `#7AE8EE` |
| `thema-deepforest` | 깊은 숲 그늘 + 자작나무 크림 | `#001308` | `#F8EED5` | `#D9CF4B` |
| `thema-night` | 어두운 남색 + 따뜻한 주황 커서 | `#16181D` | `#D4D7DD` | `#F2A65A` |

## 설치

Terminator, Python 3, `configobj`가 필요합니다. `configobj`가 없으면 Ubuntu/Debian에서는 `sudo apt install python3-configobj`로 설치합니다.

```bash
git clone git@github.com:sh-park120/thema.git
cd thema/terminal

./install-terminator.sh --all                    # 모든 테마를 프로필로 등록
./install-terminator.sh thema-deepsea            # 하나만 등록
./install-terminator.sh thema-deepsea --default  # 등록하고 기본 프로필 색으로도 지정
```

설치한 뒤 Terminator를 완전히 종료했다가 다시 실행하세요. 테마는 터미널 우클릭 → **프로필**에서 바꿉니다. `./preview.sh`를 실행하면 현재 터미널의 16색을 볼 수 있습니다.

테마 이름은 `Deepsea`나 `"Thema Deepsea"`처럼 써도 됩니다. 대소문자는 구분하지 않습니다.

아래 명령은 모두 `terminal/` 폴더에서 실행합니다.

## Ctrl+Alt+T로 Terminator 열기

Ubuntu 26.04 GNOME에서는 `Ctrl+Alt+T`가 기본으로 Ptyxis를 엽니다. Terminator로 바꾸려면 다음을 실행합니다. 같은 파일이 이미 있으면 덮어씁니다.

```bash
echo 'terminator.desktop' > ~/.config/ubuntu-xdg-terminals.list
xdg-terminal-exec --print-id    # terminator.desktop 이 나오면 정상
```

되돌리려면 `~/.config/ubuntu-xdg-terminals.list`를 삭제합니다. 이 단축키에는 `update-alternatives` 설정이 적용되지 않습니다.

## 단축키 백업과 복원

Terminator 설정 중 단축키만 `keybindings.conf`에 저장하고 되돌립니다.

```bash
./keybindings.sh save                        # 현재 단축키 저장
./keybindings.sh restore                     # 목록에서 골라 복원
./keybindings.sh restore split_horiz         # 이름으로 복원
./keybindings.sh restore 'switch_to_tab_*'   # 와일드카드로 복원
./keybindings.sh restore --all               # 전체 복원
```

- 일부만 복원하면 나머지 단축키는 그대로 둡니다.
- 전체 복원은 백업과 똑같이 맞추므로, 백업에 없는 기존 단축키는 제거됩니다.

저장소에 들어 있는 단축키:

| 단축키 | 동작 |
|---|---|
| `Ctrl`+`↓` | 위아래로 화면 분할 |
| `Ctrl`+`→` | 좌우로 화면 분할 |
| `Alt`+`1`~`9`, `0` | 1~10번 탭으로 전환 |

## 테마 만들기

```bash
./theme-picker.py
```

배경, 깊이, 글자색, 커서색, 채도를 차례로 고르면 미리보기가 갱신됩니다. 저장하면 `themes/`에 테마 파일이 생기고 바로 적용할 수도 있습니다. 같은 이름의 테마가 있으면 덮어씁니다.

## 터미널 수족관 (abyss)

```bash
./aquarium/abyss.py             # 바다 속에서 셸 실행 (exit 또는 Ctrl+D로 종료)
./aquarium/abyss.py --demo      # 수족관만 보기 (아무 키나 누르면 종료)
./aquarium/abyss.py --snapshot  # 한 장면만 출력
```

생물은 글자가 없는 빈 칸에만 그려집니다. 터미널이 높을수록 바다가 깊어져 더 다양한 생물이 나옵니다.

| 환경 변수 | 기본값 | 설명 |
|---|---|---|
| `ABYSS_THEME` | `thema-deepsea` | 색을 가져올 테마 |
| `ABYSS_FPS` | `12` | 초당 프레임 (2~30) |
| `ABYSS_DENSITY` | `1` | 생물 수 배율 |

## 설정 되돌리기

`install-terminator.sh`와 `keybindings.sh restore`는 기존 설정을 바꾸기 전에 `backup/`에 복사합니다. 되돌리려면 Terminator를 종료하고 다른 터미널에서 원하는 백업을 복사하세요.

```bash
ls backup/
cp backup/terminator-<날짜-시각>.config ~/.config/terminator/config
```

`backup/`은 개인 설정이라 git에 올라가지 않습니다.

## 폴더 구조

```
terminal/
├── themes/                 테마 파일
├── install-terminator.sh   테마 설치
├── keybindings.sh          단축키 백업/복원
├── keybindings.conf        저장된 단축키
├── theme-picker.py         테마 생성기
├── preview.sh              16색 미리보기
├── aquarium/               터미널 수족관
└── install.sh, uninstall.sh   GNOME Terminal용 설치/제거
```

`aquarium/vendor/`에는 [pyte](https://github.com/selectel/pyte)와 [wcwidth](https://github.com/jquast/wcwidth)가 들어 있으며, 각각의 라이선스를 따릅니다.
