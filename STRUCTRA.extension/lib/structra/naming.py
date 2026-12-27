# -*- coding: utf-8 -*-
"""أسماء الجداول والشيتات والعروض: دوّر بالاسم الأول، حدّث، وإنشئ بس لو مش موجود.

قاعدة التكرار (idempotency): ممنوع أي أداة تفشل لأن اسم موجود بالفعل، وممنوع
تعمل نسخة تانية بنفس الاسم.
"""
import Autodesk.Revit.DB as _DB


def norm(s):
    return u" ".join((u"%s" % (s if s is not None else u"",)).split()).strip().lower()


def _views(doc):
    try:
        return list(_DB.FilteredElementCollector(doc).OfClass(_DB.View).ToElements())
    except Exception:
        pass
    try:
        return list(_DB.FilteredElementCollector(doc).OfClass(_DB.ViewSchedule).ToElements())
    except Exception:
        return []


def find_view(doc, name, want_schedule=False):
    """أول عرض بالاسم (مش متأثر بحالة الأحرف أو المسافات)."""
    want = norm(name)
    if not want:
        return None
    for v in _views(doc):
        try:
            if want_schedule and not isinstance(v, _DB.ViewSchedule):
                continue
            if norm(getattr(v, "Name", u"")) == want:
                return v
        except Exception:
            continue
    return None


def find_schedule(doc, name):
    try:
        for v in _DB.FilteredElementCollector(doc).OfClass(_DB.ViewSchedule).ToElements():
            try:
                if norm(getattr(v, "Name", u"")) == norm(name):
                    return v
            except Exception:
                continue
    except Exception:
        pass
    return find_view(doc, name, want_schedule=True)


def find_sheet(doc, number):
    try:
        for sh in _DB.FilteredElementCollector(doc).OfClass(_DB.ViewSheet).ToElements():
            try:
                if norm(getattr(sh, "SheetNumber", u"")) == norm(number):
                    return sh
            except Exception:
                continue
    except Exception:
        pass
    return None


def unique_name(doc, base, exclude=None):
    """اسم فاضي في الموديل — بيزوّد (2) (3) … لو الاسم مستخدم."""
    base = u"%s" % (base or u"",)
    if find_view(doc, base) is None:
        return base
    i = 2
    while i < 500:
        cand = u"%s (%d)" % (base, i)
        v = find_view(doc, cand)
        if v is None:
            return cand
        i += 1
    return base


def rename_view(view, desired):
    """يعيّن اسم العرض من غير ما يفشل لو الاسم موجود. بيرجع الاسم الفعلي."""
    try:
        view.Name = desired
        return desired
    except Exception:
        pass
    try:
        nm = unique_name(view.Document, desired)
        view.Name = nm
        return nm
    except Exception:
        try:
            return view.Name
        except Exception:
            return desired


def clear_schedule(sched):
    """يفضي حقول الجدول قبل ما نعيد بناءها (تحديث في نفس المكان)."""
    try:
        d = sched.Definition
        for i in range(d.GetFieldCount() - 1, -1, -1):
            try:
                d.RemoveField(d.GetField(i))
            except Exception:
                try:
                    d.RemoveField(i)
                except Exception:
                    pass
        return True
    except Exception:
        return False


def ensure_schedule(doc, name, cat_id):
    """(جدول, اتعمل جديد؟) — بيدور بالاسم الأول، وبيعمل بس لو مش موجود."""
    s = find_schedule(doc, name)
    if s is not None:
        return s, False
    try:
        s = _DB.ViewSchedule.CreateSchedule(doc, cat_id)
    except Exception:
        s = None
    if s is None:
        return None, False
    try:
        s.Name = name
    except Exception:
        #  ريفيت ممكن يكون سمّاه باسم تاني — ندوّر بالاسم تاني، وبعدين اسم فاضي
        again = find_schedule(doc, name)
        if again is not None:
            return again, True
        try:
            s.Name = unique_name(doc, name)
        except Exception:
            pass
    return s, True


def ensure_sheet(doc, number, symbol, sheet_name=u"", fields=None):
    """(شيت, اتعمل جديد؟) — بيدور برقم الشيت، وبيحدّث الاسم لو موجود."""
    sh = find_sheet(doc, number)
    created = False
    if sh is None:
        sh = _DB.ViewSheet.Create(doc, symbol.Id)
        created = True
        try:
            sh.SheetNumber = number
        except Exception:
            pass
    if sheet_name:
        try:
            if norm(getattr(sh, "SheetName", u"")) != norm(sheet_name):
                sh.SheetName = sheet_name
        except Exception:
            pass
    return sh, created
