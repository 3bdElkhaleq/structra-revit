# -*- coding: utf-8 -*-
"""STRUCTRA — تسليح الأعمدة

أسياخ رأسية + كانات حسب بنود 13-2 و13-4
"""
from structra import buttons, specs

buttons.run(u"columns", specs.ALL.get(u"columns") or [],
            u"تسليح الأعمدة", note=u"أسياخ رأسية + كانات حسب بنود 13-2 و13-4", needs_selection=True)
