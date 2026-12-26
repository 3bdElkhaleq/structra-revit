# -*- coding: utf-8 -*-
"""STRUCTRA — المستخلص الشهري / Certificate"""
from structra import buttons, specs

buttons.run(u"certificate", specs.ALL.get(u"certificate") or [],
            u"المستخلص الشهري",
            note=u"التأمين والدفعة المقدمة مدخلات منك — مفيش رقم مخترع", needs_selection=False)
