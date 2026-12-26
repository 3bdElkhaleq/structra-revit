# -*- coding: utf-8 -*-
"""بديل clr للاختبار بره ريفيت."""
class _Ref(object):
    def __init__(self, name):
        self.Name = name


def AddReference(name, *a, **k):
    return _Ref(name)


def GetClrType(t):
    return t
