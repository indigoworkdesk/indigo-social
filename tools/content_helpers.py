import math, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = '/mnt/user-data/outputs/xhs'
os.makedirs(OUT, exist_ok=True)
CREAM = (248, 246, 240); INK = (22, 22, 30); MUTE = (115, 112, 125); HL = (255, 222, 90)
IND = (61, 58, 140); LINE = (226, 224, 232); CARDBG = (255, 255, 255)
_fc = {}
def Z(w, s):
    k = (w, s)
    if k not in _fc:
        name = {'r': 'Regular', 'm': 'Medium', 'b': 'Bold', 'k': 'Black'}[w]
        _fc[k] = ImageFont.truetype(f'/usr/share/fonts/opentype/noto/NotoSansCJK-{name}.ttc', s, index=2)
    return _fc[k]

def clamp(x): return max(0.0, min(1.0, x))
def prog(f, s, d): return clamp((f - s) / d)
def eo(t): return 1 - (1 - t) ** 3
def eob(t, k=1.7):
    t -= 1; return 1 + (k + 1) * t ** 3 + k * t ** 2
def lerp(a, b, t): return a + (b - a) * t

TOK = re.compile(r'[A-Za-z0-9$.,:;\'’!?()/%#&@–\-]+ ?|\s+|.')
def tokens(text): return TOK.findall(text)

# ---------- rich text layout: parts = [(text, bold)] -> list of (x,y,text,bold,pid) ----------
def layout(parts, x0, y0, maxw, size, lh, wbold='b', wreg='r'):
    out = []; x, y = x0, y0
    for item in parts:
        text, bold = item[0], item[1]; pid = item[2] if len(item) > 2 else None
        f = Z(wbold if bold else wreg, size)
        for t in tokens(text):
            if '\n' in t:
                x, y = x0, y + lh * t.count('\n'); continue
            w = f.getlength(t)
            if x + w > x0 + maxw and t.strip() and t not in '，。、！？；：）」』%':
                x, y = x0, y + lh
                if not t.strip(): continue
            if x == x0 and not t.strip(): continue
            out.append((x, y, t, bold, pid, w)); x += w
    return out, y + lh

def draw_runs(d, runs, size, color=INK, n=None, wbold='b', wreg='r'):
    for i, (x, y, t, bold, pid, w) in enumerate(runs):
        if n is not None and i >= n: break
        d.text((x, y), t, font=Z(wbold if bold else wreg, size), fill=color)

def hl_rects(runs, pid, size):
    rows = {}
    for x, y, t, bold, p, w in runs:
        if p == pid and t.strip():
            r = rows.setdefault(y, [x, x + w]); r[0] = min(r[0], x); r[1] = max(r[1], x + w)
    return [(a - 6, y + size * 0.12, b + 4, y + size * 1.28) for y, (a, b) in rows.items()]

# ---------- cards ----------
def shadowed(im, pad=50, blur=24, alpha=60):
    w, h = im.size
    out = Image.new('RGBA', (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    m = Image.new('L', out.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((pad, pad + 14, pad + w, pad + h + 14), 34, fill=alpha)
    out.paste((20, 18, 40), (0, 0), m.filter(ImageFilter.GaussianBlur(blur)))
    out.alpha_composite(im, (pad, pad)); return out

def card(blocks, width=780, hl=None, reveal=None, hlp=None):
    """blocks: list of dicts. Returns RGBA card (with shadow)."""
    # measure pass
    pad = 52; inner = width - 2 * pad
    items = []; y = pad
    for b in blocks:
        k = b['k']
        if k == 'label':
            items.append(('text', pad, y, b['t'], Z('m', 28), MUTE)); y += 48
        elif k == 'subject':
            runs, y2 = layout([(b['t'], True)], pad, y, inner, 36, 52)
            items.append(('runs', runs, 36, INK)); y = y2 + 6
        elif k == 'head':
            items.append(('text', pad, y, b['t'], Z('b', 34), IND)); y += 60
        elif k == 'div':
            items.append(('div', pad, y + 14, width - pad)); y += 40
        elif k == 'p':
            size = b.get('size', 38); lh = int(size * 1.55)
            runs, y2 = layout(b['parts'], pad + b.get('indent', 0), y, inner - b.get('indent', 0), size, lh)
            items.append(('runs', runs, size, b.get('color', INK))); y = y2 + b.get('gap', 10)
        elif k == 'bullets':
            size = 40; lh = 66
            for t in b['items']:
                items.append(('dot', pad + 8, y + 26))
                runs, y2 = layout([(t, False)], pad + 40, y, inner - 40, size, lh)
                items.append(('runs', runs, size, INK)); y = y2 + 8
        elif k == 'sp':
            y += b.get('h', 20)
    h = y + pad - 10
    im = Image.new('RGBA', (width, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, width - 1, h - 1), 32, fill=CARDBG, outline=(30, 28, 40), width=6)
    total_runs = [it for it in items if it[0] == 'runs']
    # highlights first
    if hl:
        for it in total_runs:
            for pid in hl:
                p = 1 if hlp is None else hlp.get(pid, 0)
                if p <= 0: continue
                for (a, yy, b2, yb) in hl_rects(it[1], pid, it[2]):
                    d.rounded_rectangle((a, yy, a + (b2 - a) * p, yb), 6, fill=HL)
    cnt = 0
    for it in items:
        if it[0] == 'text':
            if reveal is not None and cnt >= reveal: break
            d.text((it[1], it[2]), it[3], font=it[4], fill=it[5]); cnt += 1
        elif it[0] == 'div':
            d.line((it[1], it[2], it[3], it[2]), fill=LINE, width=3)
        elif it[0] == 'dot':
            d.ellipse((it[1], it[2] - 7, it[1] + 14, it[2] + 7), fill=IND)
        elif it[0] == 'runs':
            left = None if reveal is None else max(0, reveal - cnt)
            draw_runs(d, it[1], it[2], it[3], left)
            cnt += len(it[1])
            if reveal is not None and cnt >= reveal: break
    return shadowed(im)

def count_units(blocks):
    c = card(blocks)  # cheap enough
    return None

# ---------- cover/image note page ----------
W3, H3 = 1080, 1440
def page(title1, title2, sub, cardimg, angle=-2.5, card_y=560):
    im = Image.new('RGB', (W3, H3), CREAM); d = ImageDraw.Draw(im)
    f = Z('k', 104)
    d.text((80, 110), title1, font=f, fill=INK)
    tw = f.getlength(title2)
    d.rectangle((76, 300, 80 + tw + 10, 352), fill=HL)
    d.text((80, 230), title2, font=f, fill=INK)
    d.text((84, 400), sub, font=Z('m', 42), fill=(70, 68, 80))
    c = cardimg.rotate(angle, Image.BICUBIC, expand=True)
    if c.width > 980:
        s = 980 / c.width; c = c.resize((int(c.width * s), int(c.height * s)), Image.LANCZOS)
    maxh = H3 - card_y - 20
    s = min(1060 / c.width, maxh / c.height, 1.25)
    c = c.resize((int(c.width * s), int(c.height * s)), Image.LANCZOS)
    im.paste(c, ((W3 - c.width) // 2, card_y + (maxh - c.height) // 2), c)
    return im

def list_page(title, items, foot):
    im = Image.new('RGB', (W3, H3), CREAM); d = ImageDraw.Draw(im)
    d.text((80, 120), title, font=Z('k', 92), fill=INK)
    y = 330
    for t in items:
        d.rounded_rectangle((80, y, W3 - 80, y + 150), 30, fill=(255, 255, 255), outline=(30, 28, 40), width=5)
        d.ellipse((120, y + 45, 180, y + 105), fill=HL)
        d.line([(134, y + 76), (147, y + 89), (168, y + 60)], fill=INK, width=7)
        d.text((215, y + 44), t, font=Z('b', 50), fill=INK)
        y += 185
    d.text((80, H3 - 170), foot, font=Z('m', 40), fill=(90, 88, 100))
    return im

# ---------- video helpers ----------
W, H, FPS = 1080, 1920, 30
def vbg():
    return Image.new('RGB', (W, H), CREAM)

def paste(base, layer, x, y, a=1.0):
    if a <= 0: return
    if a < 1:
        layer = layer.copy(); layer.putalpha(layer.getchannel('A').point(lambda v: int(v * a)))
    base.paste(layer, (int(round(x)), int(round(y))), layer)

def paste_c(base, layer, cx, cy, scale=1.0, a=1.0, angle=0):
    if scale != 1:
        layer = layer.resize((max(1, int(layer.width * scale)), max(1, int(layer.height * scale))), Image.BICUBIC)
    if angle: layer = layer.rotate(angle, Image.BICUBIC, expand=True)
    paste(base, layer, cx - layer.width / 2, cy - layer.height / 2, a)

_tc = {}
def timg(text, w, s, color):
    k = (text, w, s, color)
    if k not in _tc:
        f = Z(w, s); bb = f.getbbox(text)
        im = Image.new('RGBA', (int(bb[2]) + 8, int(s * 1.5)), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((0, 0), text, font=f, fill=color); _tc[k] = im
    return _tc[k]

def vcaption(base, lines, f, start, y0=250, size=92, hlline=None):
    """Chinese caption: chunks separated by '|' pop in one after another."""
    gi = 0; y = y0
    d = ImageDraw.Draw(base)
    for li, line in enumerate(lines):
        chunks = line.split('|'); s = size
        fnt = Z('k', s)
        while fnt.getlength(''.join(chunks)) > 960: s -= 4; fnt = Z('k', s)
        tw = fnt.getlength(''.join(chunks)); x = (W - tw) / 2
        if hlline == li:
            p = eo(prog(f, start + 6, 10))
            if p > 0: d.rectangle((x - 8, y + s * 0.72, x - 8 + (tw + 16) * p, y + s * 1.22), fill=HL)
        for ch in chunks:
            p = eo(prog(f, start + gi * 4, 7))
            if p > 0: paste(base, timg(ch, 'k', s, INK), x, y + 36 * (1 - p), p)
            x += fnt.getlength(ch); gi += 1
        y += int(s * 1.3)

def ring(base, x, y, p, color=IND):
    if p <= 0 or p >= 1: return
    r = 12 + 60 * eo(p); a = int(200 * (1 - p))
    lay = Image.new('RGBA', (160, 160), (0, 0, 0, 0))
    ImageDraw.Draw(lay).ellipse((80 - r, 80 - r, 80 + r, 80 + r), outline=color + (a,), width=6)
    paste(base, lay, x - 80, y - 80)

def finger(base, x, y):
    d = ImageDraw.Draw(base)
    d.ellipse((x - 26, y - 26, x + 26, y + 26), fill=(30, 28, 40, 255), outline=(255, 255, 255), width=5)

def chip(text, sub, w=820):
    h = 150
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 40, fill=(255, 255, 255), outline=(30, 28, 40), width=5)
    d.ellipse((34, 42, 100, 108), fill=HL)
    d.line([(50, 76), (63, 89), (85, 60)], fill=INK, width=8)
    d.text((130, 34), text, font=Z('k', 56), fill=INK)
    fs = Z('m', 32); d.text((w - 40 - fs.getlength(sub), 56), sub, font=fs, fill=MUTE)
    return shadowed(im, 40, 18, 50)

_logo = None
def logo():
    global _logo
    if _logo is None:
        lg = Image.open('/mnt/user-data/uploads/742fa5c1-image.jpg').convert('RGB').crop((180, 300, 1840, 700))
        m = lg.convert('L').point(lambda v: 255 if v < 200 else int((255 - v) * 4.6))
        lg = lg.convert('RGBA'); lg.putalpha(m)
        _logo = lg.resize((800, round(lg.height * 800 / lg.width)), Image.LANCZOS)
    return _logo

def end_scene(f, gf):
    im = vbg()
    p = eo(prog(f, 0, 14)); paste_c(im, logo(), 540, 840, lerp(0.92, 1, p), p)
    pa = eo(prog(f, 14, 10))
    t = timg('Ideas in. Done out.', 'b', 60, (90, 88, 110))
    paste(im, t, (W - t.width) / 2, 1040 + 20 * (1 - pa), pa)
    pb = eo(prog(f, 26, 10))
    t2 = timg('看懂来信 · 回复 · 翻译', 'm', 48, INK)
    paste(im, t2, (W - t2.width) / 2, 1160 + 20 * (1 - pb), pb)
    return im

def app_panel(tab, top=620, height=1000):
    """A Chinese-UI app mock with 翻译 / 邮件 switch on top."""
    w = 920
    im = Image.new('RGBA', (w, height), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, height - 1), 40, fill=(255, 255, 255), outline=(30, 28, 40), width=6)
    d.text((50, 44), 'Indigo', font=Z('b', 40), fill=IND)
    # segmented switch
    sx = w - 50 - 360
    d.rounded_rectangle((sx, 36, sx + 360, 106), 35, fill=(238, 236, 246))
    i = 0 if tab == '翻译' else 1
    d.rounded_rectangle((sx + 6 + 177 * i, 42, sx + 6 + 177 * i + 171, 100), 30, fill=IND)
    for j, t in enumerate(['翻译', '邮件']):
        f = Z('b', 34); tw = f.getlength(t)
        d.text((sx + 6 + 177 * j + (171 - tw) / 2, 48), t, font=f, fill=(255, 255, 255) if j == i else MUTE)
    return shadowed(im, 50, 22, 55)

def render_video(name, scenes):
    tmpd = f'/home/claude/xhs/v_{name}'; os.makedirs(tmpd, exist_ok=True)
    gf = 0; files = []
    for i, (fn, n) in enumerate(scenes, 1):
        tmp = f'{tmpd}/tmp_{i}.mp4'; out = f'{tmpd}/s{i}.mp4'
        p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                              '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast',
                              '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
        for f in range(n): p.stdin.write(fn(f, gf + f).tobytes())
        p.stdin.close()
        if p.wait() == 0: os.replace(tmp, out)
        files.append(out); gf += n
    with open(f'{tmpd}/list.txt', 'w') as fh:
        for fpath in files: fh.write(f"file '{fpath}'\n")
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'{tmpd}/list.txt',
                    '-c', 'copy', '-movflags', '+faststart', f'{OUT}/{name}.mp4'], check=True)
