# -*- coding: utf-8 -*-
"""خريطة أعمدة إكسل — قابلة للتعديل من الإعدادات، مش مكتوبة في الكود.

الفكرة: كل بند (كمية متعاقد / فئة / منفذ / خصومات / محتجز / مقاول باطن ...)
ليه قايمة أسماء أعمدة محتملة. لو أسماء أعمدة ملفه مختلفة، بيعدّل ملف
STRUCTRA_mapping.json (أو بيفتحه من زرار «إعدادات») وخلاص — مفيش تعديل كود.
"""
import io
import json
import os

# (المفتاح، الاسم بالعربي، الاسم بالإنجليزي، الأسماء المحتملة في الإكسل)
FIELDS = [
    ("item", u"البند", u"Item",
     [u"البند", u"بند", u"اسم البند", u"الوصف", u"وصف البند", u"رقم البند",
      u"Item", u"Item No", u"Item Description", u"Description", u"BOQ Item"]),
    ("unit", u"الوحدة", u"Unit",
     [u"الوحدة", u"وحدة", u"Unit", u"UOM", u"Unit of Measure"]),
    ("contract_qty", u"الكمية المتعاقد", u"Contract Qty",
     [u"الكمية المتعاقد", u"الكمية التعاقدية", u"كمية العقد", u"الكمية",
      u"Contract Qty", u"Contract Quantity", u"Contract", u"BOQ Qty"]),
    ("rate", u"الفئة", u"Rate",
     [u"الفئة", u"السعر", u"سعر الوحدة", u"فئة الوحدة", u"Rate",
      u"Unit Rate", u"Price", u"Unit Price"]),
    ("executed_qty", u"المنفذ (إجمالي)", u"Executed Qty",
     [u"المنفذ", u"الكمية المنفذة", u"اجمالي المنفذ", u"إجمالي المنفذ", u"المنفذ حتى تاريخه",
      u"Executed Qty", u"Executed", u"Total Executed", u"Executed to Date"]),
    ("previous_qty", u"منفذ سابقاً", u"Previous Qty",
     [u"منفذ سابقا", u"منفذ سابقاً", u"السابق", u"كمية سابقة", u"المنفذ سابقا",
      u"Previous", u"Previous Qty", u"Previously Executed"]),
    ("month_qty", u"هذا الشهر", u"This Month",
     [u"هذا الشهر", u"كمية الشهر", u"الشهر", u"This Month", u"Month Qty", u"Current Qty"]),
    ("deductions", u"الخصومات", u"Deductions",
     [u"الخصومات", u"خصومات", u"خصم", u"Deductions", u"Deduction", u"Deduct"]),
    ("retention", u"المحتجز", u"Retention",
     [u"المحتجز", u"المحتجزات", u"محتجز", u"Retention", u"Retention Amount"]),
    ("subcontractor", u"مقاول الباطن", u"Subcontractor",
     [u"مقاول الباطن", u"المقاول", u"اسم المقاول", u"Subcontractor", u"Sub", u"Vendor"]),
    ("notes", u"ملاحظات", u"Notes",
     [u"ملاحظات", u"ملاحظة", u"Notes", u"Remarks", u"Comment"]),
]

DEFAULTS = dict((k, list(c)) for (k, ar, en, c) in FIELDS)
LABELS = dict((k, (ar, en)) for (k, ar, en, c) in FIELDS)
KEYS = [k for (k, ar, en, c) in FIELDS]


def path(folder=None):
    """مسار ملف الخريطة: جنب الإضافة، ولو مش قابل للكتابة → في مجلد المستخدم."""
    here = os.path.dirname(os.path.abspath(__file__))
    ext_root = os.path.dirname(os.path.dirname(here))   # STRUCTRA.extension
    for cand in ([os.path.join(folder, "STRUCTRA_mapping.json")] if folder else []) + \
                [os.path.join(ext_root, "STRUCTRA_mapping.json"),
                 os.path.join(os.path.expanduser("~"), "STRUCTRA_mapping.json")]:
        try:
            d = os.path.dirname(cand)
            if os.path.isdir(d) and (os.path.exists(cand) or os.access(d, os.W_OK)):
                return cand
        except Exception:
            continue
    return os.path.join(os.path.expanduser("~"), "STRUCTRA_mapping.json")


def defaults():
    return dict((k, list(v)) for k, v in DEFAULTS.items())


def load(file_path=None):
    """يقرا الخريطة. أي مفتاح ناقص بيرجع للافتراضي."""
    p = file_path or path()
    cfg = defaults()
    try:
        if os.path.exists(p):
            data = json.loads(io.open(p, encoding="utf-8").read())
            for k in KEYS:
                v = data.get(k)
                if isinstance(v, list) and v:
                    cfg[k] = [u"%s" % (x,) for x in v]
                elif isinstance(v, str) and v.strip():
                    cfg[k] = [v.strip()]
    except Exception:
        pass
    return cfg


def save(cfg=None, file_path=None):
    """يكتب الخريطة على القرص (عشان تبقى قابلة للتعديل)."""
    p = file_path or path()
    data = defaults()
    data.update(cfg or {})
    try:
        d = os.path.dirname(p)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        txt = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)
        io.open(p, "w", encoding="utf-8").write(u"%s\n" % txt)
        return p
    except Exception:
        return None


def ensure_file(file_path=None):
    """لو الملف مش موجود يكتبه بالافتراضي، ويرجع مساره."""
    p = file_path or path()
    if not os.path.exists(p):
        save(None, p)
    return p


def resolve(headers, cfg=None):
    """بيرجع ({مفتاح: اسم العمود}, [مفاتيح مش موجودة]) من عناوين الأعمدة."""
    from structra import excel
    cfg = cfg or load()
    cols, missing = {}, []
    for k in KEYS:
        col = excel.find_column(headers, cfg.get(k) or DEFAULTS.get(k))
        if col is None:
            missing.append(k)
        else:
            cols[k] = col
    return cols, missing


def describe(cfg=None):
    """نص عربي للأعمدة وأسمائها المحتملة (يتعرض في التقرير)."""
    cfg = cfg or load()
    out = []
    for k in KEYS:
        ar, en = LABELS.get(k, (k, k))
        out.append(u"- %s / %s: %s" % (ar, en, u" | ".join(cfg.get(k) or [])))
    return u"\n".join(out)
