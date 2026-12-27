# -*- coding: utf-8 -*-
"""تثبيت STRUCTRA + PyRebar في مجلد إضافات pyRevit.

بيشتغل من غير إنترنت، ومايفشلش التثبيت لو pyRevit مش موجود —
بيسجّل الحالة في install_log.txt ويكمّل.
"""
import os
import shutil
import sys
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "install_log.txt")
EXTENSIONS = ("STRUCTRA.extension", "PyRebar.extension")


def log(msg):
    line = u"[%s] %s" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + u"\n")
    except Exception:
        pass


def pyrevit_dirs():
    out = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        out.append(os.path.join(appdata, "pyRevit", "Extensions"))
    home = os.path.expanduser("~")
    out.append(os.path.join(home, "pyRevit", "Extensions"))
    return out


def main():
    log(u"بداية التثبيت — STRUCTRA + PyRebar")
    target = None
    for d in pyrevit_dirs():
        if os.path.isdir(os.path.dirname(d)):
            target = d
            break
    if target is None:
        log(u"pyRevit مش موجود على الجهاز — التثبيت التلقائي اتخطى، "
            u"انسخ مجلدات .extension لمجلد إضافات pyRevit يدويًا. التثبيت كمّل عادي.")
        return 0
    try:
        os.makedirs(target, exist_ok=True)
    except Exception as e:
        log(u"مش قادر أعمل مجلد الإضافات (%s) — التثبيت كمّل بدون نسخ." % (e,))
        return 0
    for name in EXTENSIONS:
        src = os.path.join(HERE, name)
        if not os.path.isdir(src):
            log(u"%s مش موجود في حزمة التثبيت — اتجاهل." % (name,))
            continue
        dst = os.path.join(target, name)
        try:
            if os.path.isdir(dst):
                shutil.rmtree(dst)
            shutil.copytree(src, dst)
            log(u"اتنسخ %s → %s" % (name, dst))
            if name == "PyRebar.extension":
                log(u"PyRebar اتثبت: أداة مراجعة حديد التسليح — بتكشف الأسياخ القصيرة/الطويلة، "
                    u"المكررة، والمخفية، وتعدّد بالقطر، وتحسب الكتلة ونسبة الحديد للخرسانة. "
                    u"له تاب مستقل باسم pyRebar، ومش بيغيّر تاب STRUCTRA ولا أزراره.")
        except Exception as e:
            log(u"نسخ %s فشل: %s — كمّلنا." % (name, e))
    log(u"نهاية التثبيت. افتح ريفيت، هتلاقي تاب STRUCTRA وتاب pyRebar.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
