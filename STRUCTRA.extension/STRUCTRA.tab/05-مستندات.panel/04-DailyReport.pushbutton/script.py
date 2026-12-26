# -*- coding: utf-8 -*-
"""STRUCTRA — تقرير يومي / Daily Report"""
from structra import buttons, specs

buttons.run(u"documents", specs.ALL.get(u"doc_daily") or [],
            u"تقرير يومي", note=u"تقرير يومي", needs_selection=False, preset={'type': 'daily'})
