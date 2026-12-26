# -*- coding: utf-8 -*-
"""STRUCTRA — بلاطة فلات

4 شبكات + شرايط علوية
"""
from structra import buttons, specs

buttons.run(u"slab_flat", specs.ALL.get(u"slab_flat") or [],
            u"بلاطة فلات", note=u"4 شبكات + شرايط علوية", needs_selection=True)
