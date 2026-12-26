# -*- coding: utf-8 -*-
"""STRUCTRA — سكشنات وتفاصيل

عند السند ومنتصف البحر
"""
from structra import buttons, specs

buttons.run(u"sections_create", specs.ALL.get(u"sections_create") or [],
            u"سكشنات وتفاصيل", note=u"عند السند ومنتصف البحر", needs_selection=True)
