# -*- coding: utf-8 -*-
"""STRUCTRA — السلم كعنصر

Stairs بدروة أو دروتين
"""
from structra import buttons, specs

buttons.run(u"stairs_model", specs.ALL.get(u"stairs_model") or [],
            u"السلم كعنصر", note=u"Stairs بدروة أو دروتين", needs_selection=False)
