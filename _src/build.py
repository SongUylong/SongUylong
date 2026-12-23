#!/usr/bin/env python3
"""Build the profile README's SVG panels in the style of portfolio.uylonglab.xyz.

Fonts, colours, icons, props and screenshots come from the portfolio checkout, so the two stay in step.
Every panel is written twice: <name>.svg (840 wide) and <name>-m.svg (420 wide, for phones).

  node _src/capture_figure.js ../portfolio _src/figure   # only when the character changes
  python3 _src/build.py                                  # PORTFOLIO=<dir> if it is not ../portfolio

Needs fonttools, brotli and Pillow. Text is converted to outlines, so the README alt text carries the words.
"""
import base64, io, os, re
from html import escape
from pathlib import Path
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SITE = Path(os.environ.get("PORTFOLIO", ROOT.parent / "portfolio"))
OUT = ROOT / "assets"

ACCENT, WARM, BLUE, LIME = "#ff5100", "#ff8a3d", "#2196f3", "#daff3e"
TEXT, TEXT2, TEXT3 = "#f3f7ff", "#cfdcf3", "#9db2d6"
LINE = "rgba(120,170,255,.2)"

# ---------- fonts ----------
FONT_SRC = {"chewy": ("chewy", None), "sans": ("montserrat", 500), "bold": ("montserrat", 700), "mono": ("roboto-mono", 500)}
FONTS = {}
for key, (file, weight) in FONT_SRC.items():
    f = TTFont(SITE / f"assets/fonts/{file}.woff2")
    if weight:
        f = instancer.instantiateVariableFont(f, {"wght": weight})
    FONTS[key] = (f.getGlyphSet(), f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm)


def width(s, font, size, spacing=0):
    _, cmap, hmtx, upm = FONTS[font]
    return sum(hmtx[cmap[ord(c)]][0] for c in s) * size / upm + spacing * len(s)


def wrap(s, font, size, limit):
    lines, cur = [], ""
    for word in s.split():
        trial = f"{cur} {word}".strip()
        if cur and width(trial, font, size) > limit:
            lines.append(cur); cur = word
        else:
            cur = trial
    return lines + [cur]


def glyph(key, c):
    glyphs, cmap, _, _ = FONTS[key]
    pen = SVGPathPen(glyphs, ntos=lambda v: str(round(v))); glyphs[cmap[ord(c)]].draw(pen)
    return pen.getCommands()


# ---------- images ----------
def img_uri(path, size=None, crop=None, quality=82):
    im = Image.open(path)
    im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
    if crop: im = im.crop(crop)
    if size:
        r = max(size[0] / im.width, size[1] / im.height)
        im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS) if r < 1 else im
    buf = io.BytesIO(); im.save(buf, "WEBP", quality=quality, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


class Svg:
    def __init__(self, w, label):
        self.w, self.label, self.body, self.defs, self.css, self.chars, self.n = w, label, [], [], [], {}, 0
        self.m = w < 600  # phone version

    def add(self, s): self.body.append(s)

    def text(self, x, y, s, font="sans", size=16, fill=TEXT, anchor="start", spacing=0, extra=""):
        missing = [c for c in s if ord(c) not in FONTS[font][1]]
        assert not missing, f"{font} has no {missing} in {s!r}"
        self.chars.setdefault(font, set()).update(s)
        # Text is drawn as shapes: an embedded font can still be loading when GitHub first paints the image, leaving blanks.
        _, cmap, hmtx, upm = FONTS[font]
        total, k, pos, uses = width(s, font, size, spacing), size / upm, 0, []
        if anchor != "start": x -= total if anchor == "end" else total / 2
        for c in s:
            if c != " ": uses.append(f'<use href="#{font[0]}{ord(c)}" x="{pos:.0f}"/>')
            pos += hmtx[cmap[ord(c)]][0] + spacing / k
        self.add(f'<g fill="{fill}" transform="matrix({k:.5f} 0 0 {-k:.5f} {x:.2f} {y:.2f})"{extra}>{"".join(uses)}</g>')
        return x + total

    def para(self, x, y, s, limit, font="sans", size=16, fill=TEXT2, lh=1.45):
        for line in wrap(s, font, size, limit):
            self.text(x, y, line, font, size, fill); y += size * lh
        return y

    def image(self, x, y, w, h, uri, extra="", fit="xMidYMid meet"):
        self.add(f'<image x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" preserveAspectRatio="{fit}" href="{uri}"{extra}/>')

    def prop(self, name, x, y, size, delay=0):
        self.image(x, y, size, size, img_uri(SITE / f"assets/props/{name}.webp", (size * 2, size * 2)),
                   f' class="float" style="animation-delay:-{delay}s"')

    def icon(self, name, x, y, size):
        s = (SITE / f"assets/tech/{name}.svg").read_text()
        s = re.sub(r"<metadata>.*?</metadata>|<title>.*?</title>|<!--.*?-->|<\?xml.*?\?>", "", s, flags=re.S)
        tag, inner = re.search(r"<svg([^>]*)>(.*)</svg>", s, re.S).groups()
        self.n += 1
        inner = re.sub(r'\bid="([^"]+)"', rf'id="i{self.n}\1"', inner)
        inner = re.sub(r'url\(#', f'url(#i{self.n}', inner); inner = re.sub(r'href="#', f'href="#i{self.n}', inner)
        inner = inner.replace("xlink:href", "href")
        vb = re.search(r'viewBox="([^"]+)"', tag).group(1); fill = re.search(r'\bfill="([^"]+)"', tag)
        f = f' fill="{fill.group(1)}"' if fill else ""
        self.add(f'<svg x="{x:g}" y="{y:g}" width="{size}" height="{size}" viewBox="{vb}"{f}>{inner}</svg>')

    def logo(self, name, x, y, size):
        self.add(f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="7" fill="#fff"/>')
        self.image(x + 4, y + 4, size - 8, size - 8, img_uri(SITE / f"assets/img/logo-{name}.webp", (size * 2, size * 2), quality=90))

    def panel(self, x, y, w, h, fill="url(#panel)", corner=18):
        r = 8
        self.add(f'<rect x="{x + .75:g}" y="{y + .75:g}" width="{w - 1.5:g}" height="{h - 1.5:g}" rx="{r}" fill="{fill}" stroke="{LINE}" stroke-width="1.5"/>')
        a, b, c, d = x + 1.25, y + 1.25, x + w - 1.25, y + h - 1.25
        self.add(f'<path d="M{a:g} {b + corner:g}V{b + r:g}Q{a:g} {b:g} {a + r:g} {b:g}H{a + corner:g}M{c:g} {d - corner:g}V{d - r:g}Q{c:g} {d:g} {c - r:g} {d:g}H{c - corner:g}" fill="none" stroke="{ACCENT}" stroke-width="2.5"/>')

    def badge(self, x, y, s="NOW"):
        w = width(s, "mono", 12.5) + 14
        self.add(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="20" rx="3" fill="{LIME}"/>')
        self.text(x + 7, y + 14.6, s, "mono", 12.5, "#001029")
        return w

    def head(self, index, eyebrow, title, prop):
        """Section header: 01 /04 ----, // eyebrow, big title, floating prop. Returns the y below it."""
        p = 24 if self.m else 36
        x = self.text(p, 46, f"{index:02d}", "mono", 16, ACCENT)
        x = self.text(x + 5, 46, "/04", "mono", 14, TEXT3)
        self.add(f'<rect x="{x + 12:g}" y="40" width="{120 if self.m else 200}" height="1.5" fill="url(#rule)"/>')
        self.text(p, 78, f"// {eyebrow.upper()}", "mono", 14, TEXT3, spacing=1.4)
        size = 42 if self.m else 50
        self.text(p, 126 if self.m else 132, title, "chewy", size)
        s = 78 if self.m else 104
        self.prop(prop, self.w - p - s, 24, s, 1.5)
        return 158 if self.m else 172

    def write(self, name, h, bg=True, radius=10):
        w = self.w
        shapes = "".join(f'<path id="{k[0]}{ord(c)}" d="{glyph(k, c)}"/>' for k, cs in self.chars.items() for c in sorted(cs) if c != " ")
        css = ("@keyframes float{50%{transform:translateY(-7px)}}.float{animation:float 5s ease-in-out infinite}"
               "@keyframes pulse{50%{opacity:.25}}.pulse{animation:pulse 2s ease-in-out infinite}" + "".join(self.css)
               + "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
        back = ""
        if bg:
            back = (f'<g clip-path="url(#clip)"><rect width="{w}" height="{h}" fill="url(#bg)"/><rect width="{w}" height="{h}" fill="url(#grid)"/>'
                    f'<rect width="{w}" height="{h}" fill="url(#gb)"/><rect width="{w}" height="{h}" fill="url(#go)"/></g>')
        defs = (f'<clipPath id="clip"><rect width="{w}" height="{h}" rx="{radius}"/></clipPath>'
                '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#001029"/><stop offset=".55" stop-color="#06204a"/><stop offset="1" stop-color="#0b2a5a"/></linearGradient>'
                '<linearGradient id="panel" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#092046"/><stop offset="1" stop-color="#000f26"/></linearGradient>'
                f'<linearGradient id="rule"><stop stop-color="#78aaff" stop-opacity=".5"/><stop offset="1" stop-color="#78aaff" stop-opacity="0"/></linearGradient>'
                '<pattern id="grid" width="44" height="44" patternUnits="userSpaceOnUse"><path d="M44 0H0V44" fill="none" stroke="#78aaff" stroke-opacity=".08"/></pattern>'
                f'<radialGradient id="gb" gradientUnits="userSpaceOnUse" cx="0" cy="{min(h * .3, 200):g}" r="380"><stop stop-color="{BLUE}" stop-opacity=".3"/><stop offset="1" stop-color="{BLUE}" stop-opacity="0"/></radialGradient>'
                f'<radialGradient id="go" gradientUnits="userSpaceOnUse" cx="{w}" cy="{h}" r="380"><stop stop-color="{ACCENT}" stop-opacity=".2"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>'
                + shapes + "".join(self.defs))
        out = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h:g}" viewBox="0 0 {w} {h:g}" role="img" aria-label="{escape(self.label, quote=True)}">'
               f"<style>{css}</style><defs>{defs}</defs>{back}{''.join(self.body)}</svg>")
        (OUT / f"{name}{'-m' if self.m else ''}.svg").write_text(out)
        print(f"{name}{'-m' if self.m else ''}.svg  {w}x{h:g}  {len(out) // 1024} KB")


# ---------- panels ----------
FIG_CROP = (90, 118, 970, 948)  # head to waist of the captured figure


def banner(w):
    s = Svg(w, "Song Uylong, full-stack developer in Phnom Penh"); m = s.m
    h = 560 if m else 400
    fw, fx, fy = (350, 62, 230) if m else (432, 402, 0)
    fh = fw * (FIG_CROP[3] - FIG_CROP[1]) / (FIG_CROP[2] - FIG_CROP[0])
    if not m: fy = h - fh + 6
    s.defs.append(f'<radialGradient id="halo"><stop stop-color="{ACCENT}" stop-opacity=".5"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>')
    s.add(f'<g clip-path="url(#clip)"><ellipse cx="{fx + fw * .56:g}" cy="{fy + fh * .45:g}" rx="{fw * .62:g}" ry="{fh * .62:g}" fill="url(#halo)"/>')
    # light streaks sliding across, as on the site
    s.css.append("@keyframes streak{from{transform:translateX(-300px)}to{transform:translateX(1100px)}}.streak{animation:streak 9s linear infinite}")
    for y, d in ((h * .27, 0), (h * .56, 3.4), (h * .82, 6.1)):
        s.add(f'<rect class="streak" style="animation-delay:-{d}s" x="0" y="{y:g}" width="150" height="1.5" fill="url(#rule)"/>')
    if m:
        s.prop("rocket", 322, 26, 72, 0); s.prop("coffee", 20, 440, 62, 2); s.prop("laptop", 318, 232, 78, 3.2)
    else:
        s.prop("pencil", 392, 34, 62, 0); s.prop("rocket", 746, 26, 76, 2); s.prop("coffee", 372, 296, 62, 3.2)
    # he changes from the suit into the club jersey and back: the new outfit fades in first, then the old one leaves
    s.css.append("@keyframes kit{0%,42%{opacity:0}46%,92%{opacity:1}96%,100%{opacity:0}}@keyframes suit{0%,46%{opacity:1}50%,88%{opacity:0}92%,100%{opacity:1}}"
                 ".kit{opacity:0;animation:kit 12s linear infinite}.suit{animation:suit 12s linear infinite}")
    for name in ("suit", "kit"):
        s.image(fx, fy, fw, fh, img_uri(HERE / f"figure/wave-{name}.png", (fw * 2, fh * 2), FIG_CROP), f' class="{name}"')
    s.add("</g>")
    p = 26 if m else 40
    # HUD corner brackets
    s.add(f'<path d="M14 34V14H34M{w - 14} {h - 34}V{h - 14}H{w - 34}" fill="none" stroke="#78aaff" stroke-opacity=".45" stroke-width="1.5"/>')
    y = 52 if m else 60
    s.add(f'<circle cx="{p + 5}" cy="{y - 5}" r="4.5" fill="{LIME}"/><circle class="pulse" cx="{p + 5}" cy="{y - 5}" r="8.5" fill="none" stroke="{LIME}"/>')
    s.text(p + 22, y, "OPEN TO TECH OPPORTUNITIES", "mono", 13 if m else 14, LIME, spacing=.8)
    big = 84 if m else 98
    y += big * .92
    s.text(p, y, "Song", "chewy", big)
    y += big * .86
    s.text(p + 3, y, "Uylong", "chewy", big, BLUE, extra=' opacity=".55"'); s.text(p, y, "Uylong", "chewy", big, ACCENT)
    if m:
        pass
    else:
        s.text(p, y + 60, "Full-stack developer", "bold", 26)
        s.text(p, y + 88, "I code it and I design it.", "sans", 17, TEXT2)
        x = s.text(p, h - 30, ">", "mono", 15, LIME)
        s.text(x + 9, h - 30, "portfolio.uylonglab.xyz", "mono", 15, TEXT3)
    if m:
        s.add(f'<rect y="{h - 100}" width="{w}" height="100" fill="url(#fade)"/>')
        s.defs.append('<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#001029" stop-opacity="0"/><stop offset=".45" stop-color="#001029" stop-opacity=".92"/><stop offset="1" stop-color="#001029"/></linearGradient>')
        s.text(p, h - 40, "Full-stack developer", "bold", 22)
        s.text(p, h - 17, "I code it and I design it.", "sans", 15, TEXT2)
    s.write("banner", h)


TERM = [("$", "whoami"), ("", "song_uylong"), ("", "full-stack developer"), ("$", "cat now.txt"), (">", "agent loops @ sala.co"),
        (">", "tech & ops @ gyldc"), (">", "growing opportunityforcambodia"), ("$", "status --hire"), ("ok", "available for new projects")]
FACTS = [("BASED IN", "Phnom Penh"), ("STUDYING", "MIS @ Paragon.U"), ("SHIPPED", "14 projects"), ("CODING SINCE", "2023")]


def about(w):
    s = Svg(w, "About Song Uylong"); m = s.m
    tw = w if m else 540
    size, lh = (16, 27) if m else (17, 29)
    th = 46 + 24 + lh * len(TERM) + 8
    s.panel(0, 0, tw, th)
    for i, c in enumerate((ACCENT, WARM, LIME)): s.add(f'<circle cx="{24 + i * 17}" cy="23" r="5" fill="{c}"/>')
    s.text(tw - 22, 28, "uylong@pnh: ~", "mono", 14, TEXT3, "end")
    s.add(f'<rect x="1" y="45" width="{tw - 2}" height="1.5" fill="{LINE}"/>')
    s.css.append("@keyframes in{from{opacity:0}}.ln{animation:in .15s linear both}@keyframes blink{50%{opacity:0}}.caret{animation:blink 1.1s steps(1) infinite}")
    y, t = 78, .3
    for mark, line in TERM:
        s.add(f'<g class="ln" style="animation-delay:{t:g}s">')
        x = 24
        if mark == "ok":
            s.add(f'<circle cx="{x + 5}" cy="{y - 5.5:g}" r="4.5" fill="{LIME}"/>'); x += 20
        elif mark:
            s.text(x, y, mark, "mono", size, LIME if mark == "$" else ACCENT); x += 20
        end = s.text(x, y, line, "mono", size, LIME if mark == "ok" else TEXT if mark == "$" else TEXT2)
        if mark == "ok": s.add(f'<rect class="caret" x="{end + 6:g}" y="{y - 15:g}" width="9" height="18" fill="{LIME}"/>')
        s.add("</g>")
        y += lh; t += .45 if mark == "$" else .2
    if m:
        gap, cw, ch, top = 10, (w - 10) / 2, 78, th + 10
        for i, (k, v) in enumerate(FACTS):
            x, yy = (i % 2) * (cw + gap), top + (i // 2) * (ch + gap)
            s.panel(x, yy, cw, ch, corner=12)
            s.text(x + 16, yy + 31, k, "mono", 13, TEXT3, spacing=.6); s.text(x + 16, yy + 57, v, "bold", 17)
        h = top + 2 * ch + gap
    else:
        x, cw, h = tw + 14, w - tw - 14, th
        s.panel(x, 0, cw, h)
        step = h / 4
        for i, (k, v) in enumerate(FACTS):
            yy = i * step
            if i: s.add(f'<rect x="{x + 22}" y="{yy:g}" width="{cw - 44}" height="1.5" fill="{LINE}"/>')
            s.text(x + 24, yy + step / 2 - 6, k, "mono", 14, TEXT3, spacing=.8); s.text(x + 24, yy + step / 2 + 20, v, "bold", 20)
    s.write("about", h, bg=False)


def button(name, label, primary=False):
    s = Svg(200, label)
    w = s.w; s.m = False
    if primary: s.add(f'<rect x="1" y="1" width="{w - 2}" height="50" rx="8" fill="{ACCENT}"/>')
    else: s.panel(0, 0, w, 52, corner=14)
    tw = width(label, "bold", 18)
    x = (w - tw - 24) / 2
    s.text(x, 32.5, label, "bold", 18, "#fff")
    ax = x + tw + 11
    s.add(f'<path d="M{ax:g} 31L{ax + 11:g} 20M{ax + 2:g} 20H{ax + 11:g}V29" fill="none" stroke="{"#fff" if primary else LIME}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>')
    s.write(f"btn-{name}", 52, bg=False)


def header(name, *args):
    for w in (840, 420):
        s = Svg(w, args[2])
        s.write(name, s.head(*args), radius=10)


def card(w, side, name, tag, title, text, shot=None, tech=()):
    """One project. Two sit side by side, so the phone version is only 210 wide and drops the small print."""
    s = Svg(w, title); m = s.m = w < 300
    full, w = w, w - (5 if m else 7)  # the gutter is part of the image, so two at 50% line up with the full-width panels
    if side: s.add(f'<g transform="translate({full - w})">')
    p = 14 if m else 22
    ih = 0
    h = (208 if m else 404) if shot else (84 if m else 188)
    s.panel(0, 0, w, h)
    if shot:
        ih = 118 if m else 226
        s.defs.append(f'<clipPath id="shot"><rect x="{p / 2}" y="{p / 2}" width="{w - p}" height="{ih - p / 2}" rx="5"/></clipPath>')
        s.image(p / 2, p / 2, w - p, ih - p / 2, img_uri(SITE / f"assets/img/{shot}.webp", ((w - p) * 2, ih * 2), quality=78), ' clip-path="url(#shot)"', "xMidYMin slice")
    y = ih + (24 if m else 34)
    s.text(p, y, tag, "mono", 10.5 if m else 14, LIME, spacing=.4)
    size = 16.5 if m else 23
    y += 23 if m else 32
    for line in wrap(title, "bold", size, w - 2 * p): s.text(p, y, line, "bold", size); y += size * 1.2
    if not m:
        s.para(p, y + 4, text, w - 2 * p, size=16, lh=1.4)
        x = p
        for t in tech:
            tw = width(t, "mono", 13.5) + 16
            if x + tw > w - p: break
            s.add(f'<rect x="{x:g}" y="{h - 40}" width="{tw:g}" height="24" rx="4" fill="#78aaff" fill-opacity=".08" stroke="{LINE}"/>')
            s.text(x + 8, h - 23.5, t, "mono", 13.5, TEXT2); x += tw + 6
    if side: s.add("</g>")
    s.write(name, h, bg=False)


def cta(w):
    s = Svg(w, "See all 14 projects on portfolio.uylonglab.xyz"); m = s.m
    h = 104 if m else 124
    s.defs.append(f'<linearGradient id="hot" x1="0" y1="0" x2="1" y2="0"><stop stop-color="{ACCENT}"/><stop offset="1" stop-color="{WARM}"/></linearGradient>')
    s.add(f'<rect width="{w}" height="{h}" rx="10" fill="url(#hot)"/><rect width="{w}" height="{h}" rx="10" fill="url(#grid)"/>')
    p = 24 if m else 36
    s.text(p, 50 if m else 62, "See all 14 projects", "chewy", 33 if m else 46, "#fff")
    s.text(p, 79 if m else 95, "portfolio.uylonglab.xyz", "mono", 16 if m else 19, "#001029")
    z = 84 if m else 112
    s.prop("rocket", w - z - (10 if m else 40), (h - z) / 2 + 3, z)
    s.write("cta", h, bg=False)


STACK = [
    ("Frontend & web", "React:react Next.js:nextdotjs Nuxt.js:nuxt Vue:vuedotjs TypeScript:typescript JavaScript:javascript Tailwind_CSS:tailwindcss Framer_Motion:framer GSAP:greensock Redux:redux"),
    ("Backend & APIs", "NestJS:nestjs Spring_Boot:springboot Laravel:laravel PHP:php Node.js:nodedotjs Express:express Supabase:supabase WebSockets:#W"),
    ("Data & distributed", "PostgreSQL:postgresql MySQL:mysql MariaDB:mariadb Prisma:prisma Hibernate:hibernate Kafka:apachekafka RabbitMQ:rabbitmq Eureka_/_Nacos:#E"),
    ("DevOps & cloud", "Docker:docker NGINX:nginx Cloudflare:cloudflare GitHub_Actions:githubactions Vercel:vercel Git:git Linux:linux Figma:figma"),
    ("AI & agentic loops", "Claude_Code:claude OpenAI_Codex:openai Pi_Agent:pi RAG_·_Neuron_AI:neuron Prompt_&_context:prompt"),
]


def stack(w):
    s = Svg(w, "Tech stack"); m = s.m
    y = s.head(2, "Technical skills", "Full-stack toolkit", "gear")
    o = 12 if m else 24
    pad = 14 if m else 20
    size, ch, ic = (15, 38, 19) if m else (15.5, 42, 21)
    for title, items in STACK:
        chips = [i.rsplit(":", 1) for i in items.split()]
        x, rows, place = o + pad, 0, []
        for label, icon in chips:
            label = label.replace("_", " ")
            cw = width(label, "mono", size) + ic + 32
            if x + cw > w - o - pad: x = o + pad; rows += 1
            place.append((x, rows, cw, label, icon)); x += cw + 8
        h = 54 + (rows + 1) * (ch + 8) + pad - 8
        s.panel(o, y, w - 2 * o, h, corner=14)
        s.text(o + pad, y + 34, title, "bold", 18)
        s.text(w - o - pad, y + 34, f"{len(chips):02d}", "mono", 14, TEXT3, "end")
        for x, r, cw, label, icon in place:
            cy = y + 54 + r * (ch + 8)
            s.add(f'<rect x="{x:g}" y="{cy:g}" width="{cw:g}" height="{ch}" rx="5" fill="#78aaff" fill-opacity=".07" stroke="{LINE}"/>')
            if icon[0] == "#":
                s.add(f'<rect x="{x + 11:g}" y="{cy + (ch - ic) / 2:g}" width="{ic}" height="{ic}" rx="4" fill="{LIME}"/>')
                s.text(x + 11 + ic / 2, cy + ch / 2 + 5, icon[1], "mono", 14, "#001029", "middle")
            else: s.icon(icon, x + 11, cy + (ch - ic) / 2, ic)
            s.text(x + ic + 20, cy + ch / 2 + 5.2, label, "mono", size, TEXT2)
        y += h + 12
    s.write("stack", y + (0 if m else 10))


ROLES = [
    ("gyldc", "Project Management, Tech & Operations", "Global Youth Leadership Development Council", "Since Jan 2026", 1),
    ("sala", "Full Stack Developer", "SALATECH PTE LTD", "Since Jan 2026", 1),
    ("paragon", "Backend Developer & RAG Engineer Intern", "Paragon International University", "Nov 2025 - Nov 2026", 0),
    ("osg", "Marketing Executive", "OSG Youth Alliance", "Jan - Apr 2026", 0),
    ("origins", "Webapp & Tech Dev Executive Intern", "Origins Studios", "Aug - Oct 2025", 0),
    ("cfc", "Frontend Developer Intern", "CodeForCambodia", "Nov 2024 - Feb 2025", 0),
]


def journey(w):
    s = Svg(w, "Experience"); m = s.m
    y = s.head(3, "Professional experience", "Where I work", "briefcase")
    lx = 26 if m else 48
    x = lx + (22 if m else 34); cw = w - x - (12 if m else 24); start = y + 30
    slot = len(s.body); s.add("")
    for logo, role, org, when, now in ROLES:
        ls = 40 if m else 48
        tx = x + 16 + ls + 14
        size = 16.5 if m else 19
        limit = w - (12 if m else 24) - 14 - tx
        lines = wrap(role, "bold", size, limit if m else limit - 190)
        orgs = wrap(org, "sans", 15 if m else 16, limit if m else limit - 190)
        body = len(lines) * size * 1.25 + len(orgs) * 21 + (24 if m else 0)
        h = max(body + 32, ls + 32)
        s.panel(x, y, cw, h, corner=14)
        s.logo(logo, x + 16, y + (16 if m else (h - ls) / 2), ls)
        ty = y + (h - body) / 2 + size
        for l in lines: s.text(tx, ty, l, "bold", size); ty += size * 1.25
        for l in orgs: s.text(tx, ty, l, "sans", 15 if m else 16, WARM); ty += 21
        if m:
            e = s.text(tx, ty + 3, when, "mono", 14, TEXT3)
            if now: s.badge(e + 10, ty - 12)
        else:
            s.text(w - 24 - 20, y + h / 2 + (-6 if now else 5), when, "mono", 15, TEXT3, "end")
            if now: s.badge(w - 24 - 20 - width("NOW", "mono", 12.5) - 14, y + h / 2 + 6)
        cy = y + h / 2
        fill, stroke = (ACCENT, ACCENT) if now else ("#001029", ACCENT)
        s.add(f'<rect x="{lx - 6}" y="{cy - 6:g}" width="12" height="12" fill="{fill}" stroke="{stroke}" stroke-width="2" transform="rotate(45 {lx} {cy:g})"/>')
        last = cy; y += h + 12
    s.defs.append(f'<linearGradient id="spine" gradientUnits="userSpaceOnUse" x1="0" y1="{start}" x2="0" y2="{last:g}"><stop stop-color="{ACCENT}"/><stop offset="1" stop-color="#78aaff" stop-opacity=".3"/></linearGradient>')
    s.css.append(f"@keyframes run{{0%{{transform:translateY(0);opacity:0}}8%,88%{{opacity:1}}100%{{transform:translateY({last - start:g}px);opacity:0}}}}.run{{animation:run 7s ease-in-out infinite}}")
    s.body[slot] = f'<rect x="{lx - 1.25}" y="{start}" width="2.5" height="{last - start:g}" fill="url(#spine)"/>'
    s.add(f'<circle class="run" cx="{lx}" cy="{start}" r="5" fill="{LIME}"/>')
    s.write("journey", round(y + (2 if m else 12)))


WINS = [
    ("2026", "AI Technical Coach", "AI in Motion, FirstWave × MPTC"),
    ("2025", "Top 3 of 60 teams", "UniPreneur Season 3, with Bac.ai"),
    ("2024", "Best Presentation", "ACIYLS 2024, team Jubbly"),
    ("2024", "National Finalist", "ASEAN Data Science Explorers"),
    ("2024", "Finalist", "Techno Innovation Challenge"),
    ("2024", "100% scholarship", "Paragon IU, national exam 99.5"),
]


def wins(w):
    s = Svg(w, "Wins and recognition"); m = s.m
    y = s.head(4, "Wins & recognition", "Highlights", "trophy")
    o, gap, cols = (12, 10, 1) if m else (24, 14, 2)
    cw = (w - 2 * o - gap * (cols - 1)) / cols; ch = 84 if m else 92
    for i, (year, title, sub) in enumerate(WINS):
        x, yy = o + (i % cols) * (cw + gap), y + (i // cols) * (ch + gap)
        s.panel(x, yy, cw, ch, corner=14)
        s.text(x + 18, yy + ch / 2 + 9, year, "chewy", 26, ACCENT)
        s.add(f'<rect x="{x + 84:g}" y="{yy + 20:g}" width="1.5" height="{ch - 40}" fill="{LINE}"/>')
        s.text(x + 100, yy + ch / 2 - 5, title, "bold", 18)
        s.text(x + 100, yy + ch / 2 + 19, sub, "sans", 15, TEXT2)
    rows = -(-len(WINS) // cols)
    s.write("wins", y + rows * (ch + gap) - gap + o)


def footer(w):
    s = Svg(w, "Let's connect: uylongsong@gmail.com"); m = s.m
    h = 250 if m else 300
    crop = (60, 130, 930, 1050)
    fw = 218 if m else 276; fh = fw * (crop[3] - crop[1]) / (crop[2] - crop[0])
    fx = w - fw - (0 if m else 44)
    s.add('<g clip-path="url(#clip)">')
    s.image(fx, h - fh + 4, fw, fh, img_uri(HERE / "figure/back-kit.png", (fw * 2, fh * 2), crop)); s.add("</g>")
    if not m: s.prop("paddle", 418, 40, 70); s.prop("ball", 462, 176, 34, 1.8)
    p = 24 if m else 40
    s.text(p, 50 if m else 62, "// CONTACT", "mono", 14, TEXT3, spacing=1.4)
    y = 98 if m else 120
    s.text(p, y, "Let’s", "chewy", 50 if m else 62); s.text(p, y + (46 if m else 58), "connect", "chewy", 50 if m else 62, ACCENT)
    if m:
        s.text(p, 186, "Email me at", "sans", 15, TEXT2); s.text(p, 210, "uylongsong", "mono", 15, LIME); s.text(p, 230, "@gmail.com", "mono", 15, LIME)
    else:
        s.text(p, 214, "Email is the fastest way to reach me.", "sans", 17, TEXT2); s.text(p, 240, "uylongsong@gmail.com", "mono", 17, LIME)
    s.write("footer", h)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for w in (840, 420):
        banner(w); about(w); cta(w); stack(w); journey(w); wins(w); footer(w)
    button("portfolio", "Portfolio", True); button("cv", "View CV"); button("linkedin", "LinkedIn"); button("email", "Email")
    header("head-work", 1, "Projects", "Shipped projects", "laptop")
    for w in (420, 210):
        card(w, 0, "p-o4c", "FOUNDER", "Opportunity for Cambodia", "Cambodia’s platform for scholarships, internships and fellowships.", "p-o4c", ("Next.js", "NestJS", "PostgreSQL"))
        card(w, 1, "p-innohub", "PLATFORM", "InnoHub", "Matches young people with SDG challenges from international organizations.", "p-site-innohub", ("Java", "Spring Boot", "React"))
        card(w, 0, "p-cbvh", "E-COMMERCE", "Cheang Bak Van Hong", "Online store for a Cambodian jewelry brand, with Telegram order alerts.", "p-cbvh", ("Turborepo", "NestJS", "Next.js"))
        card(w, 1, "p-amnan", "5K+ DOWNLOADS", "Amnan Preahthor", "Khmer Dharma audio app. I built its backend, auth and audio delivery.", "p-amnan", ("Supabase", "Cloudflare", "iOS"))
        card(w, 0, "r-dropzone", "OPEN CODE", "Dropzone", "Event ticketing microservices, built to prevent double bookings.", None, ("Java", "Spring Boot", "Kafka"))
        card(w, 1, "r-techcompass", "OPEN CODE", "TechCompass", "Turns free resources into structured learning paths for tech careers.", None, ("Nuxt.js", "Laravel", "MySQL"))
        card(w, 0, "r-finshark", "OPEN CODE", "FinShark", "Stock research with live metrics, portfolios and comments.", None, (".NET 8", "C#", "React"))
        card(w, 1, "r-origins", "OPEN CODE", "Origins Studio System", "Tasks, scheduling and equipment for a studio team.", None, ("Next.js", "TypeScript", "Prisma"))
