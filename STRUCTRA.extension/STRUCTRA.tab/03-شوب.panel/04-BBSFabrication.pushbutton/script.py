# -*- coding: utf-8 -*-
"""STRUCTRA — جدول القص والثني / Cut List"""
from structra import buttons, specs

buttons.run(u"bbs_fab", specs.ALL.get(u"bbs_fab") or [],
            u"جدول القص والثني",
            note=u"W = D²/162 — والشكل والأبعاد من الموديل، و«مش متأكد» لو ناقصة", needs_selection=False)
