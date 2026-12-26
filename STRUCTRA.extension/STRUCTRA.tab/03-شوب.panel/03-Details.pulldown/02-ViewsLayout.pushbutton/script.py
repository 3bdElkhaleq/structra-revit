# -*- coding: utf-8 -*-
"""STRUCTRA — تقسيم العروض

وضع العروض على الشيت بدون تراكب
"""
from structra import buttons, specs

buttons.run(u"views_layout", specs.ALL.get(u"views_layout") or [],
            u"تقسيم العروض", note=u"وضع العروض على الشيت بدون تراكب", needs_selection=False)
