# -*- coding: utf-8 -*-
"""STRUCTRA — التايتل بلوك

تعبئة بيانات المشروع
"""
from structra import buttons, specs

buttons.run(u"titleblock_fill", specs.ALL.get(u"titleblock_fill") or [],
            u"التايتل بلوك", note=u"تعبئة بيانات المشروع", needs_selection=False)
