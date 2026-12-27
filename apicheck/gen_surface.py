# -*- coding: utf-8 -*-
"""يستخرج سطح الـAPI الحقيقي من DLL (RevitAPI / RevitAPIUI / WPF / WinForms) لـJSON.

لكل نوع: الدوال بعدد معاملاتها (وكل overload)، الخصائص (وهل ليها setter)،
وقيم الحقول (الـenums). ده اللي بيتحقق عليه كود الإضافة.
"""
import json
import sys

import dnfile

BASE = "/tmp/api/net48/build/.NETFramework/v4.8/"
PATHS = {
    "revit": "/tmp/api/revitapi/ref/net48/RevitAPI.dll",
    "revitui": "/tmp/api/revitapiui/ref/net48/RevitAPIUI.dll",
    "wpf": BASE + "PresentationFramework.dll",
    "wpfcore": BASE + "PresentationCore.dll",
    "windowsbase": BASE + "WindowsBase.dll",
    "winforms": BASE + "System.Windows.Forms.dll",
    "drawing": BASE + "System.Drawing.dll",
}


def _s(v):
    try:
        return u"%s" % (v,)
    except Exception:
        return u""


def _idx(li):
    out = []
    for x in (li or []):
        try:
            out.append(x.row_index)
        except Exception:
            try:
                out.append(int(x))
            except Exception:
                continue
    return out


def build(path):
    pe = dnfile.dnPE(path)
    mdt = pe.net.mdtables
    td = list(mdt.TypeDef.rows)
    methods = list(mdt.MethodDef.rows)
    params = list(mdt.Param.rows)
    fields = list(mdt.Field.rows)
    props = list(mdt.Property.rows)
    sem = list(mdt.MethodSemantics.rows)
    pmap = list(mdt.PropertyMap.rows)
    emap = list(mdt.EventMap.rows)
    nested = list(mdt.NestedClass.rows)
    events = list(mdt.Event.rows)

    #  index -> (type full name)
    out = {}

    def add(full):
        return out.setdefault(full, {"base": None, "methods": {}, "props": {},
                                     "fields": {}})

    for t in td:
        ns = _s(t.TypeNamespace)
        nm = _s(t.TypeName)
        if not nm:
            continue
        full = (ns + "." + nm) if ns else nm
        e = add(full)
        try:
            b = t.Extends.row if t.Extends is not None else None
            if b is not None:
                bns = _s(getattr(b, "TypeNamespace", u""))
                bnm = _s(getattr(b, "TypeName", u""))
                if bnm:
                    e["base"] = (bns + "." + bnm) if bns else bnm
        except Exception:
            pass

        for mi in _idx(t.MethodList):
            if mi - 1 >= len(methods) or mi < 1:
                continue
            m = methods[mi - 1]
            mn = _s(m.Name)
            if not mn:
                continue
            n = 0
            for pi in _idx(m.ParamList):
                if pi - 1 >= len(params) or pi < 1:
                    continue
                try:
                    seq = params[pi - 1].Sequence
                except Exception:
                    seq = None
                if seq in (None, 0):
                    if seq == 0:
                        continue
                n += 1
            static = False
            try:
                static = bool(m.Flags.mdStatic)
            except Exception:
                pass
            e["methods"].setdefault(mn, {"args": [], "static": static})
            if n not in e["methods"][mn]["args"]:
                e["methods"][mn]["args"].append(n)

        for fi in _idx(t.FieldList):
            if fi - 1 >= len(fields) or fi < 1:
                continue
            f = fields[fi - 1]
            fn = _s(f.Name)
            if not fn:
                continue
            val = None
            try:
                if f.Constant is not None:
                    val = f.Constant.Value
            except Exception:
                val = None
            e["fields"][fn] = val

    #  الخصائص
    setters = set()
    for s in sem:
        try:
            if not bool(s.Semantics.msSetter):
                continue
            if type(s.Association.table).__name__ != "Property":
                continue
            setters.add(s.Association.row_index)
        except Exception:
            continue
    for pm in pmap:
        try:
            ti = pm.Parent.row_index - 1
            t = td[ti]
            ns = _s(t.TypeNamespace)
            nm = _s(t.TypeName)
            full = (ns + "." + nm) if ns else nm
            e = add(full)
            for pi in _idx(pm.PropertyList):
                if pi - 1 >= len(props) or pi < 1:
                    continue
                p = props[pi - 1]
                pn = _s(p.Name)
                if pn:
                    e["props"][pn] = (pi in setters)
        except Exception:
            continue
    #  الأنواع المتداخلة: SpecTypeId.Int -> "SpecTypeId.Int"
    try:
        for nc in nested:
            try:
                inner = nc.NestedClass.row_index - 1
                outer = nc.EnclosingClass.row_index - 1
                ti = td[inner]
                to = td[outer]
                ins = _s(ti.TypeName)
                ons = _s(to.TypeNamespace)
                onm = _s(to.TypeName)
                ofull = (ons + "." + onm) if ons else onm
                if ofull in out and ins:
                    out[ofull + "." + ins] = out.pop(ins, {"base": ofull, "methods": {},
                                                           "props": {}, "fields": {},
                                                           "events": {}})
                    out[ofull + "." + ins]["base"] = ofull
            except Exception:
                continue
    except Exception:
        pass

    #  الأحداث (Events) — للـWPF: Click / MouseEnter ...
    for em in emap:
        try:
            ti = em.Parent.row_index - 1
            t = td[ti]
            ns = _s(t.TypeNamespace)
            nm = _s(t.TypeName)
            full = (ns + "." + nm) if ns else nm
            e = add(full)
            for ei in _idx(em.EventList):
                if ei - 1 >= len(events) or ei < 1:
                    continue
                ev = events[ei - 1]
                en = _s(ev.Name)
                if en:
                    e.setdefault("events", {})[en] = True
        except Exception:
            continue
    for e in out.values():
        e.setdefault("events", {})
    return out


def main():
    out = {}
    for k, p in PATHS.items():
        out[k] = build(p)
        print(k, len(out[k]), "types")
    json.dump(out, open("surface.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("written surface.json")


if __name__ == "__main__":
    main()
