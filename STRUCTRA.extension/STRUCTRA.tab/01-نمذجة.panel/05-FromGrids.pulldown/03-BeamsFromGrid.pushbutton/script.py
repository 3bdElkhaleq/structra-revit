# -*- coding: utf-8 -*-
"""STRUCTRA — كمرات من المحاور

كمرة بين كل عمودين
"""
from structra import buttons, specs

buttons.run(u"beams_model", specs.ALL.get(u"beams_model") or [],
            u"كمرات من المحاور", note=u"كمرة بين كل عمودين", needs_selection=False)
