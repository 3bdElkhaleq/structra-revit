# -*- coding: utf-8 -*-
"""STRUCTRA — كوابيل وبروزات

كمرة كابولية أو بلاطة بروز
"""
from structra import buttons, specs

buttons.run(u"cantilever", specs.ALL.get(u"cantilever") or [],
            u"كوابيل وبروزات", note=u"كمرة كابولية أو بلاطة بروز", needs_selection=True)
