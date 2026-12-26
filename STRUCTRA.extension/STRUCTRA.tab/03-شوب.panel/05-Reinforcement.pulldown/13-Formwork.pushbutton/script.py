# -*- coding: utf-8 -*-
"""STRUCTRA — حساب الشدات

مساحة شدة لكل عنصر
"""
from structra import buttons, specs

buttons.run(u"formwork", specs.ALL.get(u"formwork") or [],
            u"حساب الشدات", note=u"مساحة شدة لكل عنصر", needs_selection=True)
