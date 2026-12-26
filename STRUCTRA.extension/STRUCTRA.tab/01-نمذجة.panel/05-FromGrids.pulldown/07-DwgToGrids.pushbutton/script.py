# -*- coding: utf-8 -*-
"""STRUCTRA — تحويل DWG مستورد لمحاور Grid (ImportInstance -> Grids)."""
from structra import buttons, specs

buttons.run(u"dwg_grids", specs.ALL.get(u"dwg_grids") or [],
            u"محاور من DWG",
            note=u"اختار الـImportInstance (الـDWG) الأول. هيطلعلك معاينة قبل التنفيذ.",
            needs_selection=True)
