"""Screen-recording style video: 物业停水通知 -> Indigo 看懂。"""
import sys, math, os, subprocess, wave
import numpy as np
sys.path.insert(0, '/home/claude/xhs')
from content import Z, layout, draw_runs, clamp, prog, eo, eob, lerp, logo
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
_ef = {}
def E(w, s):
    k = (w, s)
    if k not in _ef: _ef[k] = ImageFont.truetype(f'/usr/share/fonts/opentype/inter/Inter-{w}.otf', s)
    return _ef[k]
INK = (17, 17, 20); GRAY = (138, 138, 142); BLUE = (10, 122, 255); IND = (61, 58, 140); HL = (255, 214, 0)

def eio(t): return 3 * t * t - 2 * t * t * t

def status_bar(d, dark=False):
    c = (255, 255, 255) if dark else INK
    d.text((96, 40), '9:41', font=E('SemiBold', 44), fill=c)
    x = 830
    for i in range(4):
        h = 12 + i * 7; d.rounded_rectangle((x + i * 16, 78 - h, x + i * 16 + 10, 78), 3, fill=c)
    d.rounded_rectangle((920, 48, 990, 80), 9, outline=c, width=3); d.rounded_rectangle((926, 54, 970, 74), 5, fill=c)
    d.rectangle((993, 58, 998, 70), fill=c)

# ---------------- screens ----------------
def lock_bg():
    im = Image.new('RGB', (W, H))
    top, bot = (24, 40, 92), (120, 86, 160)
    px = np.zeros((H, W, 3), np.uint8)
    t = np.linspace(0, 1, H)[:, None]
    for i in range(3): px[:, :, i] = (top[i] + (bot[i] - top[i]) * t).astype(np.uint8)
    return Image.fromarray(px)
LOCKBG = lock_bg()

def notif_img():
    w, h = 960, 230
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 44, fill=(245, 245, 248, 235))
    d.rounded_rectangle((30, 34, 120, 124), 22, fill=BLUE)
    d.rectangle((48, 58, 102, 98), outline=(255, 255, 255), width=5)
    d.line([(48, 58), (75, 82), (102, 58)], fill=(255, 255, 255), width=5)
    d.text((145, 32), 'Maple Court Strata', font=E('SemiBold', 36), fill=INK)
    d.text((w - 110, 36), '现在', font=Z('r', 30), fill=GRAY)
    d.text((145, 80), 'Notice: Scheduled Water Shut-Off', font=E('Medium', 34), fill=INK)
    d.text((145, 128), 'Please be advised that the water supply', font=E('Regular', 32), fill=(80, 80, 86))
    d.text((145, 170), 'will be shut off on Thursday, Decem…', font=E('Regular', 32), fill=(80, 80, 86))
    return im
NOTIF = notif_img()

def lock_screen(g):
    im = LOCKBG.copy(); d = ImageDraw.Draw(im)
    status_bar(d, True)
    d.text((540 - Z('m', 40).getlength('12月6日 星期六') / 2, 190), '12月6日 星期六', font=Z('m', 40), fill=(235, 235, 245))
    f = E('SemiBold', 220); t = '9:41'
    d.text((540 - f.getlength(t) / 2, 230), t, font=f, fill=(245, 245, 250))
    p = eob(prog(g, 4, 14))
    if p > 0:
        im.paste(NOTIF, (60, int(lerp(-260, 620, p))), NOTIF)
    return im

BODY = ("Dear Residents,\n\nPlease be advised that the domestic water supply will be shut off on Thursday, December 11, "
        "from 9:00 a.m. to 1:00 p.m. for scheduled plumbing maintenance.\n\nPlease store water in advance and make sure "
        "all taps are closed during this period. Water pressure may be low for a short time after service resumes.\n\n"
        "We apologize for any inconvenience.\n\nMaple Court Strata Management")

def en_layout(text, x0, y0, maxw, size, lh, font):
    out = []; y = y0
    for para in text.split('\n'):
        if not para: y += lh; continue
        line = ''
        for w in para.split(' '):
            t = (line + ' ' + w).strip()
            if font.getlength(t) <= maxw: line = t
            else: out.append((x0, y, line)); y += lh; line = w
        out.append((x0, y, line)); y += lh
    return out, y

BODY_LINES, _ = en_layout(BODY, 64, 720, 950, 40, 64, E('Regular', 40))

def mail_screen(g, scroll=0, selected=False, menu=False):
    im = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(im)
    status_bar(d)
    d.text((40, 120), '‹ 收件箱', font=Z('r', 44), fill=BLUE)
    oy = -scroll
    d.ellipse((60, 250 + oy, 160, 350 + oy), fill=(196, 198, 206))
    d.text((83, 274 + oy), 'MC', font=E('SemiBold', 40), fill=(255, 255, 255))
    d.text((190, 254 + oy), 'Maple Court Strata', font=E('SemiBold', 42), fill=INK)
    d.text((190, 308 + oy), '收件人：我', font=Z('r', 32), fill=GRAY)
    d.text((820, 262 + oy), '上午 9:12', font=Z('r', 32), fill=GRAY)
    d.line((64, 390 + oy, 1016, 390 + oy), fill=(225, 225, 230), width=2)
    d.text((64, 430 + oy), 'Notice: Scheduled Water', font=E('Bold', 56), fill=INK)
    d.text((64, 505 + oy), 'Shut-Off', font=E('Bold', 56), fill=INK)
    d.line((64, 640 + oy, 1016, 640 + oy), fill=(240, 240, 244), width=2)
    f = E('Regular', 40)
    if selected:
        for x, y, t in BODY_LINES:
            d.rectangle((x - 4, y + oy - 4, x + f.getlength(t) + 4, y + oy + 54), fill=(200, 222, 255))
    for x, y, t in BODY_LINES: d.text((x, y + oy), t, font=f, fill=INK)
    if selected:
        d.rectangle((58, BODY_LINES[0][1] + oy - 8, 64, BODY_LINES[0][1] + oy + 58), fill=BLUE)
        d.ellipse((52, BODY_LINES[0][1] + oy - 20, 70, BODY_LINES[0][1] + oy - 2), fill=BLUE)
    if menu:
        my = BODY_LINES[0][1] + oy - 130
        d.rounded_rectangle((200, my, 880, my + 96), 24, fill=(40, 40, 44))
        for i, t in enumerate(['拷贝', '全选', '翻译', '查询']):
            fx = 200 + 170 * i
            d.text((fx + 85 - Z('m', 38).getlength(t) / 2, my + 22), t, font=Z('m', 38), fill=(255, 255, 255))
            if i: d.line((fx, my + 20, fx, my + 76), fill=(90, 90, 96), width=2)
    return im

def grad_bg():
    top, bot = (232, 228, 250), (250, 246, 238)
    px = np.zeros((H, W, 3), np.uint8); t = np.linspace(0, 1, H)[:, None]
    for i in range(3): px[:, :, i] = (top[i] + (bot[i] - top[i]) * t).astype(np.uint8)
    return Image.fromarray(px)
GBG = grad_bg()

SUM = [('h', '说了什么'),
       ('p', [('12月11日（周四）', True, 0), ('上午9点到下午1点', True, 1), ('停水，做管道维修。恢复供水后，水压可能会低一阵。', False)]),
       ('h', '你要做什么'),
       ('c', '提前存好水'), ('c', '停水期间关好家里的水龙头')]

def indigo_screen(g, pasted=False, pressed=False, loading=False, result=0.0, hlp=(0, 0), checks=(0, 0)):
    im = GBG.copy(); d = ImageDraw.Draw(im)
    status_bar(d)
    d.text((64, 130), 'indigo', font=E('Bold', 56), fill=IND)
    sx = 1016 - 380
    d.rounded_rectangle((sx, 124, 1016, 204), 40, fill=(255, 255, 255))
    d.rounded_rectangle((sx + 192, 130, 1010, 198), 34, fill=IND)
    d.text((sx + 96 - Z('b', 36).getlength('翻译') / 2, 140), '翻译', font=Z('b', 36), fill=(120, 118, 140))
    d.text((sx + 286 - Z('b', 36).getlength('邮件') / 2, 140), '邮件', font=Z('b', 36), fill=(255, 255, 255))
    # glass card
    d.rounded_rectangle((40, 250, 1040, 1700), 48, fill=(255, 255, 255), outline=(230, 228, 240), width=2)
    if result <= 0:
        d.text((90, 300), '粘贴收到的邮件', font=Z('m', 36), fill=(110, 108, 125))
        d.rounded_rectangle((80, 360, 1000, 1080), 28, fill=(248, 247, 252), outline=(225, 223, 235), width=2)
        if pasted:
            lines, _ = en_layout(BODY, 120, 395, 840, 32, 50, E('Regular', 32))
            for x, y, t in lines[:13]: d.text((x, y), t, font=E('Regular', 32), fill=INK)
        else:
            d.text((120, 400), '把邮件全文粘贴到这里', font=Z('r', 34), fill=(170, 168, 180))
        d.text((90, 1130), '用什么语言看', font=Z('m', 36), fill=(110, 108, 125))
        d.rounded_rectangle((80, 1190, 520, 1290), 26, fill=(255, 255, 255), outline=IND, width=4)
        d.text((120, 1212), '中文', font=Z('b', 44), fill=INK)
        d.polygon([(450, 1230), (484, 1230), (467, 1252)], fill=IND)
        d.rounded_rectangle((80, 1350, 1000, 1470), 60, fill=(36, 33, 95) if pressed or loading else IND)
        t = '正在看…' if loading else '看懂这封邮件'
        d.text((540 - Z('b', 48).getlength(t) / 2, 1374), t, font=Z('b', 48), fill=(255, 255, 255))
        return im
    # result view
    a = eo(clamp(result))
    y = 300 + int(30 * (1 - a))
    for kind, v in SUM:
        if kind == 'h':
            d.text((90, y), v, font=Z('b', 42), fill=IND); y += 80
        elif kind == 'p':
            runs, y2 = layout(v, 90, y, 900, 48, 80)
            for pid, p in enumerate(hlp):
                if p > 0:
                    rows = {}
                    for x, yy, t, bold, pp, w in runs:
                        if pp == pid:
                            r = rows.setdefault(yy, [x, x + w]); r[0] = min(r[0], x); r[1] = max(r[1], x + w)
                    for yy, (x0, x1) in rows.items():
                        d.rectangle((x0 - 6, yy + 10, x0 - 6 + (x1 - x0 + 12) * p, yy + 66), fill=HL)
            draw_runs(d, runs, 48, INK)
            y = y2 + 30; d.line((90, y, 990, y), fill=(232, 230, 240), width=3); y += 50
        elif kind == 'c':
            i = 0 if '存' in v else 1; p = checks[i]
            d.rounded_rectangle((90, y + 8, 150, y + 68), 14, outline=IND, width=4, fill=IND if p > 0 else (255, 255, 255))
            if p > 0:
                pts = [(102, y + 38), (116, y + 52), (140, y + 22)]
                k = clamp(p * 2)
                d.line([pts[0], (lerp(pts[0][0], pts[1][0], k), lerp(pts[0][1], pts[1][1], k))], fill=(255, 255, 255), width=8)
                if p > 0.5:
                    k2 = clamp((p - 0.5) * 2)
                    d.line([pts[1], (lerp(pts[1][0], pts[2][0], k2), lerp(pts[1][1], pts[2][1], k2))], fill=(255, 255, 255), width=8)
            d.text((180, y + 2), v, font=Z('m', 48), fill=INK); y += 100
    if a < 1:  # fade-in veil
        veil = Image.new('RGB', (W, H), (255, 255, 255))
        mask = Image.new('L', (W, H), 0); ImageDraw.Draw(mask).rectangle((42, 260, 1038, 1690), fill=int(255 * (1 - a)))
        im.paste(veil, (0, 0), mask)
    return im

def touch(im, x, y, r=46, a=0.55):
    lay = Image.new('RGBA', (r * 2 + 4, r * 2 + 4), (0, 0, 0, 0))
    ImageDraw.Draw(lay).ellipse((2, 2, r * 2 + 2, r * 2 + 2), fill=(120, 120, 130, int(255 * a)), outline=(255, 255, 255, 180), width=3)
    im.paste(lay, (int(x - r), int(y - r)), lay)

# ---------------- timeline ----------------
TAPS = []  # (frame, kind) for sfx
def screen_at(g):
    if g < 48:
        im = lock_screen(g)
        if 42 <= g < 50: touch(im, 540, 735)
        return im
    if g < 190:
        sc = int(60 * eio(prog(g, 60, 30)))
        sel = g >= 152; menu = 152 <= g < 174
        im = mail_screen(g, sc, sel, menu)
        if g < 58:  # open animation
            p = eo(prog(g, 48, 10)); s = lerp(0.82, 1, p)
            small = im.resize((int(W * s), int(H * s))); base = lock_screen(60)
            base.paste(small, ((W - small.width) // 2, int(lerp(620, 0, p))))
            return base
        if 138 <= g < 154: touch(im, 540, 900, int(46 + 10 * prog(g, 138, 14)))
        if 168 <= g < 174: touch(im, 285, BODY_LINES[0][1] - sc - 82)
        return im
    if g < 200:
        p = eio(prog(g, 190, 10))
        a = mail_screen(g, 60, True, False); b = indigo_screen(g)
        im = Image.new('RGB', (W, H)); im.paste(a, (int(-W * p), 0)); im.paste(b, (int(W * (1 - p)), 0))
        return im
    if g < 258:
        pasted = g >= 230
        im = indigo_screen(g, pasted, pressed=250 <= g < 258)
        if 212 <= g < 218: touch(im, 540, 700)
        if 218 <= g < 230:
            d = ImageDraw.Draw(im); d.rounded_rectangle((420, 560, 660, 650), 22, fill=(40, 40, 44))
            d.text((540 - Z('m', 40).getlength('粘贴') / 2, 580), '粘贴', font=Z('m', 40), fill=(255, 255, 255))
        if 226 <= g < 232: touch(im, 540, 605)
        if 246 <= g < 254: touch(im, 540, 1410)
        return im
    if g < 276:
        im = indigo_screen(g, True, loading=True)
        d = ImageDraw.Draw(im)
        for i in range(3):
            a = 0.3 + 0.7 * (0.5 + 0.5 * math.sin(g * 0.7 - i * 1.1))
            c = tuple(int(lerp(255, v, a)) for v in IND)
            d.ellipse((480 + 45 * i, 1520, 510 + 45 * i, 1550), fill=c)
        return im
    hl = (eo(prog(g, 312, 10)), eo(prog(g, 322, 10)))
    ck = (prog(g, 404, 10), prog(g, 420, 10))
    return indigo_screen(g, True, result=prog(g, 276, 8), hlp=hl, checks=ck)

# camera keyframes: (frame, zoom, fx, fy)
CAM = [(0, 1.0, 540, 900), (40, 1.06, 540, 760), (48, 1.0, 540, 960), (88, 1.0, 540, 960), (96, 1.45, 420, 900),
       (128, 1.5, 400, 900), (136, 1.0, 540, 960), (300, 1.0, 540, 960), (310, 1.12, 540, 560), (380, 1.14, 540, 560),
       (390, 1.0, 540, 960), (396, 1.1, 540, 1000), (460, 1.12, 540, 1000), (470, 1.0, 540, 960)]
def cam(g):
    for (a, za, xa, ya), (b, zb, xb, yb) in zip(CAM, CAM[1:]):
        if a <= g < b:
            t = eio((g - a) / (b - a)); return lerp(za, zb, t), lerp(xa, xb, t), lerp(ya, yb, t)
    return CAM[-1][1:]

def apply_cam(im, g):
    z, fx, fy = cam(g)
    sx = sy = 0
    if 96 <= g < 104: sx, sy = 10 * math.sin(g * 3), 8 * math.cos(g * 2.5)
    if z <= 1.001 and not sx: return im
    cw, ch = W / z, H / z
    x0 = min(max(fx - cw / 2 + sx, 0), W - cw); y0 = min(max(fy - ch / 2 + sy, 0), H - ch)
    return im.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))

CAPS = [(0, 48, [[('物业又发', 0), ('英文邮件', 1), ('了…', 0)]]),
        (52, 92, [[('一大段英文', 0)], [('从哪看起？', 0)]]),
        (92, 136, [[('停水是', 0), ('哪天？几点？', 1)]]),
        (136, 190, [[('全选，复制', 0)]]),
        (192, 276, [[('贴进 Indigo，', 0), ('选中文', 1)]]),
        (276, 392, [[('12月11日周四', 1)], [('上午9点到下午1点', 1), ('停水', 0)]]),
        (392, 470, [[('存好水，关好水龙头', 0)], [('搞定', 1)]])]
def captions(im, g):
    for a, b, lines in CAPS:
        if a <= g < b:
            p = eob(prog(g, a, 6)); s = 76
            d = ImageDraw.Draw(im)
            y = 1360 - (len(lines) - 1) * 50
            for line in lines:
                f = Z('k', s); tw = sum(f.getlength(t) for t, _ in line)
                lay = Image.new('RGBA', (int(tw) + 60, 130), (0, 0, 0, 0)); dl = ImageDraw.Draw(lay); x = 30
                for t, y1 in line:
                    dl.text((x, 10), t, font=f, fill=HL if y1 else (255, 255, 255), stroke_width=9, stroke_fill=(15, 15, 18))
                    x += f.getlength(t)
                sc = 0.8 + 0.2 * p
                lay2 = lay.resize((max(1, int(lay.width * sc)), max(1, int(lay.height * sc))), Image.BICUBIC)
                im.paste(lay2, (int(540 - lay2.width / 2), int(y + 65 - lay2.height / 2)), lay2)
                y += 108

def end_card(f):
    im = Image.new('RGB', (W, H), (248, 246, 240))
    p = eo(prog(f, 0, 12)); lg = logo()
    s = lerp(0.9, 1, p); l2 = lg.resize((int(lg.width * s), int(lg.height * s)))
    if p > 0:
        a = l2.getchannel('A').point(lambda v: int(v * p)); l2.putalpha(a)
        im.paste(l2, ((W - l2.width) // 2, 800 - l2.height // 2), l2)
    d = ImageDraw.Draw(im); q = eo(prog(f, 12, 10))
    if q > 0:
        t = '看懂来信 · 回复 · 翻译'; c = tuple(int(lerp(248, v, q)) for v in (40, 40, 50))
        d.text((540 - Z('b', 52).getlength(t) / 2, 980), t, font=Z('b', 52), fill=c)
    return im

TOTAL, END = 470, 60
def frame(g):
    if g >= TOTAL: return end_card(g - TOTAL)
    im = apply_cam(screen_at(g), g); captions(im, g); return im

# ---------------- sound effects ----------------
def sfx(path):
    sr = 44100; n = int((TOTAL + END) / FPS * sr) + sr
    buf = np.zeros(n)
    rng = np.random.default_rng(1)
    def add(t, sig):
        i = int(t * sr); buf[i:i + len(sig)] += sig[:max(0, n - i)]
    def tap():
        L = int(0.035 * sr); x = rng.standard_normal(L) * np.exp(-np.linspace(0, 9, L)); return 0.25 * np.diff(x, prepend=0)
    def whoosh():
        L = int(0.32 * sr); x = rng.standard_normal(L); env = np.sin(np.linspace(0, np.pi, L)) ** 2
        y = np.convolve(x, np.ones(12) / 12, 'same'); return 0.22 * y * env
    def ding(f1=1320, f2=1760, L=0.5):
        L = int(L * sr); t = np.arange(L) / sr
        return 0.16 * (np.sin(2 * np.pi * f1 * t) + 0.6 * np.sin(2 * np.pi * f2 * t)) * np.exp(-t * 7)
    def pop():
        L = int(0.12 * sr); t = np.arange(L) / sr; f = 600 + 900 * t / 0.12
        return 0.2 * np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 25)
    add(6 / FPS, ding(1046, 1568, 0.6))
    for fr in (44, 170, 214, 228, 250): add(fr / FPS, tap())
    add(140 / FPS, tap()); add(150 / FPS, pop())
    for fr in (48, 190): add(fr / FPS, whoosh())
    add(276 / FPS, ding(1568, 2093, 0.45))
    for fr in (312, 322, 404, 420): add(fr / FPS, pop())
    for a, b, _ in CAPS: add(a / FPS, 0.5 * pop())
    add(TOTAL / FPS, ding(784, 1175, 0.8))
    buf = np.clip(buf, -1, 1); data = (buf * 32767).astype(np.int16)
    st = np.repeat(data[:, None], 2, axis=1)
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes(st.tobytes())

if __name__ == '__main__':
    if sys.argv[1] == 'preview':
        picks = [20, 70, 110, 160, 196, 240, 265, 330, 425, 490]
        ims = [frame(g).resize((216, 384)) for g in picks]
        sh = Image.new('RGB', (222 * len(ims), 384), (255, 255, 255))
        for i, im in enumerate(ims): sh.paste(im, (i * 222, 0))
        sh.save('/home/claude/xhs/rec_preview.png'); print('ok')
    else:
        d = '/home/claude/xhs/rec'; os.makedirs(d, exist_ok=True)
        segs = [(0, 190), (190, 276), (276, TOTAL), (TOTAL, TOTAL + END)]
        files = []
        for i, (a, b) in enumerate(segs):
            tmp = f'{d}/tmp{i}.mp4'; out = f'{d}/s{i}.mp4'
            p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                                  '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-profile:v', 'high', '-level', '4.0',
                                  '-crf', '19', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
            for g in range(a, b): p.stdin.write(frame(g).tobytes())
            p.stdin.close()
            if p.wait() == 0: os.replace(tmp, out)
            files.append(out)
        with open(f'{d}/list.txt', 'w') as fh:
            for f in files: fh.write(f"file '{f}'\n")
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'{d}/list.txt', '-c', 'copy', f'{d}/video.mp4'], check=True)
        sfx(f'{d}/sfx.wav')
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{d}/video.mp4', '-i', f'{d}/sfx.wav', '-map', '0:v', '-map', '1:a',
                        '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart',
                        '/mnt/user-data/outputs/xhs/xhs_water_notice.mp4'], check=True)
        print('done')
