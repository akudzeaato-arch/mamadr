# -*- coding: utf-8 -*-
"""Рендер видео-поздравления «Цветочный сад» (1920x1080, 25 fps)."""
import os, sys, math, time, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageEnhance, ImageChops

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, 'assets')
SRC = r'C:\Users\Глеб\Desktop\LostArk'
FPS = 25
W, H = 1920, 1080

PHOTOS = [
    'photo_2025-11-29_17-59-57.jpg',
    'photo_2025-11-29_18-02-05.jpg',
    'photo_2025-11-29_18-00-08.jpg',
    'photo_2025-11-29_18-02-13.jpg',
    'photo_2025-11-29_18-12-50.jpg',
    'photo_2025-11-29_18-03-34.jpg',
    'photo_2025-11-29_18-02-16.jpg',
    'photo_2025-11-29_18-12-47.jpg',
    'photo_2025-11-29_18-13-00.jpg',
    'photo_2025-11-29_18-02-10.jpg',
    'photo_2025-11-29_18-00-13.jpg',
    'photo_2025-11-29_18-07-20.jpg',
    'photo_2025-11-29_18-13-22.jpg',
    'photo_2025-11-29_18-12-54.jpg',
]
SLIDE = 2.4
XFADE = 0.8
INTRO = 7.0
FINALE_START = INTRO + len(PHOTOS) * SLIDE      # 40.6
DUR = FINALE_START + 9.6                        # 50.2
TB = 5.15                                       # раскрытие бутона

FONT_SCRIPT = r'C:\Windows\Fonts\segoesc.ttf'
FONT_SERIF = r'C:\Windows\Fonts\georgiai.ttf'

PALETTE = [(255, 199, 222), (255, 217, 234), (243, 209, 255), (231, 216, 255),
           (255, 226, 189), (255, 243, 209), (255, 186, 199), (240, 205, 255)]
TEXT_PAL = [(232, 128, 166), (247, 158, 187), (255, 182, 203), (238, 140, 176),
            (255, 205, 220), (255, 198, 158)]

# ---------------------------------------------------------------- утилиты
def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)

def ease_io(x):
    x = min(max(x, 0.0), 1.0)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2

def lerp(a, b, k):
    return a + (b - a) * k

def lerp_col(c1, c2, k):
    return tuple(int(lerp(c1[i], c2[i], k)) for i in range(3))

# ---------------------------------------------------------------- лепесток
_BASE = 192
_HILITE = Image.new('RGBA', (1, 1))
def petal_image(color, w_ratio=0.56, vein=0.10, base=_BASE):
    """Лепесток: округлый кончик, заострённое основание, мягкая светотень."""
    n = base
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    t = (yy + 0.5) / n
    w1 = np.sqrt(np.clip(1 - ((0.26 - t) / 0.26) ** 2, 0, 1))
    k = np.clip((t - 0.26) / 0.74, 0, 1)
    w2 = (1 - k ** 1.5) ** 0.6
    s = np.where(t < 0.26, w1, w2)
    halfw = s * (n * w_ratio) / 2.0
    dx = xx + 0.5 - n / 2.0
    hw = np.maximum(halfw, 1e-6)
    rel = np.abs(dx) / hw
    alpha = np.clip((1.0 - rel) * hw / 1.7, 0, 1)
    shade = 1.0 - 0.26 * np.clip(rel, 0, 1) ** 1.6
    grad = 0.90 + 0.20 * (1 - t)
    vn = 1.0 - vein * np.exp(-(dx / (n * 0.012 + 1.0)) ** 2)
    rgb = np.array(color, dtype=np.float32)[None, None, :] * (shade * grad * vn)[..., None]
    rgb = np.clip(rgb, 0, 255)
    arr = np.dstack([rgb, alpha * 255]).astype(np.uint8)
    return Image.fromarray(arr, 'RGBA')

ROT_BINS = 18
_ATLAS = None
def atlas():
    global _ATLAS
    if _ATLAS is None:
        _ATLAS = []
        for c in PALETTE:
            p = petal_image(c)
            _ATLAS.append([p.rotate(-360.0 * b / ROT_BINS, resample=Image.BICUBIC)
                           for b in range(ROT_BINS)])
        _ATLAS.append([petal_image(LEAF_COL, 0.44, 0.26).rotate(-360.0 * b / ROT_BINS, resample=Image.BICUBIC)
                       for b in range(ROT_BINS)])
        for c in TEXT_PAL:
            p = petal_image(c, 0.54)
            _ATLAS.append([p.rotate(-360.0 * b / ROT_BINS, resample=Image.BICUBIC)
                           for b in range(ROT_BINS)])
    return _ATLAS

_SPR = {}
def sprite(col_i, size, rot):
    b = int(round(rot / (360.0 / ROT_BINS))) % ROT_BINS
    key = (col_i, int(size), b)
    s = _SPR.get(key)
    if s is None:
        s = atlas()[col_i][b].resize((max(4, int(size)), max(4, int(size))), Image.BILINEAR)
        _SPR[key] = s
    return s

def paste_center(canvas, sp, cx, cy, alpha=255):
    if alpha <= 3: return
    w = sp.width
    x, y = int(cx - w * 0.5), int(cy - w * 0.5)
    if x >= canvas.width or y >= canvas.height or x + w <= 0 or y + w <= 0: return
    if alpha < 250:
        a = sp.split()[3].point(lambda v: v * alpha // 255)
        canvas.paste(sp, (x, y), a)
    else:
        canvas.paste(sp, (x, y), sp)

# ---------------------------------------------------------------- фоны
def make_show_bg():
    bg = Image.new('RGB', (W, H), (255, 250, 252))
    d = ImageDraw.Draw(bg)
    for y in range(H):
        k = y / H
        c = lerp_col((253, 241, 249), (255, 249, 240), k)
        d.line([(0, y), (W, y)], fill=c)
    blobs = Image.new('RGB', (W, H), (0, 0, 0))
    bd = ImageDraw.Draw(blobs)
    rng = np.random.default_rng(11)
    for i in range(22):
        cx, cy = rng.integers(0, W), rng.integers(0, H)
        rx, ry = rng.integers(240, 640), rng.integers(200, 500)
        bd.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=PALETTE[rng.integers(0, len(PALETTE))])
    blobs = blobs.filter(ImageFilter.GaussianBlur(160))
    return Image.blend(bg, blobs, 0.5)

def make_dark_bg():
    bg = Image.new('RGB', (W, H), (6, 5, 11))
    d = ImageDraw.Draw(bg)
    for y in range(H):
        d.line([(0, y), (W, y)], fill=lerp_col((5, 4, 10), (26, 16, 34), y / H))
    glow = Image.new('RGB', (W, H), (0, 0, 0))
    ImageDraw.Draw(glow).ellipse([W * 0.5 - 420, H * 0.55, W * 0.5 + 420, H * 0.55 + 900],
                                 fill=(60, 34, 62))
    glow = glow.filter(ImageFilter.GaussianBlur(200))
    return ImageChops.add(bg, glow)

# ---------------------------------------------------------------- фото-слайды
def prepare_slides():
    out = []
    bw, bh = int(W * 1.2), int(H * 1.2)
    for name in PHOTOS:
        im = ImageOps.exif_transpose(Image.open(os.path.join(SRC, name))).convert('RGB')
        bg = ImageOps.fit(im, (bw, bh), method=Image.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(38))
        bg = ImageEnhance.Brightness(bg).enhance(1.16)
        bg = ImageEnhance.Color(bg).enhance(1.25)
        bg = Image.blend(bg, Image.new('RGB', (bw, bh), (255, 246, 250)), 0.45)

        fit = ImageOps.contain(im, (1150, 850), method=Image.LANCZOS)
        border = 16
        cw, chh = fit.width + border * 2, fit.height + border * 2
        radius = 28
        pad = 150
        shadow = Image.new('RGBA', (cw + pad, chh + pad), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle(
            [pad / 2, pad / 2 + 12, pad / 2 + cw, pad / 2 + 12 + chh],
            radius=radius, fill=(120, 70, 110, 110))
        shadow = shadow.filter(ImageFilter.GaussianBlur(28))
        card = Image.new('RGBA', (cw + pad, chh + pad), (0, 0, 0, 0))
        card.alpha_composite(shadow)
        mask = Image.new('L', (cw, chh), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw - 1, chh - 1], radius=radius, fill=255)
        plate = Image.new('RGBA', (cw, chh), (255, 254, 255, 255))
        plate.paste(fit.convert('RGBA'), (border, border))
        card.paste(plate, (int(pad / 2), int(pad / 2)), mask)
        ImageDraw.Draw(card).rounded_rectangle(
            [pad / 2, pad / 2, pad / 2 + cw, pad / 2 + chh],
            radius=radius, outline=(255, 255, 255, 230), width=5)
        out.append({'bg': bg, 'card': card,
                    'pos': ((W - card.width) // 2, (H - card.height) // 2 - 4)})
    return out

# ---------------------------------------------------------------- текст
def text_masks():
    f1 = ImageFont.truetype(FONT_SCRIPT, 102)
    f2 = ImageFont.truetype(FONT_SCRIPT, 150)
    lines = [('С Днём Рождения,', f1), ('Мама!', f2)]
    probe = ImageDraw.Draw(Image.new('L', (10, 10)))
    info = []
    for text, f in lines:
        bb = probe.textbbox((0, 0), text, font=f)
        info.append((text, f, bb[2] - bb[0], bb[3] - bb[1], bb))
    total = sum(i[3] for i in info) + 30
    y = (H - total) / 2 - 54
    mask = Image.new('L', (W, H), 0)
    dm = ImageDraw.Draw(mask)
    positions = []
    for text, f, tw, th, bb in info:
        positions.append((text, f, (W - tw) / 2 - bb[0], y - bb[1]))
        dm.text((positions[-1][2], positions[-1][3]), text, font=f, fill=255)
        y += th + 30
    return mask, positions

def build_text_layer(mask, positions):
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for text, f, x, y in positions:
        d.text((x, y), text, font=f, fill=(198, 84, 124, 255))
    solid = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    for radius, tint, strength in ((46, (255, 255, 255), 1.7), (18, (255, 228, 238), 1.6)):
        g = layer.filter(ImageFilter.GaussianBlur(radius))
        r_, g_, b_, a_ = g.split()
        a_ = a_.point(lambda v: min(255, int(v * strength)))
        solid.alpha_composite(Image.merge('RGBA', (
            r_.point(lambda _: tint[0]), g_.point(lambda _: tint[1]),
            b_.point(lambda _: tint[2]), a_)))
    solid.alpha_composite(layer)
    fs = ImageFont.truetype(FONT_SERIF, 50)
    sub = 'с любовью'
    bb = d.textbbox((0, 0), sub, font=fs)
    sy = positions[-1][3] + 232
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], sy), sub, font=fs,
           fill=(166, 106, 132, 245), layer=solid)
    return solid

def sample_points(mask, limit=520):
    arr = np.array(mask)
    ys, xs = np.nonzero(arr > 120)
    best = None
    for s in (34, 30, 27, 25, 23, 21, 19, 17):
        cells = {}
        for x, y in zip(xs, ys):
            cells[(x // s, y // s)] = (x, y)
        if len(cells) > limit:
            break
        best = (list(cells.values()), s)
    pts, s = best
    return pts, s

# ---------------------------------------------------------------- лепестки
rng = np.random.default_rng(2711)

NB = 250
B_COL = rng.integers(0, len(PALETTE), NB)
B_ANG = rng.uniform(0, 2 * math.pi, NB)
B_SPD = rng.uniform(320, 1250, NB)
B_DELAY = rng.uniform(0.0, 0.5, NB)
B_SIZE = rng.uniform(34, 72, NB)
B_ROT0 = rng.uniform(0, 360, NB)
B_ROTV = rng.uniform(-150, 150, NB)
B_SWAY = rng.uniform(0, 2 * math.pi, NB)
B_SWAYF = rng.uniform(0.5, 1.5, NB)

def bud_xy():
    return (W * 0.5, H * 0.44)

def burst_petal(i, t):
    dt = t - (TB + B_DELAY[i])
    if dt < 0:
        return None
    x0, y0 = bud_xy()
    k = 1.7
    dist = B_SPD[i] * (1 - math.exp(-k * dt)) / k
    a = B_ANG[i]
    x = x0 + math.cos(a) * dist * 1.35
    y = y0 + math.sin(a) * dist * 0.8 + 22 * dt * dt
    x += math.sin(t * B_SWAYF[i] + B_SWAY[i]) * (10 + 7 * min(dt, 4))
    y += math.cos(t * B_SWAYF[i] * 0.8 + B_SWAY[i]) * 8
    rot = B_ROT0[i] + B_ROTV[i] * dt
    alpha = int(255 * min(1.0, dt / 0.2))
    alpha = int(alpha * max(0.0, 1 - (t - (TB + 1.5)) / 1.7))
    if t > FINALE_START - 0.6:
        alpha = int(alpha * max(0.0, 1 - (t - (FINALE_START - 0.6)) / 1.4))
    return x, y, rot, B_SIZE[i], alpha

TEXT_PTS, TEXT_CELL = None, 17

def prepare_text_petals(mask):
    global TEXT_PTS, TEXT_CELL, T_COL, T_DELAY, T_SWAY, T_SIZE, T_START, T_CTRL, T_ROT0, NT
    TEXT_PTS, TEXT_CELL = sample_points(mask, 520)
    NT = len(TEXT_PTS)
    T_COL = len(PALETTE) + 1 + rng.integers(0, len(TEXT_PAL), NT)
    T_DELAY = rng.uniform(0, 1.0, NT)
    T_SWAY = rng.uniform(0, 2 * math.pi, NT)
    T_SIZE = np.array([TEXT_CELL * 1.75 + rng.uniform(-1, 6) for _ in range(NT)])
    T_START, T_CTRL, T_ROT0 = [], [], rng.uniform(0, 360, NT)
    for i in range(NT):
        a = rng.uniform(0, 2 * math.pi)
        rad = rng.uniform(0.5, 1.1)
        sx = W * 0.5 + math.cos(a) * W * rad
        sy = H * 0.5 + math.sin(a) * H * rad
        T_START.append((sx, sy))
        T_CTRL.append((lerp(sx, TEXT_PTS[i][0], 0.5) + rng.uniform(-220, 220),
                       lerp(sy, TEXT_PTS[i][1], 0.5) + rng.uniform(-220, 220)))

NF = 26
F_X = rng.uniform(0, W, NF)
F_SPD = rng.uniform(22, 58, NF)
F_SIZE = rng.uniform(30, 68, NF)
F_COL = rng.integers(0, len(PALETTE), NF)
F_PH = rng.uniform(0, 1, NF)
F_ROTV = rng.uniform(-45, 45, NF)
F_SWF = rng.uniform(0.35, 0.95, NF)
F_AMP = rng.uniform(26, 90, NF)
F_AL = rng.uniform(70, 140, NF)

def fall_petals(t):
    out = []
    span = H + 260
    for i in range(NF):
        y = (F_PH[i] * span + t * F_SPD[i]) % span - 130
        x = F_X[i] + math.sin(t * F_SWF[i] + F_PH[i] * 6.283) * F_AMP[i]
        rot = F_ROTV[i] * t + F_PH[i] * 360
        out.append((int(F_COL[i]), x, y, rot, F_SIZE[i], int(F_AL[i])))
    return out

def text_petal(i, t):
    d0 = (t - (FINALE_START + 0.15 + T_DELAY[i])) / 1.9
    if d0 <= 0:
        return None
    k = ease_io(min(d0, 1.0))
    sx, sy = T_START[i]; cx, cy = T_CTRL[i]; tx, ty = TEXT_PTS[i]
    x = (1 - k) ** 2 * sx + 2 * (1 - k) * k * cx + k * k * tx
    y = (1 - k) ** 2 * sy + 2 * (1 - k) * k * cy + k * k * ty
    if d0 >= 1:
        w = t - (FINALE_START + 0.15 + T_DELAY[i] + 1.9)
        x += math.sin(w * 1.5 + T_SWAY[i]) * 2.0
        y += math.cos(w * 1.3 + T_SWAY[i]) * 2.0
    return x, y, T_ROT0[i] + (1 - k) * 200, T_SIZE[i], 255

# ---------------------------------------------------------------- росток
LEAF_COL = (152, 192, 156)
STEM_COL = (137, 178, 141)

def draw_sprout(t):
    """Росток на отдельном слое; t — глобальное время."""
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = W * 0.5
    base_y = H * 1.01
    grow = smooth((t - 0.9) / 2.0)
    leaf = smooth((t - 1.7) / 1.3)
    bud = smooth((t - 2.9) / 1.5)
    bloom = smooth((t - 4.15) / 0.8) if t > 4.15 else 0.0
    if grow <= 0.002:
        return layer, (cx, base_y)
    top_y = lerp(base_y, H * 0.50, grow)
    sway = math.sin(t * 1.1) * 16 * grow
    n = 80
    path = []
    for i in range(n + 1):
        k = i / n
        y = lerp(base_y, top_y, k)
        x = cx + sway * (k ** 2.2) + math.sin(k * 2.6 + t) * 5 * k
        path.append((x, y))
    # стебель — сужающийся полигон
    left, right = [], []
    for i, (x, y) in enumerate(path):
        k = i / n
        wdt = lerp(11.0, 5.0, k) * (0.35 + 0.65 * grow)
        nxt = path[min(i + 1, n)]
        dx, dy = nxt[0] - x, nxt[1] - y
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        left.append((x + nx * wdt, y + ny * wdt))
        right.append((x - nx * wdt, y - ny * wdt))
    d.polygon(left + right[::-1], fill=STEM_COL + (255,))
    d.line(path, fill=lerp_col(STEM_COL, (255, 255, 255), 0.35) + (120,), width=2)
    # листья
    for at, sc, ang in ((0.34, 1.0, 205.0), (0.58, 0.86, -28.0), (0.82, 0.62, 202.0)):
        if leaf <= 0.02: break
        x, y = path[int(at * n)]
        size = 190 * sc * leaf
        a = math.radians(ang)
        cx_ = x + math.cos(a) * size * 0.34
        cy_ = y + math.sin(a) * size * 0.34
        paste_center(layer, sprite(len(PALETTE), size, -ang - 90), cx_, cy_)
    # бутон / распустившийся цветок
    tipx, tipy = path[-1]
    if bud > 0.02:
        if bloom > 0.05:
            d.ellipse([tipx - 17, tipy - 17, tipx + 17, tipy + 17],
                      fill=(255, 232, 168, 255))
            d.ellipse([tipx - 17, tipy - 17, tipx + 17, tipy + 17],
                      outline=(244, 202, 132, 255), width=3)
        for i in range(8):
            a = 2 * math.pi * i / 8 + 0.3
            rad = lerp(6, 58, bloom)
            size = lerp(80, 118, bloom) * bud
            cx_ = tipx + math.cos(a) * rad
            cy_ = tipy + math.sin(a) * rad * 0.92
            paste_center(layer, sprite((i + 2) % len(PALETTE), size, -math.degrees(a) + 90), cx_, cy_)
    return layer, path[-1]

# ---------------------------------------------------------------- рендер
slides = None
show_bg = dark_bg = text_layer = None
static_petals = None

def render(t):
    canvas = Image.new('RGBA', (W, H), (0, 0, 0, 255))
    if t < INTRO:
        k = smooth(t / 1.3)
        base = Image.blend(Image.new('RGB', (W, H), (0, 0, 0)), dark_bg, k)
        if t > TB:
            wash = smooth((t - TB) / 1.15)
            base = Image.blend(base, show_bg, wash)
        canvas.paste(base, (0, 0))
        # нижнее свечение
        gl = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl)
        r = 620 * smooth(t / 2.2) + 40
        a = int(58 * (1 - smooth((t - TB) / 1.4)))
        gd.ellipse([W * 0.5 - r, H * 0.95 - r * 0.8, W * 0.5 + r, H * 0.95 + r * 0.8],
                   fill=(150, 110, 165, max(a, 0)))
        gl = gl.filter(ImageFilter.GaussianBlur(90))
        canvas.alpha_composite(gl)
        spr, tip = draw_sprout(t)
        if t > TB + 0.2:
            fade = max(0.0, 1 - (t - TB - 0.2) / 1.2)
            if fade < 1:
                spr.putalpha(spr.split()[3].point(lambda v: int(v * fade)))
        canvas.alpha_composite(spr)
        # вспышка раскрытия
        if t > TB:
            fl = max(0.0, 1 - (t - TB) / 1.0) ** 2
            if fl > 0.01:
                fl_layer = Image.new('RGBA', (W, H), (255, 231, 244, int(200 * fl)))
                canvas.alpha_composite(fl_layer)
        for i in range(NB):
            p = burst_petal(i, t)
            if p:
                x, y, rot, size, al = p
                paste_center(canvas, sprite(int(B_COL[i]), size, rot), x, y, al)
        return canvas

    if t < FINALE_START:
        tt = t - INTRO
        idx = min(int(tt // SLIDE), len(slides) - 1)
        lt = tt - idx * SLIDE
        in_x = idx > 0 and lt < XFADE
        out_x = idx < len(slides) - 1 and lt > SLIDE - XFADE
        if in_x:
            xk = smooth(lt / XFADE)
            render_slide(canvas, idx, lt, xk)
        elif out_x:
            xk = smooth((lt - (SLIDE - XFADE)) / XFADE)
            render_slide(canvas, idx, lt, 1 - xk)
        else:
            render_slide(canvas, idx, lt, 1.0)
        for col, x, y, rot, size, al in fall_petals(t):
            paste_center(canvas, sprite(col, size, rot), x, y, al)
    else:
        last = len(slides) - 1
        render_slide(canvas, last, SLIDE - 0.01, 1.0)
        k = smooth((t - FINALE_START) / 1.7)
        canvas.alpha_composite(Image.new('RGBA', (W, H), (255, 250, 252, int(112 * k))))
        for col, x, y, rot, size, al in fall_petals(t):
            paste_center(canvas, sprite(col, size, rot), x, y, int(al * (1 - k)))

    # фоновые лепестки
    for i in range(NB):
        p = burst_petal(i, t)
        if p:
            x, y, rot, size, al = p
            paste_center(canvas, sprite(int(B_COL[i]), size, rot), x, y, al)

    if t > FINALE_START:
        glow = smooth((t - FINALE_START) / 1.4)
        gl = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(gl).ellipse([W * 0.5 - 760, H * 0.5 - 380, W * 0.5 + 760, H * 0.5 + 380],
                                   fill=(255, 232, 242, int(90 * glow)))
        gl = gl.filter(ImageFilter.GaussianBlur(120))
        canvas.alpha_composite(gl)
        for i in range(NT):
            p = text_petal(i, t)
            if p:
                x, y, rot, size, al = p
                paste_center(canvas, sprite(int(T_COL[i]), size, rot), x, y, al)
        kk = smooth((t - (FINALE_START + 3.7)) / 1.4)
        if kk > 0.01:
            tl = text_layer.copy()
            tl.putalpha(tl.split()[3].point(lambda v: int(v * kk)))
            canvas.alpha_composite(tl)

    if t > DUR - 1.5:
        k = smooth((t - (DUR - 1.5)) / 1.5)
        canvas.alpha_composite(Image.new('RGBA', (W, H), (255, 250, 252, int(255 * k))))
    return canvas

def render_slide(canvas, idx, lt, card_fade):
    sl = slides[idx]
    z = 1.05 + 0.02 * (idx % 3)
    src = sl['bg']
    cw, ch = int(W * 1.2 / z), int(H * 1.2 / z)
    x0 = int((src.width - cw) / 2 + math.sin(idx * 2.3 + lt * 0.6) * 20)
    y0 = int((src.height - ch) / 2 + math.cos(idx * 1.3 + lt * 0.5) * 14)
    x0 = max(0, min(src.width - cw, x0)); y0 = max(0, min(src.height - ch, y0))
    canvas.paste(src.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR), (0, 0))
    if card_fade <= 0.01:
        return
    card = sl['card']
    px, py = sl['pos'][0], sl['pos'][1] + math.sin(lt * 0.85 + idx) * 7
    if card_fade < 0.999:
        c = card.copy()
        c.putalpha(c.split()[3].point(lambda v: int(v * card_fade)))
        canvas.paste(c, (int(px), int(py)), c)
    else:
        canvas.paste(card, (int(px), int(py)), card)

# ---------------------------------------------------------------- main
def main():
    global slides, show_bg, dark_bg, text_layer
    t0 = time.time()
    print('bg...', flush=True)
    show_bg = make_show_bg(); dark_bg = make_dark_bg()
    print('slides...', flush=True)
    slides = prepare_slides()
    mask, positions = text_masks()
    prepare_text_petals(mask)
    text_layer = build_text_layer(mask, positions)
    print('text petals:', NT, 'cell', TEXT_CELL, '| setup %.1fs' % (time.time() - t0), flush=True)
    atlas()

    if '--preview' in sys.argv:
        d = os.path.join(ROOT, 'preview'); os.makedirs(d, exist_ok=True)
        for ts in [1.5, 3.4, 4.6, 5.05, 5.4, 6.2, 9.0, 24.7, 41.8, 43.6, 44.6, 48.9]:
            render(ts).convert('RGB').save(os.path.join(d, 'f_%05.1f.jpg' % ts), quality=88)
            print('preview', ts, flush=True)
        return

    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ff = 'ffmpeg'
    video = os.path.join(ASSETS, 'video.mp4')
    n_frames = int(DUR * FPS)
    cmd = [ff, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
           '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-i', os.path.join(ASSETS, 'music.wav'),
           '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p',
           '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', video]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t1 = time.time()
    for f in range(n_frames):
        proc.stdin.write(render(f / FPS).convert('RGB').tobytes())
        if f % 100 == 0:
            el = time.time() - t1
            print('frame %d/%d  %.0fs  eta %.0fs' % (f, n_frames, el, el / max(1, f) * (n_frames - f)), flush=True)
    proc.stdin.close(); proc.wait()
    print('DONE', video, '%.0fs' % (time.time() - t1))

if __name__ == '__main__':
    main()
