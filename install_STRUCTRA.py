# -*- coding: utf-8 -*-
"""تثبيت STRUCTRA + PyRebar في مجلد إضافات pyRevit.

بيشتغل من غير إنترنت، ومايفشلش التثبيت لو pyRevit مش موجود —
بيسجّل الحالة في install_log.txt ويكمّل.
"""
import os
import shutil
import sys
import datetime

VERSION = "2.4.3"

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


def _is_user_data(rel, fname):
    """ملفات المستخدم اللي التثبيت مايلمسهاش: الإعدادات والسكربتات المخصوصة."""
    if fname == "STRUCTRA_config.json":
        return True
    return rel.split(os.sep)[0] in ("CustomScripts",) or "CustomScripts" in rel


def pyrevit_dirs():
    out = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        out.append(os.path.join(appdata, "pyRevit", "Extensions"))
    home = os.path.expanduser("~")
    out.append(os.path.join(home, "pyRevit", "Extensions"))
    return out


def main():
    log(u"بداية التثبيت — STRUCTRA %s + PyRebar" % (VERSION,))
    target = None
    for d in pyrevit_dirs():
        if os.path.isdir(os.path.dirname(d)):
            target = d
            break
    if target is None:
        log(u"تحذير: pyRevit مش موجود على الجهاز — مافيش أي ملف اتنسخ. "
            u"سطّب pyRevit الأول وشغّل الملف ده تاني، أو انسخ مجلدات .extension "
            u"لمجلد إضافات pyRevit يدويًا. كود الخروج = 2 (التثبيت ماخلّصش).")
        return 2
    try:
        os.makedirs(target, exist_ok=True)
    except Exception as e:
        log(u"مش قادر أعمل مجلد الإضافات (%s) — التثبيت كمّل بدون نسخ." % (e,))
        return 0
    import time
    stamp = time.strftime("%Y%m%d-%H%M%S")
    #  النسخ الاحتياطية بره مجلد Extensions — عشان pyRevit ميحمّلهاش كإضافة مكررة
    backup_base = os.path.join(os.path.expanduser("~"), "Documents", "STRUCTRA", "backups")
    for name in EXTENSIONS:
        src = os.path.join(HERE, name)
        if not os.path.isdir(src):
            log(u"%s مش موجود في حزمة التثبيت — اتجاهل." % (name,))
            continue
        dst = os.path.join(target, name)
        backup_root = os.path.join(backup_base, "_STRUCTRA_backup_%s" % (stamp,), name)
        copied = backed = unchanged = 0
        try:
            for root, dirs, files in os.walk(src):
                rel = os.path.relpath(root, src)
                dest_dir = dst if rel == "." else os.path.join(dst, rel)
                try:
                    os.makedirs(dest_dir, exist_ok=True)
                except Exception as e:
                    log(u"مش قادر أعمل مجلد %s: %s — كمّلنا." % (dest_dir, e))
                    continue
                for f in files:
                    sp = os.path.join(root, f)
                    dp = os.path.join(dest_dir, f)
                    #  ملفات المستخدم: مانلمسهاش أصلًا
                    if os.path.exists(dp) and _is_user_data(rel, f):
                        log(u"محفوظ زي ما هو (ملف مستخدم): %s" % (dp,))
                        continue
                    #  لو الملف الموجود مطابق بالبايت، مفيش نسخة احتياطية ومفيش نسخ
                    if os.path.exists(dp):
                        try:
                            with open(sp, "rb") as f_src, open(dp, "rb") as f_dst:
                                if f_src.read() == f_dst.read():
                                    unchanged += 1
                                    continue
                        except Exception:
                            pass
                    #  بناخد نسخة من أي ملف موجود واتغيّر قبل ما نغطّيه
                    if os.path.exists(dp):
                        try:
                            bp = os.path.join(backup_root, rel, f) if rel != "." else os.path.join(backup_root, f)
                            os.makedirs(os.path.dirname(bp), exist_ok=True)
                            shutil.copy2(dp, bp)
                            backed += 1
                        except Exception as e:
                            log(u"نسخة احتياطية فشلت لـ %s: %s — كمّلنا." % (f, e))
                    try:
                        shutil.copy2(sp, dp)
                        copied += 1
                    except Exception as e:
                        log(u"نسخ %s فشل: %s — كمّلنا." % (f, e))
            log(u"%s: اتنسخ %d ملف (مفيش حذف)، %d ملف مطابق زي ما هو، ونسخة احتياطية لـ %d ملف متغيّر في %s"
                % (name, copied, unchanged, backed, os.path.join(backup_base, "_STRUCTRA_backup_%s" % (stamp,))))
            if name == "PyRebar.extension":
                log(u"PyRebar اتثبت: أداة مراجعة حديد التسليح — بتكشف الأسياخ القصيرة/الطويلة، "
                    u"المكررة، والمخفية، وتعدّد بالقطر، وتحسب الكتلة ونسبة الحديد للخرسانة. "
                    u"له تاب مستقل باسم pyRebar، ومش بيغيّر تاب STRUCTRA ولا أزراره.")
        except Exception as e:
            log(u"تثبيت %s واجه مشكلة: %s — كمّلنا." % (name, e))
    log(u"نهاية التثبيت — STRUCTRA %s. افتح ريفيت، هتلاقي تاب STRUCTRA وتاب pyRebar." % (VERSION,))
    return 0


if __name__ == "__main__":
    sys.exit(main())
