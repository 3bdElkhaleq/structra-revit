# -*- coding: utf-8 -*-
"""STRUCTRA — حوائط / Walls"""
from structra import buttons, specs

buttons.run(u"dwg_walls", specs.ALL.get(u"dwg_walls") or [],
            u"حوائط", note=u"حوائط من DWG بالتصنيف 12/20/25", needs_selection=True)
