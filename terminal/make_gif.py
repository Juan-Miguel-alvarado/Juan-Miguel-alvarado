"""Renders terminaal.gif: a fake terminal session typed over a wallpaper.

    python make_gif.py [background image] [-o out.gif]

Needs pillow and pyfiglet. Edit script() near the bottom to change what gets typed.
"""
import argparse
import random
from pathlib import Path

import pyfiglet
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).parent
FONT_DIR = Path("/usr/share/fonts/TTF")
FONT = FONT_DIR / "JetBrainsMonoNerdFontMono-Regular.ttf"
FONT_BOLD = FONT_DIR / "JetBrainsMonoNerdFontMono-Bold.ttf"

W, H = 840, 540
RADIUS = 8
TITLE_H = 0
PAD_X, PAD_Y = 18, 16
FONT_SIZE = 15
LINE_H = 20

COLORS = {
    "fg": (236, 236, 236),
    "out": (206, 206, 206),
    "dim": (140, 140, 140),
    "faint": (96, 96, 96),
    "bold": (255, 255, 255),
    "green": (120, 214, 140),
}
# prompt green plus darker steps so antialiased edges stay green
GREENS = [tuple(round(c * k) for c in COLORS["green"]) for k in (1, 0.7, 0.45, 0.25)]
PROFILE_URL = "github.com/Juan-Miguel-alvarado"

random.seed(7)


# ---------------------------------------------------------------- background

def cover(img, w, h):
    scale = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    left, top = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((left, top, left + w, top + h))


def build_background(path):
    """Wallpaper, darkened towards the left where the text lives."""
    body_h = H - TITLE_H
    wall = cover(Image.open(path).convert("RGB"), W, body_h)
    wall = wall.filter(ImageFilter.GaussianBlur(0.6))

    # horizontal shade: ~78% black on the left, ~25% on the right, plus a top vignette
    shade = Image.new("L", (W, body_h))
    px = shade.load()
    for x in range(W):
        t = x / (W - 1)
        base = 228 - 30 * t
        for y in range(body_h):
            px[x, y] = int(base)
    black = Image.new("RGB", (W, body_h), (6, 6, 8))
    wall = Image.composite(black, wall, shade)

    win = Image.new("RGB", (W, H), (22, 22, 24))
    win.paste(wall, (0, TITLE_H))
    return win


def draw_chrome(win):
    """Hyprland-style window: no title bar, just a thin border."""
    d = ImageDraw.Draw(win)
    d.rounded_rectangle((0, 0, W - 1, H - 1), RADIUS, outline=(170, 170, 172), width=2)
    return win


def corner_mask():
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, W - 1, H - 1), RADIUS, fill=255)
    return m.point(lambda v: 255 if v > 127 else 0)


# ---------------------------------------------------------------- terminal model

class Term:
    def __init__(self, bg):
        self.bg = bg
        self.lines = [[]]          # each line: list of (text, style)
        self.frames = []           # (rgb image, duration ms)
        self.font = ImageFont.truetype(str(FONT), FONT_SIZE)
        self.font_bold = ImageFont.truetype(str(FONT_BOLD), FONT_SIZE)
        self.cw = self.font.getlength("M")
        self.rows = (H - TITLE_H - 2 * PAD_Y) // LINE_H

    # -- state helpers
    def _scroll(self):
        while len(self.lines) > self.rows:
            self.lines.pop(0)

    def write(self, text, style="out"):
        self.lines[-1].append((text, style))

    def newline(self):
        self.lines.append([])
        self._scroll()

    def prompt(self):
        self.write("alvarado", "green")
        self.write("@tacit ", "out")
        self.write("~", "green")
        self.write("> ", "fg")

    # -- rendering
    def render(self, cursor=True):
        img = self.bg.copy()
        d = ImageDraw.Draw(img)
        y = TITLE_H + PAD_Y
        for i, line in enumerate(self.lines):
            x = PAD_X
            for text, style in line:
                f = self.font_bold if style == "bold" else self.font
                d.text((x, y), text, font=f, fill=COLORS[style])
                x += self.cw * len(text)
            if cursor and i == len(self.lines) - 1:
                d.rectangle((x + 1, y + 2, x + self.cw, y + LINE_H - 3), fill=COLORS["fg"])
            y += LINE_H
        return img

    def snap(self, ms, cursor=True):
        self.frames.append((self.render(cursor), ms))

    # -- actions
    def idle(self, ms, blink=530):
        # browsers stretch GIF delays under 20ms to 100ms, so fold remainders in
        n = max(1, round(ms / blink))
        for i in range(n):
            self.snap(ms // n, cursor=i % 2 == 0)

    def type(self, cmd):
        self.prompt()
        self.idle(700)
        for ch in cmd:
            self.write(ch, "fg")
            # human rhythm: quick inside words, slower on spaces/punctuation
            ms = random.choice([40, 50, 60, 70]) + (60 if ch in " -|./" else 0)
            self.snap(ms)
        self.idle(350, blink=350)
        self.newline()

    def out(self, *lines, ms=45):
        """Each line is a str or a list of (text, style) spans."""
        for line in lines:
            spans = [(line, "out")] if isinstance(line, str) else line
            for text, style in spans:
                self.write(text, style)
            self.newline()
            self.snap(ms, cursor=False)

    def set_last(self, spans, ms):
        """Rewrite the line just above the cursor (for progress bars that update in place).
        The caller must have just printed that line with out()."""
        self.lines[-2] = list(spans)
        self.snap(ms, cursor=False)

    def wipe(self, ms=120):
        self.lines = [[]]
        self.snap(ms)

    def clear(self):
        self.type("clear")
        self.wipe()


# ---------------------------------------------------------------- content helpers

ARCH = [
    "       /\\       ",
    "      /  \\      ",
    "     /\\   \\     ",
    "    /      \\    ",
    "   /   ,,   \\   ",
    "  /   |  |  -\\  ",
    " /_-''    ''-_\\ ",
]


def fetch_lines():
    info = [
        [("alvarado", "bold"), ("@", "dim"), ("tacit", "bold")],
        [("─" * 30, "faint")],
        [("os      ", "dim"), ("Arch Linux x86_64", "out")],
        [("wm      ", "dim"), ("Hyprland", "out")],
        [("term    ", "dim"), ("foot", "out")],
        [("shell   ", "dim"), ("fish", "out")],
        [("theme   ", "dim"), ("monochrome · matugen", "out")],
        [("langs   ", "dim"), ("rust · typescript · python · dart", "out")],
        [("kernel  ", "dim"), ("7.2.14-arch1-1", "out")],
        [("        ", "out")] + [("███", s) for s in ("bold", "fg", "out", "dim", "faint")],
    ]
    logo = ARCH + [" " * 16] * (len(info) - len(ARCH))
    return [[("  " + l, "bold")] + [("  ", "out")] + i for l, i in zip(logo, info)]


def projects():
    rows = [
        ("wisp", "rust", "yazi-compatible file manager, 6-14x faster startup"),
        ("why-cli", "rust", "git blame that answers why, not just who"),
        ("footballbot", "python", "discord bot: crest trivia, live scores, standings"),
        ("chess-coach", "ts", "chess.com + lichess stats for chess teachers"),
        ("chess-analyzer", "ts", "in-browser stockfish analysis with move ratings"),
        ("quizlive", "ts", "real-time quizzes · react + socket.io + prisma"),
        ("mono-favicons", "js", "chromium ext: every favicon in black and white"),
    ]
    out = []
    for name, lang, desc in rows:
        out.append([(f"{name + '/':<16}", "bold"), (f"{lang:<8}", "dim"), (desc, "out")])
    return out


def banner():
    art = pyfiglet.figlet_format("alva", font="small").rstrip("\n").split("\n")
    return [[("  " + l, "bold")] for l in art if l.strip()]


# ---------------------------------------------------------------- script

LOAD = [
    "~/.config/fish/config.fish",
    "~/.config/hypr/hyprland.conf",
    "~/projects/wisp",
    "~/projects/why-cli",
    "~/projects/footballbot",
    "~/projects/chess-coach",
    "~/projects/quizlive",
]


def bar(pct, width=28):
    full = round(width * pct / 100)
    return [("[", "dim"), ("#" * full, "bold"), ("-" * (width - full), "faint"),
            ("]", "dim"), (f" {pct:>3}%", "out")]


def boot(t):
    """Fake startup: files get loaded one by one, then a progress bar fills up."""
    t.out([("::", "bold"), (" loading profile...", "out")], ms=400)
    for path in LOAD:
        t.out([("  ", "out"), ("[ ", "dim"), ("OK", "green"), (" ] ", "dim"), (path, "out")],
              ms=random.choice([90, 120, 160, 220]))
    t.out("", bar(0), ms=150)
    pct = 0
    while pct < 100:
        pct = min(100, pct + random.choice([4, 7, 9, 12, 15]))
        t.set_last(bar(pct), random.choice([50, 70, 90, 140]))
    t.out([("::", "bold"), (" ready", "out")], ms=700)
    t.wipe(150)


def script(t):
    t.idle(600)
    boot(t)

    t.type("whoami")
    t.out("alvarado", "", ms=90)
    t.out(*banner(), ms=60)
    t.out("", [("  frontend dev on arch · ", "dim"), ("react · tailwind · rust", "out")], "")
    t.idle(1800)

    t.type("fastfetch")
    t.out("", *fetch_lines(), "", ms=55)
    t.idle(2600)
    t.clear()

    t.type("ls ~/projects")
    t.out(*projects(), "", ms=70)
    t.idle(2600)

    t.type("cat stack.txt")
    t.out(
        [("web     ", "dim"), ("react · vite · tailwind · supabase · socket.io", "out")],
        [("native  ", "dim"), ("rust · flutter", "out")],
        [("daily   ", "dim"), ("arch · hyprland · foot · fish · git", "out")],
        "",
        ms=70,
    )
    t.idle(2600)
    t.clear()

    t.type('echo "gracias por pasar"')
    t.out("gracias por pasar", "")
    t.idle(600)
    t.type(f"xdg-open https://{PROFILE_URL}")
    t.out([("→ ", "dim"), (PROFILE_URL, "bold")], "")
    t.idle(5200)


BG_COLORS = 216


def quantize_background(bg):
    """Dither the wallpaper once into BG_COLORS colors, then append a grey ramp for
    antialiased text plus the prompt green. Frames are mapped to this palette without
    dithering, so untouched background pixels come out identical in every frame."""
    q = bg.quantize(colors=BG_COLORS, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
    pal = q.getpalette()[: BG_COLORS * 3]
    extra = [(v, v, v) for v in range(4, 256, 8)] + GREENS  # 32 + 4
    for c in extra:
        pal += list(c)
    pal += [0, 0, 0] * (255 - len(pal) // 3) + [255, 0, 255]  # index 255 = transparent corners
    pal_img = Image.new("P", (1, 1))
    pal_img.putpalette(pal)
    return q.convert("RGB"), pal_img


def save_gif(frames, pal_img, out):
    mask = corner_mask()
    out_frames, durations = [], []
    for img, ms in frames:
        p = img.quantize(palette=pal_img, dither=Image.Dither.NONE)
        p.paste(255, mask=Image.eval(mask, lambda v: 255 - v))
        if out_frames and ms and p.tobytes() == out_frames[-1].tobytes():
            durations[-1] += ms
            continue
        out_frames.append(p)
        durations.append(ms)

    out_frames[0].save(
        out, save_all=True, append_images=out_frames[1:], duration=durations,
        loop=0, transparency=255, disposal=1, optimize=False,
    )
    print(f"{out}: {len(out_frames)} frames, {sum(durations) / 1000:.1f}s, "
          f"{Path(out).stat().st_size / 1e6:.2f} MB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("background", nargs="?", default=HERE / "bg.jpg")
    ap.add_argument("-o", "--out", default=HERE / "terminaal.gif")
    args = ap.parse_args()
    bg, pal_img = quantize_background(build_background(args.background))
    draw_chrome(bg)
    t = Term(bg)
    script(t)
    save_gif(t.frames, pal_img, args.out)


if __name__ == "__main__":
    main()
