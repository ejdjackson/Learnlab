"""Remove the Labs' (and guides') file-based "Save progress / Load progress" feature from the copies in content/.

In Learn Lab, progress saves to the learner's account automatically, so the banner, buttons,
reminder tips, progress-file dialog and the JavaScript behind them are not needed.
The originals in the S2 folder are never touched (they still work as standalone files).

Usage (run after copying new or updated Labs from S2 into content/):
    python3 tools/strip_file_saving.py            # all Labs in content/01 Maths and content/03 Science
    python3 tools/strip_file_saving.py <file> ... # just these files
It is safe to run more than once.
"""
import glob
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'content')

HTML_PATTERNS = [
    # header banner: <div class="save-remind">…</div> (all on one line)
    re.compile(r'\s*<div class="save-remind"[^\n]*?</div>'),
    # under flashcards / practice: <div class="save-row">…</div>
    re.compile(r'\s*<div class="save-row"[^>]*>.*?</div>', re.S),
    # test / mastery bar: separator + Save + Load buttons
    re.compile(r'\s*<span class="sep"></span>\s*<button[^>]*data-save[^>]*>.*?</button>\s*<button[^>]*data-load[^>]*>.*?</button>', re.S),
    # any other stray Save / Load buttons
    re.compile(r'\s*<button[^>]*data-(?:save|load)\b[^>]*>.*?</button>', re.S),
    # "Finished for today? Press Save progress…" tips
    re.compile(r'\s*<p class="save-tip">.*?</p>', re.S),
    # the Save / Load dialog
    re.compile(r'\s*<div id="pModal".*?</div>\s*</div>\s*</div>', re.S),
]

# Inside the PROG block: everything from the hosted-download setup to the Save/Load click handler.
JS_BLOCK = re.compile(r"\n  const HOSTED = .*?\n  document\.addEventListener\('click', e => \{ if \(e\.target\.closest\('\[data-save\]'\)\) save\(\);[^\n]*\n", re.S)
JS_LINES = [
    re.compile(r"\n  \$\$\('\[data-autonote\]'\)[^\n]*"),
    re.compile(r"/\* -+ Progress: saved in this browser, plus a file to carry between devices -+ \*/"),
]


def strip(path):
    s = open(path, encoding='utf-8').read()
    before = len(s)
    for p in HTML_PATTERNS:
        s = p.sub('', s)
    s, n = JS_BLOCK.subn('\n', s)
    # the flashcard keyboard handler checked whether the (now removed) dialog was open
    s = s.replace("$('#pModal').classList.contains('show')", "false")
    for p in JS_LINES:
        s = p.sub(lambda m: '/* ---------- Progress: kept in localStorage (Learn Lab saves it to the account) ---------- */' if m.group(0).startswith('/*') else '', s)
    # leftover CSS rules for these classes are harmless; check everything outside <style>
    no_css = re.sub(r'<style>.*?</style>', '', s, flags=re.S)
    leftovers = [k for k in ('data-save', 'data-load', 'pModal', 'save-remind', 'save-tip', 'save-row', 'const HOSTED', 'data-autonote') if k in no_css]
    open(path, 'w', encoding='utf-8').write(s)
    return before - len(s), n, leftovers


GUIDE_SUBS = [
    # "Load progress files / Choose a folder / Clear" buttons and their hidden file inputs
    (re.compile(r'\s*<div class="btns">\s*<button[^>]*id="lpFiles".*?</div>\s*<input[^>]*id="lpIn"[^>]*>\s*<input[^>]*id="lpDir"[^>]*>', re.S), ''),
    # "How this works" panel explaining Save progress files / Load progress files
    (re.compile(r'\s*<details><summary>How this works</summary>.*?</details>', re.S), ''),
]
GUIDE_JS = [
    # the guide's script still wires these up; give it detached stand-ins so nothing breaks
    ("document.getElementById('lpFiles')", "document.createElement('button')"),
    ("document.getElementById('lpFolder')", "document.createElement('button')"),
    ("document.getElementById('lpClear')", "document.createElement('button')"),
    ("document.getElementById('lpIn')", "document.createElement('input')"),
    ("document.getElementById('lpDir')", "document.createElement('input')"),
    ("document.getElementById('lpMsg')", "document.createElement('span')"),
    ("'from this browser'", "'saved to your account'"),
]


# Progress now has its own page per subject (/progress/<subject>), so the guide keeps only the
# syllabus and a "Go To Lab" button on each outcome line.
GUIDE_PROGRESS_PAGE = {'S2 Mathematics': 'maths', 'S2 Science': 'science',
                       'National 5 Mathematics': 'n5-maths', 'S2 Social Subjects': 'social-subjects'}
PROGRESS_PANEL = re.compile(
    r'<div class="pp"[^>]*>\s*<div>\s*<h3>[^<]*[Pp]rogress</h3>.*?<div class="totw">.*?</small>\s*</div>\s*</div>', re.S)
# the per-line box: keep the Lab button (renamed), drop the save note and the three score donuts
OPEN_LAB_JS = re.compile(r"""title="Open the '\+L\.t\+' Lab">(\S+) [^\n]*""")
# ids the guide's script still writes to; kept as hidden stand-ins so it doesn't throw
PANEL_STUBS = ('<span hidden><span id="lpTot"></span><span id="lpTotNote"></span>'
               '<span id="lpWarn"></span><span id="lpWarnN"></span><span id="lpCap"></span></span>')


def move_progress_out(s, section):
    panel = ('<div class="pp" id="labProgress"><div><h3>Progress</h3><p>Progress for every Lab now has its own page.</p></div>'
             f'<a class="open" href="/progress/{section}">See progress →</a>{PANEL_STUBS}</div>')
    s = PROGRESS_PANEL.sub(lambda m: panel, s, count=1)
    s = OPEN_LAB_JS.sub(lambda m: f"""title="Go to the '+L.t+' Lab">{m.group(1)} Go To Lab</a></div>';""", s)
    s = s.replace('🧮 Open Lab', '🧮 Go To Lab')
    s = s.replace('its <strong>Open Lab</strong> button and live 3-donut progress tracker appear automatically on every matching outcome',
                  'its <strong>Go To Lab</strong> button appears on every matching outcome and its progress shows on the progress page')
    s = s.replace(' &amp; live progress</h2>', '</h2>')
    return s


def strip_guide(path):
    s = open(path, encoding='utf-8').read()
    before = len(s)
    for p, r in GUIDE_SUBS:
        s = p.sub(r, s)
    for a, b in GUIDE_JS:
        s = s.replace(a, b)
    section = next((v for k, v in GUIDE_PROGRESS_PAGE.items() if os.path.basename(path).startswith(k)), None)
    if section:
        s = move_progress_out(s, section)
    no_css = re.sub(r'<style>.*?</style>', '', s, flags=re.S)
    left = re.findall(r"""id="lp(?:Files|Folder|Clear|In|Dir)"|getElementById\('lp(?:Files|Folder|Clear|In|Dir|Msg)'\)""", no_css)
    open(path, 'w', encoding='utf-8').write(s)
    return before - len(s), 0, left


if __name__ == '__main__':
    files = sys.argv[1:] or sorted(glob.glob(os.path.join(ROOT, '01 Maths', '*Lab.html')) + glob.glob(os.path.join(ROOT, '03 Science', '*Lab.html'))
                                   + glob.glob(os.path.join(ROOT, '00 Curriculum & Syllabus', '*Guide.html')))
    for f in files:
        removed, js, left = (strip_guide if f.endswith('Guide.html') else strip)(f)
        print(f'{os.path.basename(f)[:70]:70}  -{removed:6} chars  js:{js}  {"LEFT: " + ", ".join(left) if left else "clean"}')
