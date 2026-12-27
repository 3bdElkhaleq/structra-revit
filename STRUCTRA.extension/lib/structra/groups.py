# -*- coding: utf-8 -*-
"""مجموعات الأدوات — زرار واحد بيفتح نافذة فيها أدوات المجموعة.

كل صف في النافذة = أداة: أيقونة + الاسم العربي، والاسم الإنجليزي في سطر تحته.
الصف بينفّذ نفس المحرك اللي الزرار القديم كان بينفّذه.
"""
import os

from structra import buttons, specs

# (key, عنوان المجموعة عربي, إنجليزي, [(عنوان عربي, إنجليزي, engine, specs, icon, note, preset)])
GROUPS = [
    ("grids", u"أدوات المحاور", u"Grid tools", [
        (u"المناسيب والمحاور", u"Levels & Grids", "levels_grids", "levels_grids", "levels",
         u"إنشاء المناسيب والمحاور من قايمة", None),
        (u"أعمدة من المحاور", u"Columns from Grids", "columns_model", "columns_model", "cols_grid",
         u"أعمدة على تقاطعات المحاور", None),
        (u"كمرات من المحاور", u"Beams from Grids", "beams_model", "beams_model", "beams_grid",
         u"كمرات بين المحاور", None),
        (u"بلاطات من المحاور", u"Slabs from Grids", "slabs_model", "slabs_model", "slabs_grid",
         u"بلاطات بين المحاور", None),
        (u"قواعد من المحاور", u"Footings from Grids", "footings_model", "footings_model", "foot_grid",
         u"قواعد تحت الأعمدة", None),
        (u"السلم", u"Stair Model", "stairs_model", "stairs_model", "stairs",
         u"سلم بين منسوبين", None),
        (u"محاور من رسم", u"Grids from DWG", "dwg_grids", "dwg_grids", "dwg",
         u"يقرا خطوط المحاور من رسم DWG", None),
    ]),
    ("import", u"الاستيراد والإعداد", u"Import & setup", [
        (u"استيراد رسم", u"CAD Import", "cad_import", "cad_import", "dwg",
         u"يقرا لوحة DXF ويبني الأعمدة والحوائط على منسوب واحد بتقرير لكل لاير", None),
        (u"تشغيل ملف مواصفات", u"Run Spec File", "spec_run", "spec_run", "import",
         u"ينفّذ ملف JSON من أي وكيل AI بنفس تحقق الفورم ويكتب ملف النتيجة", None),
        (u"استيراد إكسل", u"Excel Import", "excel_import_btn", "excel_import", "excel",
         u"قراءة ملف الإكسل والتحقق والتنفيذ صف صف", None),
        (u"بارامترات الإضافة", u"Shared Parameters", "setup_params", "setup_params", "params",
         u"ربط بارامترات الإضافة بالفئات", None),
        (u"إعدادات الموديل", u"AI Settings", "ai_settings", "ai_settings", "ai",
         u"اختياري: تشغيل نموذج لغوي — مقفول افتراضيًا وكل حاجة شغالة من غيره", None),
    ]),
    ("details", u"التفاصيل والشيتات", u"Details & sheets", [
        (u"سكشنات وتفاصيل", u"Sections", "sections_create", "sections_create", "sections",
         u"سكشن عند السند ومنتصف البحر", None),
        (u"تقسيم العروض", u"Views Layout", "views_layout", "views_layout", "layout",
         u"توزيع العروض على الشيت", None),
        (u"الشيتات", u"Sheets", "sheets_create", "sheets_create", "sheets",
         u"إنشاء شيتات برقم وتايتل بلوك", None),
        (u"التايتل بلوك", u"Title Block", "titleblock_fill", "titleblock_fill", "titleblock",
         u"تعبئة بيانات التايتل بلوك", None),
        (u"ترقيم الأسياخ", u"Bar Marks", "bar_marks", "bar_marks", "barmark",
         u"ترقيم الأسياخ وربطها بالـBBS", None),
    ]),
    ("rebar", u"أدوات التسليح", u"Reinforcement", [
        (u"تاجات الحديد", u"Rebar Tags", "rebar_tags", "rebar_tags", "tag",
         u"تاجات تلقائية على الحديد: MRA للمجموعات وتاج مفرد كبديل، بلا تراكب", None),
        (u"القواعد المنفصلة", u"Isolated Footings", "footings", "footings", "footing",
         u"شبكات سفلية وعلوية وروابط", None),
        (u"القواعد المشتركة", u"Combined Footings", "footings_combined", "footings_combined", "footing2",
         u"قواعد مشتركة بشريط رابط", None),
        (u"اللبشة", u"Raft", "raft", "raft", "raft", u"شبكة سفلية وعلوية للبشة", None),
        (u"الميدة", u"Grade Beam", "mieda", "mieda", "mieda", u"تسليح الميدة", None),
        (u"الأعمدة", u"Columns", "columns", "columns", "column", u"أسياخ رأسية وكانات", None),
        (u"الكمرات", u"Beams", "beams", "beams", "beam", u"سفلي وعلوي وكانات", None),
        (u"بلاطة سوليد", u"Solid Slab", "slab_solid", "slab_solid", "slab", u"شبكة سفلية", None),
        (u"فلات سلاب", u"Flat Slab", "slab_flat", "slab_flat", "slab_flat",
         u"شبكة وشرايط عمود", None),
        (u"هولو بلوك", u"Hollow Block", "slab_hollow", "slab_hollow", "slab_hollow",
         u"أعصاب وبلاطة تغطية", None),
        (u"السلالم", u"Stairs", "stairs", "stairs", "stairs2", u"تسليح السلم", None),
        (u"الكوابيل", u"Cantilever", "cantilever", "cantilever", "cantilever",
         u"تسليح الكابولي", None),
        (u"حوائط ساندة", u"Retaining Wall", "wall_retaining", "wall_retaining", "retaining",
         u"تسليح الحائط الساند", None),
        (u"الشدات", u"Formwork", "formwork", "formwork", "formwork", u"مساحات الشدات", None),
    ]),
    ("reports", u"التقارير", u"Reports", [
        (u"تقرير يومي", u"Daily Report", "documents", "doc_daily", "daily",
         u"تقرير يومي بالعناصر المنفذة", {"type": "daily"}),
        (u"تقرير أسبوعي", u"Weekly Report", "documents", "doc_weekly", "weekly",
         u"تقرير أسبوعي", {"type": "weekly"}),
    ]),
]

BY_KEY = dict((g[0], g) for g in GROUPS)

# عناوين صغيرة جوه القوايم الطويلة: (العنوان, عدد الصفوف)
SECTIONS = {
    "rebar": [(u"التاجات", 1), (u"الأساسات", 4), (u"الأعمدة والكمرات", 2),
              (u"البلاطات", 3), (u"أخرى", 4)],
    "details": [(u"السكشنات والعروض", 2), (u"الشيتات", 3)],
    "grids": [(u"المناسيب", 1), (u"العناصر من المحاور", 5), (u"من الرسم", 1)],
}


def sections(key, count):
    """يقسّم صفوف المجموعة لعناوين. لو مفيش تعريف، قسم واحد."""
    spec = SECTIONS.get(key)
    if not spec:
        return [(None, 0, count)]
    out, i = [], 0
    for title, n in spec:
        n = min(n, count - i)
        if n <= 0:
            break
        out.append((title, i, i + n))
        i += n
    if i < count:
        out.append((None, i, count))
    return out


def entries(key):
    g = BY_KEY.get(key)
    return list(g[3]) if g else []


def title(key):
    g = BY_KEY.get(key)
    return (g[1], g[2]) if g else (key, key)


def icon_path(kind):
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons", u"%s.png" % (kind,))
    return p if os.path.exists(p) else None


def run_entry(entry, show_report=True):
    """ينفّذ صف واحد: نفس المحرك ونفس حقول الفورم اللي الزرار القديم كان بيستخدمها."""
    ar, en, engine, spec_key, icon, note, preset = entry
    fields = specs.ALL.get(spec_key) or []
    if engine in ("excel_import_btn", "setup_params"):
        return _run_button_script(engine, show_report=show_report)
    return buttons.run(engine, fields, ar, note=note,
                       needs_selection=(engine not in ("documents",)),
                       show_report=show_report, preset=preset)


def _run_button_script(kind, show_report=True):
    """أدوات المجموعة اللي مش محركات: استيراد الإكسل / بارامترات STRUCTRA."""
    from structra import tools_excel
    if kind == "excel_import_btn":
        return tools_excel.run_excel(show_report=show_report)
    return tools_excel.run_setup(show_report=show_report)


def run_group(key):
    """يفتح نافذة المجموعة، وينفّذ اللي يتختار."""
    from structra import picker
    items = entries(key)
    if not items:
        return None
    ar, en = title(key)
    choice = picker.choose(ar, en, items, sections(key, len(items)))
    if choice is None:
        return None
    return run_entry(choice)
