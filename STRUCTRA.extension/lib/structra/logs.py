# -*- coding: utf-8 -*-
"""تسجيل الأخطاء اللي بتتبلع: أي استثناء بيتمسك لازم يبان في اللوج، مش يختفي."""


def swallowed(where, ex):
    """سطر في لوج الجلسة بدل `except: pass` — مكان الخطأ ونصه."""
    msg = u"[%s] %s: %s" % (where, type(ex).__name__, ex)
    try:
        from structra import sessionlog
        sessionlog.step(u"guard", msg)
    except Exception:
        try:
            print(u"[STRUCTRA] " + msg)
        except Exception:
            pass
