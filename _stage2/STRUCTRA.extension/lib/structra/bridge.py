# -*- coding: utf-8 -*-
"""الوصول للمستند والعناصر المحددة - من pyRevit أو من دينامو أو من أي مكان."""


def doc_uidoc():
    """يرجع (document, uidocument)."""
    # 1) pyRevit
    try:
        from pyrevit import revit
        d = revit.doc
        u = revit.uidoc
        if d is not None:
            return d, u
    except Exception:
        pass
    # 2) __revit__ (لو اتنادى من سكريبت pyRevit مباشرة)
    import sys
    try:
        g = sys._getframe(1).f_globals
    except Exception:
        g = {}
    r = g.get("__revit__")
    if r is not None:
        uiapp = getattr(r, "Application", r)
        uidoc = getattr(uiapp, "ActiveUIDocument", None)
        if uidoc is not None:
            return uidoc.Document, uidoc
    # 3) دينامو
    try:
        from RevitServices.Persistence import DocumentManager
        return (DocumentManager.Instance.CurrentDBDocument,
                DocumentManager.Instance.CurrentUIDocument)
    except Exception:
        pass
    raise Exception(u"مش قادر أوصل لمستند ريفيت. شغّل الأمر من تاب STRUCTRA في ريفيت.")


def selection(uidoc):
    out = []
    try:
        for eid in uidoc.Selection.GetElementIds():
            e = uidoc.Document.GetElement(eid)
            if e is not None:
                out.append(e)
    except Exception:
        pass
    return out
