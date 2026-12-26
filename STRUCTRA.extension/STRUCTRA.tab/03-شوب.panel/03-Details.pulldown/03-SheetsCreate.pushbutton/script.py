# -*- coding: utf-8 -*-
"""STRUCTRA — إنشاء الشيتات

شيتات بمقاس وتايتل بلوك
"""
from structra import buttons, specs

buttons.run(u"sheets_create", specs.ALL.get(u"sheets_create") or [],
            u"إنشاء الشيتات", note=u"شيتات بمقاس وتايتل بلوك", needs_selection=False)
