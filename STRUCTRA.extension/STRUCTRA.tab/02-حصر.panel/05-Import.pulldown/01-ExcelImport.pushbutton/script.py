# -*- coding: utf-8 -*-
"""STRUCTRA — استيراد من إكسل (يقرا الملف، يتحقق، وينفذ صف صف)."""
from structra import bridge, excel_import, report

path = None
try:
    import clr
    clr.AddReference("System.Windows.Forms")
    from System.Windows.Forms import OpenFileDialog, DialogResult
    dlg = OpenFileDialog()
    dlg.Title = u"اختار ملف الإكسل"
    dlg.Filter = u"Excel (*.xlsx)|*.xlsx|CSV (*.csv)|*.csv"
    if dlg.ShowDialog() == DialogResult.OK:
        path = dlg.FileName
except Exception as ex:
    report.warn(u"مش قادر أفتح نافذة اختيار الملف: %s" % (ex,))

if path:
    try:
        doc, uidoc = bridge.doc_uidoc()
        txt, results = excel_import.run_import(doc, uidoc, path)
        report.show(txt, u"STRUCTRA — استيراد من إكسل")
    except Exception as ex:
        import traceback
        report.warn(u"خطأ في الاستيراد: %s\n%s" % (ex, traceback.format_exc()))
