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
    raw = {}
    for f in fields:
        d = f.get("default")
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
                                          MessageBoxButtons, MessageBoxIcon)
        from System.Drawing import Point, Size
    except Exception:
        # مش في ريفيت (اختبار): نرجّع القيم الافتراضية
        vals, errs = parse_values(fields, _defaults(fields))
        return vals, errs

    form = Form()
    form.Text = title
    form.Width = 470
    form.RightToLeft = RightToLeft.Yes
    form.RightToLeftLayout = True
    form.FormBorderStyle = FormBorderStyle.FixedDialog
    form.StartPosition = FormStartPosition.CenterScreen
    form.MaximizeBox = False
    form.MinimizeBox = False
    form.AutoScaleMode = AutoScaleMode.Font

    y = 12
    if note:
        lbl = Label()
        lbl.Text = note
        lbl.Location = Point(12, y)
        lbl.Size = Size(430, 40)
        form.Controls.Add(lbl)
        y += 44

    controls = {}
    for f in fields:
        lbl = Label()
        lbl.Text = f.get("label") or f.get("key")
        lbl.Location = Point(12, y + 3)
        lbl.Size = Size(200, 20)
        form.Controls.Add(lbl)

        kind = f.get("kind", "text")
        if kind == "combo":
            c = ComboBox()
            c.DropDownStyle = 2  # DropDownList
            for opt in (f.get("options") or []):
                c.Items.Add(u"%s" % (opt,))
            d = f.get("default")
            if d is not None:
                try:
                    c.SelectedItem = u"%s" % (d,)
                except Exception:
                    pass
            c.Location = Point(220, y)
            c.Size = Size(220, 22)
        elif kind == "bool":
            c = CheckBox()
            c.Checked = bool(f.get("default"))
            c.Location = Point(220, y)
            c.Size = Size(220, 22)
        else:
            c = TextBox()
            d = f.get("default")
            c.Text = u"" if d is None else u"%s" % (d,)
            c.Location = Point(220, y)
            c.Size = Size(150, 22)
            if f.get("unit"):
                ul = Label()
                ul.Text = f.get("unit")
                ul.Location = Point(375, y + 3)
                ul.Size = Size(60, 20)
                form.Controls.Add(ul)
        form.Controls.Add(c)
        controls[f.get("key")] = c
        if f.get("hint"):
            h = Label()
            h.Text = f.get("hint")
            h.Location = Point(220, y + 23)
            h.Size = Size(220, 18)
            form.Controls.Add(h)
            y += 42
        else:
            y += 30

    btn_ok = Button()
    btn_ok.Text = ok_text
    btn_ok.Location = Point(240, y + 10)
    btn_ok.Size = Size(90, 28)
    btn_ok.DialogResult = DialogResult.OK
    form.Controls.Add(btn_ok)

    btn_no = Button()
    btn_no.Text = cancel_text
    btn_no.Location = Point(340, y + 10)
    btn_no.Size = Size(90, 28)
    btn_no.DialogResult = DialogResult.Cancel
    form.Controls.Add(btn_no)

    form.AcceptButton = btn_ok
    form.CancelButton = btn_no
    form.Height = y + 90

    res = form.ShowDialog()
    if res != DialogResult.OK:
        return None, []

    raw = {}
    for f in fields:
        c = controls.get(f.get("key"))
        kind = f.get("kind", "text")
        if kind == "combo":
            raw[f.get("key")] = u"%s" % (c.SelectedItem,) if c.SelectedItem is not None else u""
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
