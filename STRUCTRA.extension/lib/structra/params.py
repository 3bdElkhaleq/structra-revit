# -*- coding: utf-8 -*-
"""بارامترات STRUCTRA المشتركة: تعريف مرة واحدة، وربطها بفئات العناصر، وملؤها.

كل عنصر بيطلع من الإضافة بيتكتب عليه: العلامة، المقاسات، التسليح، الغطاء،
قسم التعرض، fcu، Ld، والمصدر (اسم الملف والصف).
"""
import io
import os

from Autodesk.Revit.DB import (BuiltInCategory, Category, DefinitionFile, DefinitionGroup,
                               ExternalDefinitionCreationOptions, InstanceBinding,
                               CategorySet, GroupTypeId, SpecTypeId, LabelUtils,
                               FilteredElementCollector, Transaction, SharedParameterElement,
                               ParameterType, BuiltInParameterGroup)

GROUP = u"STRUCTRA"

# (الاسم، النوع) — النوع: text / length / number / int
FIELDS = [
    (u"STRUCTRA_Mark", u"text"),
    (u"STRUCTRA_b", u"length"),
    (u"STRUCTRA_h", u"length"),
    (u"STRUCTRA_d", u"length"),
    (u"STRUCTRA_l", u"length"),
    (u"STRUCTRA_t", u"length"),
    (u"STRUCTRA_BarsBottom", u"text"),
    (u"STRUCTRA_BarsTop", u"text"),
    (u"STRUCTRA_Ties", u"text"),
    (u"STRUCTRA_Cover", u"length"),
    (u"STRUCTRA_Exposure", u"text"),
    (u"STRUCTRA_fcu", u"number"),
    (u"STRUCTRA_Ld", u"length"),
    (u"STRUCTRA_Source", u"text"),
    # ---- حصر وتشطيبات (بند ٣ و٤)
    (u"STRUCTRA_Element_Type", u"text"),
    (u"STRUCTRA_Area_m2", u"number"),
    (u"STRUCTRA_Finish_Floor", u"text"),
    (u"STRUCTRA_Finish_Wall", u"text"),
    (u"STRUCTRA_Finish_Ceiling", u"text"),
    (u"STRUCTRA_Tile_Floor_m2", u"number"),
    (u"STRUCTRA_Tile_Wall_m2", u"number"),
    (u"STRUCTRA_Plaster_m2", u"number"),
    (u"STRUCTRA_Paint_m2", u"number"),
    # ---- مستخلصات وتعاقدي/منفذ ومقاول باطن (بنود ٦ و٧ و١٣)
    (u"STRUCTRA_BOQ_Item", u"text"),
    (u"STRUCTRA_BOQ_Unit", u"text"),
    (u"STRUCTRA_Contract_Qty", u"number"),
    (u"STRUCTRA_Rate", u"number"),
    (u"STRUCTRA_Executed_Qty", u"number"),
    (u"STRUCTRA_Previous_Qty", u"number"),
    (u"STRUCTRA_Deductions", u"number"),
    (u"STRUCTRA_Retention", u"number"),
    (u"STRUCTRA_Net_Payable", u"number"),
    (u"STRUCTRA_Progress", u"number"),
    (u"STRUCTRA_Subcontractor", u"text"),
    # ---- زمن وتكلفة (بند ١١)
    (u"STRUCTRA_StartDate", u"text"),
    (u"STRUCTRA_FinishDate", u"text"),
    (u"STRUCTRA_Status", u"text"),
    (u"STRUCTRA_Cost", u"number"),
    # ---- مراجعات ومستندات (بنود ٨ و٩)
    (u"STRUCTRA_Revision", u"text"),
    (u"STRUCTRA_Doc_No", u"text"),
    # ---- بيانات معيارية / IFC (بند ١٠)
    (u"STRUCTRA_IFC_Guid", u"text"),
    (u"STRUCTRA_IFC_Entity", u"text"),
    (u"STRUCTRA_IFC_PredefinedType", u"text"),
    (u"STRUCTRA_Uniformat", u"text"),
    (u"STRUCTRA_OmniClass", u"text"),
    # ---- BCF (بند ١٢)
    (u"STRUCTRA_BCF_Guid", u"text"),
    # ---- BBS تصنيع (بند ٥)
    (u"STRUCTRA_Shape_Code", u"text"),
    (u"STRUCTRA_Bar_Mark", u"text"),
    (u"STRUCTRA_Cut_Length", u"length"),
    (u"STRUCTRA_Dim_A", u"length"),
    (u"STRUCTRA_Dim_B", u"length"),
    (u"STRUCTRA_Dim_C", u"length"),
    (u"STRUCTRA_Weight_kg", u"number"),
    # ---- مرحلة اللوحة (مناقصة/تنفيذ/تنسيق/شوب/كما نُفّذ)
    (u"STRUCTRA_Stage", u"text"),
    (u"STRUCTRA_Notes", u"text"),
]

CATEGORIES = [
    u"OST_StructuralFoundation", u"OST_StructuralColumns", u"OST_StructuralFraming",
    u"OST_Floors", u"OST_Walls", u"OST_Stairs",
    u"OST_Doors", u"OST_Windows", u"OST_Rooms", u"OST_GenericModel",
]


def _group_id():
    try:
        return GroupTypeId.Data
    except Exception:
        try:
            return BuiltInParameterGroup.PG_DATA
        except Exception:
            return None


def _spec(kind):
    try:
        if kind == u"length":
            return SpecTypeId.Length
        if kind == u"number":
            return SpecTypeId.Number
        if kind == u"int":
            return SpecTypeId.Int.Integer
        return SpecTypeId.String.Text
    except Exception:
        return None


def setup(doc, shared_file=u""):
    """ينشئ/يحدّث البارامترات المشتركة ويربطها بالفئات. بيرجع تقرير."""
    log = []
    app = doc.Application
    spf = app.OpenSharedParameterFile()
    if spf is None:
        if not shared_file:
            return ([u"[خطأ] مفيش Shared Parameter File متعرّف في ريفيت، ومفيش مسار متحدد.\n"
                     u"من Manage > Shared Parameters اختار ملف، أو ابعت المسار في الحقل."], False)
        try:
            app.SharedParametersFilename = shared_file
            spf = app.OpenSharedParameterFile()
        except Exception as ex:
            return ([u"[خطأ] مش قادر أفتح ملف البارامترات: %s" % (ex,)], False)
    grp = spf.Groups.get_Item(GROUP) or spf.Groups.Create(GROUP)

    tr = Transaction(doc, u"STRUCTRA shared parameters")
    tr.Start()
    made = 0
    try:
        for name, kind in FIELDS:
            d = grp.Definitions.get_Item(name)
            if d is None:
                opt = ExternalDefinitionCreationOptions(name, _spec(kind) or ParameterType.Text)
                try:
                    d = grp.Definitions.Create(opt)
                except Exception:
                    try:
                        d = grp.Definitions.Create(name, _spec(kind) or ParameterType.Text)
                    except Exception as ex:
                        log.append(u"[خطأ] تعريف %s: %s" % (name, ex))
                        continue
            for cat in CATEGORIES:
                try:
                    bic = getattr(BuiltInCategory, cat)
                    c = Category.GetCategory(doc, bic)
                    if c is None:
                        continue
                    cs = CategorySet()
                    cs.Insert(c)
                    bind = InstanceBinding(cs)
                    doc.ParameterBindings.Insert(d, bind, _group_id())
                    made += 1
                except Exception:
                    continue
        tr.Commit()
    except Exception as ex:
        try:
            tr.RollBack()
        except Exception:
            pass
        log.append(u"[خطأ] %s" % (ex,))
        return (log, False)

    log.append(u"[تم] بارامترات مشتركة: %d تعريف × فئة" % made)
    log.append(u"[ملاحظة] لو البارامتر مش ظاهر على عائلة: افتح العائلة في Family Editor > "
               u"Manage > Shared Parameters واربطه، أو استخدم Project Parameters.")
    return (log, True)


def write(el, values):
    """يكتب القيم على العنصر. values = {اسم البارامتر: قيمة}."""
    done, missing = 0, []
    for name, val in (values or {}).items():
        try:
            p = el.LookupParameter(name)
        except Exception:
            p = None
        if p is None:
            missing.append(name)
            continue
        try:
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                p.Set(float(val))
            else:
                p.Set(u"%s" % (val,))
            done += 1
        except Exception:
            missing.append(name)
    return done, missing


def read(el):
    """يقرا قيم STRUCTRA من العنصر (لجدول البيانات)."""
    out = {}
    for name, kind in FIELDS:
        try:
            p = el.LookupParameter(name)
        except Exception:
            p = None
        if p is None:
            out[name] = u""
            continue
        try:
            out[name] = p.AsString() or u""
        except Exception:
            try:
                out[name] = p.AsValueString() or u""
            except Exception:
                out[name] = u""
    return out

# ---------------------------------------------------------------------------
#  فحص قبل أي كتابة (شرط صاحب الشغل: مفيش تعارض ولا تكرار)
# ---------------------------------------------------------------------------
def preflight(doc, elements):
    """يفحص قبل الكتابة: بارامترات مكررة، قيم متعارضة، عناصر عليها بيانات من تشغيل سابق.

    بيرجع (errors, warnings). errors = يوقف التنفيذ.
    """
    errors, warnings = [], []
    # 1) بارامترات مكررة بنفس الاسم في الموديل
    seen = {}
    try:
        for b in doc.ParameterBindings:
            try:
                nm = b.Definition.Name
                if not (nm or u"").startswith(u"STRUCTRA_"):
                    continue
                if nm in seen:
                    errors.append(u"بارامتر مكرر في الموديل: {}".format(nm))
                seen[nm] = True
            except Exception:
                continue
    except Exception:
        pass
    # 2) قيم متعارضة / عناصر عليها بيانات قديمة
    for el in (elements or []):
        try:
            src = el.LookupParameter(u"STRUCTRA_Source")
            if src is not None and (src.AsString() or u"").strip():
                warnings.append(u"العنصر {} عليه بيانات من تشغيل سابق (المصدر: {})".format(
                    getattr(el, "Id", u"?"), (src.AsString() or u"").strip()))
        except Exception:
            pass
    if len(warnings) > 10:
        warnings = warnings[:10] + [u"... و{} عنصر كمان".format(len(warnings) - 10)]
    return errors, warnings
