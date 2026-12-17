#!/usr/bin/env python3
"""
abyss — 셸 글자 뒤에서 바다 생물이 헤엄치는 터미널 래퍼

  abyss                 셸을 바다 속에서 실행 (exit 또는 Ctrl+D 로 종료)
  abyss --demo [초]     셸 없이 수족관만 보기 (아무 키나 누르면 종료)
  abyss --snapshot      현재 크기로 한 장면을 출력하고 종료 (확인용)

원리
  셸을 가상 터미널(pyte)에서 실행해 화면 내용을 받아 두고, 글자가 없는 빈 칸에만
  생물을 그려 실제 터미널로 내보냅니다. 그래서 글자는 항상 생물보다 앞에 보입니다.

터미널 높이 = 바다의 깊이
  ~19줄  표층   작은 물고기, 거품, 수면 물결
  20줄~  중층   + 해파리, 바다거북, 오징어, 물고기 떼
  35줄~  심해   + 아귀(발광 미끼), 샛비늘치, 곰치, 해저(모래·해초·불가사리)
  50줄~  해구   + 고래, 게
  위쪽은 밝고 아래로 갈수록 어두워지는 수심 그라데이션이 배경에 깔립니다.

환경 변수
  ABYSS_THEME=thema-deepsea   색을 가져올 테마 (../themes/*.conf)
  ABYSS_FPS=12                초당 프레임
  ABYSS_DENSITY=1.0           생물 수 배율
"""
import copy, fcntl, math, os, pty, random, re, select, signal, struct, sys, termios, time, tty

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "vendor"))
import pyte  # noqa: E402
from pyte import graphics  # noqa: E402

# ───────────────────────── 색 ─────────────────────────
def h2rgb(h): return tuple(int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
def lerp(a, b, t): return tuple(round(x + (y - x) * t) for x, y in zip(a, b))

def load_theme(name):
    path = os.path.join(HERE, "..", "themes", name + ".conf")
    try:
        txt = open(path, encoding="utf-8").read()
        get = lambda k: re.search(rf'^{k}="(#[0-9A-Fa-f]{{6}})"', txt, re.M).group(1)
        pal = re.findall(r'"(#[0-9A-Fa-f]{6})"', txt[txt.index("PALETTE"):])[:16]
        return h2rgb(get("BACKGROUND")), h2rgb(get("HIGHLIGHT_BG")), [h2rgb(c) for c in pal]
    except (OSError, AttributeError, ValueError):
        pal = ["#0A1C32", "#E88F87", "#66C093", "#C8A753", "#73B0EE", "#C097DF", "#3EBFC6", "#BECFCA",
               "#4E6582", "#FFB5AE", "#93DEB6", "#E4C882", "#A2CFFF", "#DDBAF9", "#7ADDE2", "#F6EFD5"]
        return h2rgb("#010C1F"), h2rgb("#002957"), [h2rgb(c) for c in pal]

BG, HL, PAL = load_theme(os.environ.get("ABYSS_THEME", "thema-deepsea"))

def depth_bg(y):
    """수심 그라데이션: 0줄=햇빛 드는 수면, 30줄=테마 배경, 60줄 이하=더 깊은 어둠."""
    top, deep = lerp(BG, HL, 0.5), lerp(BG, (0, 0, 0), 0.45)
    d = min(y / 60, 1.0)
    return lerp(top, BG, d / 0.5) if d < 0.5 else lerp(BG, deep, (d - 0.5) / 0.5)

def muted(idx, amount=0.4):
    """배경 쪽으로 섞어 '글자 뒤에 있는' 느낌을 줌."""
    return lerp(PAL[idx], BG, amount)

# ───────────────────────── 생물 ─────────────────────────
_MIRROR = str.maketrans("()<>/\\[]{}", ")(><\\/][}{")
def flip(frames): return [[ln[::-1].translate(_MIRROR) for ln in f] for f in frames]

GLOW_YELLOW, GLOW_CYAN = PAL[11], PAL[14]

# 오른쪽을 바라보는 모양으로만 정의 (왼쪽은 자동 좌우반전). 공백은 투명.
SPECIES = {
    # 표층
    "fish":    dict(zone=0, w=5, color=6,  speed=(4, 9),   frames=[["><>"]]),
    "fish2":   dict(zone=0, w=3, color=3,  speed=(3, 6),   frames=[["><((°>"]]),
    "fish3":   dict(zone=0, w=3, color=1,  speed=(3, 7),   frames=[["><=°>"]]),
    # 중층
    "school":  dict(zone=1, w=1.5, color=4, speed=(3, 5), frames=[
        ["><>    ><>", "   ><>     ", "><>   ><>  "],
        [" ><>  ><> ", "  ><>      ", "><>    ><> "]]),
    "jelly":   dict(zone=1, w=2, color=13, speed=(0.2, 0.5), vertical=True, frames=[
        [" .-. ", "(   )", " )|( ", " ( ) "],
        [" .-. ", "(   )", " (|) ", "  )  "],
        [" .-. ", "(   )", " )|( ", "  (  "]]),
    "turtle":  dict(zone=1, w=1, color=2,  speed=(1.5, 2.5), frames=[
        ["   ____   ", " _/____\\_o", "  /    \\  "],
        ["   ____   ", " _/____\\_o", "  \\    /  "]]),
    "squid":   dict(zone=1, w=1.5, color=9, speed=(4, 8), pulse=True, frames=[
        ["~~~~=(°  )>"], ["~-~-=(°  )>"]]),
    # 심해
    "angler":  dict(zone=2, w=1, color=8,  speed=(1, 2), glow={"*": GLOW_YELLOW}, frames=[
        ["         .*", "  .---. /  ", "}(  vvv°)> ", "  '---'    "],
        ["         * ", "  .---. /  ", "}(  vvv°)> ", "  '---'    "]]),
    "lantern": dict(zone=2, w=3, color=4,  speed=(2, 4), glow={"•": GLOW_CYAN}, frames=[["><•>"]]),
    "eel":     dict(zone=2, w=1, color=2,  speed=(2, 3.5), frames=[
        ["~^~^~^~=°>"], ["^~^~^~^=°>"]]),
    # 해구
    "whale":   dict(zone=3, w=0.4, color=12, speed=(1, 1.6), big=True, frames=[[
        "\\         .-'''''''-.     ",
        " \\    .-''            '-.  ",
        "  >--'                 o \\ ",
        " /   '-.._____________.-' ",
        "/                         "]]),
    "crab":    dict(zone=3, w=1, color=1,  speed=(1, 2), floor=True, frames=[["/\\(°°)/\\"], ["\\/(°°)\\/"]]),
}
ZONE_ROWS = [0, 20, 35, 50]   # 각 수층이 열리는 터미널 높이

class Creature:
    def __init__(self, kind, world, anywhere):
        s = SPECIES[kind]
        self.kind, self.s = kind, s
        self.dir = random.choice((1, -1))
        self.frames = s["frames"] if self.dir == 1 else flip(s["frames"])
        self.h = len(self.frames[0])
        self.w = max(len(ln) for f in self.frames for ln in f)
        self.speed = random.uniform(*s["speed"])
        self.phase = random.uniform(0, 10)
        top, bot = world.band(s["zone"])
        if s.get("floor"):
            self.y = world.rows - 2 - self.h + 1
        else:
            self.y = float(random.randint(top, max(top, bot - self.h)))
        if anywhere:
            self.x = random.uniform(0, max(1, world.cols - self.w))
        else:
            self.x = -self.w if self.dir == 1 else world.cols
        self.vy = random.choice((-1, 1)) * random.uniform(0.3, 0.7) if s.get("vertical") else 0
        self.band = (top, bot)

    def step(self, dt, t):
        v = self.speed
        if self.s.get("pulse"):                       # 오징어: 물을 뿜듯 쭉 나갔다 멈칫
            v *= 0.3 + 1.7 * max(0, math.sin(t * 2.2 + self.phase)) ** 2
        self.x += self.dir * v * dt
        if self.vy:
            self.y += self.vy * dt
            if self.y < self.band[0] or self.y + self.h > self.band[1]:
                self.vy = -self.vy
                self.y = min(max(self.y, self.band[0]), self.band[1] - self.h)

    def alive(self, cols):
        return -self.w - 2 <= self.x <= cols + 2

    def draw(self, layer, t, world):
        f = self.frames[int(t * (1.5 if self.s.get("vertical") else 3) + self.phase) % len(self.frames)]
        body = world.fg(muted(self.s["color"], 0.35 if self.s["zone"] < 2 else 0.25))
        glow = self.s.get("glow", {})
        x0, y0 = int(round(self.x)), int(round(self.y))
        for dy, ln in enumerate(f):
            y = y0 + dy
            if not 0 <= y < world.rows:
                continue
            row = layer[y]
            for dx, ch in enumerate(ln):
                x = x0 + dx
                if ch != " " and 0 <= x < world.cols:
                    row[x] = (ch, world.fg(glow[ch], bold=True) if ch in glow else body)

class World:
    def __init__(self, rows, cols):
        self.rows, self.cols = rows, cols
        self.creatures, self.bubbles = [], []
        self.fg_cache = {}
        self.depth = sum(1 for r in ZONE_ROWS if rows >= r)          # 열린 수층 수
        self.floor = rows >= ZONE_ROWS[2]
        self.water_h = rows - (3 if self.floor else 0)
        self.target = int(max(3, min(45, cols * rows / 260)) * float(os.environ.get("ABYSS_DENSITY", "1")))
        rnd = random.Random(cols * 7 + rows)
        self.sand = "".join(rnd.choice("_.,_-~_ '_") for _ in range(cols))
        self.kelp = [(x, rnd.randint(2, max(3, min(7, rows // 7))), rnd.uniform(0, 6))
                     for x in range(rnd.randint(2, 6), cols - 1, rnd.randint(10, 17))] if self.floor else []
        self.deco = {x: rnd.choice("*@") for x in rnd.sample(range(cols), min(cols, max(1, cols // 25)))} if self.floor else {}
        self.kinds = [k for k, s in SPECIES.items() if s["zone"] < self.depth]
        for _ in range(self.target):
            self.spawn(anywhere=True)

    def band(self, zone):
        """수층별 세로 구간. 열린 수층 수로 물을 나눔 (해구 생물은 중층~심해를 넓게 씀)."""
        n = max(1, min(self.depth, 3))
        z = min(zone, n - 1)
        if zone == 3:
            return int(self.water_h * 0.3), self.water_h - 1
        return max(1, int(self.water_h * z / n)), max(2, int(self.water_h * (z + 1) / n))

    def spawn(self, anywhere=False):
        pool = [k for k in self.kinds if not (SPECIES[k].get("big") and any(c.kind == k for c in self.creatures))]
        kind = random.choices(pool, weights=[SPECIES[k]["w"] for k in pool])[0]
        self.creatures.append(Creature(kind, self, anywhere))

    def fg(self, rgb, bold=False):
        key = (rgb, bold)
        if key not in self.fg_cache:
            self.fg_cache[key] = ("1;" if bold else "") + "38;2;%d;%d;%d" % rgb
        return self.fg_cache[key]

    def step(self, dt, t):
        for c in self.creatures:
            c.step(dt, t)
        self.creatures = [c for c in self.creatures if c.alive(self.cols)]
        while len(self.creatures) < self.target:
            self.spawn()
        # 거품: 아래에서 생겨 위로. 올라갈수록 수압이 줄어 커짐 (. → o → O)
        if random.random() < dt * self.cols / 25:
            self.bubbles.append([random.uniform(0, self.cols - 1), float(self.water_h - 1), random.uniform(2, 4)])
        for b in self.bubbles:
            b[1] -= b[2] * dt
            b[0] += math.sin(t * 3 + b[2] * 5) * dt * 0.8
        self.bubbles = [b for b in self.bubbles if b[1] > 0.5]

    def layer(self, t):
        L = [dict() for _ in range(self.rows)]
        wave = self.fg(muted(12, 0.55))
        for x in range(self.cols):                                     # 수면 물결
            if math.sin(x * 0.35 + t * 1.6) + math.sin(x * 0.13 - t * 0.9) > 1.3:
                L[0][x] = ("~", wave)
        if self.floor:                                                 # 해저
            sand, kelp_c, deco_c = self.fg(muted(3, 0.55)), self.fg(muted(2, 0.4)), self.fg(muted(9, 0.45))
            for x, ch in enumerate(self.sand):
                L[self.rows - 1][x] = (ch, sand)
            for x, ch in self.deco.items():
                L[self.rows - 2][x] = (ch, deco_c)
            for x, h, ph in self.kelp:
                for i in range(h):
                    sway = int(math.sin(t * 1.2 + ph + i * 0.5) * (i / h) * 1.6)
                    xx = x + sway
                    if 0 <= xx < self.cols:
                        L[self.rows - 2 - i][xx] = ("()"[(i + int(t * 1.2 + ph)) % 2], kelp_c)
        bub = self.fg(muted(14, 0.5))
        for bx, by, _ in self.bubbles:
            y, x = int(by), int(bx)
            if 0 <= y < self.rows and 0 <= x < self.cols:
                p = by / max(1, self.water_h)
                L[y][x] = ("O" if p < 0.25 else "o" if p < 0.6 else ".", bub)
        for c in self.creatures:
            c.draw(L, t, self)
        return L

# ───────────────────────── 가상 화면 ─────────────────────────
ALT_MODES = (47, 1047, 1049)
MIRROR_MODES = (1, 1000, 1002, 1003, 1005, 1006, 1015, 2004)   # 바깥 터미널에도 켜야 하는 모드

class AbyssScreen(pyte.Screen):
    def __init__(self, cols, rows, fd):
        super().__init__(cols, rows)
        self.fd, self.saved, self.out = fd, None, []

    def write_process_input(self, data):          # 커서 위치 질의 등 응답을 셸로
        os.write(self.fd, data.encode())

    def bell(self, *a):
        self.out.append("\a")

    def set_mode(self, *modes, **kw):              # vim·less 등의 대체 화면
        if kw.get("private") and any(m in ALT_MODES for m in modes) and self.saved is None:
            self.save_cursor()
            self.saved = copy.deepcopy(self.buffer)
            self.buffer.clear()
            self.dirty.update(range(self.lines))
        super().set_mode(*modes, **kw)

    def reset_mode(self, *modes, **kw):
        if kw.get("private") and any(m in ALT_MODES for m in modes) and self.saved is not None:
            self.buffer.clear()
            self.buffer.update(self.saved)
            self.saved = None
            self.restore_cursor()
            self.dirty.update(range(self.lines))
        super().reset_mode(*modes, **kw)

def _tolerant(fn):
    """pyte가 모르는 시퀀스(예: vim의 CSI > 4;2 m)를 만나도 파서가 죽지 않게."""
    def call(*a, **kw):
        try:
            return fn(*a, **kw)
        except TypeError:
            if kw.pop("private", None):
                return None
            try:
                return fn(*a, **kw)
            except Exception:
                return None
        except Exception:
            return None
    return call

def make_screen(cols, rows, fd):
    scr = AbyssScreen(cols, rows, fd)
    names = set()
    for table in (pyte.Stream.basic, pyte.Stream.escape, pyte.Stream.sharp, pyte.Stream.csi):
        names.update(table.values())
    names.update(("draw", "set_title", "set_icon_name", "debug"))
    for n in names:
        if hasattr(scr, n):
            setattr(scr, n, _tolerant(getattr(scr, n)))
    return scr

NAMES =["black", "red", "green", "brown", "blue", "magenta", "cyan", "white"]
HEX16 = {}
for _i in range(15, -1, -1):
    HEX16[graphics.FG_BG_256[_i]] = _i

def ccode(c, base):
    if c == "default":
        return None
    if c in NAMES:
        return str(base + NAMES.index(c))
    if c.startswith("bright") and c[6:] in NAMES:
        return str(base + 60 + NAMES.index(c[6:]))
    if len(c) == 6:
        if c in HEX16:                                  # 256색 중 0~15번은 테마 팔레트를 쓰도록
            i = HEX16[c]
            return str(base + i) if i < 8 else str(base + 52 + i)
        try:
            return "%d;2;%d;%d;%d" % ((base + 8,) + h2rgb(c))
        except ValueError:
            return None
    return None

class Renderer:
    def __init__(self, screen, rows, cols):
        self.screen = screen
        self.resize(rows, cols)
        self.sgr_cache, self.modes, self.title = {}, set(), None

    def resize(self, rows, cols):
        self.rows, self.cols = rows, cols
        self.rowbg = ["48;2;%d;%d;%d" % depth_bg(y) for y in range(rows)]
        self.empty = [(" ", "\x1b[0;%sm" % self.rowbg[y]) for y in range(rows)]
        self.cache = [None] * rows
        self.prev = [None] * rows
        self.prev_wide = [True] * rows
        self.anim_sgr = {}

    def sgr(self, c, y):
        key = (c.fg, c.bg, c.bold, c.italics, c.underscore, c.blink, c.reverse, c.strikethrough, y)
        s = self.sgr_cache.get(key)
        if s is None:
            p = ["0"]
            for on, code in ((c.bold, "1"), (c.italics, "3"), (c.underscore, "4"),
                             (c.blink, "5"), (c.reverse, "7"), (c.strikethrough, "9")):
                if on:
                    p.append(code)
            f, b = ccode(c.fg, 30), ccode(c.bg, 40)
            if f:
                p.append(f)
            if b:
                p.append(b)
            elif not c.reverse:
                p.append(self.rowbg[y])
            s = self.sgr_cache[key] = "\x1b[" + ";".join(p) + "m"
        return s

    def screen_row(self, y):
        line = self.screen.buffer[y]
        cells, empties, wide = [], [], False
        for x in range(self.cols):
            c = line[x]
            d = c.data
            if d == " " and c.bg == "default" and not c.reverse and not c.underscore and not c.strikethrough:
                cells.append(None)
                empties.append(x)
            else:
                if d == "":
                    wide = True
                cells.append((d, self.sgr(c, y)))
        # 글자가 있는 줄은 마지막 글자 + 1칸 여백 오른쪽만 바다로 (단어 사이에 생물이 끼지 않게)
        last = max((x for x, c in enumerate(cells) if c is not None), default=-2)
        empties = [x for x in empties if x > last + 1]
        for x in range(self.cols):
            if cells[x] is None and x <= last + 1:
                cells[x] = self.empty[y]
        return cells, empties, wide

    def frame(self, layer):
        scr, out = self.screen, []
        for y in scr.dirty:
            if y < self.rows:
                self.cache[y] = None
        scr.dirty.clear()
        for y in range(self.rows):
            if self.cache[y] is None:
                self.cache[y] = self.screen_row(y)
            cells, empties, wide = self.cache[y]
            row = list(cells)
            an, e = layer[y] if layer else {}, self.empty[y]
            for x in empties:
                a = an.get(x)
                if a is None:
                    row[x] = e
                else:
                    k = (a[1], y)
                    s = self.anim_sgr.get(k)
                    if s is None:
                        s = self.anim_sgr[k] = "\x1b[0;%s;%sm" % (a[1], self.rowbg[y])
                    row[x] = (a[0], s)
            prev = self.prev[y]
            if row == prev:
                continue
            last = None
            if wide or self.prev_wide[y] or prev is None:
                out.append("\x1b[%d;1H" % (y + 1))
                for ch, s in row:
                    if ch == "":
                        continue
                    if s != last:
                        out.append(s)
                        last = s
                    out.append(ch)
            else:
                x, n = 0, self.cols
                while x < n:
                    if row[x] == prev[x]:
                        x += 1
                        continue
                    out.append("\x1b[%d;%dH" % (y + 1, x + 1))
                    while x < n and row[x] != prev[x]:
                        ch, s = row[x]
                        if s != last:
                            out.append(s)
                            last = s
                        out.append(ch)
                        x += 1
            self.prev[y], self.prev_wide[y] = row, wide
        # 모드·제목·커서
        want = {m for m in MIRROR_MODES if (m << 5) in scr.mode}
        for m in want - self.modes:
            out.append("\x1b[?%dh" % m)
        for m in self.modes - want:
            out.append("\x1b[?%dl" % m)
        self.modes = want
        if scr.title != self.title:
            self.title = scr.title
            if scr.title:
                out.append("\x1b]0;%s\x07" % scr.title)
        out.extend(scr.out)
        scr.out.clear()
        cx, cy = min(scr.cursor.x, self.cols - 1), min(scr.cursor.y, self.rows - 1)
        out.append("\x1b[0m\x1b[%d;%dH" % (cy + 1, cx + 1))
        out.append("\x1b[?25l" if scr.cursor.hidden else "\x1b[?25h")
        return "".join(out)

# ───────────────────────── 실행 ─────────────────────────
def term_size(fd=0):
    try:
        r, c, _, _ = struct.unpack("HHHH", fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\0" * 8))
        if r and c:
            return r, c
    except OSError:
        pass
    return 24, 80

def set_size(fd, rows, cols):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

def write_all(fd, data):
    b = data.encode("utf-8", "replace") if isinstance(data, str) else data
    while b:
        try:
            n = os.write(fd, b)
        except BlockingIOError:
            select.select([], [fd], [])
            continue
        b = b[n:]

ENTER = "\x1b[?1049h\x1b[?7l\x1b[2J"
def LEAVE(modes): return "".join("\x1b[?%dl" % m for m in modes) + "\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l"

def run(demo_seconds=None):
    if os.environ.get("ABYSS"):
        print("이미 abyss 안에서 실행 중입니다.")
        return 0
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("터미널에서 실행해 주세요.")
        return 1
    rows, cols = term_size()
    fps = max(2.0, min(30.0, float(os.environ.get("ABYSS_FPS", "12"))))
    if demo_seconds is None:
        shell = os.environ.get("SHELL", "/bin/bash")
        pid, fd = pty.fork()
        if pid == 0:
            os.environ["ABYSS"] = "1"
            os.environ["TERM"] = "xterm-256color"
            os.execvp(shell, [shell])
        set_size(fd, rows, cols)
    else:
        pid, fd = None, None
    screen = make_screen(cols, rows, fd)
    stream = pyte.ByteStream(screen)
    rend, world = Renderer(screen, rows, cols), World(rows, cols)
    if demo_seconds is not None:
        stream.feed("\x1b[?25l 🌊 abyss 데모 — 아무 키나 누르면 종료합니다.\r\n".encode())
    resized = [False]
    signal.signal(signal.SIGWINCH, lambda *a: resized.__setitem__(0, True))
    old = termios.tcgetattr(0)
    tty.setraw(0)
    write_all(1, ENTER)
    t0 = last = time.monotonic()
    next_frame = t0
    try:
        while True:
            now = time.monotonic()
            rl = [0] + ([fd] if fd is not None else [])
            try:
                r, _, _ = select.select(rl, [], [], max(0.0, next_frame - now))
            except InterruptedError:
                r = []
            if 0 in r:
                data = os.read(0, 65536)
                if fd is None:
                    break
                write_all(fd, data)
            if fd is not None and fd in r:
                try:
                    data = os.read(fd, 65536)
                except OSError:
                    break
                if not data:
                    break
                stream.feed(data)
            if resized[0]:
                resized[0] = False
                rows, cols = term_size()
                screen.resize(rows, cols)
                if fd is not None:
                    set_size(fd, rows, cols)
                screen.dirty.update(range(rows))
                rend.resize(rows, cols)
                world = World(rows, cols)
                write_all(1, "\x1b[0m\x1b[2J")
            now = time.monotonic()
            if now >= next_frame:
                world.step(min(now - last, 0.25), now - t0)
                last = now
                write_all(1, rend.frame(world.layer(now - t0)))
                next_frame = now + 1 / fps
            if demo_seconds and now - t0 > demo_seconds:
                break
    finally:
        write_all(1, LEAVE(MIRROR_MODES))
        termios.tcsetattr(0, termios.TCSADRAIN, old)
        if pid:
            try:
                os.kill(pid, signal.SIGHUP)
            except ProcessLookupError:
                pass
            try:
                os.waitpid(pid, 0)
            except ChildProcessError:
                pass
    return 0

def snapshot():
    rows, cols = term_size(1) if sys.stdout.isatty() else (int(os.environ.get("LINES", 40)), int(os.environ.get("COLUMNS", 100)))
    screen = make_screen(cols, rows, None)
    pyte.ByteStream(screen).feed("diver@abyss:~/심해$ ls\r\nsonar.py  shipwreck.log  treasure/\r\ndiver@abyss:~/심해$ ".encode())
    world = World(rows, cols)
    for i in range(40):
        world.step(0.1, i * 0.1)
    rend = Renderer(screen, rows, cols)
    sys.stdout.write("\x1b[2J" + rend.frame(world.layer(4.0)) + "\x1b[%d;1H\x1b[0m\n" % rows)

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--snapshot"]:
        snapshot()
    elif a[:1] == ["--demo"]:
        sys.exit(run(float(a[1]) if len(a) > 1 else 0))
    else:
        sys.exit(run())
