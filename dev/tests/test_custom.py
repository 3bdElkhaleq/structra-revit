# -*- coding: utf-8 -*-
import sys, os, tempfile, io
import harness as H
import model

TMP = tempfile.mkdtemp()
doc = model.bind_params(model.build())
uid = H.UIDoc(doc)
cu = H.engine("custom")
cu.doc = doc
cu.uidoc = uid

# مسار خارج الفولدر مرفوض
p, why = cu.safe_path(TMP, u"..\\windows\\evil.py")
H.check(u"مخصوص: رفض الخروج بره الفولدر", p is None, why)
p2, why2 = cu.safe_path(TMP, u"C:\\Windows\\evil.py")
H.check(u"مخصوص: رفض المسار المطلق", p2 is None, why2)

# فحص نداء الشبكة
hits = cu.network_hits(u"import urllib\nurllib.urlopen('http://x')\n")
H.check(u"مخصوص: كشف نداء الشبكة", len(hits) >= 2, hits)

# سكريبت محلي: يكتب على حيطة
script = os.path.join(TMP, "mark_wall.py")
io.open(script, "w", encoding="utf-8").write(
    u"# سكريبت تجريبي\n"
    u"from structra import params as sp\n"
    u"walls = [e for e in doc._elements if e.__class__.__name__ == 'Wall']\n"
    u"sp.write(walls[0], {'STRUCTRA_Notes': u'تم من المخصوص'})\n"
    u"print('done')\n")
p3, why3 = cu.safe_path(TMP, u"mark_wall.py")
H.check(u"مخصوص: قبل السكريبت جوه الفولدر", p3 is not None, why3)
txt, _ = cu.read_script(p3)
good, msg = cu.run_script(p3, txt)
H.check(u"مخصوص: السكريبت اتنفذ", good, msg[:200])
wall = [e for e in doc._elements if e.__class__.__name__ == "Wall"][0]
H.check(u"مخصوص: السكريبت كتب على العنصر",
        (wall.LookupParameter("STRUCTRA_Notes").AsString() or u"") == u"تم من المخصوص",
        wall.LookupParameter("STRUCTRA_Notes").AsString())

# من غير تأكيد مفيش تنفيذ (بره ريفيت مفيش واجهة)
H.check(u"مخصوص: مفيش تنفيذ من غير تأكيد", cu.confirm(p3, txt, []) is False)
sys.exit(H.summary())
