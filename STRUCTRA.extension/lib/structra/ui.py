# -*- coding: utf-8 -*-
"""فورم الإدخال (Windows Forms) — كل الأطوال بالمتر/السم/الملي.

الحقول بتوصف في specs.py: [{key, label, kind, default, options, unit, hint}]
kind: text / number / combo / bool
"""
from structra import units


def parse_values(fields, raw):
    """يحوّل القيم الخام (نص من الفورم) لقيم مكتوبة. بيرجع (values, errors)."""
    values, errors = {}, []
    for f in fields:
        key = f.get("key")
        kind = f.get("kind", "text")
        v = raw.get(key)
        if kind == "number":
            if v is None or (u"%s" % (v,)).strip() == u"":
                values[key] = None
            else:
                try:
                    values[key] = float((u"%s" % (v,)).replace(u",", u"."))
                except Exception:
                    values[key] = None
                    errors.append(f.get("label") or key)
        elif kind == "bool":
            values[key] = bool(v)
        else:
            values[key] = (u"" if v is None else (u"%s" % (v,)).strip())
    return values, errors


def to_overrides(fields, values):
    """قيم الفورم -> قاموس CONFIG (الأطوال بتتحول لمليمتر)."""
    out = {}
    for f in fields:
        key = f.get("key")
        if key not in values:
            continue
        v = values[key]
        cfg_key = f.get("config") or key
        if f.get("kind") == "number" and f.get("unit"):
            if v is None:
                out[cfg_key] = None
            else:
                out[cfg_key] = units.to_mm(v, f.get("unit"))
        else:
            out[cfg_key] = v
    return out


def _defaults(fields):
    """القيم الابتدائية — بتتحسب وقت فتح الفورم (مش وقت تحميل المكتبة)."""
    raw = {}
    for f in fields:
        d = f.get("default")
        fn = f.get("default_fn")
        if fn is not None:
            try:
                v = fn()
                if v is not None:
                    d = v
            except Exception:
                pass
        raw[f.get("key")] = u"" if d is None else d
    return raw


def ask(title, fields, note=u"", ok_text=u"تنفيذ", cancel_text=u"إلغاء"):
    """يفتح الفورم ويرجع (values, errors) أو (None, []) لو المستخدم لغى."""
    try:
        import clr
        clr.AddReference("System.Windows.Forms")
        clr.AddReference("System.Drawing")
        from System.Windows.Forms import (Form, Label, TextBox, ComboBox, CheckBox, Button,
                                          DialogResult, FormBorderStyle, FormStartPosition,
                                          AutoScaleMode, RightToLeft, MessageBox,
                                          MessageBoxButtons, MessageBoxIcon, ComboBoxStyle)
        from System.Drawing import Point, Size
    except Exception:
        # مش في ريفيت (اختبار): نرجّع القيم الافتراضية
        vals, errs = parse_values(fields, _defaults(fields))
        return vals, errs

    def _set(obj, name, value, alt=None):
        """يعيّن خاصية على كنترول بأمان.

        بعض خصائص ويندوز فورمز بتاخد enum مش رقم (ComboBoxStyle مثلاً)، وبعض
        إصدارات بايثون في ريفيت بترفض الرقم وترمي TypeError. بنجرب الـenum الأول،
        وبعدين الرقم لو موجود، وبعدين نتخطى — من غير ما الفورم كله يقع.
        """
        try:
            setattr(obj, name, value)
            return True
        except Exception:
            pass
        if alt is not None:
            try:
                setattr(obj, name, alt)
                return True
            except Exception:
                pass
        return False

    form = Form()
    _set(form, "Text", title)
    _set(form, "Width", 470)
    _set(form, "RightToLeft", RightToLeft.Yes)
    _set(form, "RightToLeftLayout", True)
    _set(form, "FormBorderStyle", FormBorderStyle.FixedDialog)
    _set(form, "StartPosition", FormStartPosition.CenterScreen)
    _set(form, "MaximizeBox", False)
    _set(form, "MinimizeBox", False)
    _set(form, "AutoScaleMode", AutoScaleMode.Font)

    y = 12
    if note:
        lbl = Label()
        _set(lbl, "Text", note)
        _set(lbl, "Location", Point(12, y))
        _set(lbl, "Size", Size(430, 40))
        form.Controls.Add(lbl)
        y += 44

    controls = {}
    for f in fields:
        lbl = Label()
        _set(lbl, "Text", f.get("label") or f.get("key"))
        _set(lbl, "Location", Point(12, y + 3))
        _set(lbl, "Size", Size(200, 20))
        form.Controls.Add(lbl)

        kind = f.get("kind", "text")
        if kind == "combo":
            c = ComboBox()
            # DropDownList = قايمة مقفولة. لازم الـenum نفسه مش رقمه:
            # الرقم بيشتغل في IronPython بس، وبيرمي TypeError في CPython3.
            if not _set(c, "DropDownStyle", ComboBoxStyle.DropDownList, 2):
                # آخر حل: نسيبها قايمة مفتوحة بدل ما الفورم يقع
                _set(c, "IsEditable", False)
            for opt in (f.get("options") or []):
                c.Items.Add(u"%s" % (opt,))
            d = f.get("default")
            if d is not None:
                try:
                    c.SelectedItem = u"%s" % (d,)
                except Exception:
                    pass
            _set(c, "Location", Point(220, y))
            _set(c, "Size", Size(220, 22))
        elif kind == "bool":
            c = CheckBox()
            c.Checked = bool(f.get("default"))
            _set(c, "Location", Point(220, y))
            _set(c, "Size", Size(220, 22))
        else:
            c = TextBox()
            d = f.get("default")
            _set(c, "Text", u"" if d is None else u"%s" % (d,))
            _set(c, "Location", Point(220, y))
            _set(c, "Size", Size(150, 22))
            if f.get("unit"):
                ul = Label()
                _set(ul, "Text", f.get("unit"))
                _set(ul, "Location", Point(375, y + 3))
                _set(ul, "Size", Size(60, 20))
                form.Controls.Add(ul)
        form.Controls.Add(c)
        controls[f.get("key")] = c
        if f.get("hint"):
            h = Label()
            _set(h, "Text", f.get("hint"))
            _set(h, "Location", Point(220, y + 23))
            _set(h, "Size", Size(220, 18))
            form.Controls.Add(h)
            y += 42
        else:
            y += 30

    btn_ok = Button()
    _set(btn_ok, "Text", ok_text)
    _set(btn_ok, "Location", Point(240, y + 10))
    _set(btn_ok, "Size", Size(90, 28))
    _set(btn_ok, "DialogResult", DialogResult.OK)
    form.Controls.Add(btn_ok)

    btn_no = Button()
    _set(btn_no, "Text", cancel_text)
    _set(btn_no, "Location", Point(340, y + 10))
    _set(btn_no, "Size", Size(90, 28))
    _set(btn_no, "DialogResult", DialogResult.Cancel)
    form.Controls.Add(btn_no)

    _set(form, "AcceptButton", btn_ok)
    _set(form, "CancelButton", btn_no)
    _set(form, "Height", y + 90)

    res = form.ShowDialog()
    if res != DialogResult.OK:
        return None, []

    raw = {}
    for f in fields:
        c = controls.get(f.get("key"))
        kind = f.get("kind", "text")
        if kind == "combo":
            try:
                sel = c.SelectedItem
            except Exception:
                sel = None
            if sel is None:
                try:
                    sel = c.Text
                except Exception:
                    sel = None
            raw[f.get("key")] = u"" if sel is None else u"%s" % (sel,)
        elif kind == "bool":
            raw[f.get("key")] = bool(c.Checked)
        else:
            raw[f.get("key")] = u"%s" % (c.Text,)
    vals, errs = parse_values(fields, raw)
    if errs:
        try:
            MessageBox.Show(u"قيم مش مفهومة في: " + u"، ".join(errs),
                            u"STRUCTRA", MessageBoxButtons.OK, MessageBoxIcon.Warning)
        except Exception:
            pass
    return vals, errs
