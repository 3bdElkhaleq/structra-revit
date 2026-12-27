# -*- coding: utf-8 -*-
"""زرار «مخصوص» — يشغّل سكريبت صغير من فولدر انت اللي بتتحكم فيه.

الأمان:
  - بيسكان بس الفولدر المتحدد (ومفيش خروج عنه بـ .. أو symlink).
  - بيعرض المسار وبصمة الملف (SHA-256) وأول سطور قبل أي تنفيذ، وبيطلب تأكيد.
  - بيرفض أي سكريبت فيه نداء شبكة (socket / urllib / requests / http) إلا لو
    فعّلت «اسمح بالشبكة» بنفسك — الفحص ده حماية مش sandbox كامل، والكود بيشتغل
    بصلاحية ريفيت بتاعتك.
  - مفيش أي تحميل من الإنترنت ولا تنفيذ لأي حاجة جاية من برّه الفولدر ده.
"""
import hashlib
import io
import os

from Autodesk.Revit.DB import Transaction

from structra.elements import _common
from structra.elements._common import _s, err, warn, info, ok, table

doc = None
uidoc = None
LOG = []

NETWORK_TOKENS = [u"import socket", u"import urllib", u"import requests", u"from urllib",
                  u"urlopen(", u"http://", u"https://", u"ftplib", u"smtplib"]

CONFIG = {
    "folder": u"",
    "script": u"",
    "args": u"",
    "allow_network": False,
    "preview_lines": 20,
    "timeout_note": u"",
}


def default_folder():
    """<extension>/CustomScripts — يتعمل لو مش موجود."""
    here = os.path.dirname(os.path.abspath(__file__))          # .../lib/structra/elements
    ext = os.path.dirname(os.path.dirname(os.path.dirname(here)))  # .../STRUCTRA.extension
    folder = os.path.join(ext, u"CustomScripts")
    try:
        if not os.path.isdir(folder):
            os.makedirs(folder)
    except Exception:
        folder = os.path.join(os.path.expanduser("~"), u"STRUCTRA_CustomScripts")
        try:
            if not os.path.isdir(folder):
                os.makedirs(folder)
        except Exception:
            pass
    return folder


def folder_path():
    return (CONFIG.get("folder") or u"").strip() or default_folder()


def list_scripts(folder):
    out = []
    try:
        for f in sorted(os.listdir(folder)):
            if f.lower().endswith(u".py") and not f.startswith(u"_"):
                out.append(f)
    except Exception:
        pass
    return out


def safe_path(folder, name):
    """مسار داخل الفولدر بس (بيرفض .. والمسارات المطلقة)."""
    if not name:
        return (None, u"مفيش سكريبت متحدد")
    if os.path.isabs(name) or u".." in name.replace(u"\\", u"/").split(u"/"):
        return (None, u"اسم السكريبت لازم يكون جوه الفولدر بس")
    p = os.path.abspath(os.path.join(folder, name))
    root = os.path.abspath(folder)
    if not p.startswith(root + os.sep):
        return (None, u"المسار بيخرج بره الفولدر المسموح")
    if not os.path.isfile(p):
        return (None, u"الملف مش موجود: %s" % (p,))
    if os.path.islink(p):
        return (None, u"مش هشغّل symlink")
    return (p, u"")


def read_script(path):
    try:
        size = os.path.getsize(path)
        if size > 512 * 1024:
            return (None, u"الملف كبير (أكبر من 512 كيلو)")
        raw = io.open(path, "rb").read()
        txt = raw.decode("utf-8")
    except Exception as ex:
        return (None, u"مش قادر أقرا الملف: %s" % (ex,))
    return (txt, u"")


def network_hits(txt):
    low = txt.lower()
    return [t for t in NETWORK_TOKENS if t in low]


def confirm(path, txt, hits):
    """يعرض اللي هيتنفذ ويطلب تأكيد. بيرجع True/False."""
    head = u"\n".join(txt.splitlines()[:int(CONFIG.get("preview_lines") or 20)])
    digest = hashlib.sha256(txt.encode("utf-8")).hexdigest()[:16]
    msg = (u"هيشغّل السكريبت ده:\n%s\n\nبصمة الملف (SHA-256): %s\n\n"
           u"أول %d سطر:\n%s\n\n"
           u"الكود بيشتغل بصلاحية ريفيت بتاعتك. تكمل؟"
           % (path, digest, int(CONFIG.get("preview_lines") or 20), head))
    if hits:
        msg = (u"تحذير: السكريبت فيه نداء شبكة (%s) وانت مش مفعّل «اسمح بالشبكة».\n\n"
               % (u"، ".join(hits),)) + msg
    try:
        from System.Windows.Forms import MessageBox, MessageBoxButtons, MessageBoxIcon
        r = MessageBox.Show(msg, u"STRUCTRA — مخصوص", MessageBoxButtons.YesNo, MessageBoxIcon.Warning)
        return (u"%s" % (r,) == u"Yes")
    except Exception:
        # بره ريفيت (اختبار): من غير واجهة مفيش تنفيذ
        return False


def run_script(path, txt):
    """ينفّذ السكريبت في نطاق فيه doc / uidoc / structra."""
    d = doc if doc is not None else getattr(_common, "doc", None)
    u = uidoc if uidoc is not None else getattr(_common, "uidoc", None)
    g = {"__name__": u"__structra_custom__", "__file__": path,
         "doc": d, "uidoc": u, "args": CONFIG.get("args") or u""}
    try:
        import structra
        g["structra"] = structra
        from structra import params as sp
        g["params"] = sp
        from structra import sheet_out
        g["sheet_out"] = sheet_out
    except Exception:
        pass
    code = compile(txt, path, "exec")
    # لو السكريبت مش فاتح Transaction بنفسه، نفتحله واحدة ونعمل commit بعد النجاح
    own_tx = False
    try:
        own_tx = bool(d.IsModifiable)
    except Exception:
        own_tx = False
    tr = None
    if not own_tx and d is not None:
        tr = Transaction(d, u"STRUCTRA custom")
        tr.Start()
    try:
        exec(code, g)
        if tr is not None:
            tr.Commit()
        return (True, u"تم")
    except Exception as ex:
        import traceback
        if tr is not None:
            try:
                tr.RollBack()
            except Exception:
                pass
        return (False, u"%s\n%s" % (ex, traceback.format_exc()))


def main():
    LOG.append(u"STRUCTRA — مخصوص (سكريبت من فولدرك)")
    LOG.append(u"=" * 60)
    folder = folder_path()
    LOG.append(u"الفولدر: %s" % (folder,))
    scripts = list_scripts(folder)
    if not scripts:
        info(u"مفيش سكريبتات .py في الفولدر. حط ملفاتك هناك وارجع اضغط الزرار.")
        return u"\n".join(LOG)
    info(u"المتاح: %s" % (u"، ".join(scripts),))

    name = (CONFIG.get("script") or u"").strip()
    if not name:
        err(u"اختار السكريبت من القايمة (أو اكتب اسمه في خانة «السكريبت»).")
        return u"\n".join(LOG)

    path, why = safe_path(folder, name)
    if path is None:
        err(why)
        return u"\n".join(LOG)
    txt, why = read_script(path)
    if txt is None:
        err(why)
        return u"\n".join(LOG)

    hits = network_hits(txt)
    if hits and not CONFIG.get("allow_network"):
        err(u"السكريبت فيه نداء شبكة (%s) — مقفول. لو انت كاتبه ومتأكد، فعّل "
            u"«اسمح بالشبكة» في الفورم." % (u"، ".join(hits),))
        return u"\n".join(LOG)

    if not confirm(path, txt, hits):
        info(u"اتلغى — مفيش حاجة اتنفذت.")
        return u"\n".join(LOG)

    good, msg = run_script(path, txt)
    if good:
        ok(u"اتنفذ: %s" % (os.path.basename(path),))
        out = None
        try:
            out = None
        except Exception:
            pass
    else:
        err(u"فشل: %s" % (msg,))
    return u"\n".join(LOG)


def run(document, uidocument, overrides=None, elements=None):
    global doc, uidoc, LOG
    doc = document
    uidoc = uidocument
    LOG = []
    _common.set_log(LOG, doc, uidoc)
    for k, v in (overrides or {}).items():
        if v is not None:
            CONFIG[k] = v
    return main()
