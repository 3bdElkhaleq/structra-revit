# -*- coding: utf-8 -*-
"""STRUCTRA — IR / طلب استلام"""
from structra import buttons, specs

buttons.run(u"documents", specs.ALL.get(u"doc_ir") or [],
            u"IR", note=u"طلب استلام أعمال (Request for Inspection)", needs_selection=False, preset={'type': 'ir'})
