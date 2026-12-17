#!/usr/bin/env python3
"""
깊은 바다 테마 생성기 — 색채학 기반 (OKLCH 지각 균등 색공간)

  ./theme-picker.py            대화형: 색 계열을 하나씩 물어보고 실시간 미리보기
  ./theme-picker.py --preset   추천값으로 바로 생성 (Thema Deepsea)

원리
  1. OKLCH 색공간: 사람 눈에 '같은 밝기'로 보이도록 L(밝기)을 맞춰서,
     6개 ANSI 색 중 어느 것도 튀거나 묻히지 않게 합니다.
  2. 보색 대비(한난 대비): 차가운 바다 배경(청색, h≈250)의 반대편인
     따뜻한 노랑(h≈95) 계열로 글자를 만들어 '바다 위 별빛' 느낌 + 최대 가독성.
  3. 유사색 조화: 파랑·청록·초록은 배경과 이웃한 색상으로 '물'의 가족을,
     빨강·노랑은 산호·모래처럼 소량의 따뜻한 포인트로 씁니다 (60-30-10 법칙).
  4. 대비 보장: WCAG 기준으로 본문 글자 ≥ 7:1(AAA), 색 글자 ≥ 4.5:1,
     주석용 회색 ≥ 3:1이 되도록 자동으로 밝기를 보정합니다.
"""
import math, os, re, subprocess, sys

DIR = os.path.dirname(os.path.abspath(__file__))

# ───────────────────────── 색 변환 ─────────────────────────
def _oklch_to_linear(L, C, h):
    a, b = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)

def _ok(rgb): return all(-1e-5 <= c <= 1 + 1e-5 for c in rgb)

def oklch(L, C, h):
    """OKLCH → #RRGGBB. sRGB 범위를 벗어나면 색상·밝기는 유지하고 채도만 줄임."""
    rgb = _oklch_to_linear(L, C, h)
    if not _ok(rgb):
        lo, hi = 0.0, C
        for _ in range(24):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if _ok(_oklch_to_linear(L, mid, h)) else (lo, mid)
        rgb = _oklch_to_linear(L, lo, h)
    enc = lambda c: 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
    return "#" + "".join(f"{round(min(max(enc(c), 0), 1) * 255):02X}" for c in rgb)

def _lum(hx):
    dec = lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (dec(int(hx[i:i + 2], 16) / 255) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b

def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)

def readable(L, C, h, bg, target):
    """bg 대비가 target 이상이 될 때까지 밝기를 올림."""
    while L < 0.99 and contrast(oklch(L, C, h), bg) < target:
        L += 0.01
    return oklch(L, C, h)

# ───────────────────────── 선택지 ─────────────────────────
# (라벨, 설명, 값)
SEA = [  # 배경 색상(hue)과 배경 채도
    ("심해 남색",   "가장 바다다운 짙은 청남색",       dict(h=255, c=0.045)),
    ("청록 바다",   "열대 바다의 깊은 에메랄드 그림자", dict(h=215, c=0.040)),
    ("해구 남보라", "빛이 닿지 않는 보랏빛 어둠",       dict(h=280, c=0.045)),
    ("북극 바다",   "채도를 뺀 차가운 회청색",          dict(h=240, c=0.022)),
]
DEPTH = [  # 배경 밝기 L
    ("중층",   "어둡지만 바다색이 잘 보임",  0.19),
    ("심해",   "검정에 가까운 남색 (추천)",  0.155),
    ("해구",   "거의 검정, 색은 살짝만",     0.13),
    ("표층",   "한결 밝고 부드러움",          0.23),
]
TEXT = [  # 본문 글자 (h, c)
    ("별빛 아이보리", "노르스름한 흰색 — 배경의 보색",  dict(h=95,  c=0.035)),
    ("모래빛",        "더 따뜻하고 노란 기가 진함",      dict(h=85,  c=0.060)),
    ("달빛 흰색",     "거의 순백, 아주 살짝 푸름",       dict(h=250, c=0.008)),
    ("물보라 청백",   "배경과 같은 계열의 시원한 흰색",  dict(h=215, c=0.025)),
]
ACCENT = [  # 커서·선택 강조 (h, c)
    ("발광 플랑크톤", "청록빛 생물발광",   dict(h=195, c=0.12)),
    ("진주 황금",     "별빛과 이어지는 금색", dict(h=85,  c=0.12)),
    ("산호",          "따뜻한 주황 분홍",  dict(h=35,  c=0.13)),
    ("해파리 보라",   "형광 라벤더",       dict(h=305, c=0.12)),
]
SAT = [  # ANSI 색 채도
    ("보통",   "눈이 편하면서 구분이 확실함", 0.11),
    ("차분",   "물속처럼 가라앉은 색",         0.08),
    ("선명",   "생물발광처럼 쨍한 색",          0.145),
]

# ANSI 색상 — 바다 사물에 맞춘 hue (빨강=산호, 노랑=모래, 초록=해초 …)
ANSI_HUE = dict(red=25, green=160, yellow=88, blue=250, magenta=310, cyan=200)
ORDER = ["red", "green", "yellow", "blue", "magenta", "cyan"]

def build(sea, depth, text, accent, sat):
    bh, bc = sea["h"], sea["c"]
    bg = oklch(depth, bc, bh)
    fg = readable(0.95, text["c"], text["h"], bg, 12)
    bold = oklch(0.985, text["c"] * 0.6, text["h"])
    pal = [None] * 16
    pal[0] = oklch(depth + 0.07, bc * 1.1, bh)               # black: 배경보다 한 층 위
    pal[8] = readable(0.50, bc * 1.2, bh, bg, 3.0)           # 주석·흐린 글자
    for i, n in enumerate(ORDER, 1):
        pal[i] = readable(0.74, sat, ANSI_HUE[n], bg, 4.5)
        pal[i + 8] = readable(0.84, sat * 0.85, ANSI_HUE[n], bg, 6)
    pal[7] = oklch(0.84, min(text["c"], 0.02), (text["h"] + bh) / 2 if abs(text["h"] - bh) < 180 else text["h"])
    pal[15] = fg
    return dict(
        BACKGROUND=bg, FOREGROUND=fg, BOLD=bold,
        CURSOR_BG=oklch(0.84, accent["c"], accent["h"]), CURSOR_FG=bg,
        HIGHLIGHT_BG=oklch(depth + 0.13, bc * 1.8 + 0.02, bh), HIGHLIGHT_FG=bold,
        PALETTE=pal,
    )

# ───────────────────────── 미리보기 ─────────────────────────
def _rgb(hx): return ";".join(str(int(hx[i:i + 2], 16)) for i in (1, 3, 5))
def F(hx): return f"\x1b[38;2;{_rgb(hx)}m"
def B(hx): return f"\x1b[48;2;{_rgb(hx)}m"
R = "\x1b[0m"
W = 64

def preview(t):
    bg, fg, p = t["BACKGROUND"], t["FOREGROUND"], t["PALETTE"]
    def line(*parts):
        txt = "".join(c + s for c, s in parts)
        vis = sum(len(s) + sum(1 for ch in s if ord(ch) > 0x1100) for _, s in parts)
        print(B(bg) + "  " + txt + B(bg) + " " * max(0, W - vis - 2) + R)
    line()
    line((F(p[2]) + "\x1b[1m", "diver@abyss"), (F(fg), ":"), (F(p[4]) + "\x1b[1m", "~/심해/탐사"),
         (F(fg), "$ "), (F(fg), "git status"), (F(t["CURSOR_FG"]) + B(t["CURSOR_BG"]), " "), (B(bg), ""))
    line((F(fg), "On branch "), (F(p[6]), "main"))
    line((F(p[2]), "  modified:   sonar.py"))
    line((F(p[1]), "  deleted:    shipwreck.log"))
    line()
    line((F(p[5]), "def "), (F(p[4]), "dive"), (F(fg), "(depth: "), (F(p[6]), "int"),
         (F(fg), ") -> "), (F(p[6]), "str"), (F(fg), ":"))
    line((F(p[8]), "    # 수심 200m 아래는 햇빛이 닿지 않는다"))
    line((F(p[5]), "    return "), (F(p[3]), "f\"별빛 아래 {depth}m\""))
    line((F(fg), "    lights = "), (F(p[11]), "42"), (F(fg), "  "),
         (F(fg) + B(t["HIGHLIGHT_BG"]), " 선택된 텍스트 "), (B(bg), ""), (F(t["BOLD"]) + "\x1b[1m", "  굵게"))
    line((F(p[9]), "ERROR"), (F(fg), " · "), (F(p[11]), "WARN"), (F(fg), " · "), (F(p[10]), "OK"),
         (F(fg), " · "), (F(p[12]), "INFO"), (F(fg), " · "), (F(p[13]), "DEBUG"), (F(fg), " · "), (F(p[14]), "TRACE"))
    line()
    print(B(bg) + "  " + "".join(B(c) + "    " for c in p[:8]) + B(bg) + " " * (W - 34) + R)
    print(B(bg) + "  " + "".join(B(c) + "    " for c in p[8:]) + B(bg) + " " * (W - 34) + R)
    line()
    ok = lambda r, m: (F(p[10]) if r >= m else F(p[9])) + f"{r:4.1f}"
    worst = min(contrast(c, bg) for c in p[1:7])
    line((F(p[8]), "대비  본문 "), (ok(contrast(fg, bg), 7), ""), (F(p[8]), ":1   색 글자(최저) "),
         (ok(worst, 4.5), ""), (F(p[8]), ":1   주석 "), (ok(contrast(p[8], bg), 3), ""), (F(p[8]), ":1"))
    line()

def swatch_bg(h, c, L):  return B(oklch(L, c, h)) + "      " + R
def swatch_fg(h, c):     return B(oklch(0.155, 0.045, 255)) + F(oklch(0.95, c, h)) + " 별빛 Aa " + R

# ───────────────────────── 대화형 UI ─────────────────────────
def ask(title, options, sample, cur):
    print(f"\n\x1b[1m{title}\x1b[0m")
    for i, (label, desc, val) in enumerate(options, 1):
        mark = "▶" if val == cur else " "
        print(f" {mark} {i}) {sample(val)}  {label:<10} \x1b[2m{desc}\x1b[0m")
    while True:
        a = input(f"   번호 선택 [Enter=현재 유지]: ").strip()
        if a == "":
            return cur
        if a.isdigit() and 1 <= int(a) <= len(options):
            return options[int(a) - 1][2]
        print("   1~%d 사이 숫자를 입력하세요." % len(options))

def slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "thema-custom"

def write_conf(name, t, choice_note):
    path = os.path.join(DIR, "themes", slug(name) + ".conf")
    p = t["PALETTE"]
    q = lambda xs: " ".join(f'"{c}"' for c in xs)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# {name} — theme-picker.py 로 생성 (OKLCH 기반)\n# {choice_note}\n")
        f.write(f'NAME="{name}"\n')
        for k in ("BACKGROUND", "FOREGROUND", "CURSOR_BG", "CURSOR_FG", "HIGHLIGHT_BG", "HIGHLIGHT_FG", "BOLD"):
            f.write(f'{k}="{t[k]}"\n')
        f.write("# ANSI 0-7 / 8-15: black 산호(red) 해초(green) 모래(yellow) 파도(blue) 해파리(magenta) 발광(cyan) 물보라(white)\n")
        f.write(f"PALETTE=({q(p[:8])}\n         {q(p[8:])})\n")
    return path

def apply(conf_slug, where):
    if where in ("1", "3"):
        subprocess.run([os.path.join(DIR, "install-terminator.sh"), conf_slug], check=False)
    if where in ("2", "3"):
        subprocess.run([os.path.join(DIR, "install.sh"), conf_slug], check=False)

def main():
    sel = dict(sea=SEA[0][2], depth=DEPTH[1][2], text=TEXT[0][2], accent=ACCENT[0][2], sat=SAT[0][2])
    label = lambda opts, v: next(o[0] for o in opts if o[2] == v)
    note = lambda: " / ".join([label(SEA, sel["sea"]), label(DEPTH, sel["depth"]), label(TEXT, sel["text"]),
                               label(ACCENT, sel["accent"]), "채도 " + label(SAT, sel["sat"])])

    if "--preset" in sys.argv:
        t = build(**sel)
        path = write_conf("Thema Deepsea", t, note())
        preview(t)
        print("생성:", path)
        return

    print("\x1b[1m🌊 깊은 바다 테마 만들기\x1b[0m  — 질문마다 번호를 고르면 미리보기가 갱신됩니다.")
    preview(build(**sel))
    try:
        steps = [
            ("sea",    "① 바다 색 계열 (배경 색상)", SEA,    lambda v: swatch_bg(v["h"], v["c"], 0.2)),
            ("depth",  "② 깊이 (배경 밝기)",        DEPTH,  lambda v: swatch_bg(sel["sea"]["h"], sel["sea"]["c"], v)),
            ("text",   "③ 본문 글자색",             TEXT,   lambda v: swatch_fg(v["h"], v["c"])),
            ("accent", "④ 포인트 색 (커서)",        ACCENT, lambda v: B(oklch(0.84, v["c"], v["h"])) + "      " + R),
            ("sat",    "⑤ 색 글자 채도",            SAT,    lambda v: "".join(F(oklch(0.74, v, ANSI_HUE[n])) + "●" for n in ORDER) + R),
        ]
        while True:
            for key, title, opts, sample in steps:
                sel[key] = ask(title, opts, sample, sel[key])
                preview(build(**sel))
            a = input("\n이대로 저장할까요? [Y=저장 / r=처음부터 다시 / q=종료]: ").strip().lower()
            if a in ("", "y", "yes"):
                break
            if a == "q":
                return
        name = input("테마 이름 [Thema Deepsea]: ").strip() or "Thema Deepsea"
        t = build(**sel)
        path = write_conf(name, t, note())
        print("저장:", path)
        w = input("어디에 적용할까요? [1=Terminator(기본) 2=GNOME Terminal 3=둘 다 4=안 함]: ").strip() or "1"
        apply(slug(name), w)
    except (KeyboardInterrupt, EOFError):
        print("\n취소했습니다.")

if __name__ == "__main__":
    main()
