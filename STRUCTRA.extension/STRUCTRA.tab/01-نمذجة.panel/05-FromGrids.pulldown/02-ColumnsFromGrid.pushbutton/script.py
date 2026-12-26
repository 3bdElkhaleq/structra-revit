# -*- coding: utf-8 -*-
"""STRUCTRA — أعمدة من المحاور

عمود عند كل تقاطع
"""
from structra import buttons, specs

buttons.run(u"columns_model", specs.ALL.get(u"columns_model") or [],
            u"أعمدة من المحاور", note=u"عمود عند كل تقاطع", needs_selection=False)
