# -*- coding: utf-8 -*-
"""STRUCTRA — تسليح السلالم

حديد مائل + توزيع
"""
from structra import buttons, specs

buttons.run(u"stairs", specs.ALL.get(u"stairs") or [],
            u"تسليح السلالم", note=u"حديد مائل + توزيع", needs_selection=True)
