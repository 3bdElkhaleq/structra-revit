# -*- coding: utf-8 -*-
"""STRUCTRA — الميدات

تسليح الميدات
"""
from structra import buttons, specs

buttons.run(u"mieda", specs.ALL.get(u"mieda") or [],
            u"الميدات", note=u"تسليح الميدات", needs_selection=True)
