# -*- coding: utf-8 -*-
"""فحص أسماء غير معرّفة في كل ملفات الإضافة (زي اللي كسرت 13 موديول).

بيعتبر أي اسم موجود في بديل ريفيت (mock) أو في _common أو في builtins معرّف.
أي اسم باقي = NameError مستني يحصل جوه ريفيت.
"""
import ast, builtins, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
def _find_lib(start):
    d = start
    for _i in range(6):
        cand = os.path.join(d, "STRUCTRA.extension", "lib")
        if os.path.isdir(cand):
            return cand
        d = os.path.dirname(d)
    return os.path.join(os.path.dirname(start), "STRUCTRA.extension", "lib")


LIB = _find_lib(HERE)

sys.path.insert(0, os.path.join(HERE, "mock"))
import Autodesk.Revit.DB as DB
import Autodesk.Revit.DB.Architecture as ARCH
import Autodesk.Revit.DB.Structure as STR

allowed = set(dir(builtins))
for m in (DB, ARCH, STR):
    allowed |= set(dir(m))
allowed |= {"__name__", "__file__", "__doc__"}

# أسماء _common المتاحة لكل المحركات
sys.path.insert(0, LIB)
import structra.elements._common as C
allowed |= set(dir(C))
allowed |= {"List", "clr", "IN", "OUT"}

def free_names(path, extra=()):
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    defined = set(allowed) | set(extra)
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(n.name)
            for a in getattr(n, "args", ast.arguments(posonlyargs=[], args=[], kwonlyargs=[], kw_defaults=[], defaults=[])).args if hasattr(n, "args") else []:
                defined.add(a.arg)
        elif isinstance(n, ast.arg):
            defined.add(n.arg)
        elif isinstance(n, ast.Assign):
            for t in n.targets:
                for x in ast.walk(t):
                    if isinstance(x, ast.Name):
                        defined.add(x.id)
        elif isinstance(n, (ast.For, ast.comprehension)):
            for x in ast.walk(n.target):
                if isinstance(x, ast.Name):
                    defined.add(x.id)
        elif isinstance(n, ast.withitem):
            if n.optional_vars is not None:
                for x in ast.walk(n.optional_vars):
                    if isinstance(x, ast.Name):
                        defined.add(x.id)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            defined.add(n.name)
        elif isinstance(n, ast.Lambda):
            for a in n.args.args:
                defined.add(a.arg)
        elif isinstance(n, ast.Import):
            for a in n.names:
                defined.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, ast.ImportFrom):
            for a in n.names:
                defined.add(a.asname or a.name)
        elif isinstance(n, ast.Global):
            for a in n.names:
                defined.add(a)
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    return sorted(used - defined)

bad = 0
for root, dirs, files in os.walk(LIB):
    for f in sorted(files):
        if not f.endswith(".py"):
            continue
        p = os.path.join(root, f)
        miss = free_names(p)
        if miss:
            bad += 1
            print("UNDEFINED %s: %s" % (os.path.relpath(p, LIB), ", ".join(miss)))
print("\n%d ملف فيه أسماء غير معرّفة" % bad)
sys.exit(1 if bad else 0)
