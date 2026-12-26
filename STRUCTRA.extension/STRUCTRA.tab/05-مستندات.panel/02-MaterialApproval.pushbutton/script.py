# -*- coding: utf-8 -*-
"""STRUCTRA — اعتماد مواد / Material Approval"""
from structra import buttons, specs

buttons.run(u"documents", specs.ALL.get(u"doc_ma") or [],
            u"اعتماد مواد", note=u"طلب اعتماد مواد", needs_selection=False, preset={'type': 'material'})
