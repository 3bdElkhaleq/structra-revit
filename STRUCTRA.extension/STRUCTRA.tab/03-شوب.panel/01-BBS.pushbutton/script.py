# -*- coding: utf-8 -*-
"""STRUCTRA — جدول التسليح BBS

Schedule حقيقي على Structural Rebar
"""
from structra import buttons, specs

buttons.run(u"bbs_schedule", specs.ALL.get(u"bbs_schedule") or [],
            u"جدول التسليح BBS", note=u"Schedule حقيقي على Structural Rebar", needs_selection=False)
