#! python3
# -*- coding: utf-8 -*-
"""STRUCTRA — IR / طلب استلام"""

import os
import sys

# --- bootstrap: مكتبة الإضافة بتتحل من مكان السكريبت نفسه، مش من cwd ---
_lib = None
_d = os.path.dirname(os.path.abspath(__file__))
while _d and _d != os.path.dirname(_d):
    if os.path.isdir(os.path.join(_d, "lib", "structra")):
        _lib = os.path.join(_d, "lib")
        break
    _d = os.path.dirname(_d)
if _lib is None:
    _lib = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))))), "lib")
if _lib not in sys.path:
    sys.path.insert(0, _lib)
# لو نسخة قديمة من structra اتحمّلت من مسار تاني، نشيلها ونحمّل من مسارنا
_sm = sys.modules.get("structra")
if _sm is not None and not (getattr(_sm, "__file__", "") or "").startswith(_lib):
    for _k in [k for k in list(sys.modules) if k == "structra" or k.startswith("structra.")]:
        del sys.modules[_k]
try:
    from structra import buttons, specs
except Exception as _ex:
    import traceback
    _msg = (u"STRUCTRA: مش قادر يحمّل المكتبة.\n"
            u"المسار: %s\n"
            u"السبب: %s: %s\n\n%s" % (_lib, type(_ex).__name__, _ex,
                                        traceback.format_exc()))
    try:
        from System.Windows.Forms import MessageBox
        MessageBox.Show(_msg, "STRUCTRA")
    except Exception:
        print(_msg)
    raise

buttons.run(u"feat_extract", [
    {"key": "discount_label", "label": u"اسم الخصم", "kind": "text", "default": u"خصم إضافي"},
    {"key": "discount_amount", "label": u"قيمة الخصم", "kind": "number", "default": 0},
    {"key": "signatures", "label": u"خانات التوقيع (مفصولة بفاصلة)", "kind": "text",
     "default": u"المقاول,الاستشاري,المالك"},
    {"key": "company", "label": u"الشركة", "kind": "text", "default": u""},
    {"key": "project", "label": u"المشروع", "kind": "text", "default": u""},
    {"key": "period", "label": u"الفترة", "kind": "text", "default": u""},
    {"key": "folder", "label": u"مجلد الحفظ", "kind": "text", "default": u"", "hint": u"سيبه فاضي = Documents\\STRUCTRA"},
    {"key": "override", "label": u"تجاوز وتصدير على مسؤوليتي", "kind": "bool", "default": False,
     "hint": u"بيتسجل. بيتجاوز قواعد الخطأ المفتوحة في البوابة"},
],
            u"مستخلص مطبوع", needs_selection=True, show_report=True)
