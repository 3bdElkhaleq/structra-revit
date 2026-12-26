# -*- coding: utf-8 -*-
"""STRUCTRA — ترقيم الأسياخ

Schedule Mark + علامات على الشيت
"""
from structra import buttons, specs

buttons.run(u"bar_marks", specs.ALL.get(u"bar_marks") or [],
            u"ترقيم الأسياخ", note=u"Schedule Mark + علامات على الشيت", needs_selection=False)
