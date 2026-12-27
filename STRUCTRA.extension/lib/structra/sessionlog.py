# -*- coding: utf-8 -*-
"""سجل تشغيل: ملف واحد لكل جلسة ريفيت، فيه كل زرار وكل خطوة وكل استثناء.

المكان: %USERPROFILE%\\Documents\\STRUCTRA\\logs\\STRUCTRA_<تاريخ>_<وقت>.log
(أو المجلد اللي في المتغير STRUCTRA_LOG_DIR لو موجود).
"""
import os
import platform
import sys
import time
import traceback

_state = {"path": None, "opened": False}


def log_dir():
    d = os.environ.get("STRUCTRA_LOG_DIR")
    if not d:
        try:
            home = os.path.expanduser("~")
        except Exception:
            home = u"."
        d = os.path.join(home, "Documents", "STRUCTRA", "logs")
    try:
        if not os.path.isdir(d):
            os.makedirs(d)
    except Exception:
        try:
            d = os.path.join(os.environ.get("TEMP", u"."), "STRUCTRA", "logs")
            if not os.path.isdir(d):
                os.makedirs(d)
        except Exception:
            pass
    return d


def path():
    if _state["path"] is None:
        ts = time.strftime("%Y-%m-%d_%H%M%S")
        _state["path"] = os.path.join(log_dir(), u"STRUCTRA_%s.log" % (ts,))
    return _state["path"]


def _now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _write(lines):
    try:
        p = path()
        new = not os.path.exists(p)
        f = open(p, "a", encoding="utf-8")
        try:
            if new or not _state["opened"]:
                f.write(u"=" * 70 + u"\n")
                f.write(u"STRUCTRA — سجل تشغيل\n")
                f.write(u"بدأ: %s\n" % (_now(),))
                try:
                    f.write(u"بايثون: %s\n" % (sys.version.replace(u"\n", u" "),))
                    f.write(u"نظام: %s\n" % (platform.platform(),))
                except Exception:
                    pass
                try:
                    f.write(u"مجلد الإضافة: %s\n" % (os.path.dirname(os.path.dirname(
                        os.path.dirname(os.path.abspath(__file__)))),))
                except Exception:
                    pass
                f.write(u"=" * 70 + u"\n\n")
                _state["opened"] = True
            for ln in lines:
                f.write(u"%s\n" % (ln,))
        finally:
            f.close()
        return True
    except Exception:
        return False


def start(button, **info):
    """بداية زرار: بيبدأ الجلسة لو لسه، وبيكتب سطر بداية."""
    lines = [u"", u"-" * 70,
             u"[%s] ▶ %s" % (_now(), button)]
    for k in sorted(info):
        try:
            lines.append(u"    %s: %s" % (k, info[k]))
        except Exception:
            continue
    return _write(lines)


def step(button, what, **kv):
    lines = [u"[%s]   · %s — %s" % (_now(), button, what)]
    for k in sorted(kv):
        try:
            lines.append(u"        %s: %s" % (k, kv[k]))
        except Exception:
            continue
    return _write(lines)


def exc(button, where, ex):
    """استثناء كامل مع traceback."""
    lines = [u"[%s]   ✗ %s — %s: %s: %s" % (_now(), button, where,
                                          type(ex).__name__, ex)]
    try:
        tb = traceback.format_exc()
        if tb and u"NoneType: None" not in tb:
            for ln in tb.rstrip().splitlines():
                lines.append(u"        " + ln)
    except Exception:
        pass
    return _write(lines)


def state(button, title, text, limit=20000):
    """حالة التشغيل: نص التقرير كامل (مقطوع عند حد كبير)."""
    t = u"%s" % (text or u"",)
    if len(t) > limit:
        t = t[:limit] + u"\n... (اتقطع)"
    lines = [u"[%s]   = %s" % (_now(), title)]
    for ln in t.splitlines():
        lines.append(u"        " + ln)
    return _write(lines)


def finish(button, ok=True):
    return _write([u"[%s] %s %s" % (_now(), u"✔" if ok else u"✘", button)])


def open_folder():
    """يفتح المجلد اللي فيه السجل في مستكشف الملفات."""
    d = log_dir()
    try:
        if hasattr(os, "startfile"):
            os.startfile(d)
            return True
    except Exception:
        pass
    try:
        import subprocess
        subprocess.Popen(["explorer", d.replace(u"/", u"\\")])
        return True
    except Exception:
        pass
    return False
