# -*- coding: utf-8 -*-
"""STRUCTRA — RFI / استفسار فني"""
from structra import buttons, specs

buttons.run(u"documents", specs.ALL.get(u"doc_rfi") or [],
            u"RFI", note=u"استفسار فني (Request for Information)", needs_selection=False, preset={'type': 'rfi'})
