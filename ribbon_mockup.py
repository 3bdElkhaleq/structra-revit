# -*- coding: utf-8 -*-
"""يرسم صورة الريبون المحدثة (٧ بانلز بترتيب الشغل)."""
from PIL import Image, ImageDraw, ImageFont

AR = "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"
ARB = "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"
EN = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
ENB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

W, H = 1960, 1080
BG = (246, 247, 248)
PANEL_BG = (255, 255, 255)
LINE = (222, 226, 230)
TEXT = (33, 37, 41)
MUTED = (108, 117, 125)
GREEN = (15, 123, 108)
GREEN_L = (232, 245, 242)

f_ar = ImageFont.truetype(AR, 19)
f_ar_b = ImageFont.truetype(ARB, 19)
f_ar_s = ImageFont.truetype(AR, 18)
f_en = ImageFont.truetype(EN, 14)
f_en_b = ImageFont.truetype(ENB, 15)
f_panel = ImageFont.truetype(ARB, 19)
f_tab = ImageFont.truetype(ARB, 20)

def has_ar(t):
    return any(u"\u0600" <= ch <= u"\u06FF" for ch in t)


def draw_center(draw, cx, y, txt, font, fill):
    """يرسم نص في المنتصف بالاتجاه الصح (عربي rtl / لاتيني ltr)."""
    if has_ar(txt):
        tw = draw.textlength(txt, font=font, direction="rtl", language="ar")
        draw.text((cx - tw / 2.0, y), txt, font=font, fill=fill,
                  direction="rtl", language="ar")
    else:
        lat = f_en_b if font in (f_ar_b, f_panel, f_ar) else font
        tw = draw.textlength(txt, font=lat)
        draw.text((cx - tw / 2.0, y), txt, font=lat, fill=fill)


def wrap_ar(txt, maxw):
    """يقسّم النص العربي على سطرين لو أطول من الخانة."""
    words = txt.split()
    if len(words) <= 1:
        return [txt]
    a = " ".join(words[:len(words) // 2])
    b = " ".join(words[len(words) // 2:])
    return [a, b] if b else [a]


img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)

def rtl(draw, xy, txt, font, fill):
    draw.text(xy, txt, font=font, fill=fill, direction="rtl", language="ar")

def ltr(draw, xy, txt, font, fill):
    draw.text(xy, txt, font=font, fill=fill, direction="ltr")

# ---- شريط العنوان
d.rectangle([0, 0, W, 34], fill=(255, 255, 255))
d.line([0, 34, W, 34], fill=LINE)
ltr(d, (16, 9), "Autodesk Revit 2023   ·   SAMPLE-RVT.rvt", f_en, MUTED)
d.rounded_rectangle([W - 150, 6, W - 16, 30], 6, fill=GREEN)
ltr(d, (W - 138, 9), "STRUCTRA", f_en_b, (255, 255, 255))

# ---- التابات (من اليمين)
tabs = [u"STRUCTRA", u"إنشائي", u"معماري", u"ملف"]
x = W - 20
for i, t in enumerate(tabs):
    w = 150 if i == 0 else 110
    box = [x - w, 40, x, 78]
    if i == 0:
        d.rectangle(box, fill=PANEL_BG)
        d.line([box[0], 78, box[2], 78], fill=PANEL_BG, width=2)
        draw_center(d, x - w / 2.0, 46, t, f_en_b, GREEN)
    else:
        draw_center(d, x - w / 2.0, 46, t, f_tab, MUTED)
    x -= w + 6
d.line([0, 78, W, 78], fill=LINE)

# ---- البانلز
PANELS = [
    (u"نمذجة", [
        (u"حوائط", "Walls", "wall"), (u"فتحات", "Openings", "opening"),
        (u"شبابيك", "Windows", "window"), (u"تشطيبات", "Finishes", "finish"),
        (u"من المحاور", "From Grids", "grid"), ]),
    (u"حصر", [
        (u"مساحات", "Areas", "area"), (u"بلاط", "Tiles", "tile"),
        (u"محارة ودهان", "Plaster", "paint"), (u"الجداول", "Schedules", "table"),
        (u"استيراد", "Import", "import"), ]),
    (u"شوب", [
        (u"BBS", "Bar Bending", "bbs"), (u"خطة القص", "Cutting Plan", "cut"),
        (u"التفاصيل", "Details", "detail"), (u"BBS تصنيع", "Fabrication", "fab"),
        (u"التسليح", "Reinforcement", "rebar"), ]),
    (u"فلوس", [
        (u"المستخلص", "Certificate", "cert"), (u"تعاقدي ومنفذ", "Contract / Exec", "exec"),
        (u"مقاول باطن", "Subcontractor", "sub"), (u"مستوى الشركة", "Company", "company"), ]),
    (u"مستندات", [
        (u"IR", "Inspection", "doc"), (u"اعتماد مواد", "Material", "doc"),
        (u"RFI", "RFI", "doc"), (u"تقارير", "Reports", "doc"),
        (u"المراجعات", "Revisions", "rev"), ]),
    (u"BIM", [
        (u"IFC", "IFC Data", "ifc"), (u"زمن وتكلفة", "4D / 5D", "time"),
        (u"BCF", "BCF", "bcf"), ]),
    (u"مخصوص", [
        (u"مخصوص", "Custom", "custom"), ]),
]

BTN_W, BTN_H, GAP = 150, 128, 8
ROWS = [
    [u"نمذجة", u"حصر"],
    [u"شوب", u"فلوس"],
    [u"مستندات", u"BIM", u"مخصوص"],
]
PANEL_BY_NAME = dict((t, b) for t, b in PANELS)

row_top = 92
for row in ROWS:
    x = W - 18
    max_h = 0
    for title in row:
        buttons = PANEL_BY_NAME[title]
        pw = len(buttons) * (BTN_W + GAP) + 18
        left = x - pw
        top = row_top
        bottom = top + 230
        d.rounded_rectangle([left, top, x, bottom], 8, fill=PANEL_BG, outline=LINE)
        bx = x - 12
        for ar, en, icon in buttons:
            cell = [bx - BTN_W, top + 12, bx, top + 12 + BTN_H]
            d.rounded_rectangle(cell, 7, fill=(250, 251, 252), outline=(235, 238, 241))
            cx = (cell[0] + cell[2]) // 2
            iy = cell[1] + 12
            d.rounded_rectangle([cx - 24, iy, cx + 24, iy + 44], 7, fill=GREEN_L,
                                outline=(190, 225, 218))
            col = GREEN
            if icon in ("wall", "grid"):
                for k in range(3):
                    d.line([cx - 15, iy + 12 + k * 10, cx + 15, iy + 12 + k * 10], fill=col, width=2)
                d.line([cx - 6, iy + 6, cx - 6, iy + 38], fill=col, width=2)
                d.line([cx + 8, iy + 6, cx + 8, iy + 38], fill=col, width=2)
            elif icon == "opening":
                d.rectangle([cx - 14, iy + 10, cx + 14, iy + 34], outline=col, width=2)
                d.rectangle([cx - 6, iy + 17, cx + 6, iy + 34], fill=col)
            elif icon == "window":
                d.rectangle([cx - 16, iy + 12, cx + 16, iy + 32], outline=col, width=2)
                d.line([cx, iy + 12, cx, iy + 32], fill=col, width=2)
            elif icon == "finish":
                d.rectangle([cx - 16, iy + 12, cx + 16, iy + 32], outline=col, width=2)
                for k in range(4):
                    d.line([cx - 12 + k * 8, iy + 14, cx - 12 + k * 8, iy + 30], fill=col, width=1)
            elif icon == "area":
                d.rectangle([cx - 15, iy + 10, cx + 15, iy + 34], outline=col, width=2)
                d.line([cx - 15, iy + 34, cx + 15, iy + 10], fill=col, width=1)
            elif icon == "tile":
                for r in range(2):
                    for c in range(2):
                        d.rectangle([cx - 15 + c * 16, iy + 11 + r * 12,
                                     cx - 2 + c * 16, iy + 21 + r * 12], outline=col, width=2)
            elif icon == "paint":
                d.line([cx - 12, iy + 34, cx + 12, iy + 12], fill=col, width=3)
                d.ellipse([cx + 6, iy + 8, cx + 18, iy + 20], outline=col, width=2)
            elif icon == "table":
                for k in range(3):
                    d.line([cx - 16, iy + 14 + k * 9, cx + 16, iy + 14 + k * 9], fill=col, width=2)
                d.line([cx - 16, iy + 11, cx - 16, iy + 35], fill=col, width=2)
                d.line([cx + 16, iy + 11, cx + 16, iy + 35], fill=col, width=2)
            elif icon == "import":
                d.line([cx, iy + 10, cx, iy + 30], fill=col, width=3)
                d.polygon([(cx - 7, iy + 26), (cx + 7, iy + 26), (cx, iy + 36)], fill=col)
                d.line([cx - 14, iy + 40, cx + 14, iy + 40], fill=col, width=3)
            elif icon == "bbs":
                for k in range(4):
                    d.line([cx - 16, iy + 11 + k * 8, cx + 16, iy + 11 + k * 8], fill=col, width=1)
                d.line([cx - 8, iy + 9, cx - 8, iy + 39], fill=col, width=2)
                d.line([cx + 6, iy + 9, cx + 6, iy + 39], fill=col, width=2)
            elif icon == "cut":
                d.line([cx - 16, iy + 22, cx + 16, iy + 22], fill=col, width=3)
                d.line([cx - 4, iy + 12, cx - 4, iy + 32], fill=col, width=2)
                d.line([cx + 10, iy + 12, cx + 10, iy + 32], fill=col, width=2)
            elif icon == "detail":
                d.rectangle([cx - 15, iy + 11, cx + 15, iy + 33], outline=col, width=2)
                d.line([cx - 15, iy + 33, cx + 15, iy + 11], fill=col, width=2)
            elif icon == "fab":
                d.rectangle([cx - 15, iy + 11, cx + 15, iy + 33], outline=col, width=2)
                d.line([cx - 9, iy + 11, cx - 9, iy + 33], fill=col, width=2)
                d.line([cx + 9, iy + 11, cx + 9, iy + 33], fill=col, width=2)
            elif icon == "rebar":
                for k in range(3):
                    d.line([cx - 16, iy + 13 + k * 8, cx + 16, iy + 13 + k * 8], fill=col, width=2)
            elif icon == "cert":
                d.rectangle([cx - 14, iy + 10, cx + 14, iy + 34], outline=col, width=2)
                d.line([cx - 9, iy + 18, cx + 9, iy + 18], fill=col, width=1)
                d.line([cx - 9, iy + 24, cx + 9, iy + 24], fill=col, width=1)
                d.line([cx - 9, iy + 30, cx + 4, iy + 30], fill=col, width=1)
            elif icon == "exec":
                d.rectangle([cx - 16, iy + 12, cx + 16, iy + 20], outline=col, width=2)
                d.rectangle([cx - 16, iy + 26, cx + 16, iy + 34], outline=col, width=2)
            elif icon == "sub":
                d.ellipse([cx - 10, iy + 9, cx + 10, iy + 25], outline=col, width=2)
                d.arc([cx - 16, iy + 22, cx + 16, iy + 42], 180, 360, fill=col, width=2)
            elif icon == "company":
                d.rectangle([cx - 16, iy + 14, cx - 2, iy + 36], outline=col, width=2)
                d.rectangle([cx + 2, iy + 9, cx + 16, iy + 36], outline=col, width=2)
            elif icon == "doc":
                d.rectangle([cx - 12, iy + 9, cx + 12, iy + 36], outline=col, width=2)
                for k in range(3):
                    d.line([cx - 7, iy + 17 + k * 7, cx + 7, iy + 17 + k * 7], fill=col, width=1)
            elif icon == "rev":
                d.arc([cx - 14, iy + 10, cx + 14, iy + 36], 30, 300, fill=col, width=3)
            elif icon == "ifc":
                d.polygon([(cx, iy + 9), (cx + 16, iy + 18), (cx, iy + 27), (cx - 16, iy + 18)],
                          outline=col, width=2)
                d.line([cx, iy + 27, cx, iy + 38], fill=col, width=2)
            elif icon == "time":
                d.ellipse([cx - 14, iy + 10, cx + 14, iy + 38], outline=col, width=2)
                d.line([cx, iy + 24, cx, iy + 15], fill=col, width=2)
                d.line([cx, iy + 24, cx + 8, iy + 24], fill=col, width=2)
            elif icon == "bcf":
                d.rectangle([cx - 15, iy + 12, cx + 15, iy + 34], outline=col, width=2)
                d.line([cx - 8, iy + 20, cx + 8, iy + 20], fill=col, width=2)
                d.line([cx - 8, iy + 27, cx + 3, iy + 27], fill=col, width=2)
            elif icon == "custom":
                d.line([cx - 12, iy + 16, cx + 4, iy + 26], fill=col, width=2)
                d.line([cx - 12, iy + 36, cx + 4, iy + 26], fill=col, width=2)
                d.line([cx + 10, iy + 14, cx + 10, iy + 38], fill=col, width=2)
            ty = cell[1] + 66
            lines = wrap_ar(ar, BTN_W - 10)
            for li, ln in enumerate(lines[:2]):
                draw_center(d, cx, ty + li * 24, ln, f_ar_b, TEXT)
            ew = d.textlength(en, font=f_en)
            ltr(d, (cx - ew / 2, ty + 30 + 22 * (len(lines[:2]) - 1)), en, f_en, MUTED)
            bx -= BTN_W + GAP
        draw_center(d, (left + x) / 2.0, bottom - 34, title, f_ar_b, GREEN)
        x = left - 12
        if x > 40 and title != row[-1]:
            d.line([x + 6, top + 12, x + 6, bottom - 12], fill=LINE)
    row_top += 250

# ---- شريط الحالة
d.rectangle([0, H - 34, W, H], fill=(255, 255, 255))
d.line([0, H - 34, W, H - 34], fill=LINE)
ltr(d, (16, H - 26), "STRUCTRA v2.0   ·   Revit 2023   ·   7 panels   ·   52 buttons", f_en, MUTED)
draw_center(d, W - 90, H - 27, u"الوحدات: متر / سم", f_ar_s, MUTED)

img.save("/downloads/STRUCTRA_ribbon_v2.png")
print("saved", img.size)
