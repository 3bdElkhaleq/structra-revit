# -*- coding: utf-8 -*-
"""STRUCTRA — تشطيبات وبلاط / Finishes"""
from structra import buttons, specs

buttons.run(u"finishes", specs.ALL.get(u"finishes") or [],
            u"تشطيبات وبلاط",
            note=u"بيحسب من مساحة الغرفة ومحيطها — مفيش ارتفاع مخترع", needs_selection=False)
