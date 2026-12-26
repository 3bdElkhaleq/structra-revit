# -*- coding: utf-8 -*-
"""STRUCTRA — تسليح الكمرات

سفلي وعلوي وكانات
"""
from structra import buttons, specs

buttons.run(u"beams", specs.ALL.get(u"beams") or [],
            u"تسليح الكمرات", note=u"سفلي وعلوي وكانات", needs_selection=True)
