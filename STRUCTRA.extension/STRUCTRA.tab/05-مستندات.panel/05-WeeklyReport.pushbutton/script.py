# -*- coding: utf-8 -*-
"""STRUCTRA — تقرير أسبوعي / Weekly Report"""
from structra import buttons, specs

buttons.run(u"documents", specs.ALL.get(u"doc_weekly") or [],
            u"تقرير أسبوعي", note=u"تقرير أسبوعي", needs_selection=False, preset={'type': 'weekly'})
