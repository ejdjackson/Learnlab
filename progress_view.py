"""At-a-glance progress: section strips for the home page and the Activity view.

Everything here is worked out from what the Labs already save (one Progress row per
localStorage key) plus the Activity log that /api/progress now keeps. A Lab's sections
are read from its own HTML (the "I can" check ids and section headings), so a new Lab
gets a strip with no extra set-up.
"""
import html as html_lib
import json
import os
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    LOCAL_TZ = ZoneInfo('Europe/London')
except Exception:  # pragma: no cover - zoneinfo data missing
    LOCAL_TZ = timezone.utc

# Keys whose changes are worth logging and showing (flashcard state, quiz scratch etc. are not).
TRACKED_SUFFIXES = ('-secican', '-intro', '-cloze', '-testdone', '-known', '-check', '-prac', '-mast')
MASTERY_PASS = 80  # a mastery best score at or above this counts as done

_SECTION_TAG = re.compile(r'<section\b[^>]*>', re.I)
_ATTR = re.compile(r'\b(id|data-sec)="([^"]*)"')
_HEAD = re.compile(r'<h2[^>]*>(.*?)</h2>\s*<span class="sec-badge" id="secBadge(\d+)"', re.S)
_ICAN_BOX = re.compile(r'id="secIcan(\d+)"')
_ICAN_ID = re.compile(r'''["']?\bid["']?\s*:\s*["']((?:s|ic)(\d+)[a-z])["']''')
_TAGS = re.compile(r'<[^>]+>')
_struct_cache = {}


def parse_json(v, default):
    try:
        x = json.loads(v)
    except Exception:
        return default
    return x if isinstance(x, type(default)) else default


def _part_kind(title):
    t = title.lower()
    if 'flashcard' in t:
        return 'cards', 'Cards'
    if 'gap' in t or 'test' in t:
        return 'test', 'Test'
    if 'i can' in t:
        return 'ican', 'I can'
    return None, None


def lab_structure(path):
    """Sections of a Science / Social Subjects style Lab, read from its HTML (cached by mtime).

    Returns a list of parts: {'kind', 'label', 'title', 'anchor', 'sec', 'ids'} or [] when the
    page has no section "I can" checks (Maths Labs, which use ticks / practice / mastery).
    """
    try:
        st = os.stat(path).st_mtime
    except OSError:
        return []
    hit = _struct_cache.get(path)
    if hit and hit[0] == st:
        return hit[1]
    with open(path, encoding='utf-8', errors='ignore') as fh:
        src = fh.read()
    boxes = sorted({int(n) for n in _ICAN_BOX.findall(src)})
    parts = []
    if boxes:
        anchors = {}
        for tag in _SECTION_TAG.findall(src):
            a = dict(_ATTR.findall(tag))
            if 'data-sec' in a and a.get('id') and a['data-sec'].isdigit():
                anchors[int(a['data-sec'])] = a['id']
        titles = {int(i): html_lib.unescape(_TAGS.sub('', t)).strip() for t, i in _HEAD.findall(src)}
        ids = defaultdict(list)
        for ident, sec in _ICAN_ID.findall(src):
            if ident not in ids[int(sec)]:
                ids[int(sec)].append(ident)
        n = max(boxes) + 1
        for i in range(n):
            parts.append({'kind': 'content', 'label': f'S{i + 1}', 'title': titles.get(i, f'Section {i + 1}'),
                          'anchor': anchors.get(i), 'sec': i, 'ids': ids.get(i, [])})
        for i in sorted(k for k in titles if k >= n):
            kind, label = _part_kind(titles[i])
            if kind:
                parts.append({'kind': kind, 'label': label, 'title': titles[i], 'anchor': anchors.get(i),
                              'sec': i, 'ids': []})
    _struct_cache[path] = (st, parts)
    return parts


def _count(v, limit=0):
    items = parse_json(v, [])
    if limit > 0:
        return len({i for i in items if isinstance(i, int) and not isinstance(i, bool) and 0 <= i < limit})
    return len(items)


def _frac(n, total):
    if total <= 0:
        return 1.0 if n > 0 else 0.0
    return max(0.0, min(1.0, n / total))


def _section_frac(part, secican, intro):
    ids = part['ids']
    done = sum(1 for i in ids if secican.get(i))
    if ids and done >= len(ids):
        return 1.0
    started = done > 0 or any(str(k).startswith(f's{part["sec"]}b') for k in intro)
    if not started:
        return 0.0
    return max(0.15, min(0.95, done / len(ids))) if ids else 0.5


def lab_blocks(lab, values, meta, path):
    """One block per section: {'label','title','frac','anchor'} using the Lab's saved values."""
    k = lab['key']
    get = lambda suffix: values.get(k + suffix) if k else None
    nc = int(meta.get('nc') or 0)
    if lab['section'] in ('maths', 'n5-maths'):
        np_ = int(meta.get('np') or 0)
        prac = parse_json(get('-prac') or '{}', {})
        sec = prac.get('sec') if isinstance(prac.get('sec'), list) else []
        mast = parse_json(get('-mast') or '{}', {})
        try:
            best = float(mast.get('best') or 0)
        except (TypeError, ValueError):
            best = 0.0
        return [
            {'label': 'Ticks', 'title': '"I can" ticks', 'frac': _frac(_count(get('-check') or '[]', nc), nc), 'anchor': None},
            {'label': 'Practice', 'title': 'Practice skills secured', 'frac': _frac(len(sec), np_), 'anchor': None},
            {'label': 'Mastery', 'title': f'Mastery test best {round(best)}%', 'frac': _frac(best, MASTERY_PASS), 'anchor': None},
        ]
    parts = lab_structure(path)
    secican = parse_json(get('-secican') or '{}', {})
    intro = parse_json(get('-intro') or '{}', {})
    if not parts:  # unknown layout: fall back to the three summary parts
        parts = [{'kind': 'test', 'label': 'Test', 'title': 'Final test', 'anchor': None},
                 {'kind': 'cards', 'label': 'Cards', 'title': 'Flashcards', 'anchor': None},
                 {'kind': 'ican', 'label': 'I can', 'title': 'Final "I can"', 'anchor': None}]
    answers = meta.get('a') if isinstance(meta.get('a'), list) else []
    cloze = parse_json(get('-cloze') or '{}', {})
    nf = int(meta.get('nf') or 0)
    out = []
    for p in parts:
        if p['kind'] == 'content':
            f = _section_frac(p, secican, intro)
        elif p['kind'] == 'test':
            if parse_json(get('-testdone') or 'false', False) is True:
                f = 1.0
            elif answers:
                f = min(0.95, _frac(sum(1 for i, a in enumerate(answers) if cloze.get(str(i)) == a), len(answers)))
            else:
                f = 0.3 if cloze else 0.0
        elif p['kind'] == 'cards':
            f = _frac(_count(get('-known') or '[]', nf), nf) if nf else (0.5 if get('-known') else 0.0)
        else:
            f = _frac(_count(get('-check') or '[]', nc), nc) if nc else (0.5 if get('-check') else 0.0)
        out.append({'label': p['label'], 'title': p['title'], 'frac': f, 'anchor': p.get('anchor')})
    return out


def block_class(f):
    return 'd' if f >= 0.999 else ('p' if f > 0 else '')


def lab_pct(blocks):
    return sum(b['frac'] for b in blocks) / len(blocks) if blocks else 0.0


# ---------------------------------------------------------------- activity descriptions
def _ids(v):
    d = parse_json(v or '{}', {})
    return {k for k, x in d.items() if x}


def describe_change(suffix, old, new, lab, meta, path):
    """Plain-English lines for one logged change, or [] when nothing worth showing moved."""
    nc = int(meta.get('nc') or 0)
    maths = lab['section'] in ('maths', 'n5-maths')
    if suffix == '-secican':
        added = _ids(new) - _ids(old)
        if not added:
            return []
        parts = {p['sec']: p for p in lab_structure(path) if p['kind'] == 'content'}
        newset = _ids(new)
        lines = []
        bysec = defaultdict(int)
        for i in added:
            m = re.match(r'(?:s|ic)(\d+)', i)
            bysec[int(m.group(1)) if m else -1] += 1
        for sec in sorted(bysec):
            p = parts.get(sec)
            name = f'Section {sec + 1}' if sec >= 0 else 'A section'
            if p and p['ids'] and all(x in newset for x in p['ids']):
                lines.append(f'{name} done')
            else:
                n = bysec[sec]
                lines.append(f'{name}: {n} "I can" check{"s" if n != 1 else ""} passed')
        return lines
    if suffix == '-intro':
        o, n = parse_json(old or '{}', {}), parse_json(new or '{}', {})
        secs = sorted({int(m.group(1)) for k in n if k not in o for m in [re.match(r's(\d+)b', str(k))] if m})
        return [f'Section {s + 1} started' for s in secs if not any(str(k).startswith(f's{s}b') for k in o)]
    if suffix == '-testdone':
        return ['Final test finished'] if parse_json(new or 'false', False) is True and parse_json(old or 'false', False) is not True else []
    if suffix == '-cloze':
        answers = meta.get('a') if isinstance(meta.get('a'), list) else []
        o, n = parse_json(old or '{}', {}), parse_json(new or '{}', {})
        if answers:
            ro = sum(1 for i, a in enumerate(answers) if o.get(str(i)) == a)
            rn = sum(1 for i, a in enumerate(answers) if n.get(str(i)) == a)
            return [f'Final test: {rn} of {len(answers)} gaps right'] if rn > ro else []
        return ['Final test: gaps filled'] if len(n) > len(o) else []
    if suffix == '-known':
        nf = int(meta.get('nf') or 0)
        o, n = _count(old or '[]', nf), _count(new or '[]', nf)
        return [f'Flashcards: {n}{f" of {nf}" if nf else ""} known'] if n > o else []
    if suffix == '-check':
        o, n = _count(old or '[]', nc), _count(new or '[]', nc)
        label = '"I can" ticks' if maths else 'Final "I can"'
        return [f'{label}: {n}{f" of {nc}" if nc else ""} done'] if n > o else []
    if suffix == '-prac':
        np_ = int(meta.get('np') or 0)
        so = parse_json(old or '{}', {}).get('sec') or []
        sn = parse_json(new or '{}', {}).get('sec') or []
        so, sn = (so if isinstance(so, list) else []), (sn if isinstance(sn, list) else [])
        return [f'Practice: {len(sn)}{f" of {np_}" if np_ else ""} skills secured'] if len(sn) > len(so) else []
    if suffix == '-mast':
        def best(v):
            try:
                return float(parse_json(v or '{}', {}).get('best') or 0)
            except (TypeError, ValueError):
                return 0.0
        bo, bn = best(old), best(new)
        return [f'Mastery test: best {round(bn)}%'] if bn > bo else []
    return []


def split_key(key):
    for s in TRACKED_SUFFIXES:
        if key.endswith(s):
            return key[:-len(s)], s
    return None, None


def local_day(dt):
    """UTC-naive datetime from the database -> local (UK) date."""
    return dt.replace(tzinfo=timezone.utc).astimezone(LOCAL_TZ).date()


def calendar_weeks(today, counts, weeks=8):
    """Weeks (Mon-Sun) ending with this week: [{'start': date, 'days': [{'date','n','level','future','today'}]}]."""
    start = today - timedelta(days=today.weekday() + 7 * (weeks - 1))
    out = []
    for w in range(weeks):
        ws = start + timedelta(days=7 * w)
        days = []
        for d in range(7):
            day = ws + timedelta(days=d)
            n = counts.get(day, 0)
            days.append({'date': day, 'n': n, 'level': 0 if n == 0 else 1 if n <= 2 else 2 if n <= 5 else 3,
                         'future': day > today, 'today': day == today})
        out.append({'start': ws, 'days': days})
    return out


def load_school_topics(path):
    try:
        with open(path, encoding='utf-8') as fh:
            data = json.load(fh)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []
