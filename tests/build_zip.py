# -*- coding: utf-8 -*-
"""يبني ZIP التسليم: الإضافة + القالب + dev/tests + README/HANDOFF.

قبل أي ZIP بيشغّل بوابة اللينت (apicheck/lint.py): أي اسم مش معرّف أو اسم
حر مش موجود في سطح ريفيت 2023 = البيلد بيفشل ومفيش ZIP.
"""
import io, os, re, shutil, subprocess, sys, tempfile, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLIM = "--slim" in sys.argv
def _version():
    """رقم الإصدار من الكود نفسه — عشان اسم مجلد الجذر ما يبقاش قديم."""
    import re
    src = io.open(os.path.join(ROOT, "STRUCTRA.extension", "lib", "structra", "__init__.py"),
                  encoding="utf-8").read()
    return re.search(r'__version__\s*=\s*"([^"]+)"', src).group(1)


ROOTDIR = "structra-revit-v" + _version()   # كل حاجة جوه مجلد واحد، عشان فك الضغط ما يبعترش الملفات
OUT = os.path.join(ROOT, "STRUCTRA_Addin_Revit2023_slim.zip" if SLIM else
                   "STRUCTRA_Addin_Revit2023_v2.zip")
SKIP_DIRS = {"__pycache__", ".git", ".idea"}
SKIP_EXT = {".pyc", ".pyo"}

def walk(src, arc):
    for name in sorted(os.listdir(src)):
        p = os.path.join(src, name)
        a = arc + "/" + name
        if os.path.isdir(p):
            if name in SKIP_DIRS:
                continue
            yield (p, a + "/")
            for x in walk(p, a):
                yield x
        else:
            if os.path.splitext(name)[1] in SKIP_EXT:
                continue
            yield (p, a)

#  بوابة اللينت: مفيش بيلد بأسماء مش معرّفة
GATE = os.path.join(ROOT, "apicheck", "lint.py")
if os.path.exists(GATE):
    r = subprocess.run([sys.executable, GATE], capture_output=True, text=True)
    print((r.stdout or "").strip()[:2000])
    if r.returncode != 0:
        print("البيلد اتوقف: بوابة اللينت فيها أخطاء قاتلة (شوف فوق).")
        sys.exit(1)
else:
    print("تحذير: بوابة اللينت مش موجودة — البيلد بيكمل من غيرها.")

items = []
dirs = ("STRUCTRA.extension", "PyRebar.extension", "Template") if SLIM else (
    "STRUCTRA.extension", "PyRebar.extension", "Template", "dynamo_scripts")
for d in dirs:
    src = os.path.join(ROOT, d)
    if not os.path.isdir(src) and d == "PyRebar.extension":
        src = os.path.join(ROOT, "thirdparty", d)
    items.extend(walk(src, d))
if not SLIM:
    items.extend(walk(os.path.join(ROOT, "tests"), "dev/tests"))
    items.extend(walk(os.path.join(ROOT, "apicheck"), "dev/apicheck"))
files = ("00_ADDIN_README.md", "HANDOFF_FOR_OPENCODE.md", "STRUCTRA_template.xlsx", "LICENSE", "RELEASE_NOTES_v2.2.1.md",
         "RELEASE_NOTES_v2.4.1.md", "RELEASE_NOTES_v2.4.2.md", "RELEASE_NOTES_v2.4.3.md", "RELEASE_NOTES_v2.4.4.md", "RELEASE_NOTES_v2.4.5.md",
         "install_STRUCTRA.py", "install_STRUCTRA.bat") if SLIM else (
    "00_ADDIN_README.md", "HANDOFF.md", "HANDOFF_FOR_OPENCODE.md", "STRUCTRA_template.xlsx", "LICENSE",
    "RELEASE_NOTES_v2.2.1.md", "RELEASE_NOTES_v2.4.1.md", "RELEASE_NOTES_v2.4.2.md",
    "install_STRUCTRA.py", "install_STRUCTRA.bat")
for f in files:
    p = os.path.join(ROOT, f)
    if os.path.exists(p):
        items.append((p, f))

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for p, a in items:
        arc = ROOTDIR + "/" + a
        if a.endswith("/"):
            z.writestr(arc, "")
        else:
            z.write(p, arc)
print(OUT, os.path.getsize(OUT), "bytes,", len(items), "entries")


# ---------------------------------------------------------------------------
#  بوابة الحزمة: نفك الـZIP في مجلد مؤقت ونتأكد إنه حزمة سليمة تشتغل
# ---------------------------------------------------------------------------
def check_package(path):
    """بيرجع (سليم؟, التفاصيل). بيفك الـZIP ويشغّل البوابة جواه، أو فحص بنيوي للـslim."""
    tmp = tempfile.mkdtemp(prefix="structra-pkg-")
    try:
        with zipfile.ZipFile(path) as z:
            z.extractall(tmp)
        root = os.path.join(tmp, ROOTDIR)
        if not os.path.isdir(root):
            return False, u"مجلد الجذر '%s' مش موجود جوه الـZIP" % (ROOTDIR,)
        missing = [d for d in ("STRUCTRA.extension", "PyRebar.extension")
                   if not os.path.isdir(os.path.join(root, d))]
        if missing:
            return False, u"ناقص في الحزمة: %s" % (u"، ".join(missing),)
        if not os.path.exists(os.path.join(root, "install_STRUCTRA.py")):
            return False, u"ملف التثبيت مش موجود جوه الحزمة"
        bad_dirs = []
        for dp, dn, fn in os.walk(root):
            for d in dn:
                if d in ("__pycache__",):
                    bad_dirs.append(os.path.join(dp, d))
            for f in fn:
                if f.endswith((".pyc", ".pyo")):
                    bad_dirs.append(os.path.join(dp, f))
        if bad_dirs:
            return False, u"الحزمة فيها كاش بايثون: %s" % (u"، ".join(bad_dirs[:3]),)
        runner = None
        for cand in (os.path.join(root, "tests", "run_all.py"),
                     os.path.join(root, "dev", "tests", "run_all.py")):
            if os.path.exists(cand):
                runner = cand
                break
        if runner:
            r = subprocess.run([sys.executable, runner], capture_output=True, text=True,
                               cwd=os.path.dirname(runner))
            tail = (r.stdout or "").strip().splitlines()
            if r.returncode != 0:
                return False, u"بوابة الحزمة المفكوكة فشلت:\n" + u"\n".join(tail[-8:]) + (r.stderr or "")[-300:]
            return True, tail[-1] if tail else u"بوابة الحزمة عدّت"
        #  حزمة بدون اختبارات (slim): فحص بنيوي + ترجمة كل ملفات بايثون
        n = 0
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if d != "__pycache__"]
            for f in fn:
                if not f.endswith(".py"):
                    continue
                fp = os.path.join(dp, f)
                try:
                    compile(open(fp, "rb").read(), fp, "exec")
                    n += 1
                except SyntaxError as ex:
                    return False, u"ملف بايثون مش بيترجم: %s: %s" % (f, ex)
        return True, u"فحص بنيوي + ترجمة %d ملف بايثون" % (n,)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


okpkg, detail = check_package(OUT)
print(u"فحص الحزمة: %s — %s" % (u"ناجح" if okpkg else u"فشل", detail))
if not okpkg:
    try:
        os.remove(OUT)
    except Exception:
        pass
    print(u"البيلد اتوقف: الحزمة المفكوكة مش سليمة، والـZIP اتمسح.")
    sys.exit(1)
