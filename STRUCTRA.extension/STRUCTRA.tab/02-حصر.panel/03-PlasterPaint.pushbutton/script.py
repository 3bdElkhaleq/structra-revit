# -*- coding: utf-8 -*-
"""STRUCTRA — محارة ودهان / Plaster & Paint"""
from structra import buttons, specs

buttons.run(u"finishes", specs.ALL.get(u"finishes_paint") or [],
            u"محارة ودهان", note=u"مساحات المحارة والدهان من الغرف", needs_selection=False)
