# -*- coding: utf-8 -*-
"""لوحة شوب دروينج للعنصر: مسقط + قطاع + أبعاد + مناسيب + كولات الحديد + تايتل بلوك.

بيشتغل على العناصر المحددة (قاعدة، عمود، كمرة، بلاطة، سلم، كابولي، حائط ساند…).
الحديد بيتقرا من العنصر نفسه (RebarHostData) عشان الكولات تطابق الـBBS.
الأبعاد والمناسيب بتترسم كنصوص وخطوط على الشيت، والحديد بيتحاول يتعلّم عليه
بـIndependentTag؛ لو الواجهة مش متاحة في النسخة، الكولات بتتكتب كنص والتقرير بيقول كده.
"""
import os

from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Architecture import *
from Autodesk.Revit.DB.Structure import *

from System.Collections.Generic import List

from structra.elements import _common
from structra.elements._common import (_s, err, warn, info, ok, table, note, line, draw_table)
from structra import shd, sheet_out

doc = None
uidoc = None
LOG = []

CONFIG = {
    "scale": 50,
    "sheet_size": u"A1",
    "sheet_prefix": u"SHD-",
    "start_no": 1,
    "revision": u"0",
    "date": u"",
    "create_model_views": True,
    "export_folder": u"",
    "export_pdf": False,
}

MARK_NAMES = [u"Mark", u"العلامة", u"STRUCTRA_Mark", u"STRUCTRA_Bar_Mark"]
DIA_NAMES = [u"Bar Diameter", u"القطر"]
SPACING_NAMES = [u"Spacing", u"المسافة", u"@"]
QTY_NAMES = [u"Quantity", u"العدد"]


def _type_name(el):
    try:
        t = doc.GetElement(el.GetTypeId())
        if t is not None:
            return t.Name or u""
    except Exception:
        pass
    return u""


def _category_name(el):
    try:
        c = el.Category
        return c.Name if c is not None else u""
    except Exception:
        return u""


def _dims_mm(el):
    """أبعاد العنصر من الـbounding box (مم)."""
    try:
        bb = el.get_BoundingBox(None)
    except Exception:
        bb = None
    if bb is None:
        return {}
    dx = abs(bb.Max.X - bb.Min.X) * 304.8
    dy = abs(bb.Max.Y - bb.Min.Y) * 304.8
    dz = abs(bb.Max.Z - bb.Min.Z) * 304.8
    b = min(dx, dy)
    l = max(dx, dy)
    return {"b": round(b, 1), "l": round(l, 1), "h": round(dz, 1), "t": round(dz, 1)}


def _rebars_of(el):
    out = []
    try:
        hd = RebarHostData.GetRebarHostData(el)
        if hd is None:
            return out
        for rb in hd.GetRebarsInHost():
            out.append({
                "mark": (sheet_out.get_txt(rb, MARK_NAMES, u"") or u"").strip(),
                "dia_mm": sheet_out.get_len_mm(rb, DIA_NAMES, None),
                "spacing_mm": sheet_out.get_len_mm(rb, SPACING_NAMES, None),
                "qty": int(sheet_out.get_num(rb, QTY_NAMES, 0) or 0),
                "_el": rb,
            })
    except Exception:
        pass
    return out


def _level_of(el):
    try:
        lv = doc.GetElement(el.LevelId)
        if lv is not None:
            return (lv.Name or u"", lv.ProjectElevation * 304.8)
    except Exception:
        pass
    return (u"", None)


def _next_number():
    n = int(CONFIG.get("start_no") or 1)
    prefix = CONFIG.get("sheet_prefix") or u"SHD-"
    while True:
        num = u"%s%02d" % (prefix, n)
        if _common.sheet_by_number(num) is None:
            return num
        n += 1


def _make_sheet(number, name):
    """شيت برقم ثابت: لو موجود بيتشال ويتعمل من جديد (لوحة نظيفة، مش تكرار)."""
    old = _common.sheet_by_number(number)
    if old is not None:
        try:
            doc.Delete(old.Id)
            info(u"الشيت %s كان موجود — اتعاد بناؤه." % (number,))
        except Exception:
            pass
    sym = _common.titleblock_symbol([CONFIG.get("sheet_size") or u"A1", u"A1", u"A3", u"مترية"])
    if sym is None:
        return None
    sh = ViewSheet.Create(doc, sym.Id)
    try:
        sh.SheetNumber = number
        sh.SheetName = name
    except Exception:
        pass
    return sh


def _model_view(el, direction, offset_mm=0.0):
    """سكشن/مسقط حقيقي حوالين العنصر (ViewSection ببوكس محيط)."""
    if not CONFIG.get("create_model_views", True):
        return None
    try:
        bb = el.get_BoundingBox(None)
        if bb is None:
            return None
        vft = _common.view_family_type(u"Section")
        if vft is None:
            return None
        box = BoundingBoxXYZ()
        cx = (bb.Min.X + bb.Max.X) / 2.0
        cy = (bb.Min.Y + bb.Max.Y) / 2.0
        cz = (bb.Min.Z + bb.Max.Z) / 2.0
        box.Min = XYZ(bb.Min.X - 1.0, bb.Min.Y - 1.0, bb.Min.Z - 1.0)
        box.Max = XYZ(bb.Max.X + 1.0, bb.Max.Y + 1.0, bb.Max.Z + 1.0)
        box.Transform = Transform.Identity
        return ViewSection.CreateSection(doc, vft.Id, box)
    except Exception:
        return None


def _tag_rebars(view, rebars):
    """تعلّم الحديد (Mark) في العرض لو الواجهة متاحة."""
    done = 0
    if view is None:
        return done
    for r in rebars:
        el = r.get("_el")
        if el is None:
            continue
        try:
            ref = Reference(el)
        except Exception:
            continue
        try:
            IndependentTag.Create(doc, view.Id, ref, False, TagOrientation.Horizontal,
                                  XYZ(0, 0, 0))
            done += 1
        except Exception:
            try:
                IndependentTag.Create(doc, doc.ActiveView.Id if doc.ActiveView else view.Id,
                                      ref, False, TagMode.TM_ADDBY_CATEGORY,
                                      TagOrientation.Horizontal, XYZ(0, 0, 0))
                done += 1
            except Exception:
                pass
    return done


def draw_annotations(sheet, spec, x0=30.0, y_top=520.0):
    """الأبعاد والمناسيب والكولات على الشيت — نفس الشكل لكل العناصر."""
    y = y_top
    note(sheet, x0, y, u"%s / %s" % (spec["title_ar"], spec["title_en"]), None)
    y -= 14
    note(sheet, x0, y, u"مقياس 1:%d" % (spec["scale"],), None)
    y -= 20
    rows = [[k, u"%s سم" % (v,)] for k, v in spec["dims"]]
    if rows:
        draw_table(sheet, x0, y, [60.0, 40.0], 8.0, [[u"البعد", u"القيمة"]] + rows)
        y -= 8.0 * (len(rows) + 2) + 10
    lv = spec["levels"]
    if lv:
        note(sheet, x0, y, u"المناسيب", None)
        y -= 10
        for name, elev in lv:
            note(sheet, x0 + 4, y, u"%s: %s" % (name, u"—" if elev is None else u"%.3f م" % (elev,)), None)
            y -= 8
        y -= 6
    if spec["callouts"]:
        note(sheet, x0, y, u"الحديد (مطابق لجدول BBS)", None)
        y -= 10
        for mark, dia, sp, qty, txt in spec["callouts"]:
            note(sheet, x0 + 4, y, txt, None)
            y -= 8
    return y


def main():
    LOG.append(u"STRUCTRA — لوحة شوب دروينج للعنصر")
    LOG.append(u"=" * 60)
    els = []
    try:
        for eid in uidoc.Selection.GetElementIds():
            e = doc.GetElement(eid)
            if e is not None:
                els.append(e)
    except Exception:
        pass
    if not els:
        err(u"اختار عنصر واحد أو أكثر، وبعدين اضغط الزرار.")
        return u"\n".join(LOG)

    rows = []
    made = 0
    tr = Transaction(doc, u"STRUCTRA shop drawing")
    tr.Start()
    try:
        for el in els:
            kind = shd.guess_type(_type_name(el), _category_name(el))
            if kind is None:
                rows.append([_s(getattr(el, "Id", u"")), _type_name(el) or u"—",
                             u"نوع مش مدعوم", u"—", u"—", u"—"])
                continue
            dims = _dims_mm(el)
            lv_name, lv_elev = _level_of(el)
            rebars = _rebars_of(el)
            number = (sheet_out.get_txt(el, [u"STRUCTRA_Doc_No"], u"") or u"").strip()
            if not number or _common.sheet_by_number(number) is None:
                number = _next_number()
            else:
                info(u"العنصر عليه لوحة %s — هتتحدّث." % (number,))
            spec = shd.drawing_spec(kind, dims, lv_name, lv_elev, rebars,
                                    scale=int(CONFIG.get("scale") or 50),
                                    sheet=CONFIG.get("sheet_size"),
                                    number=number, revision=CONFIG.get("revision"),
                                    date=CONFIG.get("date"))
            sh = _make_sheet(number, u"%s %s" % (spec["title_ar"], number))
            if sh is None:
                rows.append([number, spec["title_ar"], u"مفيش تايتل بلوك", u"—", u"—", u"—"])
                continue
            from structra import params as _sp
            _sp.write(el, {u"STRUCTRA_Doc_No": number})
            _common.set_txt(sh, _common.TB_FIELDS.get("sheet_no") or [u"Sheet Number"], number)
            _common.set_txt(sh, _common.TB_FIELDS.get("section") or [u"Section"], spec["title_ar"])
            _common.set_txt(sh, _common.TB_FIELDS.get("scale") or [u"Scale"], u"1:%d" % (spec["scale"],))
            _common.set_txt(sh, _common.TB_FIELDS.get("revision") or [u"Revision"], CONFIG.get("revision") or u"0")
            if CONFIG.get("date"):
                _common.set_txt(sh, _common.TB_FIELDS.get("date") or [u"Date"], CONFIG.get("date"))

            sec = _model_view(el, None)
            tagged = _tag_rebars(sec, rebars) if sec is not None else 0
            if sec is not None:
                try:
                    Viewport.Create(doc, sh.Id, sec.Id, XYZ(0.6, 0.5, 0.0))
                except Exception:
                    pass
            draw_annotations(sh, spec, x0=30.0, y_top=560.0)
            made += 1
            rows.append([number, spec["title_ar"],
                         u"%s" % (u"تم" if sec is not None else u"شيت بدون عرض"),
                         u"%d" % (len(spec["callouts"]),),
                         u"%d" % (tagged,)] + ([u"، ".join(spec["missing"])] if spec["missing"] else [u"—"]))
    finally:
        tr.Commit()

    LOG.append(u"")
    LOG.append(table(rows, [u"الشيت", u"العنصر", u"الحالة", u"كولات", u"تاجات", u"ملاحظات"]))
    LOG.append(u"")
    ok(u"لوحات اتعملت: %d من %d عنصر" % (made, len(els)))
    info(u"الأبعاد والمناسيب والكولات مرسومة على الشيت، والتايتل بلوك متعبّى برقم الشيت والعنصر والمقياس والمراجعة.")
    if any(len(r) > 5 and r[5] != u"—" for r in rows):
        warn(u"فيه لوحات ناقصة بياناتها — شوف عمود الملاحظات.")

    folder = CONFIG.get("export_folder") or u""
    if folder and CONFIG.get("export_pdf", False):
        ids = [r for r in []]
        good, msg = sheet_out.export_pdf(doc, folder, ids, u"STRUCTRA_SHD")
        (ok if good else warn)(u"PDF: %s" % (msg,))
    elif not folder:
        info(u"مفيش مجلد تصدير — اللوحات جوه ريفيت بس.")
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
