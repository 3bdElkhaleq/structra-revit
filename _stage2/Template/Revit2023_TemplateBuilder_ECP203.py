# -*- coding: utf-8 -*-
# ============================================================================
#  باني قالب ريفيت 2023  -  نسخة الكود المصري  (ECP 203)
#  Revit 2023 Template Builder - Egyptian Code Edition
# ----------------------------------------------------------------------------
#  التشغيل (3 خطوات):
#    1) افتح مشروع ريفيت 2023 -> Manage > Dynamo > New
#    2) اسحب نود Python Script، الزق الكود كله جواه، وخلي الـ Engine
#       = IronPython2 (أو CPython3، الاتنين مدعومين)
#    3) دوس Run، وبعد ما يخلص: File > Save As > Template (.rte)
#
#  اللي بيعمله جوه المشروع المفتوح:
#    1) بارامترات مشتركة على العناصر: رتبة الخرسانة / رتبة الحديد / الغطاء /
#       درجة التعرض / الكود المرجعي / علامة السيخ / البند
#    2) جداول كميات: خرسانة (حسب الرتبة) / شدة / حديد BBS / وزن الحديد / ملخص بنود
#    3) جداول فحص: عناصر بدون رتبة / غطاء أقل من الحد الأدنى
#    4) لوحة مراجع جوه المشروع: جداول الكود المصري (رتب خرسانة وحديد، أقطار
#       السوق، الغطاء، نسب التسليح والتباعد، الانحناءات والتراكب) + المقاسات
#    5) قوالب مساقط: مسقط إنشائي / قطاع / تفصيلة (مقياس + سماكات + طباعة أسود)
#    6) وحدات المشروع + أسماء المناسيب والمحاور بالعربي + لوحات A1/A3
#
# ----------------------------------------------------------------------------
#  توثيق المصادر - كل قيمة في الملف ده متأشّرة بمصدرها:
#    [G]  دليل التفاصيل الإنشائية - الملحق الثاني للكود 203 (سكانر، قراءة بصرية)
#    [E]  الترجمة الإنجليزية غير الرسمية للكود ECP 203-2007 (منشورة)
#    [X]  مرجع هندسي خارجي (كتب/أبحاث/مواقع) - مش نص الكود
#    [P]  عرف المكتب الفني المصري - مش بند كود
#    [U]  غير مؤكد - القيمة ناقصة أو غير مقروءة ومحتاجة نص الكود
#
#  مهم: نسخة الكود الرسمية مش متاحة معانا، فمفيش أي قيمة هنا متأشّرة
#  "نص كود رسمي". اللي متأشّر [E] ترجمة منشورة للنص، والباقي مراجع خارجية
#  أو عرف سوق. أي قيمة [U] مكتوبة كـ"غير مؤكدة" ومش بتتقدم كأنها بند كود.
# ============================================================================

import clr
clr.AddReference('RevitAPI')
clr.AddReference('RevitServices')

import os
import math
import Autodesk.Revit.DB          # عشان نقدر نوصل لأي كلاس موجود في 2023 بـ getattr
from Autodesk.Revit.DB import *

from RevitServices.Persistence import DocumentManager
from RevitServices.Transactions import TransactionManager

doc = DocumentManager.Instance.CurrentDBDocument

VERSION = u"ECP203 - v1.0"


# ============================================================================
#  1) الإعدادات - كل اللي تحت ده تقدر تغيّره من غير ما تلمس باقي الكود
# ============================================================================
CONFIG = {
    # ---- أسماء الجداول - لو غيّرت الاسم هنا، السكريبت هيعتبره جدول جديد
    "name_concrete": u"QTO - خرسانة (الحجم)",
    "name_shutter":  u"QTO - شدة (المساحة)",
    "name_rebar":    u"BBS - جدول حديد التسليح",
    "name_rebar_wt": u"QTO - حديد (الوزن)",
    "name_summary":  u"QTO - ملخص بنود",
    "name_check_grade": u"فحص - عناصر بدون رتبة خرسانة",
    "name_check_cover": u"فحص - غطاء أقل من الحد الأدنى",

    # ---- أسماء قوالب المساقط
    "tpl_plan":    u"SHOP - مسقط إنشائي",
    "tpl_section": u"SHOP - قطاع",
    "tpl_detail":  u"SHOP - تفصيلة",

    # ---- المقاييس (Revit scale = 1:القيمة) - عرف المكاتب المصرية
    "scale_plan": 50,
    "scale_section": 50,
    "scale_detail": 10,

    # ---- وحدات الطول: "mm" (الافتراضي) أو "cm" أو "m"
    "length_unit": "mm",

    # ---- الحد الأدنى للغطاء في جدول الفحص (مم).
    # 20 = أقل غطاء في جدول (13-4) للتعرض الأول والخرسانة أكبر من 25.
    # لو المشروع في بيئة أشد (تعرض ثاني/ثالث/رابع) غيّرها لـ 25/30/40.
    "cover_min_check": 20,

    # ---- خطوات اختيارية (اقفلها بـ False لو مش عايزها)
    "add_ecp_parameters": True,   # البارامترات المشتركة
    "add_ecp_notes_view": True,   # لوحة جداول الكود
    "create_sheets": True,        # لوحات A1/A3
    "rename_levels": True,
    "rename_grids": True,
    "update_existing": True,      # لو الجدول موجود، يضيف الأعمدة الناقصة بدل ما يتخطاه
    "black_print": True,

    # ---- كلمات البحث عن اسم مادة الخرسانة / الشدة / الحديد في الموديل
    "kw_concrete": [u"خرسانة", u"خرسانه", u"concrete"],
    "kw_shutter":  [u"شدة", u"شدات", u"formwork", u"shuttering"],
    "kw_rebar":    [u"حديد", u"تسليح", u"rebar", u"reinforcement", u"steel"],
}


# ============================================================================
#  2) بيانات الكود المصري ECP 203
#     كل سطر جنبه تأشيرة المصدر. التفاصيل الكاملة في source_ledger() تحت.
# ============================================================================
SRC = {
    "G": u"[G] دليل التفاصيل الإنشائية (ملحق 2 للكود 203) - قراءة بصرية من السكانر",
    "E": u"[E] الترجمة الإنجليزية غير الرسمية للكود ECP 203-2007 (بند)",
    "X": u"[X] مرجع هندسي خارجي - مش نص الكود",
    "P": u"[P] عرف المكتب الفني المصري - مش بند كود",
    "U": u"[U] غير مؤكد - محتاج نص الكود",
}

# ---- معاملات الكود العامة ------------------------------------------------
ECP_FACTORS = {
    "gamma_c": {"v": 1.50, "src": "E", "ref": u"γc = 1.5 (معامل أمان الخرسانة)"},
    "gamma_s": {"v": 1.15, "src": "E", "ref": u"γs = 1.15 (معامل أمان الصلب)"},
    "fcd_k":   {"v": 0.67, "src": "E", "ref": u"fcd = 0.67 x fcu / γc"},
    "ecu":     {"v": 0.003, "src": "E", "ref": u"أقصى انفعال للخرسانة 0.003"},
    "steel_density": {"v": 7850.0, "src": "P", "ref": u"كثافة الصلب 7850 كجم/م3"},
    "concrete_density": {"v": 2500.0, "src": "P", "ref": u"كثافة الخرسانة المسلحة 2500 كجم/م3"},
}

# ---- رتب الخرسانة المستخدمة في مصر --------------------------------------
# fcu بالميجاباسكال (نيوتن/مم2). 250 كجم/سم2 = 25 ميجاباسكال.
CONCRETE_GRADES = [
    {"key": u"200", "name": u"خرسانة 200", "kgcm2": 200, "fcu": 20.0,
     "use": u"نادر في مصر - خرسانة عادية/نظافة", "src": "X"},
    {"key": u"250", "name": u"خرسانة 250", "kgcm2": 250, "fcu": 25.0,
     "use": u"الأكثر استخداماً - بلاطات وكمرات", "src": "P"},
    {"key": u"300", "name": u"خرسانة 300", "kgcm2": 300, "fcu": 30.0,
     "use": u"أعمدة وقواعد", "src": "P"},
    {"key": u"350", "name": u"خرسانة 350", "kgcm2": 350, "fcu": 35.0,
     "use": u"عناصر محملة وأدوار متكررة", "src": "P"},
    {"key": u"400", "name": u"خرسانة 400", "kgcm2": 400, "fcu": 40.0,
     "use": u"خرسانة عالية المقاومة", "src": "P"},
    {"key": u"450", "name": u"خرسانة 450", "kgcm2": 450, "fcu": 45.0,
     "use": u"نادر - مشاريع خاصة", "src": "X"},
]

# ---- رتب حديد التسليح ---------------------------------------------------
# fy بالميجاباسكال. الأسعار/الرتب السوقية متغيرة، واللي مكتوب هنا أسماء
# الرتب في المواصفة المصرية 262 مش أسعار.
STEEL_GRADES = [
    {"key": u"240", "name": u"B240D-P", "ar": u"حديد مطاوع 37",
     "fy": 240.0, "fy_range": u"240", "std": u"ES 262-1/2023",
     "note": u"مطاوع - استخدام محدود في الهياكل", "src": "X"},
    {"key": u"360", "name": u"B360D-R", "ar": u"حديد 52",
     "fy": 360.0, "fy_range": u"360", "std": u"ES 262-2 (الرتبة القديمة)",
     "note": u"رتبة الكود 360/520 - السوق اتجه لـ 400/420/500", "src": "E"},
    {"key": u"400", "name": u"B400D-R", "ar": u"حديد 40",
     "fy": 400.0, "fy_range": u"400-520", "std": u"ES 262-2/2021",
     "note": u"", "src": "X"},
    {"key": u"420", "name": u"B420DWR", "ar": u"حديد 42",
     "fy": 420.0, "fy_range": u"420-546", "std": u"ES 262-2/2021",
     "note": u"", "src": "X"},
    {"key": u"450", "name": u"B450CWR", "ar": u"حديد 45",
     "fy": 450.0, "fy_range": u"450-562", "std": u"ES 262-2/2021",
     "note": u"", "src": "X"},
    {"key": u"500", "name": u"B500DWR", "ar": u"حديد 500",
     "fy": 500.0, "fy_range": u"500-650", "std": u"ES 262-2/2021",
     "note": u"الأكثر إنتاجاً في السوق المصري", "src": "X"},
]

# fy اللي بيتصمم بيه: الكود بيحدد سقف لقيمة fy في التصميم.
FY_DESIGN_CAP = {"v": 400.0, "src": "E",
                 "ref": u"ECP 203-2007 بند 4-1-2-4: fy في التصميم ≤ 400 ن/مم2 (تحديث 2017 رفعها لـ 420)"}

# ---- أقطار الحديد المتاحة في السوق المصري -------------------------------
# المساحة محسوبة من القطر، ووزن المتر من مواصفات المنتج (عز للصلب).
BAR_SIZES = [
    {"dia": 6,  "kg_m": 0.222, "note": u"سلك ملفوف - شبك وكانات", "src": "X"},
    {"dia": 8,  "kg_m": 0.395, "note": u"", "src": "X"},
    {"dia": 10, "kg_m": 0.617, "note": u"", "src": "X"},
    {"dia": 12, "kg_m": 0.888, "note": u"", "src": "X"},
    {"dia": 14, "kg_m": 1.210, "note": u"", "src": "X"},
    {"dia": 16, "kg_m": 1.580, "note": u"", "src": "X"},
    {"dia": 18, "kg_m": 2.000, "note": u"", "src": "X"},
    {"dia": 20, "kg_m": 2.470, "note": u"", "src": "X"},
    {"dia": 22, "kg_m": 2.980, "note": u"", "src": "X"},
    {"dia": 25, "kg_m": 3.850, "note": u"", "src": "X"},
    {"dia": 28, "kg_m": 4.840, "note": u"", "src": "X"},
    {"dia": 32, "kg_m": 6.310, "note": u"", "src": "X"},
    {"dia": 40, "kg_m": 9.860, "note": u"طلبيات خاصة", "src": "X"},
]
BAR_STOCK_LENGTH = {"v": 12.0, "src": "X",
                    "ref": u"طول السيخ القياسي في السوق المصري 12 م (6-24 م بالطلب)"}

# ---- الغطاء الخرساني ----------------------------------------------------
# جدول (13-4) في دليل التفاصيل: الغطاء الاسمي حسب قسم التعرض ورتبة الخرسانة
COVER_EXPOSURE = [
    {"cls": u"الأول",   "en": "I",   "le25": 25, "gt25": 20,
     "desc": u"منشآت محمية من الجو - داخل المباني"},
    {"cls": u"الثاني",  "en": "II",  "le25": 30, "gt25": 25,
     "desc": u"معرضة للجو العادي - واجهات وبلاطات مكشوفة"},
    {"cls": u"الثالث",  "en": "III", "le25": 35, "gt25": 30,
     "desc": u"معرضة لمياه أو تربة - أساسات ومواسير"},
    {"cls": u"الرابع",  "en": "IV",  "le25": 45, "gt25": 40,
     "desc": u"معرضة لمياه بحرية أو كيماويات"},
]
COVER_RULE_MIN_BAR = {"v": True, "src": "G",
                      "ref": u"الغطاء لا يقل بأي حال عن قطر أكبر سيخ (جدول 13-4)"}

# غطاء مقاومة الحريق للأعمدة: 0.5 / 1 / 1.5 / 2 / 3 / 4 ساعة
COVER_FIRE_COLUMN = {"cover": [20, 20, 20, 25, 25, 25],
                     "min_dim": [200, 200, 250, 300, 400, 450],
                     "src": "G", "ref": u"جدول (13-2) - ص.76"}

# غطاء العرف المصري في الرسومات التنفيذية (مش بند كود)
COVER_PRACTICE = {
    "slab": 20, "beam": 25, "column": 25, "foundation": 50, "blinding": 75,
    "src": "P", "ref": u"عرف المكاتب المصرية في الرسومات - لازم يتطابق مع جدول التعرض",
}

# ---- نسب التسليح الدنيا والتباعد ----------------------------------------
# نسب البلاطات والكمرات حسب رتبة الصلب (% من مساحة المقطع)
MIN_RATIO_BY_GRADE = [
    {"fy": 240, "pct": 0.250, "src": "G", "ref": u"جدول (5-2) و(9-1) - صلب 240/350"},
    {"fy": 360, "pct": 0.167, "src": "G", "ref": u"جدول (5-2) و(9-1) - صلب 360/520"},
    {"fy": 400, "pct": 0.150, "src": "G", "ref": u"جدول (5-2) و(9-1) - صلب 400/600"},
]

LIMITS = {
    # البلاطات
    "slab_asmin_formula": {"v": u"max(0.6/fy x b x d , 0.0015 x b x t)",
                           "src": "E", "ref": u"بند 6-2-1-2-3"},
    "slab_spacing_max": {"v": 200, "src": "E", "ref": u"بند 6-2-1-2-3 - أقصى مسافة للحديد الرئيسي (مم)"},
    "slab_dist_ratio": {"v": 0.20, "src": "E", "ref": u"حديد التوزيع ≥ 20% من الرئيسي"},
    "slab_dist_min_per_m": {"v": 4, "src": "E", "ref": u"أقل عدد أسياخ توزيع في المتر"},
    "slab_two_way_secondary": {"v": 0.25, "src": "E", "ref": u"الاتجاه الثانوي ≥ 25% من الرئيسي"},
    "slab_two_way_min_per_m": {"v": 5, "src": "E", "ref": u"≥ 5 أسياخ في المتر"},
    "slab_min_bar_straight": {"v": 6, "src": "E", "ref": u"أقل قطر للحديد الرئيسي المستقيم"},
    "slab_min_bar_bent": {"v": 8, "src": "E", "ref": u"أقل قطر للحديد المكسح"},
    "slab_top_mesh_over": {"v": 160, "src": "E", "ref": u"شبكة علوية إلزامية للبلاطات أسمك من 160 مم"},
    "slab_top_mesh_ratio": {"v": 0.20, "src": "E", "ref": u"الشبكة العلوية ≥ 20% من الرئيسي"},
    "slab_min_thickness": {"v": 80, "src": "X", "ref": u"أقل سمك بلاطة (أحمال استاتيكية)"},
    "slab_min_thickness_dyn": {"v": 120, "src": "X", "ref": u"أقل سمك بلاطة (أحمال ديناميكية/سيارات)"},
    # الكمرات
    "beam_asmin_formula": {"v": u"least(1.1/fy , 1.3 x As,req/(b x d))",
                           "src": "G", "ref": u"بند 9-4 - دليل التفاصيل"},
    "beam_clear_spacing_max": {"v": 250, "src": "X", "ref": u"أقصى مسافة خالصة بين الأسياخ في الطبقة (مم)"},
    "beam_clear_spacing_min": {"v": 25, "src": "X", "ref": u"أقل مسافة خالصة: 25 مم أو قطر أكبر سيخ"},
    "beam_top_min_of_main": {"v": 0.10, "src": "G", "ref": u"حديد الضغط ≥ 10% من حديد الشد الرئيسي (بند 9-4-5)"},
    "beam_side_bars_depth": {"v": 700, "src": "U", "ref": u"أسياخ انكماش جانبية للكمرات الأعمق من 700 مم - النسبة غير مقروءة في السكانر"},
    # الأعمدة
    "col_min_pct_required": {"v": 0.80, "src": "E", "ref": u"بند 6-4-7: ≥ 0.80% من مساحة المقطع المطلوب"},
    "col_min_pct_actual": {"v": 0.60, "src": "E", "ref": u"بند 6-4-7: ≥ 0.60% من مساحة المقطع الفعلي"},
    "col_max_pct_interior": {"v": 4.0, "src": "E", "ref": u"أقصى نسبة - عمود وسطي"},
    "col_max_pct_edge": {"v": 5.0, "src": "E", "ref": u"أقصى نسبة - عمود طرفي"},
    "col_max_pct_corner": {"v": 6.0, "src": "E", "ref": u"أقصى نسبة - عمود ركن"},
    "col_max_pct_lap": {"v": 8.0, "src": "E", "ref": u"أقصى نسبة عند التراكب"},
    "col_min_bar": {"v": 12, "src": "E", "ref": u"أقل قطر للحديد الطولي (مم)"},
    "col_min_side": {"v": 200, "src": "E", "ref": u"أقل بعد لمقطع العمود (مم)"},
    "col_corner_only_max_side": {"v": 300, "src": "G", "ref": u"أكبر بعد بأسياخ أركان فقط (مم)"},
    "col_side_bar_max": {"v": 250, "src": "G", "ref": u"أقصى مسافة لأسياخ وسط الضلع (مم)"},
    "col_tie_spacing": {"v": 200, "src": "E", "ref": u"كانات: ≤ 15 قطر أصغر سيخ و≤ الضلع الأصغر و≤ 200 مم"},
    "col_tie_min_dia": {"v": 8, "src": "E", "ref": u"أقل قطر كانة 8 مم أو ربع أكبر سيخ"},
    "col_tie_volume": {"v": 0.25, "src": "E", "ref": u"أقل حجم كانات 0.25% من حجم الخرسانة"},
    "col_spiral_pitch": {"v": u"30 - 80", "src": "G", "ref": u"خطوة الكانة الحلزونية (مم)"},
    # الحوائط
    "wall_min_pct": {"v": 0.50, "src": "E", "ref": u"بند 6-5-2-2: حديد رأسي ≥ 0.5% من المقطع المطلوب"},
    "wall_max_pct": {"v": 4.0, "src": "E", "ref": u"أقصى نسبة 4% من المقطع الفعلي"},
    "wall_min_bar": {"v": 10, "src": "E", "ref": u"أقل قطر سيخ في الحوائط (مم)"},
    "wall_spacing_max": {"v": 250, "src": "E", "ref": u"أقصى مسافة بين الأسياخ في الحوائط (مم)"},
}

# ---- الانحناءات والجنشات ------------------------------------------------
BENDS = {
    "inner_dia_mild": {"v": 4.0, "src": "G", "ref": u"بند 3-3: قطر الانحناء الداخلي = 4 أقطار (صلب مطاوع)"},
    "inner_dia_high_le25": {"v": 6.0, "src": "G", "ref": u"بند 3-3: 6 أقطار (عالي المقاومة حتى 25 مم)"},
    "inner_dia_high_gt25": {"v": 8.0, "src": "G", "ref": u"بند 3-3: 8 أقطار (عالي المقاومة أكبر من 25 مم)"},
    "hook_extra_length": {"v": None, "src": "U",
                          "ref": u"جدول (2-3) الطول المضاف للجنش - أرقامه غير مقروءة في السكانر"},
}

# ---- التراكب ------------------------------------------------------------
LAPS = {
    "ribbed_factor": {"v": 1.70, "src": "G", "ref": u"بند 3-4-4: 1.70 Ld للأسياخ ذات النتوءات"},
    "ribbed_min": {"v": 200, "src": "G", "ref": u"بند 3-4-4: ولا تقل عن 200 مم"},
    "plain_factor": {"v": 1.50, "src": "G", "ref": u"بند 3-4-4: 1.50 Ld للأسياخ الملساء"},
    "plain_min": {"v": 150, "src": "G", "ref": u"بند 3-4-4: ولا تقل عن 150 مم"},
    "ld_table": {"v": None, "src": "U",
                 "ref": u"جدول أطوال التماسك Ld - في الكود بند 4-2-5-1، مش موجود في الدليل"},
}

# ---- اللوحات ------------------------------------------------------------
SHEET_SIZES = [
    {"name": u"A0", "w": 1189, "h": 841, "src": "P"},
    {"name": u"A1", "w": 841,  "h": 594, "src": "P"},
    {"name": u"A2", "w": 594,  "h": 420, "src": "P"},
    {"name": u"A3", "w": 420,  "h": 297, "src": "P"},
    {"name": u"A4", "w": 297,  "h": 210, "src": "P"},
]
SHEET_RULE = {"v": u"A1 للمساقط والقطاعات - A3 للتفاصيل والجداول", "src": "P",
              "ref": u"عرف المكاتب المصرية"}
TITLE_BLOCK_FIELDS = [u"المشروع", u"رقم المشروع", u"العميل", u"الاستشاري",
                      u"المقاول", u"اسم اللوحة", u"رقم اللوحة", u"المقياس",
                      u"التاريخ", u"الرسام", u"المراجع", u"المعتمد", u"المراجعة"]

# ---- سماكات الخطوط (مم على الورق) ---------------------------------------
LINEWEIGHTS = {1: 0.13, 2: 0.18, 3: 0.25, 4: 0.35, 5: 0.50, 6: 0.70, 7: 1.00}
LINEWEIGHTS_SRC = {"src": "P", "ref": u"تدرج سماكات الخطوط في المكاتب المصرية - يتظبط في Line Weights"}

# ---- أسماء المناسيب والمحاور -------------------------------------------
LEVEL_NAMES = [u"البدروم", u"الدور الأرضي", u"الدور الأول", u"الدور الثاني",
               u"الدور الثالث", u"الدور الرابع", u"الدور الخامس",
               u"الدور السادس", u"الدور السابع", u"الدور الثامن",
               u"الدور التاسع", u"الدور العاشر", u"الروف"]
GRID_LETTERS = [u"أ", u"ب", u"ج", u"د", u"هـ", u"و", u"ز", u"ح", u"ط", u"ي",
                u"ك", u"ل", u"م", u"ن", u"س", u"ع", u"ف", u"ص", u"ق", u"ر",
                u"ش", u"ت", u"ث", u"خ", u"ذ", u"ض", u"ظ", u"غ"]
NAMING_SRC = {"src": "P", "ref": u"عرف المكاتب المصرية في تسمية المناسيب والمحاور"}


# ============================================================================
#  3) أدوات مساعدة (تقرير + بحث عن الحقول)
# ============================================================================
LOG = []

# تحويل آمن لأي قيمة نصية (IronPython2 مش بيسمح بجمع unicode + str عربي)
try:
    _text_type = unicode          # Python 2 / IronPython2
except NameError:
    _text_type = str              # Python 3 / CPython3


def _s(value):
    try:
        return value if isinstance(value, _text_type) else _text_type(value)
    except Exception:
        return u"?"


def ok(msg):    LOG.append(u"[تم] " + msg)
def info(msg):  LOG.append(u"[ملاحظة] " + msg)
def warn(msg):  LOG.append(u"[تحذير] " + msg)


def _db(name):
    """يرجّع كلاس/إينم من RevitAPI لو موجود في النسخة اللي شغالة، وإلا None."""
    return getattr(Autodesk.Revit.DB, name, None)


SpecTypeId = _db("SpecTypeId")     # موجود من 2022 وطالع
UnitTypeId = _db("UnitTypeId")
FieldDisplayType = _db("ScheduleFieldDisplayType")


def field_label(sched_field):
    """اسم الحقل الظاهر في ريفيت (بيختلف لو الواجهة عربي أو إنجليزي)."""
    try:
        return (sched_field.GetName(doc) or u"")
    except Exception:
        return u""


def pick_schedulable(definition, candidates, keywords=None):
    """بيدور على حقل مناسب بالترتيب:
       1) اسم مطابق تماماً لأي مرشح (بالأولوية)
       2) اسم فيه المرشح
       3) كل الكلمات المفتاحية موجودة في الاسم
       بيرجع SchedulableField أو None."""
    fields = list(definition.GetSchedulableFields())

    for cand in candidates:                       # 1) مطابقة تامة
        low = cand.lower()
        for f in fields:
            if field_label(f).strip().lower() == low:
                return f

    for cand in candidates:                       # 2) احتواء
        low = cand.lower()
        for f in fields:
            if low in field_label(f).strip().lower():
                return f

    if keywords:                                  # 3) كلمات مفتاحية
        for f in fields:
            nm = field_label(f).strip().lower()
            if all(k.lower() in nm for k in keywords):
                return f
    return None


def add_field(definition, candidates, heading=None, keywords=None,
              total=False, hidden=False, missing=None):
    """يضيف عمود للجدول. بيرجع ScheduleField أو None (وبيسجل اللي ناقص)."""
    sf = pick_schedulable(definition, candidates, keywords)
    if sf is None:
        if missing:
            warn(u"حقل مش موجود في الجدول: " + missing)
        return None
    try:
        f = definition.AddField(sf)
    except Exception as ex:
        warn(u"مش قادر أضيف العمود '{}': {}".format(candidates[0], _s(ex)))
        return None
    if heading:
        try:
            f.ColumnHeading = heading
        except Exception:
            pass
    if total:
        try:
            if f.CanTotal():
                f.DisplayType = FieldDisplayType.Totals
        except Exception:
            pass
    if hidden:
        try:
            f.IsHidden = True
        except Exception:
            pass
    return f


def add_count_field(definition, heading):
    """عمود العدد (Count) - دايماً موجود في ريفيت، مش بارامتر."""
    try:
        f = definition.AddField(ScheduleFieldType.Count)
        f.ColumnHeading = heading
        return f
    except Exception as ex:
        warn(u"مش قادر أضيف عمود العدد: " + _s(ex))
        return None


def add_group(definition, sched_field, header=True, footer=True,
              footer_count=True, blank=False):
    """تجميع/ترتيب الجدول على العمود ده (بترتيب الإضافة)."""
    if sched_field is None:
        return False
    try:
        if not definition.CanSortByField(sched_field.FieldId):
            return False
        sg = ScheduleSortGroupField(sched_field.FieldId, ScheduleSortOrder.Ascending)
        try:
            sg.ShowHeader = header
        except Exception:
            pass
        try:
            sg.ShowFooter = footer          # لازم الأول
            sg.ShowFooterCount = footer_count
        except Exception:
            pass
        try:
            sg.ShowBlankLine = blank
        except Exception:
            pass
        definition.AddSortGroupField(sg)
        return True
    except Exception as ex:
        warn(u"مش قادر أعمل تجميع: " + _s(ex))
        return False


def existing_schedule_names():
    names = set()
    for v in FilteredElementCollector(doc).OfClass(ViewSchedule):
        try:
            names.add(v.Name)
        except Exception:
            pass
    return names


def find_schedule(name):
    for v in FilteredElementCollector(doc).OfClass(ViewSchedule):
        try:
            if v.Name == name:
                return v
        except Exception:
            pass
    return None


def existing_template_names():
    names = set()
    for v in FilteredElementCollector(doc).OfClass(View):
        try:
            if v.IsTemplate:
                names.add(v.Name)
        except Exception:
            pass
    return names


def count_elements(bic_name):
    """عدد العناصر المرسومة فعلاً في فئة معينة (None = مش قادر أعدّها)."""
    bic = getattr(BuiltInCategory, bic_name, None)
    if bic is None:
        return None
    try:
        col = FilteredElementCollector(doc).OfCategory(bic)
        return len(list(col.WhereElementIsNotElementType()))
    except Exception:
        return None


def model_material_names():
    names = []
    for m in FilteredElementCollector(doc).OfClass(Material):
        try:
            if m.Name:
                names.append(m.Name)
        except Exception:
            pass
    return names


def keyword_hit(names, keywords):
    """بيرجع أول اسم مادة فيه أي كلمة مفتاحية، أو None."""
    for nm in names:
        low = nm.lower()
        for k in keywords:
            if k.lower() in low:
                return nm
    return None


def keyword_hits(names, keywords):
    """كل أسماء المواد اللي فيها أي كلمة مفتاحية."""
    hits = []
    for nm in names:
        low = nm.lower()
        for k in keywords:
            if k.lower() in low:
                hits.append(nm)
                break
    return hits


def grade_material_hits(names):
    """يدور على مواد باسم رتبة خرسانة مصرية (خرسانة 250 / 300 ...)."""
    hits = []
    for g in CONCRETE_GRADES:
        for nm in names:
            if g["kgcm2"] and (_s(g["kgcm2"]) in nm) and (u"خرسان" in nm or u"concrete" in nm.lower()):
                hits.append((g["name"], nm))
                break
    return hits


# ============================================================================
#  4) حسابات الكود المصري (القيم التصميمية من الرتبة)
# ============================================================================
def grade_values(g):
    """القيم التصميمية للرتبة: fcd و fctr و Ec. المعادلات من الكود."""
    fcu = g["fcu"]
    gc = ECP_FACTORS["gamma_c"]["v"]
    k = ECP_FACTORS["fcd_k"]["v"]
    return {
        "fcd": k * fcu / gc,
        "fctr": 0.6 * math.sqrt(fcu),
        "ec": 4400.0 * math.sqrt(fcu),
    }


def steel_values(st):
    """fyd = fy / γs. السقف اللي الكود 2007 بيحطه على fy مش بيغيّر الحساب،
       بس بيتعلّم عليه عشان يتراجع قبل التصميم."""
    gs = ECP_FACTORS["gamma_s"]["v"]
    cap = FY_DESIGN_CAP["v"]
    return {"fy": st["fy"], "fyd": st["fy"] / gs, "capped": st["fy"] > cap}


def bar_area(dia):
    return math.pi * dia * dia / 4.0


def bar_by_dia(dia):
    for b in BAR_SIZES:
        if abs(b["dia"] - dia) < 0.01:
            return b
    return None


def min_ratio_for(fy):
    """أدنى نسبة تسليح (%) حسب رتبة الصلب - جدول (5-2)/(9-1)."""
    best = None
    for row in MIN_RATIO_BY_GRADE:
        if abs(row["fy"] - fy) < 0.01:
            return row["pct"]
        if fy <= row["fy"]:
            best = row["pct"]
    if best is not None:
        return best
    return MIN_RATIO_BY_GRADE[-1]["pct"]


def cover_for(cls_en, fcu):
    """الغطاء الاسمي حسب قسم التعرض ورتبة الخرسانة (جدول 13-4)."""
    for row in COVER_EXPOSURE:
        if row["en"] == cls_en:
            return row["gt25"] if fcu > 25.0 else row["le25"]
    return None


# ============================================================================
#  5) البارامترات المشتركة - بيانات الكود المصري على كل عنصر
# ============================================================================
PARAM_GROUP_NAME = u"STRUCTRA ECP203"

STRUCT_CATS = ["OST_StructuralColumns", "OST_StructuralFraming",
               "OST_StructuralFoundation", "OST_Floors", "OST_Walls"]
REBAR_CAT = "OST_Rebar"

ECP_PARAMS = [
    {"name": u"رتبة الخرسانة", "kind": "text",
     "guid": "DD83919E-F8F9-5AE4-9077-CEB33258924D",
     "cats": STRUCT_CATS, "hint": u"خرسانة 250 / 300 / 350 / 400"},
    {"name": u"رتبة الحديد", "kind": "text",
     "guid": "94CBFDFA-B663-563F-B8EE-5D00908E2A69",
     "cats": STRUCT_CATS + [REBAR_CAT], "hint": u"B400DWR / B420DWR / B500DWR"},
    {"name": u"الغطاء الخرساني (مم)", "kind": "number",
     "guid": "692FD931-F20E-558D-88A4-D3A501454360",
     "cats": STRUCT_CATS, "hint": u"الغطاء الاسمي بالمليمتر - جدول 13-4"},
    {"name": u"درجة التعرض", "kind": "text",
     "guid": "7FB49A3F-51BA-538D-9CE4-4652BB9A41FB",
     "cats": STRUCT_CATS, "hint": u"الأول / الثاني / الثالث / الرابع"},
    {"name": u"الكود المرجعي", "kind": "text",
     "guid": "8EF26D77-E66C-5EEE-B735-25A059CE2191",
     "cats": STRUCT_CATS + [REBAR_CAT], "hint": u"ECP 203"},
    {"name": u"علامة السيخ", "kind": "text",
     "guid": "FA262656-EAE7-575E-AF79-53384A68370C",
     "cats": [REBAR_CAT], "hint": u"Bar Mark - رقم السيخ في جدول BBS"},
    {"name": u"البند", "kind": "text",
     "guid": "9087BD93-743B-5939-A2EC-C76F2A3A5D82",
     "cats": STRUCT_CATS + [REBAR_CAT], "hint": u"بند المقايسة"},
]


def _temp_dir():
    for k in ("TEMP", "TMP", "TMPDIR"):
        v = os.environ.get(k)
        try:
            if v and os.path.isdir(v):
                return v
        except Exception:
            pass
    return "/tmp"


def _shared_param_file(app):
    """ملف البارامترات المشتركة: لو فيه ملف متظبط، نستخدمه ونضيف جواه؛
       لو مفيش، نعمل ملف بتاعنا في فولدر الملفات المؤقتة."""
    path = u""
    try:
        path = app.SharedParametersFilename or u""
    except Exception:
        path = u""
    if path:
        try:
            if os.path.exists(path):
                return path
        except Exception:
            pass

    target = os.path.join(_temp_dir(), "STRUCTRA_ECP203_SharedParameters.txt")
    try:
        if not os.path.exists(target):
            f = open(target, "w")
            try:
                f.write("# This is a Revit shared parameter file.\n")
                f.write("*META\tVERSION\tMINVERSION\n")
                f.write("META\t2\t1\n")
                f.write("*GROUP\tID\tNAME\n")
                f.write("*PARAM\tGROUP\tGUID\tNAME\tDATATYPE\tDATA\n")
            finally:
                f.close()
        app.SharedParametersFilename = target
        return target
    except Exception as ex:
        warn(u"مش قادر أجهز ملف البارامترات المشتركة: " + _s(ex))
        return u""


def _spec_for(kind):
    """يرجّع (نوع ForgeTypeId أو ParameterType) حسب نسخة ريفيت."""
    if SpecTypeId is not None:
        if kind == "number":
            sp = getattr(SpecTypeId, "Number", None)
            if sp is not None:
                return sp
        st = getattr(SpecTypeId, "String", None)
        if st is not None:
            tx = getattr(st, "Text", None)
            if tx is not None:
                return tx
    pt = _db("ParameterType")
    if pt is not None:
        return pt.Text if kind == "text" else pt.Number
    return None


def _ensure_definition(group, name, guid, kind, hint):
    """يعمل تعريف البارامتر لو مش موجود، ويرجّعه."""
    try:
        d = group.Definitions.get_Item(name)
        if d is not None:
            return d
    except Exception:
        pass

    spec = _spec_for(kind)
    if spec is None:
        warn(u"مش قادر أحدد نوع البارامتر: " + name)
        return None

    opts = None
    try:
        opts = ExternalDefinitionCreationOptions(name, spec)
    except Exception:
        try:
            pt = _db("ParameterType")
            if pt is not None:
                opts = ExternalDefinitionCreationOptions(
                    name, pt.Text if kind == "text" else pt.Number)
        except Exception as ex:
            warn(u"مش قادر أعمل تعريف البارامتر '{}': {}".format(name, _s(ex)))
            return None
    if opts is None:
        return None

    try:
        from System import Guid
        opts.GUID = Guid(guid)
    except Exception:
        pass
    try:
        opts.Description = hint
    except Exception:
        pass
    try:
        opts.UserModifiable = True
    except Exception:
        pass

    try:
        return group.Definitions.Create(opts)
    except Exception as ex:
        warn(u"مش قادر أنشئ البارامتر '{}': {}".format(name, _s(ex)))
        return None


def _param_group_id():
    for nm in ("PG_IDENTITY_DATA", "PG_DATA", "PG_TEXT"):
        g = getattr(BuiltInParameterGroup, nm, None)
        if g is not None:
            return g
    return None


def _bind_param(defn, cats):
    """يربط البارامتر بفئات. بيرجع True لو اتربط أو كان مربوط أصلاً."""
    app = doc.Application
    try:
        cat_set = app.Create.NewCategorySet()
    except Exception:
        return False
    n = 0
    for bic_name in cats:
        bic = getattr(BuiltInCategory, bic_name, None)
        if bic is None:
            continue
        try:
            cat = Category.GetCategory(doc, bic)
            if cat is not None:
                cat_set.Insert(cat)
                n += 1
        except Exception:
            pass
    if n == 0:
        return False

    gid = _param_group_id()
    try:
        binding = app.Create.NewInstanceBinding(cat_set)
    except Exception as ex:
        warn(u"مش قادر أعمل ربط للبارامتر: " + _s(ex))
        return False

    try:
        if doc.ParameterBindings.Insert(defn, binding, gid):
            return True
    except Exception:
        pass
    try:
        if doc.ParameterBindings.ReInsert(defn, binding, gid):
            return True
    except Exception as ex:
        warn(u"مش قادر أربط البارامتر '{}': {}".format(defn.Name, _s(ex)))
    return False


def build_ecp_parameters(shared_file=None):
    """يعمل البارامترات المشتركة ويربطها بالفئات الإنشائية.
       shared_file = ملف البارامترات المفتوح (بيتفتح بره الـ Transaction)."""
    if not CONFIG["add_ecp_parameters"]:
        info(u"البارامترات المشتركة متوقفة من الإعدادات (add_ecp_parameters = False)")
        return []
    app = doc.Application
    df = shared_file
    if df is None:
        warn(u"ملف البارامترات المشتركة مش متاح - البارامترات ماتعملتش")
        return []

    group = None
    try:
        for g in df.Groups:
            if g.Name == PARAM_GROUP_NAME:
                group = g
                break
    except Exception:
        group = None
    if group is None:
        try:
            group = df.Groups.Create(PARAM_GROUP_NAME)
        except Exception as ex:
            warn(u"مش قادر أعمل مجموعة البارامترات: " + _s(ex))
            return []

    done = []
    for p in ECP_PARAMS:
        d = _ensure_definition(group, p["name"], p["guid"], p["kind"], p["hint"])
        if d is None:
            continue
        if _bind_param(d, p["cats"]):
            done.append(p["name"])
        else:
            warn(u"البارامتر '{}' اتعمل بس مش اتربط".format(p["name"]))

    if done:
        ok(u"بارامترات الكود: " + u"، ".join(done))
    else:
        warn(u"مفيش بارامتر اتضاف - الجداول هتشتغل من غير أعمدة الرتب")
    return done


# ============================================================================
#  6) بناء الجداول
# ============================================================================
existing_names = set()


def _heading_map(definition):
    """قاموس: عنوان العمود (lower) -> ScheduleField، للأعمدة الموجودة."""
    out = {}
    try:
        n = definition.GetFieldCount()
    except Exception:
        return out
    for i in range(n):
        try:
            f = definition.GetField(i)
            out[(f.ColumnHeading or u"").strip().lower()] = f
        except Exception:
            pass
    return out


def _apply_filters(d, added, spec):
    """يطبق فلاتر الجدول. الأنواع: contains / has_no_value / has_value /
       less_than / greater_than."""
    filters = list(spec.get("filters", []))
    legacy = spec.get("filter_field")
    if legacy:
        filters.append({"key": legacy["key"], "type": "contains",
                        "value": legacy["value"]})
    for filt in filters:
        f = added.get(filt["key"])
        if f is None:
            continue
        t = filt.get("type", "contains")
        try:
            if t == "contains":
                if d.CanFilterBySubstring(f.FieldId):
                    d.AddFilter(ScheduleFilter(f.FieldId,
                                               ScheduleFilterType.Contains,
                                               filt["value"]))
            elif t == "has_no_value":
                d.AddFilter(ScheduleFilter(f.FieldId, ScheduleFilterType.HasNoValue))
            elif t == "has_value":
                d.AddFilter(ScheduleFilter(f.FieldId, ScheduleFilterType.HasValue))
            elif t == "less_than":
                d.AddFilter(ScheduleFilter(f.FieldId, ScheduleFilterType.LessThan,
                                           float(filt["value"])))
            elif t == "greater_than":
                d.AddFilter(ScheduleFilter(f.FieldId, ScheduleFilterType.GreaterThan,
                                           float(filt["value"])))
        except Exception as ex:
            warn(u"مش قادر أضيف فلتر على '{}': {}".format(spec["name"], _s(ex)))


def _add_spec_fields(d, spec):
    added = {}
    for fdef in spec["fields"]:
        f = add_field(d, fdef["cands"], fdef.get("heading"),
                      fdef.get("kw"), fdef.get("total", False),
                      fdef.get("hidden", False), fdef.get("missing"))
        if f is not None:
            added[fdef["key"]] = f
    if spec.get("count_heading"):
        cnt = add_count_field(d, spec["count_heading"])
        if cnt is not None:
            added["cnt"] = cnt
    return added


def update_schedule(vs, spec):
    """الجدول موجود: نضيف الأعمدة الناقصة بس، ونضيف التجميع لو مفيش تجميع."""
    d = vs.Definition
    have = _heading_map(d)
    added = {}
    new_fields = 0
    for fdef in spec["fields"]:
        head = (fdef.get("heading") or u"").strip().lower()
        if head and head in have:
            added[fdef["key"]] = have[head]
            continue
        f = add_field(d, fdef["cands"], fdef.get("heading"),
                      fdef.get("kw"), fdef.get("total", False),
                      fdef.get("hidden", False), fdef.get("missing"))
        if f is not None:
            added[fdef["key"]] = f
            new_fields += 1

    has_sorts = False
    try:
        has_sorts = d.GetSortGroupFieldCount() > 0
    except Exception:
        has_sorts = False
    if not has_sorts:
        for gdef in spec["groups"]:
            add_group(d, added.get(gdef["key"]),
                      header=gdef.get("header", True),
                      footer=gdef.get("footer", True),
                      footer_count=gdef.get("footer_count", True),
                      blank=gdef.get("blank", False))

    _apply_filters(d, added, spec)
    if new_fields:
        ok(u"الجدول '{}' موجود - اتضاف {} عمود ناقص".format(spec["name"], new_fields))
    else:
        info(u"الجدول '{}' موجود بالفعل - تم تخطيه".format(spec["name"]))
    return vs


def build_schedule(spec):
    """spec = dict(name, material(True/False), category(BuiltInCategory أو None),
                   fields[list of dict], groups[list of dict], itemized,
                   filters[list], filter_field (قديم))"""
    if spec["name"] in existing_names:
        if CONFIG.get("update_existing", True):
            vs = find_schedule(spec["name"])
            if vs is not None:
                return update_schedule(vs, spec)
        info(u"الجدول '{}' موجود بالفعل - تم تخطيه".format(spec["name"]))
        return None

    # الفئة: None = multi-category (متاح للمادة فقط)
    multi = spec["category"] is None
    if multi:
        cat_id = ElementId.InvalidElementId
    else:
        bic = getattr(BuiltInCategory, spec["category"], None)
        if bic is None:
            warn(u"فئة غير معروفة: " + spec["category"])
            return None
        cat_id = ElementId(bic)

    # لو multi-category مش مدعوم في النسخة، بنجرب فئة واحدة واحدة
    attempts = [cat_id]
    if multi:
        for fb in spec.get("fallback", []):
            fb_bic = getattr(BuiltInCategory, fb, None)
            if fb_bic is not None:
                attempts.append(ElementId(fb_bic))

    vs = None
    for i, aid in enumerate(attempts):
        try:
            if spec["material"]:
                vs = ViewSchedule.CreateMaterialTakeoff(doc, aid)
            else:
                vs = ViewSchedule.CreateSchedule(doc, aid)
            if i > 0:
                warn(u"multi-category مش مدعوم في النسخة دي - الجدول '{}' اتعمل "
                     u"على فئة واحدة ({})".format(spec["name"],
                                                  spec.get("fallback")[i - 1]))
            break
        except Exception as ex:
            if i == len(attempts) - 1:
                warn(u"مش قادر أعمل الجدول '{}': {}".format(spec["name"], _s(ex)))
            continue
    if vs is None:
        return None

    try:
        vs.Name = spec["name"]
    except Exception as ex:
        warn(u"مش قادر أسمي الجدول '{}': {}".format(spec["name"], _s(ex)))

    d = vs.Definition
    try:
        d.ClearFields()
    except Exception:
        pass

    added = _add_spec_fields(d, spec)

    # ---- جداول الفحص: لو العمود اللي بيفحص عليه مش موجود، الجدول ملوش لازمة
    missing_req = [k for k in spec.get("skip_if_missing", []) if k not in added]
    if missing_req:
        warn(u"الجدول '{}' ماتعملش: العمود اللي بيفحص عليه مش موجود "
             u"(شغّل خطوة البارامترات المشتركة الأول)".format(spec["name"]))
        try:
            doc.Delete(vs.Id)
        except Exception:
            pass
        return None

    # ---- التجميع
    for gdef in spec["groups"]:
        add_group(d, added.get(gdef["key"]),
                  header=gdef.get("header", True),
                  footer=gdef.get("footer", True),
                  footer_count=gdef.get("footer_count", True),
                  blank=gdef.get("blank", False))

    # ---- إعدادات العرض
    try:
        d.IsItemized = spec.get("itemized", True)
    except Exception:
        pass
    try:
        d.ShowTitle = True
        d.ShowHeaders = True
    except Exception:
        pass
    if spec.get("grand_total", True):
        try:
            d.ShowGrandTotal = True
            d.ShowGrandTotalTitle = True
            d.ShowGrandTotalCount = True
            d.GrandTotalTitle = u"الإجمالي"
        except Exception:
            pass

    _apply_filters(d, added, spec)

    ok(u"اتعمل جدول: " + spec["name"])
    return vs


# ---- تعريف الجداول ----------------------------------------------------------
GRADE_CANDS = [u"رتبة الخرسانة", u"Concrete Grade", u"رتبه الخرسانه"]
STEEL_CANDS = [u"رتبة الحديد", u"Steel Grade", u"رتبه الحديد"]
COVER_CANDS = [u"الغطاء الخرساني (مم)", u"الغطاء الخرساني", u"Nominal Cover (mm)",
               u"Nominal Cover"]
EXPOSURE_CANDS = [u"درجة التعرض", u"Exposure Class", u"درجه التعرض"]
CODE_CANDS = [u"الكود المرجعي", u"Design Code"]
MARK_CANDS = [u"علامة السيخ", u"Bar Mark", u"علامه السيخ"]
BOQ_CANDS = [u"البند", u"BOQ Item"]


def schedule_specs(materials):
    conc_hits = keyword_hits(materials, CONFIG["kw_concrete"])
    shut_hits = keyword_hits(materials, CONFIG["kw_shutter"])
    conc_hit = conc_hits[0] if len(conc_hits) == 1 else None
    shut_hit = shut_hits[0] if len(shut_hits) == 1 else None
    grade_hits = grade_material_hits(materials)

    if len(conc_hits) > 1:
        info(u"فيه {} مواد خرسانة ({}). الجدول اتعمل من غير فلتر مادة "
             u"والتجميع بقى على عمود رتبة الخرسانة.".format(
                 len(conc_hits), u"، ".join(conc_hits[:4])))
    elif conc_hit:
        info(u"فلتر الخرسانة على اسم المادة: " + conc_hit)
    else:
        info(u"مفيش مادة اسمها فيه كلمة خرسانة - جدول الخرسانة اتعمل بدون فلتر "
             u"(راجع أسماء المواد أو عدّل kw_concrete)")
    if grade_hits:
        info(u"مواد بالرتبة: " + u"، ".join([u"{} = {}".format(a, b) for a, b in grade_hits]))
    else:
        info(u"مفيش مواد مسمّاة برتبة خرسانة (خرسانة 250/300/...). "
             u"سمّي المواد بالرتبة عشان جدول الخرسانة يتجمع حسب الرتبة")

    if len(shut_hits) > 1:
        info(u"فيه {} مواد شدة - جدول الشدة اتعمل من غير فلتر مادة.".format(len(shut_hits)))
    elif shut_hit:
        info(u"فلتر الشدة على اسم المادة: " + shut_hit)
    else:
        info(u"مفيش مادة اسمها 'شدة/Formwork' - جدول الشدة بيعرض مساحة المواد "
             u"زي ما هي. لو عايز مساحة شدة دقيقة: اعمل مادة اسمها Formwork "
             u"وأسندها لأسطح العناصر، أو احسبها ببارامتر يدوي (ريفيت مش بيحسب "
             u"الشدة لوحده)")

    specs = []

    # 1) خرسانة: حجم لكل عنصر + تجميع حسب رتبة الخرسانة
    specs.append({
        "name": CONFIG["name_concrete"], "material": True, "category": None,
        "itemized": True, "grand_total": True,
        "fields": [
            {"key": "grade", "cands": GRADE_CANDS, "heading": u"رتبة الخرسانة"},
            {"key": "mat", "cands": [u"Material: Name", u"اسم المادة", u"المادة: الاسم"],
             "heading": u"المادة", "kw": [u"material", u"name"]},
            {"key": "cat", "cands": [u"Category", u"الفئة"], "heading": u"الفئة"},
            {"key": "type", "cands": [u"Family and Type", u"النوع والعائلة", u"Type", u"النوع"],
             "heading": u"النوع"},
            {"key": "lvl", "cands": [u"Level", u"المنسوب", u"المستوى"], "heading": u"المنسوب"},
            {"key": "vol", "cands": [u"Material: Volume", u"حجم المادة", u"المادة: الحجم"],
             "heading": u"الحجم م3", "total": True, "kw": [u"material", u"volume"],
             "missing": u"Material: Volume"},
            {"key": "area", "cands": [u"Material: Area", u"مساحة المادة", u"المادة: المساحة"],
             "heading": u"المساحة م2", "total": True, "kw": [u"material", u"area"],
             "missing": u"Material: Area"},
        ],
        "groups": [{"key": "grade"}, {"key": "mat"}, {"key": "type"}],
        "fallback": ["OST_StructuralFoundation", "OST_StructuralColumns",
                     "OST_StructuralFraming", "OST_Floors"],
        "filter_field": {"key": "mat", "value": conc_hit} if conc_hit else None,
    })

    # 2) شدة: مساحة
    specs.append({
        "name": CONFIG["name_shutter"], "material": True, "category": None,
        "itemized": False, "grand_total": True,
        "fields": [
            {"key": "mat", "cands": [u"Material: Name", u"اسم المادة", u"المادة: الاسم"],
             "heading": u"المادة", "kw": [u"material", u"name"]},
            {"key": "type", "cands": [u"Family and Type", u"النوع والعائلة", u"Type", u"النوع"],
             "heading": u"النوع"},
            {"key": "lvl", "cands": [u"Level", u"المنسوب", u"المستوى"], "heading": u"المنسوب"},
            {"key": "area", "cands": [u"Material: Area", u"مساحة المادة", u"المادة: المساحة"],
             "heading": u"المساحة م2", "total": True, "kw": [u"material", u"area"]},
            {"key": "vol", "cands": [u"Material: Volume", u"حجم المادة", u"المادة: الحجم"],
             "heading": u"الحجم م3", "total": True, "kw": [u"material", u"volume"]},
        ],
        "groups": [{"key": "mat"}],
        "fallback": ["OST_StructuralFoundation", "OST_StructuralColumns",
                     "OST_StructuralFraming", "OST_Floors"],
        "filter_field": {"key": "mat", "value": shut_hit} if shut_hit else None,
    })

    # 3) BBS - جدول حديد التسليح (علامة السيخ + الشكل + القطر + العدد + الطول)
    specs.append({
        "name": CONFIG["name_rebar"], "material": False, "category": "OST_Rebar",
        "itemized": False, "grand_total": True,
        "fields": [
            {"key": "mark", "cands": MARK_CANDS + [u"Mark", u"Schedule Mark", u"علامة"],
             "heading": u"علامة السيخ"},
            {"key": "type", "cands": [u"Family and Type", u"النوع والعائلة", u"Type", u"النوع"],
             "heading": u"النوع"},
            {"key": "shape", "cands": [u"Rebar Shape", u"Shape", u"شكل السيخ", u"الشكل"],
             "heading": u"شكل السيخ"},
            {"key": "dia", "cands": [u"Bar Diameter", u"قطر السيخ", u"قطر الحديد", u"القطر"],
             "heading": u"القطر مم", "missing": u"Bar Diameter"},
            {"key": "len", "cands": [u"Bar Length", u"طول السيخ"], "heading": u"طول السيخ م"},
            {"key": "qty", "cands": [u"Quantity", u"Number", u"العدد", u"عدد الأسياخ"],
             "heading": u"العدد", "total": True},
            {"key": "tot", "cands": [u"Total Bar Length", u"إجمالي طول السيخ"],
             "heading": u"إجمالي الطول م", "total": True},
            {"key": "steel", "cands": STEEL_CANDS, "heading": u"رتبة الحديد"},
            {"key": "boq", "cands": BOQ_CANDS, "heading": u"البند"},
        ],
        "count_heading": u"عدد العناصر",
        "groups": [{"key": "mark"}, {"key": "dia"}, {"key": "shape"}],
    })

    # 4) حديد: الوزن (Material Takeoff على فئة الحديد)
    specs.append({
        "name": CONFIG["name_rebar_wt"], "material": True, "category": "OST_Rebar",
        "itemized": False, "grand_total": True,
        "fields": [
            {"key": "mat", "cands": [u"Material: Name", u"اسم المادة", u"المادة: الاسم"],
             "heading": u"المادة", "kw": [u"material", u"name"]},
            {"key": "wt", "cands": [u"Material: Weight", u"وزن المادة", u"المادة: الوزن"],
             "heading": u"الوزن كجم", "total": True, "kw": [u"material", u"weight"],
             "missing": u"Material: Weight (الوزن = الحجم × 7850)"},
            {"key": "vol", "cands": [u"Material: Volume", u"حجم المادة", u"المادة: الحجم"],
             "heading": u"الحجم م3", "total": True, "kw": [u"material", u"volume"]},
        ],
        "groups": [{"key": "mat"}],
    })

    # 5) ملخص بنود: سطر لكل مادة (المقايسة) + رتبة الخرسانة
    specs.append({
        "name": CONFIG["name_summary"], "material": True, "category": None,
        "itemized": False, "grand_total": True,
        "fields": [
            {"key": "grade", "cands": GRADE_CANDS, "heading": u"رتبة الخرسانة"},
            {"key": "mat", "cands": [u"Material: Name", u"اسم المادة", u"المادة: الاسم"],
             "heading": u"البند / المادة", "kw": [u"material", u"name"]},
            {"key": "vol", "cands": [u"Material: Volume", u"حجم المادة", u"المادة: الحجم"],
             "heading": u"الحجم م3", "total": True, "kw": [u"material", u"volume"]},
            {"key": "area", "cands": [u"Material: Area", u"مساحة المادة", u"المادة: المساحة"],
             "heading": u"المساحة م2", "total": True, "kw": [u"material", u"area"]},
            {"key": "wt", "cands": [u"Material: Weight", u"وزن المادة", u"المادة: الوزن"],
             "heading": u"الوزن كجم", "total": True, "kw": [u"material", u"weight"]},
        ],
        "groups": [{"key": "grade"}, {"key": "mat"}],
        "fallback": ["OST_StructuralFoundation", "OST_StructuralColumns",
                     "OST_StructuralFraming", "OST_Floors"],
    })

    # 6) فحص: عناصر مرسومة بدون رتبة خرسانة
    specs.append({
        "name": CONFIG["name_check_grade"], "material": False, "category": None,
        "itemized": True, "grand_total": False,
        "fields": [
            {"key": "cat", "cands": [u"Category", u"الفئة"], "heading": u"الفئة"},
            {"key": "type", "cands": [u"Family and Type", u"النوع والعائلة", u"Type", u"النوع"],
             "heading": u"النوع"},
            {"key": "lvl", "cands": [u"Level", u"المنسوب", u"المستوى"], "heading": u"المنسوب"},
            {"key": "grade", "cands": GRADE_CANDS, "heading": u"رتبة الخرسانة",
             "missing": u"رتبة الخرسانة (شغّل خطوة البارامترات الأول)"},
        ],
        "groups": [{"key": "cat"}],
        "fallback": ["OST_StructuralColumns", "OST_StructuralFraming",
                     "OST_StructuralFoundation", "OST_Floors"],
        "skip_if_missing": ["grade"],
        "filters": [{"key": "grade", "type": "has_no_value"}],
    })

    # 7) فحص: غطاء أقل من الحد الأدنى
    info(u"حد الفحص للغطاء = {} مم (من CONFIG['cover_min_check']) - "
         u"غيّره حسب درجة التعرض".format(CONFIG["cover_min_check"]))
    specs.append({
        "name": CONFIG["name_check_cover"], "material": False, "category": None,
        "itemized": True, "grand_total": False,
        "fields": [
            {"key": "cat", "cands": [u"Category", u"الفئة"], "heading": u"الفئة"},
            {"key": "type", "cands": [u"Family and Type", u"النوع والعائلة", u"Type", u"النوع"],
             "heading": u"النوع"},
            {"key": "lvl", "cands": [u"Level", u"المنسوب", u"المستوى"], "heading": u"المنسوب"},
            {"key": "cover", "cands": COVER_CANDS, "heading": u"الغطاء الخرساني (مم)",
             "missing": u"الغطاء الخرساني (شغّل خطوة البارامترات الأول)"},
            {"key": "expo", "cands": EXPOSURE_CANDS, "heading": u"درجة التعرض"},
        ],
        "groups": [{"key": "cat"}],
        "fallback": ["OST_StructuralColumns", "OST_StructuralFraming",
                     "OST_StructuralFoundation", "OST_Floors"],
        "skip_if_missing": ["cover"],
        "filters": [{"key": "cover", "type": "less_than",
                     "value": CONFIG["cover_min_check"]}],
    })

    return specs


# ============================================================================
#  7) لوحة مراجع الكود - ملاحظات نصية جوه المشروع
# ============================================================================
def _fmt(x, nd):
    """تنسيق رقم للعرض في الجداول النصية (بدون أصفار زيادة)."""
    try:
        v = float(x)
        if nd <= 0:
            return u"{}".format(int(round(v)))
        return u"{}".format(round(v, nd))
    except Exception:
        return _s(x)


def note_concrete():
    head = u"رتب الخرسانة في مصر (fcu = مقاومة المكعب 150مم بعد 28 يوم)"
    lines = [head, u"الرتبة | fcu | fcd | fctr | Ec | الاستخدام"]
    for g in CONCRETE_GRADES:
        v = grade_values(g)
        lines.append(u"{} | {} | {} | {} | {} | {}".format(
            g["name"], _fmt(g["fcu"], 0), _fmt(v["fcd"], 2),
            _fmt(v["fctr"], 2), _fmt(v["ec"], 0), g["use"]))
    lines.append(u"fcd = 0.67 x fcu / 1.5 [E] ، fctr = 0.6 x جذر fcu [X] ، Ec = 4400 x جذر fcu [X]")
    lines.append(u"الوحدات: fcu و fcd و fctr بالميجاباسكال، Ec بالميجاباسكال")
    return lines


def note_steel():
    lines = [u"رتب حديد التسليح (ES 262)", u"الرتبة | الاسم السوقي | fy | fyd | المصدر"]
    for st in STEEL_GRADES:
        v = steel_values(st)
        lines.append(u"{} | {} | {} | {} | {}".format(
            st["name"], st["ar"], _fmt(st["fy"], 0), _fmt(v["fyd"], 1), st["std"]))
    lines.append(u"fyd = fy / 1.15 [E]")
    lines.append(u"fy في التصميم ≤ {} ن/مم2 حسب ECP 203-2007 [E]".format(_fmt(FY_DESIGN_CAP["v"], 0)))
    lines.append(u"تحديث 2017 رفع السقف لـ 420 - الكود 2025 أضاف 600 و 700 بشروط [X]")
    lines.append(u"الرتب الأعلى من 400 مسموحة في المواصفة 262، وشرط استخدامها في التصميم")
    lines.append(u"بيتحكم فيه إصدار الكود المطبّق - راجعه قبل ما تصمم على 420 أو 500")
    lines.append(u"مهم: شرط توافق رتبة الحديد مع رتبة الخرسانة مش مؤكد عندنا - راجع نص الكود [U]")
    return lines


def note_bars():
    lines = [u"أقطار الحديد المتاحة في السوق المصري", u"القطر مم | المساحة مم2 | الوزن كجم/م | وزن سيخ 12م"]
    for b in BAR_SIZES:
        lines.append(u"{} | {} | {} | {}".format(
            _fmt(b["dia"], 0), _fmt(bar_area(b["dia"]), 1),
            _fmt(b["kg_m"], 3), _fmt(b["kg_m"] * BAR_STOCK_LENGTH["v"], 2)))
    lines.append(u"طول السيخ القياسي 12 م - من 6 لـ 24 م بالطلب [X]")
    lines.append(u"المصدر: مواصفات منتج عز للصلب (ES 262-1/2023 و ES 262-2/2021)")
    return lines


def note_cover():
    lines = [u"الغطاء الخرساني الاسمي - جدول (13-4) من دليل التفاصيل [G]",
             u"قسم التعرض | خرسانة ≤ 25 | خرسانة > 25 | الوصف"]
    for c in COVER_EXPOSURE:
        lines.append(u"{} ({}) | {} | {} | {}".format(
            c["cls"], c["en"], c["le25"], c["gt25"], c["desc"]))
    lines.append(u"الغطاء لا يقل بأي حال عن قطر أكبر سيخ [G]")
    fire = COVER_FIRE_COLUMN
    lines.append(u"مقاومة الحريق - أعمدة [G] جدول (13-2):")
    lines.append(u"المدة (ساعة) | 0.5 | 1 | 1.5 | 2 | 3 | 4")
    lines.append(u"غطاء العمود (مم) | " + u" | ".join([_s(x) for x in fire["cover"]]))
    lines.append(u"أقل بعد للعمود (مم) | " + u" | ".join([_s(x) for x in fire["min_dim"]]))
    lines.append(u"عرف المكاتب: بلاطة {} - كمرة {} - عمود {} - قاعدة {} - نظافة {} مم [P]".format(
        COVER_PRACTICE["slab"], COVER_PRACTICE["beam"], COVER_PRACTICE["column"],
        COVER_PRACTICE["foundation"], COVER_PRACTICE["blinding"]))
    return lines


def note_limits():
    L = LIMITS
    lines = [u"نسب التسليح الدنيا والتباعد - ECP 203"]
    lines.append(u"بلاطات: أقل نسبة = max(0.6/fy x b x d , 0.0015 x b x t) [E]")
    lines.append(u"والمكافئة: صلب 240 = 0.25% ، صلب 360 = 0.167% ، صلب 400 = 0.15% [G]")
    lines.append(u"أقصى مسافة للحديد الرئيسي في البلاطات = {} مم [E]".format(L["slab_spacing_max"]["v"]))
    lines.append(u"حديد التوزيع ≥ {}% من الرئيسي و ≥ {} أسياخ/م [E]".format(
        _fmt(L["slab_dist_ratio"]["v"] * 100, 0), L["slab_dist_min_per_m"]["v"]))
    lines.append(u"بلاطة اتجاهين: الثانوي ≥ {}% والعدد ≥ {}/م [E]".format(
        _fmt(L["slab_two_way_secondary"]["v"] * 100, 0), L["slab_two_way_min_per_m"]["v"]))
    lines.append(u"أقل قطر: {} مم مستقيم ، {} مم مكسح [E]".format(
        L["slab_min_bar_straight"]["v"], L["slab_min_bar_bent"]["v"]))
    lines.append(u"شبكة علوية للبلاطات أسمك من {} مم بنسبة ≥ {}% [E]".format(
        L["slab_top_mesh_over"]["v"], _fmt(L["slab_top_mesh_ratio"]["v"] * 100, 0)))
    lines.append(u"كمرات: أقل نسبة = least(1.1/fy , 1.3 x As,req / (b x d)) [G]")
    lines.append(u"كمرات: مسافة خالصة بين الأسياخ ≤ {} مم و ≥ {} مم [X]".format(
        L["beam_clear_spacing_max"]["v"], L["beam_clear_spacing_min"]["v"]))
    lines.append(u"كمرات: حديد الضغط ≥ {}% من حديد الشد [G]".format(
        _fmt(L["beam_top_min_of_main"]["v"] * 100, 0)))
    lines.append(u"أعمدة: التسليح الطولي ≥ {}% من المقطع المطلوب و ≥ {}% من الفعلي [E]".format(
        _fmt(L["col_min_pct_required"]["v"], 2), _fmt(L["col_min_pct_actual"]["v"], 2)))
    lines.append(u"أعمدة: أقصى نسبة {}% وسطي ، {}% طرفي ، {}% ركن ، {}% عند التراكب [E]".format(
        _fmt(L["col_max_pct_interior"]["v"], 0), _fmt(L["col_max_pct_edge"]["v"], 0),
        _fmt(L["col_max_pct_corner"]["v"], 0), _fmt(L["col_max_pct_lap"]["v"], 0)))
    lines.append(u"أعمدة: أقل قطر طولي {} مم ، أقل بعد {} مم [E]".format(
        L["col_min_bar"]["v"], L["col_min_side"]["v"]))
    lines.append(u"كانات: ≤ 15 قطر أصغر سيخ و≤ الضلع الأصغر و≤ {} مم [E]".format(
        L["col_tie_spacing"]["v"]))
    lines.append(u"كانة: قطر ≥ {} مم أو ربع أكبر سيخ ، حجم ≥ {}% [E]".format(
        L["col_tie_min_dia"]["v"], _fmt(L["col_tie_volume"]["v"], 2)))
    lines.append(u"حوائط: رأسي ≥ {}% من المقطع المطلوب ، ≤ {}% من الفعلي ، سيخ ≥ {} مم ، تباعد ≤ {} مم [E]".format(
        _fmt(L["wall_min_pct"]["v"], 2), _fmt(L["wall_max_pct"]["v"], 1),
        L["wall_min_bar"]["v"], L["wall_spacing_max"]["v"]))
    return lines


def note_bends_laps():
    lines = [u"الانحناءات والجنشات - بند (3-3) دليل التفاصيل [G]"]
    lines.append(u"قطر الانحناء الداخلي = {} قطر للصلب المطاوع".format(_fmt(BENDS["inner_dia_mild"]["v"], 0)))
    lines.append(u"= {} قطر لعالي المقاومة حتى 25 مم".format(_fmt(BENDS["inner_dia_high_le25"]["v"], 0)))
    lines.append(u"= {} قطر لعالي المقاومة أكبر من 25 مم".format(_fmt(BENDS["inner_dia_high_gt25"]["v"], 0)))
    lines.append(u"الطول المضاف للجنش: جدول (2-3) غير مقروء في السكانر [U] - محتاج نص الكود")
    lines.append(u"")
    lines.append(u"التراكب - بند (3-4-4) [G]")
    lines.append(u"أسياخ ذات نتوءات: {} x Ld ولا تقل عن {} مم".format(
        _fmt(LAPS["ribbed_factor"]["v"], 2), LAPS["ribbed_min"]["v"]))
    lines.append(u"أسياخ ملساء: {} x Ld ولا تقل عن {} مم".format(
        _fmt(LAPS["plain_factor"]["v"], 2), LAPS["plain_min"]["v"]))
    lines.append(u"جدول أطوال التماسك Ld غير موجود في الدليل - الكود بند (4-2-5-1) [U]")
    return lines


def note_sheets():
    lines = [u"مقاسات اللوحات وأسماء المناسيب والمحاور [P]"]
    for s in SHEET_SIZES:
        lines.append(u"{} = {} x {} مم".format(s["name"], s["w"], s["h"]))
    lines.append(u"العرف: " + SHEET_RULE["v"])
    lines.append(u"خانات التايتل بلوك: " + u"، ".join(TITLE_BLOCK_FIELDS))
    lines.append(u"أسماء المناسيب: " + u"، ".join(LEVEL_NAMES[:7]) + u" ...")
    lines.append(u"أسماء المحاور بالحروف: " + u"، ".join(GRID_LETTERS[:12]) + u" ...")
    lines.append(u"سماكات الخطوط (مم): " + u"، ".join(
        [u"{}={}".format(k, _fmt(v, 2)) for k, v in sorted(LINEWEIGHTS.items())]))
    return lines


def note_summary():
    lines = [u"طريقة توثيق المصادر في القالب ده"]
    lines.append(SRC["G"])
    lines.append(SRC["E"])
    lines.append(SRC["X"])
    lines.append(SRC["P"])
    lines.append(SRC["U"])
    lines.append(u"")
    lines.append(u"مفيش قيمة هنا متأشّرة كنص كود رسمي، لأن نسخة الكود الرسمية مش متاحة.")
    lines.append(u"أي قيمة [U] مكتوبة كغير مؤكدة - راجعها من نص الكود قبل الاعتماد.")
    return lines


def build_ecp_notes_view():
    """لوحة تفاصيل فيها جداول الكود كملاحظات نصية."""
    if not CONFIG["add_ecp_notes_view"]:
        info(u"لوحة مراجع الكود متوقفة من الإعدادات")
        return None
    name = u"ECP 203 - جداول واشتراطات"
    for v in FilteredElementCollector(doc).OfClass(ViewDrafting):
        try:
            if v.Name == name:
                info(u"لوحة المراجع موجودة بالفعل - تم تخطيها")
                return v
        except Exception:
            pass

    vft = view_family_type("Drafting") or view_family_type("Detail")
    if vft is None:
        warn(u"مفيش ViewFamilyType للتفاصيل - لوحة المراجع ماتعملتش")
        return None

    try:
        view = ViewDrafting.Create(doc, vft.Id)
        view.Name = name
    except Exception as ex:
        warn(u"مش قادر أعمل لوحة المراجع: " + _s(ex))
        return None

    try:
        tn_type = doc.GetDefaultElementTypeId(ElementTypeGroup.TextNoteType)
    except Exception:
        tn_type = ElementId.InvalidElementId

    blocks = [note_summary(), note_concrete(), note_steel(), note_bars(),
              note_cover(), note_limits(), note_bends_laps(), note_sheets()]

    made = 0
    col = 0
    row = 0
    for lines in blocks:
        txt = u"\n".join([_s(x) for x in lines])
        origin = XYZ(col * 12.0, -row * 16.0, 0.0)   # بالقدم
        try:
            TextNote.Create(doc, view.Id, origin, txt, tn_type)
            made += 1
        except Exception as ex:
            warn(u"مش قادر أكتب جدول في لوحة المراجع: " + _s(ex))
        row += 1
        if row >= 3:
            row = 0
            col += 1

    if made:
        ok(u"اتعملت لوحة مراجع الكود ({} جدول) - اسمها: {}".format(made, name))
    return view


# ============================================================================
#  8) قوالب المساقط (view templates)
# ============================================================================
def view_family_type(family_name):
    """يدور على ViewFamilyType للعائلة المطلوبة (StructuralPlan/FloorPlan/...)"""
    fam = getattr(ViewFamily, family_name, None)
    if fam is None:
        return None
    for t in FilteredElementCollector(doc).OfClass(ViewFamilyType):
        try:
            if t.ViewFamily == fam:
                return t
        except Exception:
            pass
    return None


def find_existing_view(cls, type_names):
    """يدور على عرض موجود في المشروع (مش قالب) نستخدمه مصدر للقالب،
       عشان منعملش عروض مؤقتة ونمسحها في موديل الشغل."""
    vt_cls = getattr(Autodesk.Revit.DB, "ViewType", None)
    if vt_cls is None:
        return None
    wanted = []
    for n in type_names:
        v = getattr(vt_cls, n, None)
        if v is not None:
            wanted.append(v)
    if not wanted:
        return None
    try:
        for v in FilteredElementCollector(doc).OfClass(cls):
            try:
                if v.IsTemplate:
                    continue
                if v.ViewType in wanted:
                    return v
            except Exception:
                pass
    except Exception:
        pass
    return None


def first_level():
    levels = [l for l in FilteredElementCollector(doc).OfClass(Level)]
    if not levels:
        return None
    try:
        levels.sort(key=lambda l: l.Elevation)
    except Exception:
        pass
    return levels[0]


def override_category(view, bic_name, proj_weight=None, cut_weight=None,
                      halftone=None, color=None):
    """يظبط سماكة/لون/هافتون لفئة داخل القالب."""
    bic = getattr(BuiltInCategory, bic_name, None)
    if bic is None:
        return False
    try:
        cat = Category.GetCategory(doc, bic)
        if cat is None:
            return False
        og = OverrideGraphicSettings()
        if halftone is not None:
            og.SetHalftone(halftone)
        if color is not None:
            og.SetProjectionLineColor(color)
            og.SetCutLineColor(color)
        if proj_weight is not None:
            og.SetProjectionLineWeight(proj_weight)
        if cut_weight is not None:
            og.SetCutLineWeight(cut_weight)
        view.SetCategoryOverrides(cat.Id, og)
        return True
    except Exception:
        return False


def apply_template_settings(view, scale, detail_level, weights_proj, weights_cut,
                            halftone_cats, color):
    try:
        view.Scale = scale
    except Exception as ex:
        warn(u"مش قادر أظبط المقياس: " + _s(ex))
    try:
        if view.HasDetailLevel() and view.CanModifyDetailLevel():
            view.DetailLevel = detail_level
    except Exception:
        pass
    try:
        if view.HasViewDiscipline() and view.CanModifyViewDiscipline():
            view.Discipline = ViewDiscipline.Structural
    except Exception:
        pass
    for bic_name, w in weights_proj.items():
        override_category(view, bic_name, proj_weight=w,
                          cut_weight=weights_cut.get(bic_name), color=color)
    for bic_name in halftone_cats:
        override_category(view, bic_name, halftone=True, color=color)


def build_templates():
    existing = existing_template_names()

    plan = {
        "name": CONFIG["tpl_plan"], "kind": "plan",
        "scale": CONFIG["scale_plan"], "detail": ViewDetailLevel.Fine,
        "proj": {"OST_StructuralColumns": 5, "OST_StructuralFraming": 4,
                 "OST_StructuralFoundation": 4, "OST_Floors": 3, "OST_Rebar": 2,
                 "OST_Grids": 2},
        "cut": {"OST_StructuralColumns": 6, "OST_StructuralFraming": 5,
                "OST_Floors": 4, "OST_StructuralFoundation": 4},
        "halftone": ["OST_Walls", "OST_Doors", "OST_Windows", "OST_Furniture",
                     "OST_Ceilings", "OST_Casework"],
    }
    section = {
        "name": CONFIG["tpl_section"], "kind": "section",
        "scale": CONFIG["scale_section"], "detail": ViewDetailLevel.Fine,
        "proj": {"OST_StructuralColumns": 4, "OST_StructuralFraming": 3,
                 "OST_StructuralFoundation": 3, "OST_Floors": 3, "OST_Rebar": 2},
        "cut": {"OST_StructuralColumns": 6, "OST_StructuralFraming": 5,
                "OST_Floors": 4, "OST_StructuralFoundation": 4},
        "halftone": ["OST_Walls", "OST_Doors", "OST_Windows", "OST_Furniture",
                     "OST_Ceilings"],
    }
    detail = {
        "name": CONFIG["tpl_detail"], "kind": "detail",
        "scale": CONFIG["scale_detail"], "detail": ViewDetailLevel.Fine,
        "proj": {"OST_StructuralFraming": 3, "OST_StructuralColumns": 3,
                 "OST_Rebar": 2, "OST_Floors": 2},
        "cut": {"OST_StructuralFraming": 4, "OST_StructuralColumns": 4,
                "OST_Floors": 3},
        "halftone": [],
    }

    for spec in (plan, section, detail):
        if spec["name"] in existing:
            info(u"القالب '{}' موجود بالفعل - تم تخطيه".format(spec["name"]))
            continue
        src = None
        temp = False
        try:
            if spec["kind"] == "plan":
                src = find_existing_view(ViewPlan, ["EngineeringPlan", "FloorPlan"])
                if src is not None:
                    temp = False
                vft = view_family_type("StructuralPlan") or view_family_type("FloorPlan")
                lvl = first_level()
                if vft is None or lvl is None:
                    warn(u"مفيش مستوى أو نوع مسقط في المشروع - القالب '{}' مااتعملش"
                         .format(spec["name"]))
                    continue
                if src is None:
                    src = ViewPlan.Create(doc, vft.Id, lvl.Id)
                    temp = True
            elif spec["kind"] == "section":
                src = find_existing_view(ViewSection, ["Section", "Detail"])
                if src is not None:
                    temp = False
                vft = view_family_type("Section")
                if vft is None:
                    warn(u"مفيش ViewFamilyType للقطاعات - القالب '{}' مااتعملش"
                         .format(spec["name"]))
                    continue
                bb = BoundingBoxXYZ()
                bb.Min = XYZ(-10.0, -10.0, -1.0)     # بالقدم (حوالي 3م × 3م)
                bb.Max = XYZ(10.0, 10.0, 10.0)
                if src is None:
                    src = ViewSection.CreateSection(doc, vft.Id, bb)
                    temp = True
            else:
                src = find_existing_view(ViewDrafting, ["DraftingView"])
                if src is not None:
                    temp = False
                vft = view_family_type("Drafting") or view_family_type("Detail")
                if vft is None:
                    warn(u"مفيش ViewFamilyType للتفاصيل - القالب '{}' مااتعملش"
                         .format(spec["name"]))
                    continue
                if src is None:
                    src = ViewDrafting.Create(doc, vft.Id)
                    temp = True

            if not src.IsViewValidForTemplateCreation():
                warn(u"العرض المصدر مش صالح لصناعة قالب: " + spec["name"])
                if temp:
                    doc.Delete(src.Id)
                continue

            tpl = src.CreateViewTemplate()
            try:
                tpl.Name = spec["name"]
            except Exception as ex:
                warn(u"مش قادر أسمي القالب '{}': {}".format(spec["name"], _s(ex)))

            apply_template_settings(tpl, spec["scale"], spec["detail"],
                                    spec["proj"], spec["cut"], spec["halftone"],
                                    Color(0, 0, 0))
            ok(u"اتعمل قالب: " + spec["name"])

            if temp:
                try:
                    doc.Delete(src.Id)     # نشيل العرض المؤقت، القالب بيفضل
                except Exception:
                    pass
        except Exception as ex:
            warn(u"فشل بناء القالب '{}': {}".format(spec["name"], _s(ex)))
            if temp and src is not None:
                try:
                    doc.Delete(src.Id)
                except Exception:
                    pass


# ============================================================================
#  9) إعدادات المشروع: الوحدات ودقة الأبعاد
# ============================================================================
def set_project_units():
    if SpecTypeId is None or UnitTypeId is None:
        warn(u"نسخة Revit دي مفيهاش SpecTypeId - تم تخطي ضبط الوحدات")
        return
    try:
        units = doc.GetUnits()
    except Exception as ex:
        warn(u"مش قادر أقرأ وحدات المشروع: " + _s(ex))
        return

    lu = CONFIG["length_unit"]
    if lu == "cm":
        len_unit, len_acc = u"Centimeters", 0.1
    elif lu == "m":
        len_unit, len_acc = u"Meters", 0.001
    else:
        len_unit, len_acc = u"Millimeters", 1.0

    wanted = [
        (u"Length", len_unit, len_acc, u"الطول"),
        (u"Area", u"SquareMeters", 0.01, u"المساحة"),
        (u"Volume", u"CubicMeters", 0.001, u"الحجم"),
        (u"Angle", u"Degrees", 0.1, u"الزوايا"),
        (u"ReinforcementDiameter", u"Millimeters", 1.0, u"قطر التسليح"),
        (u"ReinforcementLength", u"Meters", 0.01, u"طول التسليح"),
    ]
    done = []
    for spec_name, unit_name, acc, label in wanted:
        spec = getattr(SpecTypeId, spec_name, None)
        unit = getattr(UnitTypeId, unit_name, None)
        if spec is None or unit is None:
            info(u"وحدة مش متاحة في النسخة دي: " + label)
            continue
        try:
            fo = FormatOptions(spec)
            fo.SetUnitTypeId(unit)
            try:
                fo.Accuracy = acc
            except Exception:
                pass
            units.SetFormatOptions(spec, fo)
            done.append(label)
        except Exception as ex:
            warn(u"مش قادر أظبط وحدة {}: {}".format(label, _s(ex)))
    try:
        doc.SetUnits(units)
        ok(u"اتظبطت الوحدات: " + u"، ".join(done))
    except Exception as ex:
        warn(u"مش قادر أحفظ الوحدات: " + _s(ex))


# ============================================================================
#  10) أسماء المناسيب بالعربي (البدروم / الأرضي / الأول ...)
# ============================================================================
def looks_ours_level_name(name):
    low = (name or u"").strip().lower()
    if not low:
        return True
    # ملاحظة: "منسوب" مش في القائمة بقصد - أي منسوب اسمه بيبدأ بـ"منسوب"
    # يبقى ده اسم انت حاطه بنفسك، والسكريبت بيسيبه زي ما هو
    prefixes = list(LEVEL_NAMES) + [u"بدروم", u"level", u"المستوى",
                                    u"المستوي", u"storey", u"story"]
    for pref in prefixes:
        if low.startswith(pref.lower()):
            return True
    return False


def level_name_for(elev_m, idx_above, idx_below):
    """اسم المنسوب: الدور الأرضي (+0.00) / الدور الأول (+3.50) / بدروم 1 (-3.00)"""
    if elev_m < -0.0005:
        base = u"بدروم {}".format(idx_below)
    else:
        # LEVEL_NAMES[0] = البدروم، فالأرضي = [1] والأول = [2] ...
        k = idx_above + 1
        if k < len(LEVEL_NAMES):
            base = LEVEL_NAMES[k]
        else:
            base = u"الدور {}".format(idx_above)
    return u"{} ({:+.2f})".format(base, elev_m)


def rename_levels():
    if not CONFIG["rename_levels"]:
        info(u"إعادة تسمية المناسيب متوقفة من الإعدادات")
        return
    levels = list(FilteredElementCollector(doc).OfClass(Level))
    if not levels:
        warn(u"مفيش مناسيب في المشروع")
        return
    try:
        levels.sort(key=lambda l: l.Elevation)
    except Exception:
        pass

    below = [l for l in levels if l.Elevation < -0.0005]
    above = [l for l in levels if l.Elevation >= -0.0005]

    plan = []
    # البدروم: الأقرب للأرضي = بدروم 1
    i = 0
    for l in reversed(below):
        i += 1
        plan.append((l, level_name_for(l.Elevation * 0.3048, 0, i)))
    # فوق الأرضي: الأرضي ثم الأول ثم الثاني ...
    j = 0
    for l in above:
        plan.append((l, level_name_for(l.Elevation * 0.3048, j, 0)))
        j += 1

    renamed = 0
    for l, new_name in plan:
        try:
            old = l.Name
            if not looks_ours_level_name(old):
                info(u"سبت المنسوب '{}' زي ما هو (اسم انت حاطه)".format(old))
                continue
            if new_name == old:
                continue
            l.Name = new_name
            renamed += 1
        except Exception as ex:
            warn(u"مش قادر أسمي منسوب: " + _s(ex))
    if renamed:
        ok(u"اتسمى {} منسوب بأسماء عربية (البدروم/الأرضي/الأول ...)".format(renamed))


# ============================================================================
#  11) أسماء المحاور بالعربي (A B C -> أ ب ج)
# ============================================================================
def rename_grids():
    if not CONFIG["rename_grids"]:
        info(u"إعادة تسمية المحاور متوقفة من الإعدادات")
        return
    renamed = 0
    skipped = 0
    for g in FilteredElementCollector(doc).OfClass(Grid):
        try:
            nm = (g.Name or u"").strip()
            if len(nm) != 1:
                continue
            up = nm.upper()
            if up < u"A" or up > u"Z":
                continue
            idx = ord(up) - ord(u"A")
            if idx >= len(GRID_LETTERS):
                continue
            g.Name = GRID_LETTERS[idx]
            renamed += 1
        except Exception:
            skipped += 1
    if renamed:
        ok(u"اتسمى {} محور بحروف عربية (أ، ب، ج ...)".format(renamed))
    if skipped:
        info(u"{} محور ماتسماش (غالباً فيه محور بنفس الاسم الجديد)".format(skipped))


# ============================================================================
#  12) اللوحات - مقاسات وتايتل بلوك
# ============================================================================
def title_block_types():
    out = []
    try:
        col = FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_TitleBlocks)
        for t in col.WhereElementIsElementType():
            out.append(t)
    except Exception:
        pass
    return out


def pick_title_block(tbs, size_name):
    """يدور على تايتل بلوك اسمه فيه A1/A3 ... وإلا يرجّع الأول."""
    low = size_name.lower()
    for t in tbs:
        try:
            if low in (t.Name or u"").lower():
                return t, True
        except Exception:
            pass
    return (tbs[0] if tbs else None), False


def build_sheets():
    if not CONFIG["create_sheets"]:
        info(u"اللوحات متوقفة من الإعدادات")
        return
    tbs = title_block_types()
    if not tbs:
        warn(u"مفيش تايتل بلوك في المشروع - اللوحات ماتعملتش. "
             u"حمّل تايتل بلوك A1/A3 بتاع المكتب وبعدين شغّل السكريبت تاني.")
        return

    existing = set()
    try:
        for s in FilteredElementCollector(doc).OfClass(ViewSheet):
            try:
                existing.add((s.SheetNumber or u"").strip())
            except Exception:
                pass
    except Exception:
        pass

    plan = [
        (u"IN-S-000", u"غلاف وبيانات المشروع", u"A1"),
        (u"IN-S-001", u"مساقط إنشائية", u"A1"),
        (u"IN-S-002", u"تفاصيل إنشائية", u"A3"),
        (u"IN-S-003", u"جداول حديد التسليح BBS", u"A3"),
    ]
    made = 0
    missing_size = []
    for number, name, size in plan:
        if number in existing:
            continue
        tb, matched = pick_title_block(tbs, size)
        if tb is None:
            continue
        if not matched:
            missing_size.append(size)
        try:
            sh = ViewSheet.Create(doc, tb.Id)
            try:
                sh.SheetNumber = number
            except Exception:
                pass
            try:
                sh.Name = name
            except Exception:
                pass
            made += 1
        except Exception as ex:
            warn(u"مش قادر أعمل اللوحة '{}': {}".format(number, _s(ex)))
    if made:
        ok(u"اتعملت {} لوحة بأرقام IN-S-000 لحد IN-S-003".format(made))
    if missing_size:
        info(u"مفيش تايتل بلوك اسمه فيه {} - استخدمت أول تايتل بلوك موجود. "
             u"حمّل تايتل بلوك بالمقاس الصح.".format(u"/".join(sorted(set(missing_size)))))


# ============================================================================
#  13) إعداد الطباعة (أسود)
# ============================================================================
def set_black_print():
    if not CONFIG["black_print"]:
        return
    try:
        pm = doc.PrintManager
        cur = pm.PrintSetup.CurrentPrintSetting
        params = getattr(cur, "PrintParameters", None) or cur
        params.ColorDepth = ColorDepthType.BlackLine
        try:
            params.ReplaceHalftoneWithThinLines = True
            params.HideReforWorkPlanes = True
        except Exception:
            pass
        ok(u"إعداد الطباعة اتحول لأسود (Black lines)")
    except Exception as ex:
        warn(u"مش قادر أظبط إعداد الطباعة (ده مش بيوقف باقي الشغل): " + _s(ex))


# ============================================================================
#  14) سجل المصادر - كل قيمة ومن أين جاءت
# ============================================================================
def source_ledger():
    rows = []

    def add(group, item, value, src, ref):
        rows.append({"group": group, "item": item, "value": _s(value),
                     "src": src, "ref": ref})

    for k in sorted(ECP_FACTORS.keys()):
        d = ECP_FACTORS[k]
        add(u"معاملات", k, d["v"], d["src"], d["ref"])
    add(u"معاملات", u"fy في التصميم", FY_DESIGN_CAP["v"], FY_DESIGN_CAP["src"], FY_DESIGN_CAP["ref"])

    for g in CONCRETE_GRADES:
        v = grade_values(g)
        add(u"خرسانة", g["name"],
            u"fcu={} fcd={} fctr={} Ec={}".format(_fmt(g["fcu"], 0), _fmt(v["fcd"], 2),
                                                  _fmt(v["fctr"], 2), _fmt(v["ec"], 0)),
            g["src"], u"رتبة {} كجم/سم2 - {}".format(g["kgcm2"], g["use"]))
    for st in STEEL_GRADES:
        v = steel_values(st)
        add(u"حديد", st["name"], u"fy={} fyd={}".format(_fmt(st["fy"], 0), _fmt(v["fyd"], 1)),
            st["src"], st["std"] + u" - " + st["ar"])
    for b in BAR_SIZES:
        add(u"أقطار", u"Ø{}".format(b["dia"]), u"{} كجم/م".format(_fmt(b["kg_m"], 3)),
            b["src"], b["note"] or u"مواصفات منتج السوق")
    add(u"أقطار", u"طول السيخ", BAR_STOCK_LENGTH["v"], BAR_STOCK_LENGTH["src"], BAR_STOCK_LENGTH["ref"])

    for c in COVER_EXPOSURE:
        add(u"غطاء", u"تعرض {}".format(c["cls"]),
            u"{} / {} مم".format(c["le25"], c["gt25"]), "G", u"جدول 13-4 - " + c["desc"])
    add(u"غطاء", u"حد أدنى", u"قطر أكبر سيخ", "G", COVER_RULE_MIN_BAR["ref"])
    add(u"غطاء", u"حريق أعمدة", u"/".join([_s(x) for x in COVER_FIRE_COLUMN["cover"]]),
        "G", COVER_FIRE_COLUMN["ref"])
    add(u"غطاء", u"عرف المكاتب",
        u"بلاطة {} كمرة {} عمود {} قاعدة {}".format(COVER_PRACTICE["slab"], COVER_PRACTICE["beam"],
                                                    COVER_PRACTICE["column"], COVER_PRACTICE["foundation"]),
        COVER_PRACTICE["src"], COVER_PRACTICE["ref"])

    for k in sorted(LIMITS.keys()):
        d = LIMITS[k]
        add(u"نسب وتباعد", k, d["v"], d["src"], d["ref"])
    for row in MIN_RATIO_BY_GRADE:
        add(u"نسب وتباعد", u"أقل نسبة fy={}".format(_fmt(row["fy"], 0)),
            u"{}%".format(_fmt(row["pct"], 3)), row["src"], row["ref"])
    for k in sorted(BENDS.keys()):
        d = BENDS[k]
        add(u"انحناءات", k, d["v"], d["src"], d["ref"])
    for k in sorted(LAPS.keys()):
        d = LAPS[k]
        add(u"تراكب", k, d["v"], d["src"], d["ref"])

    for s in SHEET_SIZES:
        add(u"لوحات", s["name"], u"{}x{}".format(s["w"], s["h"]), s["src"], u"مقاس ورق قياسي")
    add(u"لوحات", u"توزيع المقاسات", SHEET_RULE["v"], SHEET_RULE["src"], SHEET_RULE["ref"])
    add(u"لوحات", u"سماكات الخطوط", u"/".join([_fmt(v, 2) for k, v in sorted(LINEWEIGHTS.items())]),
        LINEWEIGHTS_SRC["src"], LINEWEIGHTS_SRC["ref"])
    add(u"تسمية", u"المناسيب", u"، ".join(LEVEL_NAMES[:5]), NAMING_SRC["src"], NAMING_SRC["ref"])
    add(u"تسمية", u"المحاور", u"، ".join(GRID_LETTERS[:8]), NAMING_SRC["src"], NAMING_SRC["ref"])
    return rows


def print_ledger():
    rows = source_ledger()
    counts = {}
    for r in rows:
        counts[r["src"]] = counts.get(r["src"], 0) + 1

    LOG.append(u"")
    LOG.append(u"مصادر القيم في القالب:")
    for tag in ("G", "E", "X", "P", "U"):
        if tag in counts:
            LOG.append(u"  {} : {} قيمة".format(SRC[tag], counts[tag]))

    unresolved = [r for r in rows if r["src"] == "U"]
    if unresolved:
        LOG.append(u"")
        LOG.append(u"قيم غير مؤكدة (محتاجة نص الكود الرسمي):")
        for r in unresolved:
            LOG.append(u"  - {}: {}".format(r["item"], r["ref"]))
    return rows


# ============================================================================
#  15) التنفيذ
# ============================================================================
def prepare_shared_parameters():
    """تجهيز ملف البارامترات المشتركة - قبل أي Transaction."""
    if not CONFIG["add_ecp_parameters"]:
        return None
    app = doc.Application
    path = _shared_param_file(app)
    if not path:
        return None
    try:
        return app.OpenSharedParameterFile()
    except Exception as ex:
        warn(u"مش قادر أفتح ملف البارامترات المشتركة: " + _s(ex))
        return None


def main():
    if doc is None:
        return u"مفيش مشروع مفتوح في ريفيت."

    global existing_names
    LOG.append(u"باني قالب ريفيت 2023 - " + VERSION)
    existing_names = existing_schedule_names()
    materials = model_material_names()
    info(u"عدد المواد في الموديل: {}".format(len(materials)))

    shared_file = None
    if CONFIG["add_ecp_parameters"]:
        try:
            shared_file = prepare_shared_parameters()
        except Exception as ex:
            warn(u"خطأ في تجهيز ملف البارامترات: " + _s(ex))

    TransactionManager.Instance.EnsureInTransaction(doc)
    try:
        # 1) البارامترات المشتركة
        try:
            build_ecp_parameters(shared_file)
        except Exception as ex:
            warn(u"خطأ في البارامترات المشتركة: " + _s(ex))

        # 2) الجداول
        for spec in schedule_specs(materials):
            try:
                build_schedule(spec)
            except Exception as ex:
                warn(u"خطأ في جدول '{}': {}".format(spec["name"], _s(ex)))

        # 2-ب) تنبيه: فئات مش موجودة في الموديل
        for bic_name, label in [(u"OST_Rebar", u"حديد"),
                                (u"OST_StructuralFoundation", u"أساسات"),
                                (u"OST_StructuralColumns", u"أعمدة"),
                                (u"OST_StructuralFraming", u"كمرات"),
                                (u"OST_Floors", u"بلاطات")]:
            n = count_elements(bic_name)
            if n == 0:
                info(u"الموديل مفيهوش {} مرسوم دلوقتي - الجدول اتعمل فاضي "
                     u"وهيتملي لوحده أول ما ترسم".format(label))

        # 3) لوحة مراجع الكود
        try:
            build_ecp_notes_view()
        except Exception as ex:
            warn(u"خطأ في لوحة مراجع الكود: " + _s(ex))

        # 4) القوالب
        try:
            build_templates()
        except Exception as ex:
            warn(u"خطأ في قوالب المساقط: " + _s(ex))

        # 5) الوحدات
        try:
            set_project_units()
        except Exception as ex:
            warn(u"خطأ في الوحدات: " + _s(ex))

        # 6) المناسيب
        try:
            rename_levels()
        except Exception as ex:
            warn(u"خطأ في المناسيب: " + _s(ex))

        # 7) المحاور
        try:
            rename_grids()
        except Exception as ex:
            warn(u"خطأ في المحاور: " + _s(ex))

        # 8) اللوحات
        try:
            build_sheets()
        except Exception as ex:
            warn(u"خطأ في اللوحات: " + _s(ex))

        # 9) الطباعة
        try:
            set_black_print()
        except Exception as ex:
            warn(u"خطأ في الطباعة: " + _s(ex))
    finally:
        TransactionManager.Instance.TransactionTaskDone()

    LOG.append(u"")
    LOG.append(u"خلص. راجع: الجداول في Project Browser، لوحة مراجع الكود في "
               u"Drafting Views، والقوالب في View Templates.")
    try:
        print_ledger()
    except Exception as ex:
        warn(u"خطأ في سجل المصادر: " + _s(ex))
    return u"\n".join(LOG)


OUT = main()
