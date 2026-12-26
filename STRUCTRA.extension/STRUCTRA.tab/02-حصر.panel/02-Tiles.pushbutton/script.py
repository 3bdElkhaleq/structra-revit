# -*- coding: utf-8 -*-
"""STRUCTRA — بلاط / Tiles"""
from structra import buttons, specs

buttons.run(u"finishes", specs.ALL.get(u"finishes_tiles") or [],
            u"بلاط", note=u"بلاط أرضيات وحوائط من الغرف", needs_selection=False)
