"""Procedural editorial-style artwork used only for demo seed data (replace with real photos in the portal)."""
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PALETTES = {
    'dusk':   {'sky': ['#1b2747', '#7d4b5c', '#e39a6a', '#f6d29b'], 'b': ['#2a3350', '#1b2238', '#10152a'], 'win': '#ffcf8a', 'lit': .55, 'sun': '#ffd9a0', 'ground': '#141a2b'},
    'golden': {'sky': ['#3c5f86', '#c98c62', '#f0c28a', '#fbe6c4'], 'b': ['#6b6a78', '#4a4b5c', '#2d2f3d'], 'win': '#ffe2a8', 'lit': .25, 'sun': '#fff1cf', 'ground': '#3a3a35'},
    'day':    {'sky': ['#4f86b8', '#88b6d8', '#cfe3ef', '#eef4f6'], 'b': ['#8e9db0', '#6b7b8f', '#4b5a6e'], 'win': '#d9ecf7', 'lit': .15, 'sun': '#ffffff', 'ground': '#5a6a5a'},
    'night':  {'sky': ['#060a18', '#111a33', '#1f2b4d', '#2f3b5c'], 'b': ['#1a2136', '#121829', '#0a0e1b'], 'win': '#ffc861', 'lit': .7, 'sun': '#dfe6ff', 'ground': '#0b0f1c'},
    'forest': {'sky': ['#203a35', '#5f7d6b', '#d8c9a0', '#f2e7c8'], 'b': ['#3a5248', '#24382f', '#16251f'], 'win': '#ffd48f', 'lit': .45, 'sun': '#fff0c8', 'ground': '#1d2c24'},
}


def hex2rgb(h):
    if isinstance(h, tuple):
        return np.array(h, dtype=np.float32)
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)


def mix(a, b, t):
    return tuple(int(x) for x in hex2rgb(a) * (1 - t) + hex2rgb(b) * t)


def gradient(w, h, stops):
    ys = np.linspace(0, 1, h)[:, None]
    cols = [hex2rgb(c) for c in stops]
    pos = np.linspace(0, 1, len(cols))
    out = np.zeros((h, 1, 3), np.float32)
    for c in range(3):
        out[:, 0, c] = np.interp(ys[:, 0], pos, [col[c] for col in cols])
    return np.repeat(out, w, axis=1)


def glow(arr, cx, cy, radius, color, strength):
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / radius
    m = np.clip(1 - d, 0, 1) ** 2.2 * strength
    arr += m[..., None] * (hex2rgb(color) - arr) * 0.9
    return arr


def finish(img, rnd):
    arr = np.asarray(img).astype(np.float32)
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w]
    v = ((xx - w / 2) / (w / 1.3)) ** 2 + ((yy - h / 2) / (h / 1.1)) ** 2
    arr *= (1 - np.clip(v, 0, 1) * 0.35)[..., None]
    arr += np.random.default_rng(rnd.randint(0, 9999)).normal(0, 4.5, arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def skyline_layer(d, rnd, w, base_y, hmin, hmax, color, win, lit, wmin=50, wmax=140, windows=True, spires=False):
    x = -rnd.randint(0, 60)
    while x < w:
        bw = rnd.randint(wmin, wmax)
        bh = rnd.randint(hmin, hmax)
        top = base_y - bh
        d.rectangle([x, top, x + bw, base_y + 400], fill=color)
        if rnd.random() < .3:
            inset = rnd.randint(6, bw // 4)
            d.rectangle([x + inset, top - rnd.randint(10, 40), x + bw - inset, top], fill=color)
        if spires and rnd.random() < .15:
            d.rectangle([x + bw // 2 - 2, top - rnd.randint(30, 70), x + bw // 2 + 2, top], fill=color)
        if windows:
            cw, ch = rnd.choice([(6, 9), (8, 10), (5, 12)])
            gx, gy = cw + rnd.randint(5, 9), ch + rnd.randint(7, 11)
            for wy in range(top + 14, base_y - 6, gy):
                for wx in range(x + 8, x + bw - cw - 6, gx):
                    if rnd.random() < lit:
                        d.rectangle([wx, wy, wx + cw, wy + ch], fill=win)
        x += bw + rnd.randint(-8, 14)


def city(w, h, pal, rnd, tower=False):
    arr = gradient(w, h, pal['sky'])
    arr = glow(arr, w * rnd.uniform(.55, .8), h * .62, w * .55, pal['sun'], .75)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    base = int(h * .78)
    sky_low = pal['sky'][-2]
    skyline_layer(d, rnd, w, base, 120, 330, mix(pal['b'][0], sky_low, .55), mix(pal['win'], sky_low, .6), pal['lit'] * .5, 40, 110, True, True)
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    d = ImageDraw.Draw(img)
    skyline_layer(d, rnd, w, base + 20, 90, 260, mix(pal['b'][1], sky_low, .2), pal['win'], pal['lit'] * .8, 60, 150)
    if tower:
        tx, tw = int(w * rnd.uniform(.3, .55)), int(w * .17)
        top = int(h * .08)
        g = gradient(tw, base + 40 - top, [pal['b'][1], pal['b'][2]])
        tower_img = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))
        td = ImageDraw.Draw(tower_img)
        for yy in range(0, tower_img.height, 18):
            td.line([0, yy, tw, yy], fill=mix(pal['b'][2], pal['sky'][2], .25), width=2)
        for xx in range(0, tw, 26):
            td.line([xx, 0, xx, tower_img.height], fill=mix(pal['b'][2], '#000000', .3), width=2)
        for yy in range(6, tower_img.height, 18):
            for xx in range(4, tw - 20, 26):
                if rnd.random() < pal['lit'] * .9:
                    td.rectangle([xx, yy, xx + 20, yy + 9], fill=pal['win'])
        refl = gradient(tw // 3, tower_img.height, ['#ffffff', pal['sky'][2]])
        tower_img.paste(Image.blend(tower_img.crop((tw - tw // 3, 0, tw, tower_img.height)),
                                    Image.fromarray(np.clip(refl, 0, 255).astype(np.uint8)), .22), (tw - tw // 3, 0))
        img.paste(tower_img, (tx, top))
        d = ImageDraw.Draw(img)
        d.polygon([(tx, top), (tx + tw, top), (tx + tw - 18, top - 34), (tx + 18, top - 34)], fill=pal['b'][2])
    skyline_layer(d, rnd, w, base + 60, 60, 200, pal['b'][2], pal['win'], pal['lit'], 90, 220)
    d.rectangle([0, base + 60, w, h], fill=pal['ground'])
    for i in range(0, w, 3):  # water reflection shimmer
        if rnd.random() < .18:
            y = rnd.randint(base + 70, h)
            d.line([i, y, i + rnd.randint(8, 40), y], fill=mix(pal['ground'], pal['win'], rnd.uniform(.15, .45)), width=1)
    return finish(img, rnd)


def tree(d, x, y, s, color):
    d.rectangle([x - s * .06, y - s * .2, x + s * .06, y + s * .3], fill=color)
    d.ellipse([x - s * .45, y - s * 1.0, x + s * .45, y - s * .05], fill=color)
    d.ellipse([x - s * .32, y - s * 1.25, x + s * .3, y - s * .5], fill=color)


def house(w, h, pal, rnd):
    arr = gradient(w, h, pal['sky'])
    arr = glow(arr, w * .78, h * .55, w * .5, pal['sun'], .7)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    ground_y = int(h * .8)
    for i in range(14):  # background trees
        tree(d, rnd.randint(0, w), ground_y - 10, rnd.randint(110, 220), mix(pal['b'][1], pal['sky'][-2], .45))
    img = img.filter(ImageFilter.GaussianBlur(1.5))
    d = ImageDraw.Draw(img)
    dark, mid = pal['b'][2], pal['b'][1]
    x0 = int(w * rnd.uniform(.2, .32))
    # ground floor slab, upper cantilever, glass
    d.rectangle([x0, ground_y - 230, x0 + int(w * .46), ground_y], fill=mid)
    d.rectangle([x0 + 40, ground_y - 200, x0 + int(w * .46) - 40, ground_y - 20], fill=mix(pal['win'], '#000000', .05))
    for gx in range(x0 + 40, x0 + int(w * .46) - 40, 70):
        d.line([gx, ground_y - 200, gx, ground_y - 20], fill=dark, width=5)
    ux = x0 + int(w * .12)
    d.rectangle([ux, ground_y - 430, ux + int(w * .48), ground_y - 230], fill=dark)
    d.rectangle([ux + 30, ground_y - 400, ux + int(w * .30), ground_y - 260], fill=pal['win'])
    for gx in range(ux + 30, ux + int(w * .30), 60):
        d.line([gx, ground_y - 400, gx, ground_y - 260], fill=dark, width=4)
    d.rectangle([ux + int(w * .33), ground_y - 400, ux + int(w * .45), ground_y - 260], fill=mix(pal['win'], mid, .5))
    d.rectangle([ux - 20, ground_y - 445, ux + int(w * .48) + 20, ground_y - 430], fill=mix(dark, '#ffffff', .15))
    # lawn + pool
    d.rectangle([0, ground_y, w, h], fill=pal['ground'])
    d.polygon([(x0 + 60, ground_y + 30), (x0 + int(w * .55), ground_y + 30), (x0 + int(w * .6), h - 40), (x0 + 10, h - 40)],
              fill=mix('#3aa3b5', pal['sky'][1], .35))
    img2 = Image.new('RGB', img.size)
    img2.paste(img)
    d = ImageDraw.Draw(img2)
    for i in range(6):
        tree(d, rnd.choice([rnd.randint(0, x0 - 20), rnd.randint(x0 + int(w * .62), w)]), ground_y + 15, rnd.randint(180, 300), mix(dark, '#000000', .2))
    return finish(img2, rnd)


def land(w, h, pal, rnd):
    arr = gradient(w, h, pal['sky'])
    arr = glow(arr, w * rnd.uniform(.3, .7), h * .5, w * .6, pal['sun'], .85)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    hz = int(h * .56)
    for i in range(40):
        tree(d, rnd.randint(0, w), hz + 4, rnd.randint(40, 90), mix(pal['b'][1], pal['sky'][-2], .5))
    img = img.filter(ImageFilter.GaussianBlur(1))
    d = ImageDraw.Draw(img)
    field = gradient(w, h - hz, [mix('#8fa860', pal['sky'][2], .25), '#5f7a3a', '#3e5427'])
    img.paste(Image.fromarray(np.clip(field, 0, 255).astype(np.uint8)), (0, hz))
    d = ImageDraw.Draw(img)
    vx = w * rnd.uniform(.4, .6)
    for i in range(-14, 15):  # perspective furrows
        d.line([vx + i * 6, hz, vx + i * 140, h], fill=mix('#3e5427', '#c6b16a', .35 if i % 2 else .1), width=3)
    for k in range(1, 7):
        y = hz + (h - hz) * (k / 7) ** 1.8
        d.line([0, y, w, y], fill=mix('#3e5427', '#c6b16a', .25), width=2)
    # boundary pillars of a plot
    for px, py, s in [(w * .3, hz + 120, 1), (w * .7, hz + 120, 1), (w * .18, h - 60, 2.2), (w * .82, h - 60, 2.2)]:
        d.rectangle([px - 6 * s, py - 46 * s, px + 6 * s, py], fill='#e9e2d0')
        d.rectangle([px - 6 * s, py - 46 * s, px + 6 * s, py - 38 * s], fill='#b3412f')
    return finish(img, rnd)


def render(kind, palette='dusk', w=1600, h=1000, seed=1):
    rnd = random.Random(seed)
    pal = PALETTES[palette]
    if kind == 'house':
        return house(w, h, pal, rnd)
    if kind == 'land':
        return land(w, h, pal, rnd)
    return city(w, h, pal, rnd, tower=(kind == 'office'))


def floorplan(seed=1, beds=3, w=1400, h=1000):
    """Clean architectural floor-plan drawing (demo only)."""
    from PIL import ImageFont
    rnd = random.Random(seed)
    img = Image.new('RGB', (w, h), '#f7f3ec')
    d = ImageDraw.Draw(img)
    for x in range(0, w, 40):
        d.line([x, 0, x, h], fill='#efe8db', width=1)
    for y in range(0, h, 40):
        d.line([0, y, w, y], fill='#efe8db', width=1)
    try:
        f = ImageFont.load_default(size=22)
        fs = ImageFont.load_default(size=16)
    except TypeError:
        f = fs = ImageFont.load_default()
    m, wall, ink = 90, 10, '#1b2a24'
    X0, Y0, X1, Y1 = m, m, w - m, h - m
    names = ['Master Bed', 'Bedroom 2', 'Bedroom 3', 'Bedroom 4', 'Bedroom 5'][:beds]
    top = names[:(beds + 1) // 2] + ['Kitchen']
    bottom = ['Living / Dining'] + names[(beds + 1) // 2:] + ['Bath']
    midy = Y0 + (Y1 - Y0) * rnd.uniform(.46, .54)

    def row(labels, ya, yb, weights):
        tot, x = sum(weights), X0
        for lab, wt in zip(labels, weights):
            x2 = x + (X1 - X0) * wt / tot
            d.rectangle([x, ya, x2, yb], outline=ink, width=wall // 2)
            fill = '#e9dcc4' if 'Living' in lab else ('#dfe7e2' if lab in ('Kitchen', 'Bath') else None)
            if fill:
                d.rectangle([x + 6, ya + 6, x2 - 6, yb - 6], fill=fill)
            cx, cy = (x + x2) / 2, (ya + yb) / 2
            d.text((cx, cy - 10), lab, fill=ink, font=f, anchor='mm')
            d.text((cx, cy + 18), f"{int((x2 - x) / 24)}' x {int((yb - ya) / 24)}'", fill='#8a7a63', font=fs, anchor='mm')
            door = rnd.uniform(.25, .65)
            dx = x + (x2 - x) * door
            yd = yb if ya < midy else ya
            d.line([dx, yd, dx + 46, yd], fill='#f7f3ec', width=wall)
            d.arc([dx - 46, yd - 46, dx + 46, yd + 46], 0 if ya < midy else 180, 90 if ya < midy else 270, fill='#a8743a', width=2)
            x = x2

    row(top, Y0, midy, [rnd.uniform(1, 1.4) for _ in top])
    row(bottom, midy, Y1, [2.2] + [rnd.uniform(1, 1.3) for _ in bottom[1:]])
    d.rectangle([X0, Y0, X1, Y1], outline=ink, width=wall)
    for i in range(3):  # windows
        wx = X0 + (X1 - X0) * (i + .5) / 3
        d.line([wx - 50, Y0, wx + 50, Y0], fill='#9cc3cf', width=wall)
        d.line([wx - 50, Y1, wx + 50, Y1], fill='#9cc3cf', width=wall)
    d.text((X0, 40), 'FLOOR PLAN', fill=ink, font=f)
    d.text((X1 - 34, 40), 'N', fill='#a8743a', font=f, anchor='ra')
    d.polygon([(X1 - 18, 30), (X1 - 8, 62), (X1 - 28, 62)], fill='#a8743a')
    return img
