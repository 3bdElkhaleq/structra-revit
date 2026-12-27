# -*- coding: utf-8 -*-
"""بوابة اللينت: تفشّل البيلد على أي اسم مش معرّف أو مش موجود في ريفيت 2023.

بيشتغل على كل ملفات .py في الإضافة:
  1. pyflakes: أخطاء صياغة، اسم مش معرّف، إعادة تعريف، متغير مش مستخدم.
  2. symtable: كل اسم حر بييجي من `from ... import *` بيتطابق مع سطح
     Revit 2023 الحقيقي (surface.json) وموديل الاختبار. الاسم اللي مش في
     السطح = خطأ وقت التشغيل في ريفيت، فالبيلد بيفشل.

    python3 lint.py            # تقرير + كود خروج
    python3 lint.py --json     # نفس التقرير JSON
"""
import ast
import builtins
import io
import json
import os
import re
import symtable
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(HERE)
EXT = os.path.join(WORK, "STRUCTRA.extension")
MOCK = os.path.join(WORK, "tests", "mock")
SURFACE = os.path.join(HERE, "surface.json")

#  أسماء مسموحة دايمًا (builtins + ريفيت + بيئة pyRevit)
EXTRA = set("""
doc uidoc LOG CONFIG doc_uidoc __file__ __name__ __doc__ __revit__ __commandname__
__title__ __author__ __persistentengine__ self cls
""".split())

FATAL_PATTERNS = (
    "undefined name",
    "redefinition of unused",
    "syntax error",
    "unexpected indent",
    "unindent does not match",
    "invalid syntax",
    "unable to detect undefined names",   # مش خطأ بحد ذاته، بس مش خطأ برضه
)


def py_files(root):
    out = []
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
        for f in files:
            if f.endswith(".py"):
                out.append(os.path.join(base, f))
    return sorted(out)


def surface_names(path=None):
    """بيرجع (الأسماء، سبب الفشل). سبب الفشل مش None لو الملف ناقص أو مكسور أو فاضي.

    قبل كده الملف الناقص كان بيرجع مجموعة فاضية والبوابة بتعدّي من غير ما حد يعرف.
    دلوقتي كل حالة من دول بتتحسب خطأ قاتل في main().
    """
    path = path or SURFACE
    rel = os.path.relpath(path, WORK)
    names = set()
    if not os.path.isfile(path):
        return names, u"سطح ريفيت 2023 (%s) مش موجود — فحص أسماء ريفيت ماتمّش" % (rel,)
    try:
        data = json.load(io.open(path, encoding="utf-8"))
    except Exception:
        return names, u"سطح ريفيت 2023 (%s) مكسور ومش قابل للقراءة — فحص أسماء ريفيت ماتمّش" % (rel,)
    if not isinstance(data, dict):
        return names, u"سطح ريفيت 2023 (%s) شكله غلط — فحص أسماء ريفيت ماتمّش" % (rel,)
    for key in ("revit", "revitui", "wpf", "wpfcore", "windowsbase"):
        for full, info in (data.get(key) or {}).items():
            short = full.split(".")[-1]
            if not short or short.startswith("<"):
                continue
            names.add(short)
            for m in (info.get("methods") or {}):
                if m.startswith("get_") or m.startswith("set_"):
                    continue
                names.add(m)
                #  أعضاء الـenums بتتقرا كأسماء حرة برضه
    if not names:
        return names, u"سطح ريفيت 2023 (%s) فاضي — فحص أسماء ريفيت ماتمّش" % (rel,)
    return names, None


def mock_names():
    """أسماء من موديل الاختبار (بيعكس سطح ريفيت اللي بنستخدمه)."""
    names = set()
    for path in py_files(MOCK):
        try:
            tree = ast.parse(io.open(path, encoding="utf-8").read())
        except Exception:
            continue
        for node in tree.body:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef)):
                names.add(node.name)
            elif isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        names.add(t.id)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names.add(node.target.id)
    return names


def free_globals(path):
    """الأسماء الحرة في الملف (اللي مش معرّفة فيه) — من symtable."""
    src = io.open(path, encoding="utf-8").read()
    st = symtable.symtable(src, path, "exec")
    free = set()
    for sym in st.get_symbols():
        if sym.is_referenced() and not sym.is_assigned() and not sym.is_imported():
            free.add(sym.get_name())
    #  الأسماء الحرة جوه الدوال بتبان في الجدول الأعلى كـglobal referenced
    return free


def has_star_import(src):
    return bool(re.search(r"^\s*from\s+\S+\s+import\s+\*", src, re.M))


def run_pyflakes(paths):
    try:
        from pyflakes import api as pf_api, reporter as pf_rep
    except Exception:
        return None
    out = []

    class _Rep(pf_rep.Reporter):
        def unexpectedError(self, filename, msg):
            out.append((filename, 0, 0, "syntax error: %s" % (msg,)))

        def syntaxError(self, filename, msg, lineno, offset, text):
            out.append((filename, lineno or 0, offset or 0, "syntax error: %s" % (msg,)))

        def flake(self, message):
            out.append((message.filename, message.lineno, message.col,
                        message.message % message.message_args))

    rep = _Rep(None, None)
    for p in paths:
        pf_api.checkPath(p, rep)
    return out


def main():
    as_json = "--json" in sys.argv
    paths = py_files(EXT)
    problems, warnings = [], []

    pf = run_pyflakes(paths)
    if pf is None:
        problems.append({"file": "-", "line": 0, "kind": "lint",
                         "message": "pyflakes مش متسطّب — البوابة ماقدرتش تشتغل"})
    else:
        for f, ln, col, msg in pf:
            rel = os.path.relpath(f, WORK)
            if msg.startswith("'from ") or "unable to detect undefined names" in msg:
                continue        #  دي بتتغطى بفحص الأسماء الحرة تحت
            kind = "fatal" if any(k in msg for k in
                                  ("undefined name", "syntax error", "redefinition")) else "noise"
            item = {"file": rel, "line": ln, "kind": kind, "message": msg}
            (problems if kind == "fatal" else warnings).append(item)

    surface, surface_err = surface_names()
    if surface_err:
        problems.append({"file": os.path.relpath(SURFACE, WORK), "line": 0,
                         "kind": "fatal", "message": surface_err})
    allowed = surface | mock_names() | EXTRA | set(dir(builtins))
    checked = 0
    for p in paths:
        try:
            src = io.open(p, encoding="utf-8").read()
        except Exception:
            continue
        if not has_star_import(src):
            continue
        for name in sorted(free_globals(p)):
            if name.startswith("__"):
                continue
            checked += 1
            if name not in allowed:
                problems.append({
                    "file": os.path.relpath(p, WORK), "line": 0, "kind": "fatal",
                    "message": u"اسم حر مش موجود في سطح ريفيت 2023 ولا في الموديل: %s" % (name,)})

    report = {
        "files": len(paths),
        "pyflakes_findings": len(pf or []),
        "fatal": len(problems),
        "noise": len(warnings),
        "star_names_checked": checked,
        "surface_names": len(surface),
        "problems": problems[:60],
        "noise_sample": warnings[:10],
    }
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(u"ملفات: %d · pyflakes: %d · أخطاء قاتلة: %d · ضوضاء: %d · أسماء حرة اتفحصت: %d"
              % (report["files"], report["pyflakes_findings"], report["fatal"],
                 report["noise"], report["star_names_checked"]))
        for it in problems[:40]:
            print(u"  [قاتل] %s:%s %s" % (it["file"], it["line"], it["message"]))
        for it in warnings[:5]:
            print(u"  [ضوضاء] %s:%s %s" % (it["file"], it["line"], it["message"]))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
