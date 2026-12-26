# -*- coding: utf-8 -*-
"""STRUCTRA — مساحات / Areas"""
from structra import buttons, specs

buttons.run(u"areas_sched", specs.ALL.get(u"areas_sched") or [],
            u"مساحات", note=u"جداول مساحات للغرف والمناطق", needs_selection=False)
