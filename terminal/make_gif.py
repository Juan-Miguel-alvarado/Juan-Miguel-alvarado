"""Renders terminaal.gif: my Tacit foot terminal, typed over a wallpaper.

    python make_gif.py [background image] [-o out.gif]

Needs pillow and pyfiglet, plus the Tacit Mono and JetBrainsMono Nerd fonts.
Edit script() near the bottom to change what gets typed.

Everything copies Tacit's defaults: foot with Tacit Mono, pad 25, a thin beam cursor
that does not blink, the see-through #1A1A1D ground with blur, and Tacit's Starship
prompt (folder, then a bold `>` in colour 2; old prompts shrink to just `>`).
"""
import argparse
import random
from pathlib import Path

import pyfiglet
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).parent
FONT = Path("/usr/share/fonts/tacit/TacitMono[wght].ttf")
ICON_FONT = Path("/usr/share/fonts/TTF/JetBrainsMonoNerdFontMono-Regular.ttf")

W, H = 840, 520
RADIUS = 10
PAD = 25
FONT_SIZE = 15
LINE_H = 21

# the wallpaper colours matugen gives foot (~/.local/state/quickshell/.../terminal)
GROUND = (26, 26, 29)        # #1A1A1D
GROUND_ALPHA = 0.92
COLORS = {
    "fg": (232, 211, 222),     # #E8D3DE
    "dim": (140, 128, 136),
    "teal": (100, 221, 232),   # colour 2, #64DDE8
    "blue": (133, 176, 209),   # colour 4, #85B0D1
}
BOLD = {"teal", "blue"}
PROFILE_URL = "github.com/Juan-Miguel-alvarado"

random.seed(7)


# ---------------------------------------------------------------- background

def cover(img, w, h):
    scale = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    left, top = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((left, top, left + w, top + h))


def build_background(path):
    """Wallpaper blurred the way Hyprland blurs foot, under the see-through ground."""
    wall = cover(Image.open(path).convert("RGB"), W, H).filter(ImageFilter.GaussianBlur(28))
    return Image.blend(wall, Image.new("RGB", (W, H), GROUND), GROUND_ALPHA)


def draw_border(win):
    """Hyprland's hairline around the window."""
    ImageDraw.Draw(win).rounded_rectangle((0, 0, W - 1, H - 1), RADIUS, outline=(74, 66, 72))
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
        self.right = {}            # line index -> right-aligned (text, style), Starship's cmd_duration
        self.took = None           # the last command's duration, shown on the next prompt
        self.frames = []           # (rgb image, duration ms)
        self.font = ImageFont.truetype(str(FONT), FONT_SIZE)
        self.font.set_variation_by_name("Regular")
        self.bold = ImageFont.truetype(str(FONT), FONT_SIZE)
        self.bold.set_variation_by_name("Bold")
        self.icons = ImageFont.truetype(str(ICON_FONT), FONT_SIZE)
        self.cw = self.font.getlength("M")
        self.rows = (H - 2 * PAD) // LINE_H

    def write(self, text, style="fg"):
        self.lines[-1].append((text, style))

    def newline(self):
        self.lines.append([])
        while len(self.lines) > self.rows:
            self.lines.pop(0)
            self.right = {i - 1: v for i, v in self.right.items() if i > 0}

    def prompt(self):
        if self.took:
            self.right[len(self.lines) - 1] = (self.took, "dim")
            self.took = None
        self.write("~ ", "fg")
        self.write("> ", "teal")

    def render(self):
        img = self.bg.copy()
        d = ImageDraw.Draw(img)
        y = PAD
        for i, line in enumerate(self.lines):
            x = PAD
            for text, style in line:
                for ch in text:
                    f = self.icons if ord(ch) > 0xE000 else self.bold if style in BOLD else self.font
                    d.text((x, y), ch, font=f, fill=COLORS[style])
                    x += self.cw
            if i in self.right:
                text, style = self.right[i]
                d.text((W - PAD - self.cw * len(text), y), text, font=self.font, fill=COLORS[style])
            if i == len(self.lines) - 1:
                # foot's beam cursor: thin, no blink
                d.rectangle((x, y + 2, x + 1, y + LINE_H - 3), fill=COLORS["fg"])
            y += LINE_H
        return img

    def snap(self, ms):
        self.frames.append((self.render(), ms))

    # -- actions
    def type(self, cmd, took=None):
        self.prompt()
        self.snap(800)
        for ch in cmd:
            self.write(ch)
            self.snap(random.choice([45, 55, 65, 80]) + (70 if ch in " -/." else 0))
        self.snap(300)
        # Starship's transient prompt: the finished line keeps only `>`, no duration
        self.lines[-1] = [("> ", "teal"), (cmd, "fg")]
        self.right.pop(len(self.lines) - 1, None)
        self.took = took
        self.newline()

    def out(self, *lines, ms=40):
        """Each line is a str or a list of (text, style) spans."""
        for line in lines:
            for text, style in [(line, "fg")] if isinstance(line, str) else line:
                self.write(text, style)
            self.newline()
            self.snap(ms)

    def redo(self, text, ms):
        """Rewrite the line just printed above the cursor, like git's \\r progress."""
        self.lines[-2] = [(text, "fg")]
        self.snap(ms)

    def clear(self):
        self.type("clear")
        self.lines, self.right = [[]], {}
        self.snap(150)


# ---------------------------------------------------------------- what gets typed

def counter(t, label, n, steps, ms, extra=lambda pct: ""):
    """One of git's progress lines, filling in place."""
    t.out(f"{label}  0% (0/{n})", ms=60)
    for pct in steps:
        t.redo(f"{label}{pct:>3}% ({n * pct // 100}/{n}){extra(pct)}", random.choice(ms))
    t.redo(f"{label}100% ({n}/{n}){extra(100)}, done.", 150)


def clone(t):
    """git clone: the loading part."""
    total = 1284
    t.type(f"git clone https://{PROFILE_URL}/wisp", took="3s")
    t.out("Cloning into 'wisp'...", ms=500)
    t.out(f"remote: Enumerating objects: {total}, done.", ms=250)
    counter(t, "remote: Counting objects: ", total, (9, 27, 48, 71, 93), [60, 80, 110])
    counter(t, "remote: Compressing objects: ", 602, (12, 40, 66, 85), [60, 80, 110])
    received = [3, 9, 14, 22, 31, 37, 45, 52, 61, 68, 74, 83, 90, 96]
    counter(t, "Receiving objects: ", total, received, [50, 70, 90, 120],
            extra=lambda pct: f", {4.71 * pct / 100:.2f} MiB | 6.32 MiB/s")
    counter(t, "Resolving deltas: ", 731, (24, 61, 88), [70])


def card():
    art = pyfiglet.figlet_format("alva", font="small").rstrip("\n").split("\n")
    return [[(l, "teal")] for l in art if l.strip()] + [
        "",
        [("frontend dev", "fg"), (" on arch + hyprland, in tacit", "dim")],
        "react · tailwind · rust · supabase",
        [("building ", "dim"), ("wisp", "fg"), (" and ", "dim"), ("why-cli", "fg")],
        [(PROFILE_URL, "dim")],
    ]


def projects():
    """eza's grid with folder icons (foot falls back to JetBrainsMono Nerd for them)."""
    names = ["chess-analyzer", "chess-coach", "footballbot", "kodo", "mono-favicons", "quizlive", "why-cli", "wisp"]
    cells = [[(" ", "blue"), (f"{n:<17}", "blue")] for n in names]
    return [sum(cells[:4], []), sum(cells[4:], [])]


def readme():
    rows = [
        ("kodo", "QR menus + live table orders for restaurants"),
        ("wisp", "yazi-compatible file manager, 6-14x faster startup"),
        ("why-cli", "git blame that answers why, not just who"),
        ("footballbot", "discord bot: crest trivia, live scores"),
        ("chess-coach", "chess.com + lichess stats for teachers"),
        ("quizlive", "real-time quizzes, react + socket.io"),
    ]
    return [[(f"{name:<16}", "fg"), (desc, "dim")] for name, desc in rows]


def script(t):
    t.snap(500)
    t.type("whoami")
    t.out("alvarado")
    t.type("cat alva.txt")
    t.out("", *card(), "", ms=60)
    t.snap(2200)

    clone(t)
    t.snap(1200)
    t.clear()

    t.type("ls ~/projects")
    t.out(*projects(), ms=80)
    t.type("cat ~/projects/README")
    t.out(*readme(), ms=70)
    t.prompt()
    t.snap(5000)


# ---------------------------------------------------------------- gif output

BG_COLORS = 200


def quantize_background(bg):
    """Dither the wallpaper once, then add ramps from the ground up to each text colour,
    so antialiased text lands on real entries and the background stays still between frames."""
    q = bg.quantize(colors=BG_COLORS, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
    pal = q.getpalette()[: BG_COLORS * 3]
    for c in COLORS.values():
        for k in range(1, 11):
            pal += [round(g + (v - g) * k / 10) for g, v in zip(GROUND, c)]
    pal += [0, 0, 0] * (255 - len(pal) // 3) + [255, 0, 255]  # index 255 = transparent corners
    pal_img = Image.new("P", (1, 1))
    pal_img.putpalette(pal)
    return q.convert("RGB"), pal_img


def save_gif(frames, pal_img, out):
    mask = Image.eval(corner_mask(), lambda v: 255 - v)
    out_frames, durations = [], []
    for img, ms in frames:
        p = img.quantize(palette=pal_img, dither=Image.Dither.NONE)
        p.paste(255, mask=mask)
        if out_frames and p.tobytes() == out_frames[-1].tobytes():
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
    draw_border(bg)
    t = Term(bg)
    script(t)
    save_gif(t.frames, pal_img, args.out)


if __name__ == "__main__":
    main()
