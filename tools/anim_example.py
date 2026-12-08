import math, subprocess, sys, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
BG = (28, 26, 63); ACC = (166, 162, 232); BONE = (243, 241, 236); IND = (61, 58, 140)
INK = (28, 26, 63); MUTE = (110, 108, 135); HL = (255, 222, 105)
_fc = {}
def F(w, s):
    k = (w, s)
    if k not in _fc: _fc[k] = ImageFont.truetype(f'/tmp/fontdl/manrope{w}.ttf', s)
    return _fc[k]

def clamp(x): return max(0.0, min(1.0, x))
def prog(f, s, d): return clamp((f - s) / d)
def eo(t): return 1 - (1 - t) ** 3
def eob(t, k=1.7):
    t -= 1; return 1 + (k + 1) * t ** 3 + k * t ** 2
def lerp(a, b, t): return a + (b - a) * t

# ---------- background glow ----------
_glow = None
def background(gf):
    global _glow
    if _glow is None:
        m = Image.new('L', (1400, 1400), 0)
        ImageDraw.Draw(m).ellipse((300, 300, 1100, 1100), fill=120)
        _glow = m.filter(ImageFilter.GaussianBlur(170))
    im = Image.new('RGB', (W, H), BG)
    t = gf / FPS
    cx = 540 + 220 * math.sin(t * 0.45); cy = 950 + 260 * math.cos(t * 0.33)
    im.paste((72, 66, 160), (int(cx - 700), int(cy - 700)), _glow)
    return im

def paste(base, layer, x, y, a=1.0):
    if a <= 0: return
    if a < 1:
        layer = layer.copy(); al = layer.getchannel('A').point(lambda v: int(v * a)); layer.putalpha(al)
    base.paste(layer, (int(round(x)), int(round(y))), layer)

def paste_c(base, layer, cx, cy, scale=1.0, a=1.0, angle=0):
    if scale != 1:
        layer = layer.resize((max(1, int(layer.width * scale)), max(1, int(layer.height * scale))), Image.BICUBIC)
    if angle:
        layer = layer.rotate(angle, Image.BICUBIC, expand=True)
    paste(base, layer, cx - layer.width / 2, cy - layer.height / 2, a)

_tc = {}
def timg(text, w, s, color):
    k = (text, w, s, color)
    if k not in _tc:
        f = F(w, s); bb = f.getbbox(text)
        im = Image.new('RGBA', (bb[2] + 6, int(s * 1.45)), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((0, 0), text, font=f, fill=color)
        _tc[k] = im
    return _tc[k]

def caption(base, lines, f, start, y0, size=84, color=BONE):
    sp = F(700, size).getlength(' ')
    gi = 0; y = y0
    for line in lines:
        s = size
        while F(700, s).getlength(line) > 940: s -= 2
        words = line.split(); imgs = [timg(w, 700, s, color) for w in words]
        tw = sum(F(700, s).getlength(w) for w in words) + F(700, s).getlength(' ') * (len(words) - 1)
        x = (W - tw) / 2
        for w, im in zip(words, imgs):
            p = eo(prog(f, start + gi * 3, 7))
            if p > 0: paste(base, im, x, y + 40 * (1 - p), p)
            x += F(700, s).getlength(w) + F(700, s).getlength(' '); gi += 1
        y += int(s * 1.22)

def shadowed(card_rgba, pad=60, blur=28, alpha=110):
    w, h = card_rgba.size
    out = Image.new('RGBA', (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    m = Image.new('L', out.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((pad, pad + 18, pad + w, pad + h + 18), 30, fill=alpha)
    m = m.filter(ImageFilter.GaussianBlur(blur))
    out.paste((8, 6, 30), (0, 0), m)
    out.alpha_composite(card_rgba, (pad, pad))
    return out

def wrap(text, font, maxw):
    lines, cur = [], ''
    for w in text.split():
        t = (cur + ' ' + w).strip()
        if font.getlength(t) <= maxw: cur = t
        else: lines.append(cur); cur = w
    lines.append(cur); return lines

# ---------- email card ----------
EMAIL = ("Your credit card statement is ready. The statement balance is CAD 248.50. "
         "A minimum payment of CAD 25 is due on June 18. You can review and pay your "
         "statement in the banking app.")
PHRASES = [['CAD', '248.50.'], ['CAD', '25'], ['June', '18.']]

def build_card(highlight):
    cw = 880; f = F(500, 42)
    lines = wrap(EMAIL, f, cw - 100)
    ch = 220 + len(lines) * 64 + 30
    im = Image.new('RGBA', (cw, ch), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), 30, fill=(255, 255, 255, 255))
    d.text((50, 42), 'From: Card Services', font=F(600, 30), fill=MUTE)
    d.text((50, 90), 'Your statement is ready', font=F(700, 40), fill=INK)
    d.line((50, 165, cw - 50, 165), fill=(228, 226, 238), width=2)
    words = EMAIL.split(); keyidx = {}
    for pi, ph in enumerate(PHRASES):
        for i in range(len(words) - len(ph) + 1):
            if words[i:i + len(ph)] == ph and i not in keyidx:
                for j in range(len(ph)): keyidx[i + j] = pi
                break
    rects = {}; wi = 0; y = 195
    for line in lines:
        x = 50
        for w in line.split():
            ww = f.getlength(w)
            if wi in keyidx:
                r = (x - 7, y - 2, x + ww + 7, y + 54)
                rects.setdefault((keyidx[wi], y), []).append(r)
            x += ww + f.getlength(' '); wi += 1
        y += 64
    merged = {}
    for (pi, _), rs in rects.items():
        merged.setdefault(pi, []).append((min(r[0] for r in rs), rs[0][1], max(r[2] for r in rs), rs[0][3]))
    if highlight:
        for rs in merged.values():
            for r in rs: d.rounded_rectangle(r, 8, fill=HL)
    y = 195
    for line in lines:
        d.text((50, y), line, font=f, fill=INK); y += 64
    return shadowed(im), merged

CARD, KEYR = build_card(False)
CARD_HL, _ = build_card(True)
PAD = 60

def card_swept(progs):
    c = CARD.copy()
    for pi, p in progs.items():
        if p <= 0: continue
        for (x0, y0, x1, y1) in KEYR[pi]:
            xe = x0 + (x1 - x0) * p
            box = (int(x0 + PAD), int(y0 + PAD), int(xe + PAD), int(y1 + PAD))
            if box[2] > box[0]: c.paste(CARD_HL.crop(box), box[:2])
    return c

# ---------- notification ----------
def build_banner():
    w, h = 940, 150
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 36, fill=(250, 250, 253, 250))
    d.rounded_rectangle((28, 30, 118, 120), 22, fill=IND)
    d.rounded_rectangle((48, 58, 98, 92), 6, outline=(255, 255, 255), width=4)
    d.line((48, 68, 98, 68), fill=(255, 255, 255), width=5)
    d.text((145, 32), 'CARD SERVICES', font=F(700, 26), fill=MUTE)
    d.text((w - 90, 32), 'now', font=F(500, 26), fill=MUTE)
    d.text((145, 72), 'Your credit card statement is ready', font=F(700, 34), fill=INK)
    return shadowed(im, 40, 20, 90)
BANNER = build_banner()

# ---------- app frame ----------
AX0, AX1, ATOP, AH = 90, 990, 600, 940
def build_app(tabs_only=False):
    im = Image.new('RGBA', (AX1 - AX0, AH), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    w = AX1 - AX0
    d.rounded_rectangle((0, 0, w - 1, AH - 1), 34, fill=(247, 246, 252, 255))
    d.text((45, 40), 'Indigo Mail', font=F(700, 40), fill=IND)
    f = F(600, 32); x = 45; ty = 115
    for t in ['Write', 'Edit', 'Reply', 'Summarize']:
        tw = f.getlength(t)
        if t == 'Summarize':
            d.rounded_rectangle((x - 22, ty - 14, x + tw + 22, ty + 54), 34, fill=IND)
            d.text((x, ty), t, font=f, fill=(255, 255, 255))
        else:
            d.text((x, ty), t, font=f, fill=MUTE)
        x += tw + 64
    if not tabs_only:
        d.text((45, 190), 'Paste the email', font=F(600, 30), fill=MUTE)
        d.rounded_rectangle((45, 240, w - 45, 600), 20, fill=(255, 255, 255), outline=(222, 220, 236), width=2)
        d.text((45, 640), 'Summary language', font=F(600, 30), fill=MUTE)
    return shadowed(im)
APP = build_app(); APP_RES = build_app(True)

def cursor(base, x, y, s=1.0):
    pts = [(0, 0), (0, 44), (11, 33), (19, 52), (27, 48), (19, 30), (34, 30)]
    pts = [(x + px * s, y + py * s) for px, py in pts]
    d = ImageDraw.Draw(base)
    d.polygon(pts, fill=(255, 255, 255), outline=INK, width=3)

def ring(base, x, y, p):
    if p <= 0 or p >= 1: return
    r = 12 + 60 * eo(p); a = int(220 * (1 - p))
    lay = Image.new('RGBA', (160, 160), (0, 0, 0, 0))
    ImageDraw.Draw(lay).ellipse((80 - r, 80 - r, 80 + r, 80 + r), outline=ACC + (a,), width=6)
    paste(base, lay, x - 80, y - 80)

# ---------- result layout (Spanish summary) ----------
def build_result():
    px0, px1 = AX0 + 45, AX1 - 45
    x0 = px0 + 40; maxw = px1 - 40 - x0
    items = []; y = ATOP + 205
    fr, fb = F(500, 40), F(700, 40)
    def para(parts, y):
        x = x0
        for text, bold, pid in parts:
            f = fb if bold else fr
            for w in text.split():
                ww = f.getlength(w)
                if x + ww > x0 + maxw: x = x0; y += 60
                items.append(('w', w, x, y, bold, pid))
                x += ww + fr.getlength(' ')
        return y + 60
    items.append(('h', 'Qué dice', x0, y, True, None)); y += 62
    y = para([('Tu estado de cuenta de la tarjeta de crédito ya está listo. El saldo es', False, None),
              ('CAD 248.50.', True, 0)], y)
    items.append(('div', '', x0, y + 22, False, None)); y += 52
    items.append(('h', 'Qué tienes que hacer', x0, y, True, None)); y += 62
    y = para([('1. Paga al menos', False, None), ('CAD 25', True, 1), ('antes del', False, None),
              ('18 de junio.', True, 2)], y)
    y = para([('2. Puedes revisar y pagar el estado de cuenta en la app del banco.', False, None)], y + 8)
    rects = {}
    for kind, w, x, yy, bold, pid in items:
        if pid is not None:
            ww = (fb if bold else fr).getlength(w)
            rects.setdefault((pid, yy), []).append((x - 7, yy - 2, x + ww + 7, yy + 54))
    hr = {}
    for (pid, _), rs in rects.items():
        hr.setdefault(pid, []).append((min(r[0] for r in rs), rs[0][1], max(r[2] for r in rs), rs[0][3]))
    return items, hr
RES, RESR = build_result()

# ---------- scenes ----------
def s1(f, gf):
    im = background(gf)
    p = eob(prog(f + 6, 0, 16)); paste(im, BANNER, 30, lerp(-260, 110, p))
    caption(im, ["Got a bank email", "you can't quite follow?"], f, 10, 420)
    p = eo(prog(f, 24, 16)); push = prog(f, 40, 35)
    if p > 0:
        paste_c(im, CARD, 540, lerp(1260, 1180, p) - 30 * push, (0.6 + 0.4 * p) * (1 + 0.03 * push), p)
    return im

def s2(f, gf):
    im = background(gf)
    caption(im, ["Read it 3 times.", "Still not sure?"], f, 2, 300)
    sc = lerp(1.03, 1.08, f / 105)
    ang = 1.8 * math.sin(f * 0.9) * (1 - prog(f, 0, 32))
    progs = {i: eo(prog(f, 44 + 12 * i, 10)) for i in range(3)}
    paste_c(im, card_swept(progs), 540, 1150, sc, 1, ang)
    for i, (qx, qy) in enumerate([(150, 820), (930, 760), (880, 1480)]):
        p = prog(f, 6 + 6 * i, 30)
        if 0 < p < 1:
            paste_c(im, timg('?', 700, 120, ACC), qx, qy - 70 * eo(p), 1, math.sin(math.pi * p))
    return im

def app_dynamic(im, top, f):
    # input text
    fl = F(500, 32)
    lines = wrap(EMAIL, fl, 650)
    n = int(clamp((f - 16) / 12) * len(lines) + 0.999) if f >= 16 else 0
    for i, line in enumerate(lines[:n]):
        ImageDraw.Draw(im).text((AX0 + 85, top + 270 + 50 * i), line, font=fl, fill=INK)
    d = ImageDraw.Draw(im)
    lang = 'Español' if f >= 66 else 'English'
    d.rounded_rectangle((AX0 + 45, top + 690, AX0 + 445, top + 770), 18, fill=(255, 255, 255), outline=IND, width=3)
    d.text((AX0 + 75, top + 708), lang, font=F(700, 36), fill=INK)
    d.polygon([(AX0 + 390, top + 720), (AX0 + 420, top + 720), (AX0 + 405, top + 740)], fill=IND)
    pressed = 84 <= f < 94
    d.rounded_rectangle((AX1 - 385, top + 690, AX1 - 45, top + 770), 40, fill=(40, 37, 100) if pressed else IND)
    t = 'Summarize'; fb = F(700, 36)
    d.text((AX1 - 215 - fb.getlength(t) / 2, top + 708), t, font=fb, fill=(255, 255, 255))
    if 50 <= f < 66:
        opts = ['English', 'Español', 'Français', 'Português']
        y0 = top + 690 - 4 * 70 - 14
        d.rounded_rectangle((AX0 + 45, y0, AX0 + 445, top + 676), 18, fill=(255, 255, 255), outline=(210, 208, 230), width=2)
        hov = 0 if f < 58 else 1
        for i, o in enumerate(opts):
            ry = y0 + 6 + 70 * i
            if i == hov: d.rounded_rectangle((AX0 + 53, ry, AX0 + 437, ry + 62), 12, fill=(234, 232, 250))
            d.text((AX0 + 75, ry + 12), o, font=F(600, 34), fill=INK)

def s3(f, gf):
    im = background(gf)
    caption(im, ["Paste it in.", "Pick your language."], f, 2, 300)
    p = eo(prog(f, 0, 18)); top = lerp(1920, ATOP, p)
    paste(im, APP, AX0 - 60, top - 60)
    app_dynamic(im, top, f)
    q = eo(prog(f, 0, 16))
    if q < 1:
        paste_c(im, card_swept({0: 1, 1: 1, 2: 1}), lerp(540, 540, q), lerp(1150, ATOP + 420, q), lerp(1.08, 0.3, q), 1 - q)
    # cursor path
    dd = (AX0 + 300, ATOP + 735); es = (AX0 + 220, ATOP + 690 - 4 * 70 - 14 + 6 + 70 + 31); bt = (AX1 - 215, ATOP + 735)
    if f >= 26:
        if f < 48: t = eo(prog(f, 26, 22)); cx, cy = lerp(900, dd[0], t), lerp(1760, dd[1], t)
        elif f < 54: cx, cy = dd
        elif f < 68: t = eo(prog(f, 54, 10)); cx, cy = lerp(dd[0], es[0], t), lerp(dd[1], es[1], t)
        else: t = eo(prog(f, 68, 16)); cx, cy = lerp(es[0], bt[0], t), lerp(es[1], bt[1], t)
        click = (48 <= f < 51) or (64 <= f < 67) or (84 <= f < 87)
        ring(im, *dd, prog(f, 48, 12)); ring(im, *es, prog(f, 64, 12)); ring(im, *bt, prog(f, 84, 14))
        cursor(im, cx, cy, 0.9 if click else 1.0)
    return im

def s4(f, gf):
    im = background(gf)
    caption(im, ["What it says.", "What to do — and by when."], f, 30, 300)
    paste(im, APP_RES, AX0 - 60, ATOP - 60)
    d = ImageDraw.Draw(im)
    px0, px1 = AX0 + 45, AX1 - 45
    d.rounded_rectangle((px0, ATOP + 175, px1, ATOP + 900), 20, fill=(255, 255, 255), outline=(222, 220, 236), width=2)
    if f < 14:
        for i in range(3):
            a = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(f * 0.6 - i * 1.1))
            c = tuple(int(lerp(255, v, a)) for v in IND)
            d.ellipse((540 - 70 + 55 * i, ATOP + 520, 540 - 40 + 55 * i, ATOP + 550), fill=c)
        return im
    n = int((f - 14) * 1.4)
    shown = RES[:n]
    for pid in range(3):
        p = eo(prog(f, 72 + 11 * pid, 10))
        if p > 0 and any(it[5] == pid for it in shown):
            for (x0, y0, x1, y1) in RESR[pid]:
                d.rounded_rectangle((x0, y0, x0 + (x1 - x0) * p, y1), 8, fill=HL)
    for kind, w, x, y, bold, pid in shown:
        if kind == 'div': d.line((x, y, px1 - 40, y), fill=(228, 226, 238), width=2)
        elif kind == 'h': d.text((x, y), w, font=F(700, 36), fill=IND)
        else: d.text((x, y), w, font=F(700 if bold else 500, 40), fill=INK)
    return im

def chip(value, label):
    w, h = 780, 150
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 40, fill=(255, 255, 255, 255))
    d.ellipse((34, 39, 106, 111), fill=ACC)
    d.line([(52, 76), (66, 90), (90, 60)], fill=(255, 255, 255), width=9, joint='curve')
    d.text((135, 38), value, font=F(700, 60), fill=INK)
    fl = F(600, 32); d.text((w - 40 - fl.getlength(label), 60), label, font=fl, fill=MUTE)
    return shadowed(im, 40, 20, 90)
CHIPS = [chip('CAD 248.50', 'balance'), chip('CAD 25', 'minimum due'), chip('June 18', 'due date')]

def s5(f, gf):
    im = background(gf)
    caption(im, ["Nothing missed."], f, 2, 360, 96)
    for i, c in enumerate(CHIPS):
        p = prog(f, 10 + 7 * i, 12)
        if p > 0: paste_c(im, c, 540, 820 + 190 * i, 0.6 + 0.4 * eob(p), clamp(p * 2))
    return im

LOGO = None
def s6(f, gf):
    global LOGO
    im = background(gf)
    if LOGO is None:
        lg = Image.open('/home/claude/assets/logo-indigo-desk-dark.png').convert('RGB')
        m = Image.new('L', lg.size, 0)
        # knock out the logo's flat background so the glow shows through
        px = lg.load(); mp = m.load()
        for yy in range(lg.height):
            for xx in range(lg.width):
                r, g, b = px[xx, yy]
                dlt = abs(r - 28) + abs(g - 26) + abs(b - 63)
                mp[xx, yy] = max(0, min(255, int((dlt - 12) * 4)))
        lg = lg.convert('RGBA'); lg.putalpha(m)
        lw = 860; LOGO = lg.resize((lw, round(lg.height * lw / lg.width)), Image.LANCZOS)
    p = eo(prog(f, 0, 16)); paste_c(im, LOGO, 540, 820, lerp(0.92, 1, p), p)
    fT = F(600, 66); a, b = 'Ideas in.', 'Done out.'
    wa, wb, sp = fT.getlength(a), fT.getlength(b), fT.getlength(' ')
    x = (W - (wa + sp + wb)) / 2
    pa = eo(prog(f, 14, 8)); pb = eo(prog(f, 22, 8))
    paste(im, timg(a, 600, 66, BONE), x, 1010 + 30 * (1 - pa), pa)
    paste(im, timg(b, 600, 66, ACC), x + wa + sp, 1010 + 30 * (1 - pb), pb)
    pc = eo(prog(f, 32, 8))
    t = timg('Indigo Mail · Free · No sign-up', 600, 46, (214, 212, 238))
    paste(im, t, (W - t.width) / 2, 1170 + 20 * (1 - pc), pc)
    pd = eo(prog(f, 42, 10))
    if pd > 0:
        pill = Image.new('RGBA', (620, 100), (0, 0, 0, 0)); dp = ImageDraw.Draw(pill)
        dp.rounded_rectangle((0, 0, 619, 99), 50, fill=ACC)
        ft = F(700, 44); tt = 'mail.indigodesk.app'
        dp.text(((620 - ft.getlength(tt)) / 2, 22), tt, font=ft, fill=INK)
        pulse = 1 + 0.035 * math.sin(max(0, f - 52) * 0.35) if f > 52 else 1
        paste_c(im, pill, 540, 1310, (0.8 + 0.2 * eob(pd)) * pulse, clamp(pd * 1.5))
    return im

SCENES = [(s1, 75), (s2, 105), (s3, 105), (s4, 150), (s5, 75), (s6, 90)]

def render():
    os.makedirs('/home/claude/reel/v', exist_ok=True)
    gf = 0
    for i, (fn, n) in enumerate(SCENES, 1):
        tmp = f'/home/claude/reel/v/tmp_{i}.mp4'; out = f'/home/claude/reel/v/s{i}.mp4'
        p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                              '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '18',
                              '-preset', 'veryfast', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
        for f in range(n):
            p.stdin.write(fn(f, gf + f).tobytes())
        p.stdin.close()
        if p.wait() == 0: os.replace(tmp, out)
        gf += n
    with open('/home/claude/reel/v/list.txt', 'w') as fh:
        for i in range(1, len(SCENES) + 1): fh.write(f"file 's{i}.mp4'\n")

if __name__ == '__main__':
    if sys.argv[1:] == ['preview']:
        picks = [(0, 60), (1, 50), (1, 95), (2, 58), (3, 110), (4, 50), (5, 80)]
        offs = [sum(n for _, n in SCENES[:i]) for i in range(len(SCENES))]
        ims = [SCENES[s][0](f, offs[s] + f).resize((324, 576)) for s, f in picks]
        sheet = Image.new('RGB', (334 * len(ims), 576), (255, 255, 255))
        for i, im in enumerate(ims): sheet.paste(im, (i * 334, 0))
        sheet.save('/home/claude/reel/preview.png'); print('preview ok')
    else:
        render(); print('render ok')
