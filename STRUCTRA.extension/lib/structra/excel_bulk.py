# -*- coding: utf-8 -*-
"""تعديل جماعي من إكسل: معاينة الفرق قبل الكتابة، وكتابة كلها أو ولا حاجة. منطق بايثون بحت.

المفتاح (key) هو رقم العنصر، والتغييرات بتتطبق عن طريق apply(change) اللي بيرجّع True/False.
"""


def diff_preview(current, incoming, key="id", columns=None):
    """current / incoming: قوايم dict. بيرجّع {"add","change","same","missing","errors"}."""
    cur = {str(r[key]): r for r in current or [] if key in r}
    out = {"change": [], "same": [], "missing": [], "errors": []}
    seen = set()
    for row in incoming or []:
        k = row.get(key)
        if k in (None, u""):
            out["errors"].append({"row": row, "text": u"سطر من غير رقم عنصر"})
            continue
        k = str(k)
        if k in seen:
            out["errors"].append({"row": row, "text": u"رقم العنصر مكرر في الملف: %s" % k})
            continue
        seen.add(k)
        if k not in cur:
            out["missing"].append({"key": k, "text": u"العنصر مش موجود في الموديل"})
            continue
        cols = columns or [c for c in row if c != key]
        changes = {c: (cur[k].get(c), row.get(c)) for c in cols
                   if c in row and u"%s" % cur[k].get(c, u"") != u"%s" % row.get(c, u"")}
        (out["change"] if changes else out["same"]).append({"key": k, "changes": changes})
    return out


def apply_changes(changes, apply_one):
    """يكتب كل التغييرات، ولو واحد فشل بيرجّع اللي اتكتب قبله (rollback). لازم apply_one(change, revert=False)."""
    done = []
    for ch in changes:
        try:
            ok = apply_one(ch, revert=False)
        except Exception as ex:
            ok = False
            failure = u"%s" % ex
        else:
            failure = u"" if ok else u"الكتابة رفضت"
        if not ok:
            rolled = 0
            for prev in reversed(done):
                try:
                    if apply_one(prev, revert=True):
                        rolled += 1
                except Exception:
                    pass
            return {"ok": False, "written": 0, "rolled_back": rolled,
                    "failed_key": ch.get("key"), "reason": failure}
        done.append(ch)
    return {"ok": True, "written": len(done), "rolled_back": 0, "failed_key": None, "reason": u""}
