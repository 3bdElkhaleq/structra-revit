# -*- coding: utf-8 -*-
"""STRUCTRA — بلاطة سوليد

4 شبكات في الاتجاهين
"""
from structra import buttons, specs

buttons.run(u"slab_solid", specs.ALL.get(u"slab_solid") or [],
            u"بلاطة سوليد", note=u"4 شبكات في الاتجاهين", needs_selection=True)
