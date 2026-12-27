# -*- coding: utf-8 -*-
# ============================================================================
#  باني قالب ريفيت 2023  -  سكريبت Dynamo Python (بيتظبط مرة واحدة)
# ----------------------------------------------------------------------------
#  خطوات التشغيل (3 خطوات):
#    1) افتح مشروع ريفيت 2023 -> Manage > Dynamo > New
#    2) اسحب نود Python Script، الزق الكود كله جواه، وتأكد إن الـ Engine
#       = IronPython2 (أو CPython3، الاتنين شغالين)
#    3) دوس Run، وبعد ما يخلص: File > Save As > Template (.rte)
# ----------------------------------------------------------------------------
#  بيعمل جوه المشروع المفتوح:
#    1) جداول كميات:  خرسانة (حجم) / شدة (مساحة) / حديد (تفاصيل + أوزان) / ملخص بنود
#    2) 3 قوالب مساقط (view templates): مسقط إنشائي / قطاع / تفصيلة
#       (مقياس + ألوان + سماكات خطوط عن طريق category overrides)
#    3) إعدادات المشروع: الوحدات ودقة الأبعاد + أسماء المناسيب
#
#  ملاحظة مهمة: السكريبت ده معندهوش أي بيانات هندسية ثابتة (لا أقطار ولا
#  تباعد ولا غطاء) - كل حاجة بتتقرا من الموديل نفسه، فمش بيتأثر بكود مصري
#  أو سعودي. أي قيمة تصميمية تتحط في العائلة/البارامتر، مش هنا.
# ============================================================================

import clr
clr.AddReference('RevitAPI')
clr.AddReference('RevitServices')

import Autodesk.Revit.DB          # عشان نقدر نوصل لأي كلاس موجود في 2023 بـ getattr
from Autodesk.Revit.DB import *

from RevitServices.Persistence import DocumentManager
from RevitServices.Transactions import TransactionManager

doc = DocumentManager.Instance.CurrentDBDocument


# ============================================================================
#  1) الإعدادات - كل اللي تحت ده تقدر تغيّره من غير ما تلمس باقي الكود
# ============================================================================
CONFIG = {
    # أسماء الجداول - لو غيّرت الاسم هنا، السكريبت هيعتبره جدول جديد
    "name_concrete": u"QTO - خرسانة (الحجم)",
    "name_shutter":  u"QTO - شدة (المساحة)",
    "name_rebar":    u"QTO - حديد (قطر/شكل/عدد)",
    "name_rebar_wt": u"QTO - حديد (الوزن)",
    "name_summary":  u"QTO - ملخص بنود",

    # أسماء قوالب المساقط
    "tpl_plan":    u"SHOP - مسقط إنشائي",
    "tpl_section": u"SHOP - قطاع",
    "tpl_detail":  u"SHOP - تفصيلة",

    # المقاييس (Revit scale = 1:القيمة)
    "scale_plan": 50,
    "scale_section": 50,
    "scale_detail": 10,

    # وحدات الطول: "mm" (الافتراضي للمكتب الفني) أو "m"
    "length_unit": "mm",

    # إعادة تسمية المناسيب بأسماء عربية. بيعيد تسمية المناسيب اللي اسمها
    # لسه افتراضي (Level 1 / المستوى 1) وسايب أي اسم انت حاطه بنفسك.
    "rename_levels": True,

    # حبر الطباعة أسود بدل الألوان (لو الجهاز بيرفض يتغير، هيتسجل تحذير ويكمل)
    "black_print": True,

    # كلمات البحث عن اسم مادة الخرسانة / الشدة / الحديد في الموديل.
    # السكريبت بيدور على أسماء المواد الفعلية؛ لو ملقاش المادة بيعمل الجدول
    # من غير فلتر ويكتبلك كده في التقرير (مش بيعمل جدول فاضي ويسكت).
    "kw_concrete": [u"خرسانة", u"خرسانه", u"concrete"],
    "kw_shutter":  [u"شدة", u"شدات", u"formwork", u"shuttering"],
    "kw_rebar":    [u"حديد", u"تسليح", u"rebar", u"reinforcement", u"steel"],
}


# ============================================================================
#  2) أدوات مساعدة (تقرير + بحث عن الحقول)
# ============================================================================
LOG = []

# تحويل آمن لأي قيمة نصية (IronPython2 مش بيسمح بجمع unicode + str عربي)
try:
    _text_type = unicode          # Python 2 / IronPython2
except NameError:
    _text_type = str              # Python 3 / CPython3

# ---------------------------------------------------------------------------
#  علامة STRUCTRA على الحديد  -  عشان إعادة التشغيل ميتكررش الحديد
# ---------------------------------------------------------------------------
STRUCTRA_PREFIX = u"STRUCTRA-"

_BEND_DONE = {}


def structra_mark(host):
    try:
        return u"{}{}".format(STRUCTRA_PREFIX, host.Id.IntegerValue)
    except Exception:
        return STRUCTRA_PREFIX + u"?"


def existing_structra_rebar(host):
    """عدد الأسياخ اللي STRUCTRA رسمها على العنصر ده قبل كده."""
    try:
        hd = RebarHostData.GetRebarHostData(host)
        if hd is None:
            return 0
        n = 0
        for rb in hd.GetRebarsInHost():
            try:
                c = rb.LookupParameter(u"Comments")
                if c is not None and (c.AsString() or u"").startswith(STRUCTRA_PREFIX):
                    n += 1
            except Exception:
                pass
        return n
    except Exception:
        return 0


def skip_if_done(host):
    n = existing_structra_rebar(host)
    if n > 0:
        info(u"العنصر {} عليه {} سيخ من STRUCTRA بالفعل - اتخطى (مفيش تكرار).".format(
            _s(getattr(host, "Id", u"?")), n))
        return True
    return False


def inp(idx, default):
    """مدخلات نود دينامو (Is Input): لو المستخدم وصّل قيمة، بتغلب CONFIG."""
    try:
        v = IN[idx]
    except Exception:
        return default
    return default if v is None else v


def apply_inputs():
    for key, idx in (CONFIG.get("dynamo_inputs") or {}).items():
        v = inp(idx, None)
        if v is not None:
            CONFIG[key] = v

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


# أسماء الجداول الموجودة في المشروع (بتتملي في main قبل البناء)
existing_names = set()


def existing_schedule_names():
    names = set()
    for v in FilteredElementCollector(doc).OfClass(ViewSchedule):
        try:
            names.add(v.Name)
        except Exception:
            pass
    return names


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


# ============================================================================
#  3) بناء الجداول
# ============================================================================
def build_schedule(spec):
    """spec = dict(name, material(True/False), category(BuiltInCategory أو None),
                   fields[list of dict], groups[list of dict], itemized, filter_field)"""
    if spec["name"] in existing_names:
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

    # ---- الأعمدة
    added = {}
    for fdef in spec["fields"]:
        f = add_field(d, fdef["cands"], fdef.get("heading"),
                      fdef.get("kw"), fdef.get("total", False),
                      fdef.get("hidden", False), fdef.get("missing"))
        if f is not None:
            added[fdef["key"]] = f

    # ---- عمود العدد (لو الجدول محتاجه)
    if spec.get("count_heading"):
        cnt = add_count_field(d, spec["count_heading"])
        if cnt is not None:
            added["cnt"] = cnt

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

    # ---- فلتر اختياري (بس لو العمود موجود)
    filt = spec.get("filter_field")
    if filt:
        f = added.get(filt["key"])
        if f is not None:
            try:
                if d.CanFilterBySubstring(f.FieldId):
                    d.AddFilter(ScheduleFilter(f.FieldId, ScheduleFilterType.Contains,
                                               filt["value"]))
            except Exception as ex:
                warn(u"مش قادر أضيف فلتر على '{}': {}".format(spec["name"], _s(ex)))

    ok(u"اتعمل جدول: " + spec["name"])
    return vs


# ---- تعريف الجداول الخمسة ----------------------------------------------------
def schedule_specs(materials):
    conc_hit = keyword_hit(materials, CONFIG["kw_concrete"])
    shut_hit = keyword_hit(materials, CONFIG["kw_shutter"])

    if conc_hit:
        info(u"فلتر الخرسانة على اسم المادة: " + conc_hit)
    else:
        info(u"مفيش مادة اسمها فيه كلمة خرسانة - جدول الخرسانة اتعمل بدون فلتر "
             u"(راجع أسماء المواد أو عدّل kw_concrete)")

    if shut_hit:
        info(u"فلتر الشدة على اسم المادة: " + shut_hit)
    else:
        info(u"مفيش مادة اسمها 'شدة/Formwork' - جدول الشدة بيعرض مساحة المواد "
             u"زي ما هي. لو عايز مساحة شدة دقيقة: اعمل مادة اسمها Formwork "
             u"وأسندها لأسطح العناصر، أو احسبها ببارامتر يدوي (ريفيت مش بيحسب "
             u"الشدة لوحده)")

    specs = []

    # 1) خرسانة: حجم لكل عنصر (Material Takeoff متعدد الفئات = كل فئة في جدول واحد)
    specs.append({
        "name": CONFIG["name_concrete"], "material": True, "category": None,
        "itemized": True, "grand_total": True,
        "fields": [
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
        "groups": [{"key": "mat"}, {"key": "type"}],
        "fallback": ["OST_StructuralFoundation", "OST_StructuralColumns",
                     "OST_StructuralFraming", "OST_Floors"],
        "filter_field": {"key": "mat", "value": conc_hit} if conc_hit else None,
    })

    # 2) شدة: مساحة (نفس فكرة الحجم بس بالمساحة - راجع ملاحظة الشدة في التقرير)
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

    # 3) حديد: تفاصيل (قطر/شكل/طول/عدد) - جدول عناصر على فئة الحديد
    specs.append({
        "name": CONFIG["name_rebar"], "material": False, "category": "OST_Rebar",
        "itemized": False, "grand_total": True,
        "fields": [
            {"key": "dia", "cands": [u"Bar Diameter", u"قطر السيخ", u"قطر الحديد", u"القطر"],
             "heading": u"القطر مم", "missing": u"Bar Diameter"},
            {"key": "shape", "cands": [u"Rebar Shape", u"Shape", u"شكل السيخ", u"الشكل"],
             "heading": u"شكل السيخ"},
            {"key": "len", "cands": [u"Bar Length", u"طول السيخ"], "heading": u"طول السيخ"},
            {"key": "qty", "cands": [u"Quantity", u"Number", u"العدد", u"عدد الأسياخ"],
             "heading": u"العدد", "total": True},
            {"key": "tot", "cands": [u"Total Bar Length", u"إجمالي طول السيخ"],
             "heading": u"إجمالي الطول", "total": True},
            {"key": "mark", "cands": [u"Mark", u"Schedule Mark", u"علامة"],
             "heading": u"العلامة", "hidden": True},
            {"key": "type", "cands": [u"Family and Type", u"النوع والعائلة", u"Type", u"النوع"],
             "heading": u"النوع"},
        ],
        "count_heading": u"عدد العناصر",
        "groups": [{"key": "dia"}, {"key": "shape"}, {"key": "len"}],
    })

    # 4) حديد: الوزن (Material Takeoff على فئة الحديد) - الوزن من المادة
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

    # 5) ملخص بنود: سطر لكل مادة (المقايسة)
    specs.append({
        "name": CONFIG["name_summary"], "material": True, "category": None,
        "itemized": False, "grand_total": True,
        "fields": [
            {"key": "mat", "cands": [u"Material: Name", u"اسم المادة", u"المادة: الاسم"],
             "heading": u"البند / المادة", "kw": [u"material", u"name"]},
            {"key": "vol", "cands": [u"Material: Volume", u"حجم المادة", u"المادة: الحجم"],
             "heading": u"الحجم م3", "total": True, "kw": [u"material", u"volume"]},
            {"key": "area", "cands": [u"Material: Area", u"مساحة المادة", u"المادة: المساحة"],
             "heading": u"المساحة م2", "total": True, "kw": [u"material", u"area"]},
            {"key": "wt", "cands": [u"Material: Weight", u"وزن المادة", u"المادة: الوزن"],
             "heading": u"الوزن كجم", "total": True, "kw": [u"material", u"weight"]},
        ],
        "groups": [{"key": "mat"}],
        "fallback": ["OST_StructuralFoundation", "OST_StructuralColumns",
                     "OST_StructuralFraming", "OST_Floors"],
    })
    return specs


# ============================================================================
#  4) قوالب المساقط (view templates)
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
#  5) إعدادات المشروع: الوحدات ودقة الأبعاد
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

    mm = CONFIG["length_unit"] == "mm"
    wanted = [
        (u"Length", u"Millimeters" if mm else u"Meters", 1.0 if mm else 0.001, u"الطول"),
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
#  6) أسماء المناسيب
# ============================================================================
def looks_default_level_name(name):
    low = (name or u"").strip().lower()
    if not low:
        return True
    # "منسوب" مش موجودة في القائمة دي بقصد: أي منسوب اسمه بيبدأ بـ"منسوب"
    # يبقى ده اسم انت حاطه بنفسك، والسكريبت بيسيبه زي ما هو
    for pref in (u"level", u"المستوى", u"المستوي", u"storey", u"story"):
        if low.startswith(pref):
            return True
    return False


def level_display_name(elevation_m):
    """اسم المنسوب بالمتر: منسوب الأرضي ±0.00 / منسوب +3.50 / منسوب -3.00"""
    if abs(elevation_m) < 0.0005:
        return u"منسوب الأرضي ±0.00"
    if elevation_m > 0:
        return u"منسوب +{:.2f}".format(elevation_m)
    return u"منسوب -{:.2f}".format(abs(elevation_m))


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
    renamed = 0
    for l in levels:
        try:
            old = l.Name
            if not looks_default_level_name(old):
                info(u"سبت المنسوب '{}' زي ما هو (اسم انت حاطه)".format(old))
                continue
            new_name = level_display_name(l.Elevation * 0.3048)   # Revit داخلياً بالقدم
            if new_name == old:
                continue
            l.Name = new_name
            renamed += 1
        except Exception as ex:
            warn(u"مش قادر أسمي منسوب: " + _s(ex))
    if renamed:
        ok(u"اتسمى {} منسوب بأسماء عربية".format(renamed))


# ============================================================================
#  7) إعداد الطباعة (أسود) - اختياري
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
#  8) التنفيذ
# ============================================================================
def main():
    if doc is None:
        return u"مفيش مشروع مفتوح في ريفيت."

    global existing_names
    existing_names = existing_schedule_names()
    materials = model_material_names()
    info(u"عدد المواد في الموديل: {}".format(len(materials)))

    TransactionManager.Instance.EnsureInTransaction(doc)
    try:
        # 1) الجداول
        for spec in schedule_specs(materials):
            try:
                build_schedule(spec)
            except Exception as ex:
                warn(u"خطأ في جدول '{}': {}".format(spec["name"], _s(ex)))

        # 1-ب) تنبيه: فئات مش موجودة في الموديل (الجداول بتتعمل فاضية وبتتملي لوحدها)
        for bic_name, label in [(u"OST_Rebar", u"حديد"),
                                (u"OST_StructuralFoundation", u"أساسات"),
                                (u"OST_StructuralColumns", u"أعمدة"),
                                (u"OST_StructuralFraming", u"كمرات"),
                                (u"OST_Floors", u"بلاطات")]:
            n = count_elements(bic_name)
            if n == 0:
                info(u"الموديل مفيهوش {} مرسوم دلوقتي - الجدول اتعمل فاضي "
                     u"وهيتملي لوحده أول ما ترسم".format(label))

        # 2) القوالب
        try:
            build_templates()
        except Exception as ex:
            warn(u"خطأ في قوالب المساقط: " + _s(ex))

        # 3) الوحدات
        try:
            set_project_units()
        except Exception as ex:
            warn(u"خطأ في الوحدات: " + _s(ex))

        # 4) المناسيب
        try:
            rename_levels()
        except Exception as ex:
            warn(u"خطأ في المناسيب: " + _s(ex))

        # 5) الطباعة
        try:
            set_black_print()
        except Exception as ex:
            warn(u"خطأ في الطباعة: " + _s(ex))
    finally:
        TransactionManager.Instance.TransactionTaskDone()

    LOG.append(u"")
    LOG.append(u"خلص. راجع الجداول في الـ Project Browser تحت Schedules/Quantities، "
               u"والقوالب في View Templates.")
    return u"\n".join(LOG)


OUT = main()
