# -*- coding: utf-8 -*-
"""يفحص إن كل موديول في الإضافة بيتحمّل (وبالتالي مفيش NameError وقت الاستيراد)."""
import os, sys, traceback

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
sys.path.insert(0, LIB)

fails = []
import structra
mods = ["params", "excel", "excel_import", "ld", "specs", "ui", "buttons", "report", "units", "bridge"]
for m in mods:
    try:
        __import__("structra." + m)
    except Exception as ex:
        fails.append((m, traceback.format_exc()))
edir = os.path.join(LIB, "structra", "elements")
names = sorted(f[:-3] for f in os.listdir(edir) if f.endswith(".py") and not f.startswith("__"))
for n in names:
    try:
        __import__("structra.elements." + n)
    except Exception:
        fails.append((n, traceback.format_exc()))

for n, tb in fails:
    print("FAIL", n)
    print(tb.strip().splitlines()[-1])
print("%d/%d modules imported, %d failures" % (len(mods) + len(names) - len(fails), len(mods) + len(names), len(fails)))
sys.exit(1 if fails else 0)
