# -*- coding: utf-8 -*-
"""عرض التقرير للمستخدم (pyRevit output أو رسالة)."""


def _s(v):
    try:
        return u"%s" % (v,)
    except Exception:
        return u"?"


def show(text, title=u"STRUCTRA"):
    txt = _s(text)
    # pyRevit output window (أحسن عرض)
    try:
        from pyrevit import script
        out = script.get_output()
        out.print_md(txt)
        return True
    except Exception:
        pass
    try:
        from System.Windows.Forms import MessageBox, MessageBoxButtons, MessageBoxIcon
        MessageBox.Show(txt, title, MessageBoxButtons.OK, MessageBoxIcon.Information)
        return True
    except Exception:
        pass
    try:
        print(txt)
    except Exception:
        pass
    return False


def warn(text, title=u"STRUCTRA"):
    txt = _s(text)
    try:
        from System.Windows.Forms import MessageBox, MessageBoxButtons, MessageBoxIcon
        MessageBox.Show(txt, title, MessageBoxButtons.OK, MessageBoxIcon.Warning)
        return True
    except Exception:
        return show(txt, title)


def save(text, folder, name=u"structra_report.txt"):
    import io
    import os
    try:
        if not os.path.isdir(folder):
            os.makedirs(folder)
        p = os.path.join(folder, name)
        io.open(p, "w", encoding="utf-8").write(_s(text))
        return p
    except Exception:
        return None
