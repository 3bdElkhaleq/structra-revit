# -*- coding: utf-8 -*-
"""STRUCTRA — المناسيب والمحاور

مناسيب + مساقط + قراءة المحاور
"""
from structra import buttons, specs

buttons.run(u"levels_grids", specs.ALL.get(u"levels_grids") or [],
            u"المناسيب والمحاور", note=u"مناسيب + مساقط + قراءة المحاور", needs_selection=False)
