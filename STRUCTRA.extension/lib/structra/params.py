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
    (u"STRUCTRA_BarsX", u"text"),
    (u"STRUCTRA_BarsY", u"text"),
    (u"STRUCTRA_BarsTopX", u"text"),
    (u"STRUCTRA_BarsTopY", u"text"),
    (u"STRUCTRA_BarsMain", u"text"),
    (u"STRUCTRA_BarsDist", u"text"),
    (u"STRUCTRA_Hooks", u"text"),
    (u"STRUCTRA_Tag_View", u"text"),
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


def log_warn(msg):
    """سطر تحذير في لوج الجلسة — عشان الخطأ مايتوهش في صمت."""
    try:
        from structra import sessionlog
        sessionlog.step(u"params", msg)
    except Exception:
        try:
            print(u"[STRUCTRA] %s" % (msg,))
        except Exception:
            pass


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
    """الزرار اليدوي «بارامترات STRUCTRA»: بيضمن كل البارامترات (نفس مسار ensure).

    بيرجع (سطور التقرير, نجاح).
    """
    if shared_file:
        try:
            doc.Application.SharedParametersFilename = shared_file
        except Exception as ex:
            return ([u"[خطأ] مش قادر أفتح ملف البارامترات: %s" % (ex,)], False)
    res = ensure(doc)
    log = [u"[خطأ] " + e for e in res["errors"]]
    if res["created"]:
        log.append(u"[تم] اتعمل واتربط %d بارامتر: %s" % (
            len(res["created"]), u"، ".join(res["created"][:12])))
    else:
        log.append(u"[تم] كل بارامترات STRUCTRA موجودة ومربوطة (%d)" % (res["already"],))
    if res["file"]:
        log.append(u"[ملاحظة] ملف البارامترات المشتركة: %s" % (res["file"],))
    return (log, not res["errors"])


def write(el, values, bad_types=None):
    """يكتب القيم على العنصر. values = {اسم البارامتر: قيمة}.

    بيرجع (عدد اللي اتكتب, قائمة اللي مش موجود).
    القيم اللي اترفضت (نوع/وحدة/قراءة فقط) مش بتضيع: بتتسجل في REJECTED
    ويقراها التقرير بـ take_rejected(). ولو bad_types اتبعت، بتتضاف فيه برضه.
    """
    done, missing, wrong = 0, [], []
    for name, val in (values or {}).items():
        try:
            p = el.LookupParameter(name)
        except Exception as ex:
            log_warn(u"LookupParameter(%s) فشل: %s" % (name, ex))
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
        except Exception as ex:
            #  البارامتر موجود بس القيمة اترفضت (نوع/وحدة/قراءة فقط)
            log_warn(u"كتابة %s = %r مرفوضة (البارامتر موجود): %s" % (name, val, ex))
            wrong.append(name)
    if wrong:
        REJECTED.extend(wrong)
    if bad_types is not None:
        bad_types.extend(wrong)
    return done, missing


#  أسماء البارامترات اللي اترفضت في الكتابة منذ آخر take_rejected()
REJECTED = []


def take_rejected():
    """يرجّع الأسماء المرفوضة ويفضّي القائمة (للتقرير)."""
    out = list(REJECTED)
    del REJECTED[:]
    return out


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


# ---------------------------------------------------------------------------
#  ضمان وجود البارامترات قبل أي قراءة أو كتابة (تلقائي، مش زرار يدوي)
# ---------------------------------------------------------------------------
SHARED_FILE_NAME = u"STRUCTRA_shared_parameters.txt"

_DATA_TYPE = {u"text": u"TEXT", u"length": u"LENGTH", u"number": u"NUMBER",
              u"int": u"INTEGER", u"area": u"AREA", u"currency": u"CURRENCY"}


def shared_file_path():
    """مسار ملف البارامترات المشتركة جنب الإضافة."""
    here = os.path.dirname(os.path.abspath(__file__))          # .../lib/structra
    ext = os.path.dirname(os.path.dirname(here))               # .../STRUCTRA.extension
    return os.path.join(ext, SHARED_FILE_NAME)


def write_shared_file(path):
    """يكتب ملف بارامترات مشتركة بصيغة ريفيت (نص عادي) لكل بارامترات STRUCTRA."""
    try:
        d = os.path.dirname(path)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        lines = [u"# This is a Revit shared parameter file.",
                 u"*META\tVERSION\tMINVERSION",
                 u"META\t2\t1",
                 u"*GROUP\tID\tNAME",
                 u"GROUP\t1\t%s" % (GROUP,),
                 u"*PARAM\tGUID\tNAME\tDATATYPE\tDATA"]
        for name, kind in FIELDS:
            g = _guid(name)
            lines.append(u"PARAM\t%s\t%s\t%s\t0" % (g, name, _DATA_TYPE.get(kind, u"TEXT")))
        io.open(path, "w", encoding="utf-8").write(u"\n".join(lines) + u"\n")
        return path
    except Exception:
        return None


def _guid(name):
    """GUID ثابت لكل بارامتر (نفس البارامتر = نفس الـGUID في كل المشاريع)."""
    import uuid
    ns = uuid.UUID("6f1c1a2e-8f3b-4c77-9a11-5b7e2f0c9d31")
    return u"%s" % (uuid.uuid5(ns, name),)


def _bound_names(doc):
    """{اسم البارامتر: set(فئات)} من ربط المشروع الحالي."""
    out = {}
    try:
        for b in doc.ParameterBindings:
            try:
                nm = b.Definition.Name
            except Exception:
                continue
            if not (nm or u"").startswith(u"STRUCTRA_"):
                continue
            cats = set()
            try:
                for c in b.Binding.Categories:
                    cats.add(c.Name)
            except Exception:
                pass
            out.setdefault(nm, set()).update(cats)
    except Exception:
        pass
    return out


def ensure(doc, categories=None, log=None):
    """يتأكد إن كل بارامترات STRUCTRA موجودة ومربوطة بالفئات، وينشئ الناقص فورًا.

    بيرجع dict: {created:[], already:int, file:path, errors:[], message:str}
    """
    res = {"created": [], "already": 0, "file": u"", "errors": [], "message": u""}
    cats = categories or CATEGORIES
    app = doc.Application
    spf = None
    try:
        spf = app.OpenSharedParameterFile()
    except Exception as ex:
        res["errors"].append(u"OpenSharedParameterFile: %s" % (ex,))
    if spf is None:
        path = shared_file_path()
        if not os.path.exists(path):
            write_shared_file(path)
        res["file"] = path
        try:
            app.SharedParametersFilename = path
            spf = app.OpenSharedParameterFile()
        except Exception as ex:
            res["errors"].append(u"تعيين ملف البارامترات: %s" % (ex,))
    if spf is None:
        res["errors"].append(u"مش قادر أفتح/أنشئ ملف البارامترات المشتركة.")
        res["message"] = u"بارامترات STRUCTRA: فشل الإنشاء التلقائي (%s)" % (u"؛ ".join(res["errors"]),)
        return res

    bound = _bound_names(doc)
    need = []
    for name, kind in FIELDS:
        if name not in bound:
            need.append((name, kind))
    if not need:
        res["already"] = len(FIELDS)
        return res

    try:
        grp = spf.Groups.get_Item(GROUP) or spf.Groups.Create(GROUP)
    except Exception as ex:
        res["errors"].append(u"مجموعة %s: %s" % (GROUP, ex))
        res["message"] = u"بارامترات STRUCTRA: فشل (%s)" % (u"؛ ".join(res["errors"]),)
        return res

    tr = Transaction(doc, u"STRUCTRA ensure parameters")
    tr.Start()
    try:
        for name, kind in need:
            d = None
            try:
                d = grp.Definitions.get_Item(name)
            except Exception:
                d = None
            if d is None:
                try:
                    opt = ExternalDefinitionCreationOptions(
                        name, _spec(kind) or SpecTypeId.String.Text)
                    d = grp.Definitions.Create(opt)
                except Exception:
                    try:
                        d = grp.Definitions.Create(
                            name, _spec(kind) or SpecTypeId.String.Text)
                    except Exception as ex:
                        res["errors"].append(u"%s: %s" % (name, ex))
                        continue
            cs = CategorySet()
            for cat in cats:
                try:
                    c = Category.GetCategory(doc, getattr(BuiltInCategory, cat))
                    if c is not None:
                        cs.Insert(c)
                except Exception:
                    continue
            try:
                doc.ParameterBindings.Insert(d, InstanceBinding(cs), _group_id())
                res["created"].append(name)
            except Exception as ex:
                res["errors"].append(u"ربط %s: %s" % (name, ex))
        tr.Commit()
    except Exception as ex:
        try:
            tr.RollBack()
        except Exception:
            pass
        res["errors"].append(u"%s" % (ex,))
    res["already"] = len(FIELDS) - len(need)
    if res["created"]:
        res["message"] = u"بارامترات STRUCTRA: اتعمل واتربط %d بارامتر تلقائيًا (%s)" % (
            len(res["created"]), u"، ".join(res["created"][:6]) + (u"…" if len(res["created"]) > 6 else u""))
    if res["errors"]:
        res["message"] = (res["message"] + u" | أخطاء: " + u"؛ ".join(res["errors"][:3])).strip()
    return res
