# -*- coding: utf-8 -*-
"""اختبار الفورم: لازم يشتغل مع .NET الحقيقي (enums مش أرقام)."""
import sys
import harness as H

from structra import ui, specs

FIELDS = [
    {"key": "exposure_class", "label": u"قسم التعرض", "kind": "combo",
     "options": [u"I", u"II", u"III"], "default": u"II"},
    {"key": "fcu_n_mm2", "label": u"fcu", "kind": "number", "default": 30, "unit": "mm"},
    {"key": "note", "label": u"ملاحظة", "kind": "text", "default": u"اختبار"},
    {"key": "flag", "label": u"خيار", "kind": "bool", "default": True},
]

# 1) الفورم بيتبني وبيرجع قيم من غير استثناء
vals, errs = ui.ask(u"اختبار", FIELDS, note=u"ملاحظة")
H.check(u"الفورم: بيرجع قيم من غير استثناء", isinstance(vals, dict) and not errs, u"%s / %s" % (vals, errs))
H.check(u"الفورم: الكومبو بيرجع القيمة الافتراضية", vals.get("exposure_class") == u"II", vals.get("exposure_class"))
H.check(u"الفورم: الرقم اتحول", vals.get("fcu_n_mm2") == 30.0, vals.get("fcu_n_mm2"))
H.check(u"الفورم: النص اتحفظ", vals.get("note") == u"اختبار", vals.get("note"))
H.check(u"الفورم: البوليان", vals.get("flag") is True)

# 2) المحاكي بيرفض الرقم بدل enum (نفس الخطأ اللي حصل على جهازه)
from System.Windows.Forms import ComboBox, ComboBoxStyle
c = ComboBox()
try:
    c.DropDownStyle = 2
    H.check(u"المحاكي: بيرفض DropDownStyle = 2", False, u"مرفضش!")
except TypeError as ex:
    H.check(u"المحاكي: بيرفض DropDownStyle = 2", u"ComboBoxStyle" in str(ex), str(ex))
c.DropDownStyle = ComboBoxStyle.DropDownList
H.check(u"المحاكي: بيقبل الـenum", c.DropDownStyle == ComboBoxStyle.DropDownList)

# 3) خاصية بتفشل على كنترول ما بتوقعش الفورم كله
import System.Windows.Forms as W


class BadSize(W.TextBox):
    def __setattr__(self, name, value):
        if name == "Size":
            raise TypeError("لا يدعم Size")
        W.TextBox.__setattr__(self, name, value)


orig = W.TextBox
W.TextBox = BadSize
try:
    vals2, errs2 = ui.ask(u"اختبار ٢", FIELDS)
    H.check(u"الفورم: خاصية فاشلة ما بتوقعش الفورم", isinstance(vals2, dict), u"%s" % (vals2,))
finally:
    W.TextBox = orig

# 4) كل حقول specs بتتبني (مفيش حقل بيكسر الفورم)
import structra.specs as S
bad = []
for key, fields in sorted(S.ALL.items()):
    try:
        v, e = ui.ask(u"t", fields or [])
        if not isinstance(v, dict):
            bad.append(key)
    except Exception as ex:
        bad.append(u"%s: %s" % (key, ex))
H.check(u"كل حقول specs (%d مجموعة) بتفتح من غير خطأ" % (len(S.ALL),), not bad, u"، ".join(bad[:4]))
sys.exit(H.summary())
