# -*- coding: utf-8 -*-
"""STRUCTRA — بلاطات من المحاور

بلاطة لكل بحر
"""
from structra import buttons, specs

buttons.run(u"slabs_model", specs.ALL.get(u"slabs_model") or [],
            u"بلاطات من المحاور", note=u"بلاطة لكل بحر", needs_selection=False)
