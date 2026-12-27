# -*- coding: utf-8 -*-
"""أدوات تشغيل محرك STRUCTRA على الموديل الوهمي."""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _find_ext(start):
    d = start
    for _i in range(6):
        cand = os.path.join(d, "STRUCTRA.extension")
        if os.path.isdir(cand):
            return cand
        d = os.path.dirname(d)
    return os.path.join(os.path.dirname(start), "STRUCTRA.extension")


EXT = _find_ext(HERE)
sys.path.insert(0, os.path.join(HERE, "mock"))
sys.path.insert(0, os.path.join(EXT, "lib"))
sys.path.insert(0, HERE)


class _Ids(list):
    """زي ICollection<ElementId> في ريفيت: Count و get_Item."""

    @property
    def Count(self):
        return len(self)

    def get_Item(self, i):
        return self[i]


class Sel(object):
    def __init__(self, els):
        self._els = els

    def GetElementIds(self):
        return _Ids([e.Id for e in self._els])


class UIDoc(object):
    def __init__(self, doc, els=None, active_view=None):
        self.Document = doc
        self.Selection = Sel(els or [])
        self.ActiveView = active_view


def engine(name):
    return __import__("structra.elements." + name, fromlist=[str(name)])


RESULTS = []


def check(label, cond, detail=u""):
    detail = u"%s" % (detail,)
    RESULTS.append((bool(cond), label, detail))
    print(("PASS " if cond else "FAIL ") + label + (("  |  " + detail) if detail else u""))
    return bool(cond)


def summary():
    ok = len([r for r in RESULTS if r[0]])
    print("\n%d/%d checks passed" % (ok, len(RESULTS)))
    return 0 if ok == len(RESULTS) else 1
