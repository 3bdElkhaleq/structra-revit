# -*- coding: utf-8 -*-
"""إعدادات الموديل (اختياري): مقفول افتراضيًا، وبيتحفظ في STRUCTRA_config.json.

مفيش أي اتصال شبكة من هنا. الفورم بس بتكتب الإعدادات، والخطوات اللي بتستخدم
الموديل بتقراها وقت التشغيل. كل خطوة ليها بديل أوفلاين.
"""
from structra import ai, defaults

TITLE = u"إعدادات الموديل (اختياري — الإضافة شغالة من غيره)"


def status():
    """سطر واحد يقول الحالة الحالية: مقفول / متاح / ناقص إيه."""
    ok_, why = ai.available()
    if ok_:
        return u"الموديل: شغال — %s" % (why,)
    return u"الموديل: مقفول — %s. كل الخطوات بتشتغل أوفلاين." % (why,)


def values():
    """القيم الحالية للفورم."""
    s = ai.settings()
    return {
        "enabled": bool(s.get("enabled")),
        "provider": s.get("provider") or u"none",
        "endpoint": s.get("endpoint") or u"",
        "model": s.get("model") or u"",
        "api_key_env": s.get("api_key_env") or u"STRUCTRA_AI_KEY",
    }


def save(vals):
    """يحفظ الإعدادات. بيرجع (تم؟, رسالة)."""
    try:
        data = defaults.load()
    except Exception:
        data = {}
    block = dict(data.get("ai") or {})
    block["enabled"] = bool(vals.get("enabled"))
    block["provider"] = (vals.get("provider") or u"none").strip()
    block["endpoint"] = (vals.get("endpoint") or u"").strip()
    block["model"] = (vals.get("model") or u"").strip()
    block["api_key_env"] = (vals.get("api_key_env") or u"STRUCTRA_AI_KEY").strip()
    if not block["enabled"]:
        block["provider"] = block.get("provider") or u"none"
    data["ai"] = block
    try:
        defaults.save(data)
    except Exception as ex:
        return False, u"مش قادر أحفظ: %s" % (ex,)
    if block["enabled"] and block["provider"] in (u"none", u""):
        return True, u"اتحفظ — بس المزوّد لسه none، يعني الموديل مش هيشتغل."
    return True, u"اتحفظ. %s" % (status(),)


def run(show_report=True):
    """يفتح الفورم لو فيه واجهة، وإلا يطبع الحالة في التقرير."""
    vals = values()
    try:
        import clr  # noqa: F401
        from System.Windows.Forms import (Form, Label, TextBox, CheckBox, ComboBox,
                                          Button, DialogResult, MessageBox)
        from System.Drawing import Point, Size
    except Exception:
        return status()
    try:
        f = Form()
        f.Text = TITLE
        f.Width, f.Height = 560, 330
        f.RightToLeft = 1          #  RTL
        y = 12

        def add_label(txt):
            nonlocal y
            lb = Label()
            lb.Text = txt
            lb.Location = Point(12, y)
            lb.Width = 500
            f.Controls.Add(lb)
            y += 24

        add_label(status())
        chk = CheckBox()
        chk.Text = u"تشغيل الموديل (اختياري)"
        chk.Checked = vals["enabled"]
        chk.Location = Point(12, y)
        chk.Width = 400
        f.Controls.Add(chk)
        y += 30

        add_label(u"المزوّد (none / local / openai / azure)")
        cb = ComboBox()
        cb.Items.Add("none")
        cb.Items.Add("local")
        cb.Items.Add("openai")
        cb.Items.Add("azure")
        cb.Text = vals["provider"]
        cb.Location = Point(12, y)
        cb.Width = 240
        f.Controls.Add(cb)
        y += 30

        add_label(u"عنوان الخدمة (endpoint) — فاضي للنموذج المقفول")
        tb_ep = TextBox()
        tb_ep.Text = vals["endpoint"]
        tb_ep.Location = Point(12, y)
        tb_ep.Width = 520
        f.Controls.Add(tb_ep)
        y += 30

        add_label(u"اسم الموديل")
        tb_md = TextBox()
        tb_md.Text = vals["model"]
        tb_md.Location = Point(12, y)
        tb_md.Width = 240
        f.Controls.Add(tb_md)
        y += 30

        add_label(u"اسم متغير البيئة اللي فيه المفتاح (المفتاح نفسه مش بيتخزن هنا)")
        tb_key = TextBox()
        tb_key.Text = vals["api_key_env"]
        tb_key.Location = Point(12, y)
        tb_key.Width = 240
        f.Controls.Add(tb_key)
        y += 34

        btn = Button()
        btn.Text = u"حفظ"
        btn.Location = Point(12, y)
        btn.Width = 120
        f.Controls.Add(btn)
        result = {"msg": u""}

        def on_save(sender, args):
            ok_, msg = save({"enabled": chk.Checked, "provider": cb.Text,
                             "endpoint": tb_ep.Text, "model": tb_md.Text,
                             "api_key_env": tb_key.Text})
            result["msg"] = msg
            MessageBox.Show(msg)
            f.Close()

        btn.Click += on_save
        f.ShowDialog()
        return result["msg"] or status()
    except Exception as ex:
        return u"%s (الفورم اتخطى: %s)" % (status(), ex)
