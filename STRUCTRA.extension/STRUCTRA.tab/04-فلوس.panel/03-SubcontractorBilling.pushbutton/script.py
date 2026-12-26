# -*- coding: utf-8 -*-
"""STRUCTRA — مقاول باطن / Subcontractor"""
from structra import buttons, specs

buttons.run(u"sub_billing", specs.ALL.get(u"sub_billing") or [],
            u"مقاول باطن",
            note=u"لكل مقاول ولكل بند — بنفس حماية الزيادة", needs_selection=False)
