# -*- coding: utf-8 -*-
"""حقول الفورم لكل زرار.

قواعد:
  - كل الأطوال بالمتر/السم/الملي (unit) والتحويل جوه الكود بس.
  - أي قيمة مش في الدليل بتتساب فاضية (None) — مفيش رقم مخترع.
"""

# ---------------------------------------------------------------------------
#  حقول مشتركة لكل سكريبتات التسليح
# ---------------------------------------------------------------------------
EXPOSURE = {"key": "exposure_class", "label": u"قسم التعرض (I-IV)", "kind": "combo",
            "options": [u"I", u"II", u"III", u"IV"], "default": u"II",
            "hint": u"جدول 4-13 — II اختيار افتراضي، راجعه"}
FCU = {"key": "fcu_n_mm2", "label": u"مقاومة الخرسانة fcu", "kind": "number",
       "default": None, "hint": u"N/mm² — فاضية = يقراها من العنصر"}
LD = {"key": "ld_mm", "label": u"طول التماسك Ld", "kind": "number", "unit": "mm",
      "default": None, "hint": u"مش في الدليل — فاضية = الفحص متوقف"}
HOOK = {"key": "hook_extension_s_mm", "label": u"طول الجنش S", "kind": "number",
        "unit": "mm", "default": None, "hint": u"مش في الدليل (جدول 3-2 صورة)"}
COVER = {"key": "cover_override_mm", "label": u"غطاء ثابت (اختياري)", "kind": "number",
         "unit": "mm", "default": None, "hint": u"فاضية = يستخدم جدول 4-13"}
STEEL = {"key": "steel_type", "label": u"نوع الصلب", "kind": "combo",
         "options": [u"hss", u"mild"], "default": u"hss",
         "hint": u"بند 3-3 — hss عالي المقاومة / mild طري"}


def _len(key, label, unit=u"mm", default=None, hint=None, cfg=None):
    f = {"key": key, "label": label, "kind": "number", "unit": unit,
         "default": default, "hint": hint or u""}
    if cfg:
        f["config"] = cfg
    return f


#  حقول التسليح بقت بالشكل اللي المهندس بيكتبه فعلاً (rebar.py):
#  fcu + غطاء + عدد فاي قطر + قطر ومسافة الكانة + جنش (مقفول افتراضيًا).
#  قسم التعرض ونوع الصلب وLd وطول الجنش مبقوش أسئلة في الفورم — قيم افتراضية
#  في الكود، وتتعدل من STRUCTRA_rebar.json لو حب.
from structra import rebar as _rb

COMMON = [_rb.FCU_FIELD, _rb.COVER_FIELD]

FOOTINGS = _rb.fields("footings")
COLUMNS = _rb.fields("columns")
BEAMS = _rb.fields("beams")
SLAB_SOLID = _rb.fields("slab_solid")
SLAB_FLAT = _rb.fields("slab_flat")
SLAB_HOLLOW = _rb.fields("slab_hollow")
FOOTINGS_COMBINED = _rb.fields("footings_combined")
RAFT = _rb.fields("raft")
MIEDA = _rb.fields("mieda")
WALL_RETAINING = _rb.fields("wall_retaining")
STAIRS = _rb.fields("stairs")
CANTILEVER = _rb.fields("cantilever")
FORMMWORK = [
    _len("slab_thickness_mm", u"سماكة البلاطة (تخصم من الشدة)", "mm", None, u"اختياري"),
]

# ---------------------------------------------------------------------------
#  النمذجة
# ---------------------------------------------------------------------------
LEVELS_GRIDS = [
    {"key": "adjust_existing_elevations", "label": u"تعديل مناسيب موجودة؟", "kind": "bool",
     "default": False, "hint": u"مقفول = مفيش تعديل على أي منسوب موجود"},
    {"key": "create_plan_views", "label": u"عمل مسقط لكل منسوب", "kind": "bool",
     "default": True, "hint": u""},
]
COLUMNS_MODEL = [
    _len("default_size_b", u"عرض العمود b", u"cm", 30, u"مقاس عام لكل المناسيب", "default_size_b"),
    _len("default_size_h", u"عمق العمود h", u"cm", 50, u"", "default_size_h"),
    {"key": "levels", "label": u"المناسيب (فاصلة بينهم)", "kind": "text",
     "default": u"", "hint": u"فاضي = كل المناسيب"},
]
BEAMS_MODEL = [
    _len("default_size_b", u"عرض الكمرة b", u"cm", 25, u"", "default_size_b"),
    _len("default_size_d", u"عمق الكمرة d", u"cm", 60, u"", "default_size_d"),
    _len("top_offset_mm", u"وش الكمرة تحت المنسوب", u"mm", 0, u""),
]
SLABS_MODEL = [
    _len("default_thickness_mm", u"سماكة البلاطة", u"cm", 15, u""),
]
FOOTINGS_MODEL = [
    _len("default_b", u"عرض القاعدة b", u"cm", 160, u"", "default_b_cm"),
    _len("default_l", u"طول القاعدة l", u"cm", 160, u"", "default_l_cm"),
    _len("default_t", u"سمك القاعدة t", u"cm", 40, u"", "default_t_cm"),
    {"key": "footing_level", "label": u"منسوب القواعد", "kind": "text", "default": u"",
     "hint": u"فاضي = أقل منسوب"},
]
OPENINGS = []
STAIRS_MODEL = [
    {"key": "base_level", "label": u"منسوب البداية", "kind": "text", "default": u"Ground Floor"},
    {"key": "top_level", "label": u"منسوب النهاية", "kind": "text", "default": u"First Floor"},
    _len("run_width_mm", u"عرض الدروة", u"cm", 120, u""),
    _len("tread_mm", u"عمق النائمة", u"cm", 30, u""),
    _len("max_riser_mm", u"أقصى ارتفاع قائمة", u"cm", 17.5, u"راجعه على الكود عندك"),
    {"key": "direction", "label": u"الاتجاه", "kind": "combo",
     "options": [u"+X", u"-X", u"+Y", u"-Y"], "default": u"+X"},
]

# ---------------------------------------------------------------------------
#  الشوب دروينج
# ---------------------------------------------------------------------------
SHEETS_CREATE = [
    {"key": "prefix", "label": u"بادئة رقم الشيت", "kind": "text", "default": u"SD-"},
    {"key": "start_no", "label": u"يبدأ من رقم", "kind": "number", "default": 1},
    {"key": "revision", "label": u"المراجعة", "kind": "text", "default": u"0"},
]
SECTIONS = [
    {"key": "section_scale", "label": u"مقياس السكشن 1:", "kind": "number", "default": 50},
    {"key": "detail_scale", "label": u"مقياس التفصيلة 1:", "kind": "number", "default": 20},
    {"key": "support_ratio", "label": u"موضع السند (نسبة من البحر)", "kind": "number",
     "default": 0.12, "hint": u"0.12 = 12% من البحر"},
]
VIEWS_LAYOUT = [
    {"key": "cols", "label": u"عدد الأعمدة في الشيت", "kind": "number", "default": 0,
     "hint": u"0 = تلقائي"},
    _len("gap_mm", u"المسافة بين العروض", u"mm", 15, u""),
    _len("margin_mm", u"هامش الشيت", u"mm", 12, u""),
]
BBS = [
    {"key": "schedule_name", "label": u"اسم الجدول", "kind": "text", "default": u"STRUCTRA BBS",
     "hint": u"لو موجود بنفس الاسم بيتحدّث"},
    _len("x_mm", u"موضع الجدول X على الشيت", u"mm", 470, u""),
    _len("y_top_mm", u"موضع الجدول Y على الشيت", u"mm", 470, u""),
    {"key": "only_structra", "label": u"حديد STRUCTRA بس", "kind": "bool", "default": True},
]
TITLEBLOCK = [
    {"key": "project", "label": u"اسم المشروع", "kind": "text", "default": u""},
    {"key": "project_no", "label": u"رقم المشروع", "kind": "text", "default": u""},
    {"key": "owner", "label": u"المالك", "kind": "text", "default": u""},
    {"key": "consultant", "label": u"الاستشاري", "kind": "text", "default": u""},
    {"key": "structural_class", "label": u"التصنيف الإنشائي", "kind": "text", "default": u""},
]
BAR_MARKS = [
    {"key": "prefix", "label": u"بادئة العلامة", "kind": "text", "default": u""},
    {"key": "start", "label": u"يبدأ من", "kind": "number", "default": 1},
    {"key": "per_host", "label": u"ترقيم منفصل لكل عنصر", "kind": "bool", "default": True},
]

DWG_GRIDS = [
    _len("min_length_mm", u"أقل طول خط يبقى محور", u"mm", 2000, u""),
    _len("merge_tol_mm", u"مسامحة دمج الخطوط المتوازية", u"mm", 25, u""),
    {"key": "angle_tol_deg", "label": u"مسامحة الاستقامة", "kind": "number", "default": 1.5,
     "hint": u"درجات — أفقي/رأسي"},
    _len("label_max_dist_mm", u"أقصى مسافة لقراءة اسم المحور", u"mm", 1500, u""),
    {"key": "create", "label": u"تنفيذ بعد المعاينة", "kind": "bool", "default": True},
]

DWG_WALLS = [
    {"key": "scale_factor", "label": u"معامل المقياس", "kind": "number", "default": 1.0,
     "hint": u"1.0 = الرسم 1:1"},
    _len("min_len_mm", u"أقل طول حائط", u"mm", 800, u""),
    _len("wall_height_mm", u"ارتفاع الحائط", u"cm", 300, u""),
    {"key": "create_walls", "label": u"رسم بعد المعاينة", "kind": "bool", "default": True},
]

SPEC_RUN = [
    {"key": "spec_path", "label": u"مسار ملف المواصفات (JSON)", "kind": "text",
     "default": u"", "hint": u"ملف يكتبه أي وكيل AI أو إنسان — الإضافة تنفّذه"},
    {"key": "write_result", "label": u"اكتب ملف النتيجة", "kind": "bool", "default": True,
     "hint": u"بجانب الملف: <الاسم>.result.json"},
]

CAD_IMPORT = [
    {"key": "dxf_path", "label": u"مسار ملف DXF", "kind": "text", "default": u"",
     "hint": u"لوحة الدور (DWG لازم يتحول DXF أول)"},
    {"key": "level_name", "label": u"المنسوب", "kind": "text", "default": u"",
     "hint": u"فاضي = Ground Floor"},
    {"key": "create_columns", "label": u"ابني الأعمدة", "kind": "bool", "default": True},
    {"key": "create_walls", "label": u"ابني الحوائط", "kind": "bool", "default": True},
    {"key": "save_mapping", "label": u"احفظ خريطة اللايرات", "kind": "bool", "default": False},
]

ALL = {
    "spec_run": SPEC_RUN, "cad_import": CAD_IMPORT,
    "footings": FOOTINGS, "columns": COLUMNS, "beams": BEAMS,
    "slab_solid": SLAB_SOLID, "slab_flat": SLAB_FLAT, "slab_hollow": SLAB_HOLLOW,
    "footings_combined": FOOTINGS_COMBINED, "raft": RAFT, "mieda": MIEDA,
    "formwork": FORMMWORK, "wall_retaining": WALL_RETAINING, "stairs": STAIRS,
    "cantilever": CANTILEVER,
    "levels_grids": LEVELS_GRIDS, "columns_model": COLUMNS_MODEL,
    "beams_model": BEAMS_MODEL, "slabs_model": SLABS_MODEL,
    "footings_model": FOOTINGS_MODEL, "openings": OPENINGS,
    "stairs_model": STAIRS_MODEL, "dwg_grids": DWG_GRIDS, "dwg_walls": DWG_WALLS,
    "sheets_create": SHEETS_CREATE, "sections_create": SECTIONS,
    "views_layout": VIEWS_LAYOUT, "bbs_schedule": BBS,
    "titleblock_fill": TITLEBLOCK, "bar_marks": BAR_MARKS,
}

# ---------------------------------------------------------------------------
#  البنود الجديدة (١-١٤) + المخصوص
# ---------------------------------------------------------------------------
OPENINGS_PROJ = [
    {"key": "mode", "label": u"النوع / Type", "kind": "combo",
     "options": [u"door", u"window"], "default": u"door",
     "hint": u"door = أبواب · window = شبابيك"},
    {"key": "link_name", "label": u"اسم الموديل المربوط (اختياري)", "kind": "text",
     "default": u"", "hint": u"فاضي = كل المربوط + المشروع الحالي"},
    _len("tol_mm", u"مسامحة البحث عن الحيطة", u"mm", 600, u""),
    {"key": "match_by", "label": u"مطابقة الحيطة / Match", "kind": "combo",
     "options": [u"mark", u"geometry"], "default": u"mark",
     "hint": u"mark = بعلامة الحيطة · geometry = أقرب حيطة"},
    {"key": "create", "label": u"تنفيذ (مقفول = معاينة)", "kind": "bool", "default": True},
]

FINISHES = [
    _len("room_height_mm", u"ارتفاع الحائط", u"cm", None,
         u"فاضي = من بارامتر الغرفة، ومش هيحسب المحارة"),
    {"key": "floor_finish", "label": u"تشطيب الأرضية / Floor", "kind": "text", "default": u""},
    {"key": "wall_finish", "label": u"تشطيب الحوائط / Wall", "kind": "text", "default": u""},
    {"key": "ceiling_finish", "label": u"تشطيب السقف / Ceiling", "kind": "text", "default": u""},
    {"key": "wall_tile_pct", "label": u"نسبة بلاط الحوائط %", "kind": "number", "default": 0,
     "hint": u"0 = مفيش بلاط حوائط"},
]

AREAS = [
    {"key": "include_areas", "label": u"ضمّن المناطق / Areas", "kind": "bool", "default": True},
    {"key": "write_params", "label": u"اكتب المساحة على العنصر", "kind": "bool", "default": True},
]

BBS_FAB = [
    {"key": "only_structra", "label": u"حديد STRUCTRA بس", "kind": "bool", "default": True},
    {"key": "waste_pct", "label": u"هدر القص المسموح %", "kind": "number", "default": 3.0,
     "hint": u"مدخل منك — عدّله على مصنعك"},
    {"key": "chairs_pct", "label": u"زيادات وكراسي %", "kind": "number", "default": 2.5},
    {"key": "sheet_number", "label": u"رقم الشيت", "kind": "text", "default": u"SD-BBS"},
    {"key": "export_folder", "label": u"مجلد تصدير CSV", "kind": "text", "default": u""},
]

CERTIFICATE = [
    {"key": "excel_path", "label": u"ملف المقايسة (xlsx/csv)", "kind": "text", "default": u"",
     "hint": u"فاضي = من العناصر نفسها"},
    {"key": "retention_pct", "label": u"نسبة التأمين %", "kind": "number", "default": 5.0},
    {"key": "advance", "label": u"خصم دفعة مقدمة", "kind": "number", "default": 0},
    {"key": "month", "label": u"الشهر / Month", "kind": "text", "default": u""},
    {"key": "sheet_number", "label": u"رقم الشيت", "kind": "text", "default": u"BL-01"},
    {"key": "export_folder", "label": u"مجلد التصدير", "kind": "text", "default": u""},
]

CONTRACT_EXEC = [
    {"key": "excel_path", "label": u"ملف المقايسة (xlsx/csv)", "kind": "text", "default": u""},
    {"key": "tolerance_pct", "label": u"مسامحة %", "kind": "number", "default": 0},
    {"key": "sheet_number", "label": u"رقم الشيت", "kind": "text", "default": u"BL-02"},
    {"key": "export_folder", "label": u"مجلد التصدير", "kind": "text", "default": u""},
]

REVISIONS = [
    {"key": "revisions_text", "label": u"المراجعات (سطر لكل مراجعة)", "kind": "text", "default": u"",
     "hint": u"رقم | تاريخ | وصف | الجهة"},
    {"key": "sheets", "label": u"أرقام شيتات (فاصلة)", "kind": "text", "default": u"",
     "hint": u"فاضي = كل الشيتات"},
    {"key": "log_sheet", "label": u"شيت سجل المراجعات", "kind": "text", "default": u"SD-REV"},
]

DOCUMENTS = [
    {"key": "type", "label": u"نوع المستند / Type", "kind": "combo",
     "options": [u"ir", u"material", u"rfi", u"daily", u"weekly"], "default": u"ir",
     "hint": u"IR · اعتماد مواد · RFI · تقرير يومي · أسبوعي"},
    {"key": "number", "label": u"رقم المستند", "kind": "text", "default": u"",
     "hint": u"فاضي = يترقم تلقائي"},
    {"key": "date", "label": u"التاريخ", "kind": "text", "default": u""},
    {"key": "subject", "label": u"الموضوع / Subject", "kind": "text", "default": u""},
    {"key": "location", "label": u"الموقع / Location", "kind": "text", "default": u""},
    {"key": "to", "label": u"إلى / To", "kind": "text", "default": u""},
    {"key": "linked", "label": u"العناصر المرتبطة", "kind": "text", "default": u""},
    {"key": "body", "label": u"النص / Body", "kind": "text", "default": u""},
    {"key": "export_folder", "label": u"مجلد PDF", "kind": "text", "default": u""},
]

IFC_DATA = [
    {"key": "sheet_number", "label": u"رقم الشيت", "kind": "text", "default": u"DT-01"},
    {"key": "export_folder", "label": u"مجلد التصدير", "kind": "text", "default": u""},
]

TIME_COST = [
    {"key": "as_of", "label": u"تاريخ المرجع (YYYY-MM-DD)", "kind": "text", "default": u"",
     "hint": u"فاضي = الحالة مش هتتحسب"},
    {"key": "sheet_number", "label": u"رقم الشيت", "kind": "text", "default": u"DT-02"},
    {"key": "export_folder", "label": u"مجلد التصدير", "kind": "text", "default": u""},
]

BCF = [
    {"key": "mode", "label": u"الوضع / Mode", "kind": "combo",
     "options": [u"export", u"import"], "default": u"export"},
    {"key": "file_path", "label": u"مسار ملف .bcf", "kind": "text", "default": u"",
     "hint": u"فاضي في التصدير = ملف في مجلد المستخدم"},
    {"key": "title", "label": u"عنوان الموضوع", "kind": "text", "default": u""},
    {"key": "description", "label": u"الوصف", "kind": "text", "default": u""},
    {"key": "assigned_to", "label": u"المسؤول", "kind": "text", "default": u""},
    {"key": "only_selected", "label": u"العناصر المحددة بس", "kind": "bool", "default": True},
    {"key": "sheet_number", "label": u"رقم الشيت (للاستيراد)", "kind": "text", "default": u"DT-03"},
]

SUB_BILLING = [
    {"key": "excel_path", "label": u"ملف البنود (xlsx/csv)", "kind": "text", "default": u""},
    {"key": "retention_pct", "label": u"نسبة المحتجز %", "kind": "number", "default": 5.0},
    {"key": "sheet_number", "label": u"رقم الشيت", "kind": "text", "default": u"BL-03"},
    {"key": "export_folder", "label": u"مجلد التصدير", "kind": "text", "default": u""},
]

COMPANY = [
    {"key": "mode", "label": u"الوضع / Mode", "kind": "combo",
     "options": [u"export", u"aggregate", u"both"], "default": u"both"},
    {"key": "folder", "label": u"فولدر الشركة", "kind": "text", "default": u""},
    {"key": "excel_path", "label": u"ملف مقايسة المشروع", "kind": "text", "default": u""},
    {"key": "project_name", "label": u"اسم المشروع", "kind": "text", "default": u""},
    {"key": "sheet_number", "label": u"رقم الشيت", "kind": "text", "default": u"CO-01"},
]

CUSTOM = [
    {"key": "folder", "label": u"فولدر السكريبتات", "kind": "text", "default": u"",
     "hint": u"فاضي = CustomScripts جنب الإضافة"},
    {"key": "script", "label": u"اسم السكريبت (.py)", "kind": "text", "default": u""},
    {"key": "args", "label": u"مدخلات (اختياري)", "kind": "text", "default": u""},
    {"key": "allow_network", "label": u"اسمح بالشبكة", "kind": "bool", "default": False},
    {"key": "preview_lines", "label": u"عدد سطور المعاينة", "kind": "number", "default": 20},
]

CUTTING = [
    _len("stock_len_mm", u"طول سيخ المخزن", u"m", 12, u"12 م = الافتراضي في السوق"),
    _len("min_offcut_mm", u"أقل باقي تحتفظ بيه", u"mm", 300,
         u"أقل من كده يتحسب هدر"),
    _len("kerf_mm", u"سماكة القص", u"mm", 0, u"0 = مش محسوبة"),
    {"key": "only_structra", "label": u"حديد STRUCTRA بس", "kind": "bool", "default": True},
    {"key": "sheet_number", "label": u"رقم الشيت", "kind": "text", "default": u"SD-CUT"},
    {"key": "export_folder", "label": u"مجلد تصدير CSV", "kind": "text", "default": u""},
]

SHOP_DRAWING = [
    {"key": "scale", "label": u"المقياس 1:", "kind": "number", "default": 50,
     "hint": u"50 أو 25 أو 100"},
    {"key": "sheet_size", "label": u"مقاس الشيت", "kind": "combo",
     "options": [u"A1", u"A3"], "default": u"A1"},
    {"key": "sheet_prefix", "label": u"بادئة رقم اللوحة", "kind": "text", "default": u"SHD-"},
    {"key": "start_no", "label": u"يبدأ من", "kind": "number", "default": 1},
    {"key": "revision", "label": u"المراجعة", "kind": "text", "default": u"0"},
    {"key": "date", "label": u"التاريخ", "kind": "text", "default": u""},
    {"key": "export_folder", "label": u"مجلد PDF", "kind": "text", "default": u""},
    {"key": "export_pdf", "label": u"تصدير PDF", "kind": "bool", "default": False},
]

ALL.update({
    "shop_drawing": SHOP_DRAWING,
    "cutting_plan": CUTTING,
    "openings_proj": OPENINGS_PROJ, "finishes": FINISHES, "areas_sched": AREAS,
    "bbs_fab": BBS_FAB, "certificate": CERTIFICATE, "contract_exec": CONTRACT_EXEC,
    "revisions": REVISIONS, "documents": DOCUMENTS, "ifc_data": IFC_DATA,
    "time_cost": TIME_COST, "bcf": BCF, "sub_billing": SUB_BILLING,
    "company": COMPANY, "custom": CUSTOM,
})

def _copy(fields, **over):
    """نسخة من قايمة حقول مع تغيير الافتراضيات."""
    out = []
    for f in fields:
        g = dict(f)
        if g.get("key") in over:
            g["default"] = over[g["key"]]
        out.append(g)
    return out

FINISHES_TILES = _copy(FINISHES, floor_finish=u"بلاط", wall_tile_pct=20)
FINISHES_PAINT = _copy(FINISHES, wall_finish=u"محارة", ceiling_finish=u"محارة", wall_tile_pct=0)


def _doc_fields(kind_hint):
    return [f for f in _copy(DOCUMENTS) if f.get("key") != "type"]


DOC_IR = _doc_fields(u"استلام أعمال")
DOC_MA = _doc_fields(u"اعتماد مواد")
DOC_RFI = _doc_fields(u"استفسار فني")
DOC_DR = _doc_fields(u"تقرير يومي")
DOC_WR = _doc_fields(u"تقرير أسبوعي")

REBAR_TAGS = [
    {"key": "tag_type_name", "label": u"نوع التاج", "kind": "text", "default": u"",
     "hint": u"سيبه فاضي = أول تاج حديد في المشروع"},
    {"key": "max_tags", "label": u"أقصى عدد تاجات", "kind": "number", "default": 0,
     "hint": u"0 = كل الحديد"},
    {"key": "keep_outside", "label": u"خلي التاجات بره العنصر", "kind": "bool",
     "default": True},
]

AI_SETTINGS = [
    {"key": "enabled", "label": u"تشغيل الموديل (اختياري)", "kind": "bool", "default": False},
    {"key": "provider", "label": u"المزوّد", "kind": "combo",
     "options": [u"none", u"local", u"openai", u"azure"], "default": u"none"},
    {"key": "endpoint", "label": u"عنوان الخدمة", "kind": "text", "default": u""},
    {"key": "model", "label": u"اسم الموديل", "kind": "text", "default": u""},
    {"key": "api_key_env", "label": u"متغير البيئة للمفتاح", "kind": "text",
     "default": u"STRUCTRA_AI_KEY"},
]

ALL.update({
    "rebar_tags": REBAR_TAGS,
    "ai_settings": AI_SETTINGS,
})

ALL.update({
    "finishes_tiles": FINISHES_TILES, "finishes_paint": FINISHES_PAINT,
    "doc_ir": DOC_IR, "doc_ma": DOC_MA, "doc_rfi": DOC_RFI,
    "doc_daily": DOC_DR, "doc_weekly": DOC_WR,
})
