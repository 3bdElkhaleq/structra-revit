# -*- coding: utf-8 -*-
"""أدوات المجموعة اللي مش محركات عناصر: استيراد إكسل + بارامترات STRUCTRA.

دي كانت سكريبتات مستقلة جوه pulldown اتشال وقت تحويل الريبون لمجموعات،
فبقيت تتنده من نافذة المجموعة مباشرة.
"""

from structra import bridge, report


def pick_file():
    """يفتح نافذة اختيار ملف إكسل. بيرجع المسار أو None."""
    try:
        import clr
        clr.AddReference("System.Windows.Forms")
        from System.Windows.Forms import OpenFileDialog, DialogResult
    except Exception:
        return None
    try:
        dlg = OpenFileDialog()
        dlg.Title = u"اختار ملف الإكسل"
        dlg.Filter = u"Excel (*.xlsx;*.xlsm)|*.xlsx;*.xlsm|كل الملفات (*.*)|*.*"
        if dlg.ShowDialog() != DialogResult.OK:
            return None
        return dlg.FileName
    except Exception:
        return None


def confirm(text):
    """تأكيد قبل أي كتابة على الموديل. بيرجع True/False."""
    try:
        import clr
        clr.AddReference("System.Windows.Forms")
        from System.Windows.Forms import MessageBox, MessageBoxButtons, MessageBoxIcon
    except Exception:
        return False
    try:
        r = MessageBox.Show(text, u"STRUCTRA", MessageBoxButtons.YesNo, MessageBoxIcon.Question)
        return r == 6 or u"%s" % (r,) == "Yes"
    except Exception:
        return False


def run_excel(show_report=True):
    """معاينة الاستيراد الأول، وبعد التأكيد بس بيكتب على الموديل."""
    try:
        doc, uidoc = bridge.doc_uidoc()
    except Exception as ex:
        report.warn(u"%s" % (ex,))
        return None
    path = pick_file()
    if not path:
        return None
    from structra import excel_import
    preview, _ = excel_import.run_import(doc, uidoc, path, execute=False)
    if show_report:
        report.show(preview, u"STRUCTRA — معاينة الاستيراد")
    if not confirm(u"المعاينة اتفتحت. أكتب القيم على الموديل دلوقتي؟"):
        return preview
    final, _ = excel_import.run_import(doc, uidoc, path, execute=True)
    if show_report:
        report.show(final, u"STRUCTRA — استيراد من إكسل")
    return final


def run_setup(show_report=True):
    """ضمان/إعادة ربط بارامترات STRUCTRA يدويًا (نفس مسار التشغيل التلقائي)."""
    try:
        doc, _uidoc = bridge.doc_uidoc()
    except Exception as ex:
        report.warn(u"%s" % (ex,))
        return None
    from structra import params
    lines, ok = params.setup(doc)
    txt = u"# بارامترات STRUCTRA\n\n" + u"\n".join([u"- " + l for l in lines])
    if show_report:
        report.show(txt, u"STRUCTRA — بارامترات")
    return txt
