# -*- coding: utf-8 -*-
"""STRUCTRA — شبابيك / Windows"""
from structra import buttons, specs

buttons.run(u"openings_proj", specs.ALL.get(u"openings_proj") or [],
            u"شبابيك",
            note=u"نفس محرك الفتحات بوضع الشبابيك — منسوب العتبة من العنصر نفسه", needs_selection=False)
