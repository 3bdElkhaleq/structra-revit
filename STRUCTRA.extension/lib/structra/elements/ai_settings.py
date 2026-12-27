# -*- coding: utf-8 -*-
"""زرار إعدادات الموديل — محرك رقيق حوالين structra.ai_settings."""
from structra import ai_settings as _ai
from structra.elements._common import info, ok, _s

doc = None
uidoc = None
LOG = []


def run(document, uidocument, overrides=None, elements=None):
    global doc, uidoc, LOG
    doc = document
    uidoc = uidocument
    LOG = []
    from structra.elements import _common
    _common.set_log(LOG, doc, uidoc)
    vals = dict(overrides or {})
    if any(v not in (None, u"") for v in vals.values()):
        done, msg = _ai.save({k: v for k, v in vals.items() if v is not None})
        (ok if done else info)(_s(msg))
    else:
        info(_s(_ai.status()))
        _ai.run()
    return u"\n".join(LOG)
