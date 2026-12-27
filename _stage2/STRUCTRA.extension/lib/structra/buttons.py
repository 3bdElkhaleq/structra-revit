# -*- coding: utf-8 -*-
"""تشغيل زرار: تحقق من الاختيار -> فورم -> تحويل القيم -> المحرك -> تقرير."""

from structra import bridge, ui, report


def _as_text(v):
    try:
        return u"%s" % (v,)
    except Exception:
        return u""


def _split_list(v):
    t = _as_text(v).replace(u"،", u",")
    return [x.strip() for x in t.split(u",") if x.strip()]


def _post(engine, ov):
    """تحويل قيم الفورم لشكل CONFIG بتاع المحرك (التحويل للوحدات اتعمل قبلها)."""
    if engine == "columns_model":
        b = ov.pop("default_size_b", None)
        h = ov.pop("default_size_h", None)
        if b is not None and h is not None:
            ov["default_size_mm"] = (b * 10.0, h * 10.0)
        if "levels" in ov:
            ov["levels"] = _split_list(ov.get("levels"))
    if engine == "beams_model":
        b = ov.pop("default_size_b", None)
        d = ov.pop("default_size_d", None)
        if b is not None and d is not None:
            ov["default_size_mm"] = (b * 10.0, d * 10.0)
    if engine == "revisions":
        raw = ov.pop("revisions_text", None)
        specs = []
        for line in (raw or u"").splitlines():
            if not line.strip():
                continue
            parts = [x.strip() for x in line.replace(u"،", u"|").split(u"|")]
            specs.append({"number": parts[0] if len(parts) > 0 else u"",
                          "date": parts[1] if len(parts) > 1 else u"",
                          "description": parts[2] if len(parts) > 2 else u"",
                          "by": parts[3] if len(parts) > 3 else u"",
                          "to": parts[4] if len(parts) > 4 else u""})
        if specs:
            ov["revisions"] = specs
    if engine == "footings_model":
        b = ov.pop("default_b_cm", None)
        l = ov.pop("default_l_cm", None)
        t = ov.pop("default_t_cm", None)
        if None not in (b, l, t):
            ov["default_size_mm"] = (b * 10.0, l * 10.0, t * 10.0)
    return ov


def run(engine, fields, title, note=u"", needs_selection=True, show_report=True, preset=None):
    """يشغّل المحرك على العناصر المحددة."""
    try:
        doc, uidoc = bridge.doc_uidoc()
    except Exception as ex:
        report.warn(u"%s" % (ex,))
        return None

    els = bridge.selection(uidoc)
    if needs_selection and not els:
        report.warn(u"اختار العناصر الأول في ريفيت، وبعدين اضغط الزرار تاني.\n"
                    u"الزرار بيشتغل على العناصر المحددة بس.")
        return None

    values, errors = ui.ask(title, fields or [], note)
    if values is None:
        return None
    if errors:
        report.warn(u"فيه قيم مش مفهومة: " + u"، ".join(errors) + u"\nراجعها وشغّل تاني.")
        return None

    ov = ui.to_overrides(fields or [], values)
    for _k, _v in (preset or {}).items():
        ov[_k] = _v
    ov = _post(engine, ov)

    # فحص قبل أي كتابة (بارامترات مكررة / بيانات من تشغيل سابق)
    try:
        from structra import params as _pp
        errs, warns = _pp.preflight(doc, els)
        if errs:
            report.warn(u"اتوقف قبل التنفيذ:\n- " + u"\n- ".join(errs))
            return None
    except Exception:
        warns = []


    try:
        mod = __import__("structra.elements." + engine, fromlist=[str(engine)])
    except Exception as ex:
        import traceback
        try:
            import structra as _pkg
            _lib = getattr(_pkg, "__file__", u"?")
        except Exception:
            _lib = u"?"
        report.warn(
            u"مش قادر أحمّل محرك «%s».\n"
            u"المكتبة: %s\n"
            u"السبب: %s: %s\n\n%s"
            % (engine, _lib, type(ex).__name__, ex, traceback.format_exc()))
        return None

    try:
        txt = mod.run(doc, uidoc, ov)
    except Exception as ex:
        import traceback
        report.warn(u"خطأ أثناء التنفيذ: {}\n{}".format(ex, traceback.format_exc()))
        return None

    try:
        if warns:
            txt = txt + u"\n\n## فحص قبل التنفيذ\n" + u"\n".join([u"- " + w for w in warns])
    except Exception:
        pass

    if show_report:
        report.show(txt, title)
    return txt
