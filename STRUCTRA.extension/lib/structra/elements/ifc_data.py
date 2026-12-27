# -*- coding: utf-8 -*-
"""بند ١٠ — بيانات العناصر المعيارية: IFC + Uniformat.

بيكتب على كل عنصر: كيان IFC، النوع المحدد مسبقًا، Uniformat، و GUID التصدير
اللي ريفيت نفسه بيستخدمه في IFC (ExportUtils.GetExportId).
الخريطة قابلة للتعديل في STRUCTRA_ifc_mapping.json — مفيش كود مخترع.
"""
import os

from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List

from structra.elements import _common
from structra.elements._common import _s, err, warn, info, ok, table
from structra import ifccore, sheet_out

doc = None
uidoc = None
LOG = []

CONFIG = {
    "only_selected": False,
    "write_params": True,
    "sheet_number": u"DT-01",
    "export_folder": u"",
    "export_csv": True,
}

CATEGORIES = [u"OST_Walls", u"OST_Floors", u"OST_StructuralColumns", u"OST_Columns",
              u"OST_StructuralFraming", u"OST_StructuralFoundation", u"OST_Stairs",
              u"OST_Doors", u"OST_Windows", u"OST_Rooms", u"OST_Ceilings", u"OST_Roofs",
              u"OST_Furniture", u"OST_GenericModel"]


def _bic(name):
    try:
        return getattr(BuiltInCategory, name)
    except Exception:
        return None


def _ifc_guid(el):
    try:
        g = ExportUtils.GetExportId(doc, el.Id)
        if g is None:
            return u""
        try:
            return g.ToString()
        except Exception:
            return u"%s" % (g,)
    except Exception:
        return u""


def collect():
    out = []
    for name in CATEGORIES:
        bic = _bic(name)
        if bic is None:
            continue
        try:
            els = FilteredElementCollector(doc).OfCategory(bic).WhereElementIsNotElementType().ToElements()
        except Exception:
            continue
        for el in els:
            out.append((name, el))
    return out


def main():
    LOG.append(u"STRUCTRA — بيانات IFC والعناصر المعيارية")
    LOG.append(u"=" * 60)
    table_map = ifccore.load()
    items = collect()
    if not items:
        err(u"مفيش عناصر في الفئات المعيارية — مفيش حاجة تتكتب.")
        return u"\n".join(LOG)

    from structra import params as sp
    counts = {}
    unmapped = {}
    missing_params = []
    guid_ok = 0
    rows = []
    tr = Transaction(doc, u"STRUCTRA IFC data")
    tr.Start()
    try:
        for cat, el in items:
            entity, predefined, uniformat = ifccore.map_category(cat, table_map)
            if entity is None:
                unmapped[cat] = unmapped.get(cat, 0) + 1
                continue
            counts[entity] = counts.get(entity, 0) + 1
            guid = _ifc_guid(el)
            if guid:
                guid_ok += 1
            if CONFIG.get("write_params", True):
                vals = {u"STRUCTRA_IFC_Entity": entity,
                        u"STRUCTRA_IFC_PredefinedType": predefined or u"",
                        u"STRUCTRA_Uniformat": uniformat or u"",
                        u"STRUCTRA_IFC_Guid": guid}
                vals = dict((k, v) for k, v in vals.items() if v != u"")
                done, miss = sp.write(el, vals)
                for m in miss:
                    if m not in missing_params:
                        missing_params.append(m)
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    for ent in sorted(counts.keys()):
        rows.append([ent, counts[ent]])

    tr = Transaction(doc, u"STRUCTRA IFC sheet")
    tr.Start()
    try:
        out = sheet_out.write_table(
            doc, u"STRUCTRA — بيانات IFC", u"بيانات IFC", rows,
            [u"كيان IFC", u"عدد العناصر"], [80, 40],
            sheet_number=CONFIG.get("sheet_number"), sheet_name=u"بيانات IFC",
            notes=[u"إجمالي العناصر المكتوب عليها: %d" % (sum(counts.values()),),
                   u"عناصر ليها GUID تصدير: %d" % (guid_ok,),
                   u"فئات مش في الخريطة: %s" % (u"، ".join(sorted(unmapped.keys())) or u"—",)])
        tr.Commit()
    except Exception:
        if tr.HasStarted():
            tr.RollBack()
        raise

    LOG.append(u"")
    LOG.append(table(rows, [u"كيان IFC", u"عدد العناصر"]))
    LOG.append(u"")
    ok(u"اتكتب على %d عنصر · GUID تصدير: %d" % (sum(counts.values()), guid_ok))
    if unmapped:
        warn(u"فئات مش في خريطة IFC: %s" % (u"، ".join(sorted(unmapped.keys())),))
        info(u"ضيفها في STRUCTRA_ifc_mapping.json: المسار %s" % (ifccore.path(),))
    if missing_params:
        warn(u"بارامترات STRUCTRA مش مربوطة: %s" % (u"، ".join(missing_params),))
        info(u"شغّل زرار «بارامترات STRUCTRA» مرة واحدة.")

    folder = CONFIG.get("export_folder") or u""
    if folder and CONFIG.get("export_csv", True):
        p = sheet_out.export_csv(os.path.join(folder, u"STRUCTRA_ifc_data.csv"),
                                 [u"Category", u"IFC_Entity", u"PredefinedType", u"Uniformat", u"GUID"],
                                 [[cat, ifccore.map_category(cat, table_map)[0],
                                   ifccore.map_category(cat, table_map)[1],
                                   ifccore.map_category(cat, table_map)[2], _ifc_guid(el)]
                                  for cat, el in items])
        info(u"CSV: %s" % (p or u"فشل",))
    return u"\n".join(LOG)


def run(document, uidocument, overrides=None, elements=None):
    global doc, uidoc, LOG
    doc = document
    uidoc = uidocument
    LOG = []
    _common.set_log(LOG, doc, uidoc)
    for k, v in (overrides or {}).items():
        if v is not None:
            CONFIG[k] = v
    return main()
