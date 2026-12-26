# -*- coding: utf-8 -*-
"""STRUCTRA — حوائط ساندة

رأسي وأفقي على الوشين
"""
from structra import buttons, specs

buttons.run(u"wall_retaining", specs.ALL.get(u"wall_retaining") or [],
            u"حوائط ساندة", note=u"رأسي وأفقي على الوشين", needs_selection=True)
