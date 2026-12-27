# -*- coding: utf-8 -*-
"""تشغيل زرار: تحقق من الاختيار -> فورم -> تحويل القيم -> المحرك -> تقرير."""
from structra.revit_compat import element_id_int

from structra import bridge, ui, report
from structra import sessionlog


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
    try:
        _ids = []
        for _e in els:
            try:
                _ids.append(element_id_int(_e.Id))
            except Exception:
                continue
        sessionlog.start(engine, title=title, selected=len(els), ids=_ids[:60])
    except Exception:
        pass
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

    try:
        sessionlog.step(engine, u"قيم الفورم", values=values)
    except Exception:
        pass
    ov = ui.to_overrides(fields or [], values)
    for _k, _v in (preset or {}).items():
        ov[_k] = _v
    ov = _post(engine, ov)

    # ضمان وجود بارامترات STRUCTRA قبل أي قراءة أو كتابة (تلقائي)
    ens_line = u""
    try:
        from structra import params as _pp
        _ens = _pp.ensure(doc)
        if _ens.get("message"):
            ens_line = _ens["message"]
    except Exception as _ex:
        ens_line = u"بارامترات STRUCTRA: تعذّر الفحص التلقائي (%s)" % (_ex,)
        try:
            sessionlog.exc(engine, u"ضمان البارامترات", _ex)
        except Exception:
            pass

    # فحص قبل أي كتابة (بارامترات مكررة / بيانات من تشغيل سابق)
    try:
        from structra import params as _pp
        errs, warns = _pp.preflight(doc, els)
        try:
            sessionlog.step(engine, u"فحص قبل التنفيذ", errors=errs, warns=len(warns))
        except Exception:
            pass
        if errs:
            report.warn(u"اتوقف قبل التنفيذ:\n- " + u"\n- ".join(errs))
            return None
    except Exception:
        warns = []


    # ---- معاينة صيغة المسافات (100@1400 / 100@%33) قبل أي رسم أو كتابة
    try:
        from structra import rebar as _rbp
        if engine in _rbp.REBAR_ENGINES:
            _pv, _pe = _rbp.segments_preview_all(values, els, engine)
            if _pe:
                report.warn(u"مش فاهم حقول المسافات دي:\n- " + u"\n- ".join(_pe) +
                            u"\n\nاكتب: مسافة@طول (100@1400)، أو مسافة@%نسبة (100@%33)، "
                            u"أو أكتر من جزء بفاصلة.")
                return None
            if _pv:
                from System.Windows.Forms import MessageBox, MessageBoxButtons, MessageBoxIcon, DialogResult
                _txt = u"قراءة المسافات قبل التنفيذ:\n\n" + u"\n".join(_pv) + u"\n\nأكمّل؟"
                if MessageBox.Show(_txt, u"STRUCTRA — مسافات التسليح",
                                   MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes:
                    report.warn(u"اتلغى: مفيش أي حديد اترسم.")
                    return None
    except Exception as _ex:
        try:
            sessionlog.exc(engine, u"معاينة المسافات", _ex)
        except Exception:
            pass

    # ---- التسليح: نحول اللي المهندس كتبه لصيغة قياسية ونكتبه على العناصر
    rebar_lines, rebar_derived = [], u""
    try:
        from structra import rebar as _rb
        if engine in _rb.REBAR_ENGINES:
            rebar_lines, _errs, _adv = _rb.apply(doc, els, engine, values)
            for _k, _v in (_adv or {}).items():
                ov[_k] = _v
            if _errs:
                try:
                    sessionlog.step(engine, u"تسليح مرفوض", errors=_errs)
                except Exception:
                    pass
                report.warn(u"راجع التسليح الأول:\n- " + u"\n- ".join(_errs))
                return None
    except Exception as _ex:
        rebar_lines = [u"- تحذير: مش قادر أجهز التسليح (%s)" % (_ex,)]

    try:
        mod = __import__("structra.elements." + engine, fromlist=[str(engine)])
    except Exception as ex:
        import traceback
        try:
            sessionlog.exc(engine, u"تحميل المحرك", ex)
        except Exception:
            pass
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
        try:
            sessionlog.exc(engine, u"تنفيذ المحرك", ex)
            sessionlog.state(engine, u"اختيار وقت الخطأ", u"، ".join([u"%s" % (i,) for i in _ids]))
        except Exception:
            pass
        report.warn(u"خطأ أثناء التنفيذ: {}\n{}".format(ex, traceback.format_exc()))
        return None

    try:
        from structra import rebar as _rb2
        if engine in _rb2.REBAR_ENGINES:
            rebar_derived = _rb2.derived_report(engine, els, values, ov)
    except Exception:
        rebar_derived = u""
    try:
        if ens_line:
            txt = u"%s\n\n%s" % (ens_line, txt)
        if rebar_lines:
            txt = txt + u"\n\n## التسليح المكتوب على العناصر\n" + u"\n".join(rebar_lines)
        if rebar_derived:
            txt = txt + u"\n" + rebar_derived
        if warns:
            txt = txt + u"\n\n## فحص قبل التنفيذ\n" + u"\n".join([u"- " + w for w in warns])
    except Exception:
        pass

    try:
        sessionlog.state(engine, u"تقرير الزرار", txt)
        sessionlog.finish(engine, ok=bool(txt) and u"[خطأ]" not in (txt or u""))
        txt = (txt or u"") + u"\n\nسجل التشغيل: %s" % (sessionlog.path(),)
    except Exception:
        pass

    if show_report:
        report.show(txt, title)
    return txt
