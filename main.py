#!/usr/bin/env python3
"""Deterministic retro-futuristic night-shift mission patch."""

import io
import math
import os
import random
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

S = 2048
OUT = 1024
C = S // 2
R_PATCH = 880
R_FIELD = 810
SEED = 194653

NAVY = (8, 23, 43)
NAVY_DEEP = (3, 12, 27)
FIELD = (10, 32, 54)
INK = (6, 17, 30)
CREAM = (247, 229, 186)
CREAM_HI = (255, 244, 214)
CREAM_SH = (205, 169, 105)
RUST = (166, 62, 42)
RUST_D = (117, 43, 34)
ORANGE = (225, 98, 47)
TEAL = (33, 139, 137)
TEAL_MID = (20, 100, 104)
TEAL_D = (11, 66, 78)
TEAL_DD = (8, 45, 59)
GOLD = (221, 168, 72)
GOLD_D = (161, 106, 43)


def font(size):
    paths = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    )
    for path in paths:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def blank():
    return Image.new("RGBA", (S, S), (0, 0, 0, 0))


def circle_mask(radius, center=(C, C)):
    mask = Image.new("L", (S, S), 0)
    x, y = center
    ImageDraw.Draw(mask).ellipse((x - radius, y - radius, x + radius, y + radius), fill=255)
    return mask


def clipped(dst, src, mask):
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    layer.paste(src, (0, 0), mask)
    return Image.alpha_composite(dst, layer)


def gradient():
    image = Image.new("RGB", (S, S), NAVY_DEEP)
    draw = ImageDraw.Draw(image)
    for y in range(S):
        t = y / (S - 1)
        col = tuple(round(NAVY_DEEP[i] * (1 - t) + NAVY[i] * t) for i in range(3))
        draw.line((0, y, S, y), fill=col)
    return image.convert("RGBA")


def glow(layer, center, radius, color, strength=110, blur=80):
    x, y = center
    halo = blank()
    ImageDraw.Draw(halo).ellipse((x - radius, y - radius, x + radius, y + radius), fill=color + (strength,))
    layer.alpha_composite(halo.filter(ImageFilter.GaussianBlur(blur)))


def star_points(cx, cy, radius, inner=0.43):
    points = []
    for index in range(10):
        angle = -math.pi / 2 + index * math.pi / 5
        length = radius if index % 2 == 0 else radius * inner
        points.append((cx + math.cos(angle) * length, cy + math.sin(angle) * length))
    return points


def star(draw, cx, cy, radius, fill=GOLD, outline=INK, width=4):
    points = list(star_points(cx, cy, radius))
    draw.polygon(points, fill=fill)
    if width:
        draw.line(points + [points[0]], fill=outline, width=width, joint="curve")


def bezier(points, steps=120):
    p0, p1, p2, p3 = points
    path = []
    for index in range(steps + 1):
        t = index / steps
        u = 1 - t
        x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
        path.append((x, y))
    return path


def ribbon(layer, path, width, fill, outline=INK, edge=18):
    draw = ImageDraw.Draw(layer)
    draw.line(path, fill=outline, width=width + edge * 2, joint="curve")
    draw.line(path, fill=fill, width=width, joint="curve")
    radius = (width + edge * 2) // 2
    for x, y in (path[0], path[-1]):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=outline)
    radius = width // 2
    for x, y in (path[0], path[-1]):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=fill)


def arc_text(text, text_font, radius, mid_deg, spread_deg, top, fill=CREAM, stroke=INK, stroke_w=8):
    layer = blank()
    count = max(1, len(text) - 1)
    for index, char in enumerate(text):
        if char == " ":
            continue
        if top:
            angle_deg = mid_deg - spread_deg / 2 + spread_deg * index / count
            rotation = -(angle_deg + 90)
        else:
            angle_deg = mid_deg + spread_deg / 2 - spread_deg * index / count
            rotation = 90 - angle_deg
        angle = math.radians(angle_deg)
        x = C + radius * math.cos(angle)
        y = C + radius * math.sin(angle)
        pad = stroke_w + 10
        bbox = ImageDraw.Draw(Image.new("RGBA", (2, 2))).textbbox((0, 0), char, font=text_font, stroke_width=stroke_w)
        tile = Image.new("RGBA", (bbox[2] - bbox[0] + pad * 2, bbox[3] - bbox[1] + pad * 2), (0, 0, 0, 0))
        ImageDraw.Draw(tile).text((pad - bbox[0], pad - bbox[1]), char, font=text_font,
                                  fill=fill, stroke_width=stroke_w, stroke_fill=stroke)
        tile = tile.rotate(rotation, resample=Image.Resampling.BICUBIC, expand=True)
        layer.alpha_composite(tile, (round(x - tile.width / 2), round(y - tile.height / 2)))
    return layer


def grain(seed, tile_size=384):
    rng = random.Random(seed)
    pixels = []
    for _ in range(tile_size * tile_size):
        value = rng.randrange(256)
        if value < 76:
            pixels.append((2, 10, 21, rng.randint(10, 26)))
        elif value > 177:
            pixels.append((255, 242, 207, rng.randint(7, 19)))
        else:
            pixels.append((0, 0, 0, 0))
    noise = Image.new("RGBA", (tile_size, tile_size))
    noise.putdata(pixels)
    return noise.resize((S, S), Image.Resampling.BILINEAR)


def background():
    base = gradient()
    glow(base, (300, 280), 390, TEAL_D, 48, 130)
    glow(base, (1760, 1510), 470, RUST_D, 38, 160)
    stars = blank()
    draw = ImageDraw.Draw(stars)
    rng = random.Random(SEED + 17)
    for _ in range(190):
        x, y = rng.randrange(24, S - 24), rng.randrange(24, S - 24)
        radius = rng.choice((1.2, 1.5, 2.0, 2.6, 3.2))
        color = rng.choice((CREAM, GOLD, (175, 212, 205)))
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color + (rng.randint(110, 225),))
    for x, y, r in ((188, 360, 15), (1818, 302, 11), (1712, 1740, 14), (340, 1712, 10)):
        star(draw, x, y, r, CREAM, (0, 0, 0, 0), 0)
    base = Image.alpha_composite(base, stars)
    shadow = blank()
    sd = ImageDraw.Draw(shadow)
    sd.ellipse((C - R_PATCH - 10 + 28, C - R_PATCH - 10 + 34,
                C + R_PATCH + 10 + 28, C + R_PATCH + 10 + 34), fill=(0, 6, 16, 185))
    return Image.alpha_composite(base, shadow.filter(ImageFilter.GaussianBlur(46)))


def polygon(draw, points, fill, outline=INK, width=18):
    points = list(points)
    draw.polygon(points, fill=fill)
    if width:
        draw.line(points + [points[0]], fill=outline, width=width, joint="curve")


def paint_moon(scene):
    draw = ImageDraw.Draw(scene)
    glow(scene, (890, 1030), 540, CREAM, 58, 72)
    draw.ellipse((465, 525, 1435, 1495), fill=CREAM, outline=INK, width=18)
    draw.ellipse((665, 600, 1540, 1430), fill=FIELD)
    draw.arc((500, 560, 1410, 1470), start=92, end=245, fill=CREAM_HI, width=12)
    for x, y, radius in ((655, 850, 54), (555, 1055, 38), (720, 1235, 46)):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=CREAM_SH, outline=GOLD_D, width=5)
    star(draw, 620, 690, 27, GOLD, INK, 5)


def paint_planet(scene):
    glow(scene, (1530, 1430), 390, TEAL, 55, 75)
    draw = ImageDraw.Draw(scene)
    draw.ellipse((1200, 1100, 1865, 1765), fill=TEAL_MID, outline=INK, width=20)
    draw.ellipse((1235, 1128, 1735, 1695), fill=TEAL)
    draw.arc((1205, 1108, 1815, 1735), start=155, end=285, fill=(73, 178, 164), width=30)
    draw.arc((1260, 1230, 1810, 1640), start=205, end=335, fill=TEAL_MID, width=24)
    draw.arc((1260, 1380, 1810, 1720), start=195, end=345, fill=TEAL_D, width=38)
    size = 980
    ring = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    box = (46, size // 2 - 175, size - 46, size // 2 + 175)
    rd.ellipse(box, outline=INK, width=52)
    rd.ellipse(box, outline=GOLD, width=26)
    rd.arc(box, start=350, end=505, fill=CREAM, width=8)
    ring = ring.rotate(20, resample=Image.Resampling.BICUBIC)
    scene.alpha_composite(ring, (1535 - size // 2, 1435 - size // 2))


def paint_orbit(scene):
    orbit = blank()
    path = bezier(((560, 1580), (720, 1400), (1040, 1000), (1450, 735)))
    ribbon(orbit, path, 50, ORANGE, INK, 17)
    draw = ImageDraw.Draw(orbit)
    tip = path[-1]
    back = path[-22]
    dx, dy = tip[0] - back[0], tip[1] - back[1]
    length = math.hypot(dx, dy) or 1
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    arrow = [(tip[0] + ux * 32, tip[1] + uy * 32),
             (tip[0] - ux * 120 + px * 82, tip[1] - uy * 120 + py * 82),
             (tip[0] - ux * 64, tip[1] - uy * 64),
             (tip[0] - ux * 120 - px * 82, tip[1] - uy * 120 - py * 82)]
    polygon(draw, arrow, ORANGE, INK, 16)
    hint = bezier(((590, 1570), (748, 1392), (1058, 998), (1438, 745)))
    draw.line(hint, fill=(248, 155, 78), width=9, joint="curve")
    scene.alpha_composite(orbit)


def paint_robot(scene):
    glow(scene, (1158, 986), 180, (255, 172, 60), 105, 46)
    robot = blank()
    draw = ImageDraw.Draw(robot)
    draw.polygon(((930, 1160), (1190, 1160), (1255, 1395), (875, 1395)), fill=TEAL_D, outline=INK, width=24)
    draw.ellipse((860, 1152, 1260, 1305), fill=TEAL_MID, outline=INK, width=22)
    draw.arc((820, 735, 1260, 1225), start=196, end=344, fill=INK, width=50)
    draw.arc((820, 735, 1260, 1225), start=196, end=344, fill=TEAL, width=28)
    draw.ellipse((830, 748, 1268, 1210), fill=TEAL_D, outline=INK, width=26)
    draw.ellipse((866, 780, 1228, 1182), fill=CREAM, outline=INK, width=22)
    draw.arc((890, 798, 1205, 1165), start=188, end=266, fill=CREAM_HI, width=18)
    draw.arc((918, 825, 1220, 1204), start=18, end=118, fill=CREAM_SH, width=20)
    draw.arc((834, 750, 1262, 1222), start=208, end=332, fill=INK, width=42)
    draw.arc((834, 750, 1262, 1222), start=208, end=332, fill=TEAL, width=22)
    draw.rounded_rectangle((994, 1032, 1258, 1212), radius=68, fill=CREAM, outline=INK, width=20)
    draw.polygon(((1014, 1152), (1242, 1128), (1238, 1190), (1024, 1190)), fill=CREAM_SH)
    draw.ellipse((826, 996, 956, 1154), fill=TEAL_D, outline=INK, width=20)
    draw.ellipse((852, 1022, 930, 1128), fill=RUST, outline=GOLD, width=8)
    draw.ellipse((868, 1040, 902, 1074), fill=GOLD_D, outline=INK, width=4)
    draw.line(((906, 584), (1004, 792)), fill=INK, width=25)
    draw.line(((906, 584), (1004, 792)), fill=GOLD, width=11)
    draw.ellipse((897, 547, 939, 589), fill=GOLD, outline=INK, width=6)
    tip = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    td = ImageDraw.Draw(tip)
    td.ellipse((18, 18, 142, 142), fill=GOLD, outline=INK, width=10)
    cut = Image.new("L", (160, 160), 255)
    ImageDraw.Draw(cut).ellipse((92, 10, 166, 108), fill=0)
    tip.putalpha(ImageChops.multiply(tip.getchannel("A"), cut))
    robot.alpha_composite(tip, (826, 484))
    draw.rounded_rectangle((1026, 842, 1264, 902), radius=28, fill=RUST, outline=INK, width=14)
    draw.ellipse((1034, 872, 1272, 1110), fill=GOLD_D, outline=INK, width=20)
    draw.ellipse((1050, 888, 1256, 1094), fill=INK)
    draw.ellipse((1068, 906, 1238, 1076), fill=(255, 174, 62))
    draw.ellipse((1110, 950, 1194, 1034), fill=INK)
    draw.ellipse((1090, 926, 1136, 972), fill=CREAM_HI)
    draw.ellipse((1210, 1016, 1234, 1040), fill=CREAM)
    draw.rounded_rectangle((1108, 1100, 1246, 1180), radius=26, fill=TEAL_D, outline=INK, width=14)
    for y in (1124, 1150):
        draw.rounded_rectangle((1132, y, 1224, y + 10), radius=5, fill=GOLD)
    mic_path = bezier(((888, 1112), (956, 1226), (1060, 1234), (1162, 1194)), 48)
    ribbon(robot, mic_path, 18, TEAL, INK, 10)
    draw.ellipse((1138, 1170, 1198, 1230), fill=GOLD, outline=INK, width=8)
    draw.ellipse((1152, 1182, 1184, 1214), fill=RUST)
    for x, y in ((940, 862), (1018, 792), (1120, 786), (1208, 846), (918, 1090), (1192, 1188)):
        draw.ellipse((x - 11, y - 11, x + 11, y + 11), fill=GOLD, outline=INK, width=5)
    scene.alpha_composite(robot)


def paint_foreground(scene, inner_mask):
    foreground = blank()
    draw = ImageDraw.Draw(foreground)
    mountains = ((332, 1840), (508, 1652), (608, 1738), (712, 1528), (826, 1702),
                 (936, 1574), (1054, 1768), (1162, 1650), (1274, 1792), (1364, 1840))
    polygon(draw, mountains, TEAL_D, INK, 18)
    ridge = ((512, 1678), (610, 1768), (712, 1560), (792, 1690), (773, 1720),
             (710, 1634), (608, 1800), (548, 1760))
    polygon(draw, ridge, TEAL_MID, INK, 8)
    for x, width, height in ((1184, 70, 134), (1256, 88, 205), (1348, 62, 158),
                             (1414, 104, 238), (1522, 58, 170), (1584, 76, 118)):
        draw.rectangle((x, 1838 - height, x + width, 1838), fill=TEAL_DD, outline=INK, width=10)
        for wx in range(x + 20, x + width - 10, 28):
            for wy in range(1838 - height + 28, 1808, 46):
                draw.rectangle((wx, wy, wx + 9, wy + 15), fill=GOLD)
    draw.rectangle((1458, 1522, 1500, 1602), fill=TEAL_DD, outline=INK, width=10)
    draw.line(((1479, 1522), (1508, 1478)), fill=GOLD, width=7)
    draw.ellipse((1494, 1464, 1522, 1492), fill=ORANGE, outline=INK, width=5)
    polygon(draw, ((360, 1844), (1664, 1844), (1664, 1770), (1480, 1738), (1300, 1762),
                   (1110, 1734), (908, 1770), (706, 1728), (540, 1782)), TEAL_DD, INK, 16)
    draw.line(((410, 1782), (1612, 1782)), fill=GOLD, width=7)
    return clipped(scene, foreground, inner_mask)


def dashes(draw, radius, count, length, width):
    for index in range(count):
        start = index * 360 / count
        draw.arc((C - radius, C - radius, C + radius, C + radius),
                 start=start, end=start + length, fill=CREAM, width=width)


def make_patch(scene, inner_mask):
    patch = blank()
    draw = ImageDraw.Draw(patch)
    draw.ellipse((C - R_PATCH, C - R_PATCH, C + R_PATCH, C + R_PATCH), fill=RUST, outline=INK, width=18)
    draw.ellipse((C - R_FIELD, C - R_FIELD, C + R_FIELD, C + R_FIELD), fill=FIELD, outline=INK, width=24)
    patch = clipped(patch, scene, inner_mask)
    draw = ImageDraw.Draw(patch)
    draw.ellipse((C - R_FIELD - 5, C - R_FIELD - 5, C + R_FIELD + 5, C + R_FIELD + 5), outline=INK, width=36)
    ring_box = (C - R_FIELD + 7, C - R_FIELD + 7, C + R_FIELD - 7, C + R_FIELD - 7)
    draw.ellipse(ring_box, outline=GOLD, width=20)
    shade = blank()
    ImageDraw.Draw(shade).ellipse(
        (C - R_FIELD + 22, C - R_FIELD + 22, C + R_FIELD - 22, C + R_FIELD - 22),
        outline=(0, 5, 12, 150), width=30,
    )
    patch.alpha_composite(shade.filter(ImageFilter.GaussianBlur(22)))
    draw = ImageDraw.Draw(patch)
    draw.arc(ring_box, start=198, end=252, fill=CREAM_HI + (170,), width=5)
    draw.arc(ring_box, start=18, end=64, fill=CREAM_SH + (110,), width=4)
    dashes(draw, 850, 70, 2.15, 11)
    draw.ellipse((C - 870, C - 870, C + 870, C + 870), outline=(102, 44, 32, 130), width=4)
    top = arc_text("NIGHT SHIFT OPERATOR", font(91), 724, -90, 116, True)
    bottom = arc_text("AUTONOMOUS UNIT  -  EST 2087", font(68), 727, 90, 111, False)
    patch.alpha_composite(top)
    patch.alpha_composite(bottom)
    draw = ImageDraw.Draw(patch)
    for x in (C - 738, C + 738):
        star(draw, x, C, 31, GOLD, INK, 7)
    return patch


def save_entry(image):
    output = image.convert("RGB")
    candidates = []
    try:
        os.makedirs("/output", exist_ok=True)
        candidates.append("/output/entry.png")
    except OSError:
        pass
    candidates.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png"))
    for path in candidates:
        try:
            output.save(path, "PNG", optimize=True, compress_level=9)
            if os.path.getsize(path) > 1024 * 1024:
                reduced = output.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
                reduced.save(path, "PNG", optimize=True, compress_level=9)
            return path
        except OSError:
            continue
    raise OSError("No writable output path")


def main():
    base = background()
    inner_mask = circle_mask(R_FIELD)
    scene = blank()
    draw = ImageDraw.Draw(scene)
    rng = random.Random(SEED + 31)
    for _ in range(84):
        radius = rng.uniform(20, 748)
        angle = rng.uniform(0, math.tau)
        x, y = C + math.cos(angle) * radius, C + math.sin(angle) * radius
        dot = rng.uniform(2.0, 5.5)
        draw.ellipse((x - dot, y - dot, x + dot, y + dot), fill=CREAM + (rng.randint(110, 220),))
    paint_moon(scene)
    paint_planet(scene)
    paint_orbit(scene)
    paint_robot(scene)
    draw = ImageDraw.Draw(scene)
    star(draw, 1372, 838, 27, GOLD, INK, 6)
    star(draw, 1282, 1218, 17, CREAM, INK, 4)
    scene = paint_foreground(scene, inner_mask)
    patch = make_patch(scene, inner_mask)
    final = Image.alpha_composite(base, patch)
    final = Image.alpha_composite(final, grain(SEED + 101))
    final = final.convert("RGB").resize((OUT, OUT), Image.Resampling.LANCZOS)
    save_entry(final)


if __name__ == "__main__":
    main()
