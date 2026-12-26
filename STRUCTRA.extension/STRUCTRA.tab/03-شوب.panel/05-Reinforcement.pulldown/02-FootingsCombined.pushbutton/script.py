# -*- coding: utf-8 -*-
"""STRUCTRA — قواعد مشتركة

قاعدة + شريط رابط
"""
from structra import buttons, specs

buttons.run(u"footings_combined", specs.ALL.get(u"footings_combined") or [],
            u"قواعد مشتركة", note=u"قاعدة + شريط رابط", needs_selection=True)
