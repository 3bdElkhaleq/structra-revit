# -*- coding: utf-8 -*-
"""فاحص الـimports: كل `from Autodesk.X import name` لازم يكون الاسم ده موجود فعلاً
في واجهة ريفيت 2023 (surface.json.gz). check_api.py بيفحص الاستدعاءات بس، ومش بيشوف الـimport،
فالفاحص ده بيمسك أي اسم مستورد مش موجود في السطح (زي UnitType اللي اتشال).

ملاحظة مهمة: ParameterType **موجود** في واجهة 2023 واتشال من الكود لأنه مهجور (deprecated)،
مش لأنه ناقص — ده كان خطأ في وصف السبب في v2.4.0.

الاستعمال: python3 -I apicheck/check_imports.py [مسار_lib]
"""
import ast
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def surface_names():
    """كل الأسماء الكاملة (Namespace.Name) الموجودة في واجهة ريفيت 2023 (managed)."""
    path = os.path.join(HERE, "surface.json.gz")
    with gzip.open(path, "rt", encoding="utf-8") as f:
        data = json.load(f)
    out = set()
    for grp in data.values():
        for full in grp.keys():
            out.add(full)
    return out


def iter_py(root):
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in ("__pycache__",)]
        for f in fn:
            if f.endswith(".py"):
                yield os.path.join(dp, f)


def check(root, names):
    problems = []
    checked = 0
    for path in iter_py(root):
        try:
            with open(path, "rb") as fh:
                tree = ast.parse(fh.read(), filename=path)
        except SyntaxError as ex:
            problems.append((path, 0, u"syntax: %s" % ex))
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or not node.module:
                continue
            if not node.module.startswith("Autodesk."):
                continue
            for alias in node.names:
                if alias.name == "*":
                    continue
                checked += 1
                full = "%s.%s" % (node.module, alias.name)
                if full not in names:
                    problems.append((path, node.lineno, full))
    return checked, problems


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "STRUCTRA.extension", "lib")
    names = surface_names()
    checked, problems = check(root, names)
    for path, line, what in problems:
        print(u"%s:%s: %s غير موجود في ريفيت 2023" % (path, line, what))
    print(u"import checked: %d, problems: %d" % (checked, len(problems)))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
