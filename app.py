"""Learn Lab: a small Flask app that serves the S2 curriculum guides and topic Labs
behind a login, and saves every learner's progress to the database.

Same stack as CMP: Flask + Flask-SQLAlchemy + Postgres (psycopg 3) + Flask-Migrate,
werkzeug password hashing, cookie sessions, Docker Compose locally, gunicorn in production.

The guide and Lab pages live in content/ (copies taken from the S2 folder) and are
served unchanged;, as each page is served, two things are injected:
  * the learner's saved progress, written into localStorage before the page's own
    scripts run, so the Lab (and the guide's donuts) show it straight away;
  * /static/sync.js, which watches localStorage writes and quick-check answers and
    sends them back to /api/progress.
"""
import hmac
import json
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps
from urllib.parse import quote

from dotenv import load_dotenv
from flask import (Flask, abort, flash, jsonify, redirect, render_template, request,
                   send_file, session, url_for)
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.sql import func
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import safe_join

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY') or 'dev-only-change-me'
db_url = os.getenv('DATABASE_URL', 'sqlite:///learnlab-dev.db')
if db_url.startswith('postgres://'):
    db_url = 'postgresql://' + db_url[len('postgres://'):]
if db_url.startswith('postgresql://'):
    db_url = 'postgresql+psycopg://' + db_url[len('postgresql://'):]
app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'pool_pre_ping': True}
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SECURE'] = os.getenv('SESSION_COOKIE_SECURE', 'false').lower() == 'true'
app.config['PERMANENT_SESSION_LIFETIME'] = 60 * 60 * 24 * 60  # stay signed in for 60 days

CONTENT_DIR = os.path.abspath(os.getenv('CONTENT_DIR') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'content'))
ALLOW_SIGNUP = os.getenv('ALLOW_SIGNUP', 'true').lower() == 'true'
SERVE_EXT = {'.html', '.pdf', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.css', '.js'}

db = SQLAlchemy(app)
migrate = Migrate(app, db)


# ---------------------------------------------------------------- models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    display_name = db.Column(db.String(100))
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, server_default=func.now())
    last_active_at = db.Column(db.DateTime)


class Progress(db.Model):
    """One row per localStorage key a Lab or guide writes (e.g. 'rates-check')."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False, index=True)
    key = db.Column(db.String(200), nullable=False)
    value = db.Column(db.Text, nullable=False)
    updated_at = db.Column(db.DateTime, server_default=func.now(), onupdate=func.now())
    __table_args__ = (db.UniqueConstraint('user_id', 'key', name='uq_progress_user_key'),)


# ---------------------------------------------------------------- helpers
def current_user():
    uid = session.get('uid')
    return db.session.get(User, uid) if uid else None


def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if not current_user():
            if request.path.startswith('/api/'):
                return jsonify(error='not signed in'), 401
            return redirect(url_for('login', next=request.full_path.rstrip('?')))
        return view(*a, **kw)
    return wrapped


def safe_next(target):
    return target if target and target.startswith('/') and not target.startswith('//') else url_for('home')


def csrf_token():
    tok = session.get('_csrf')
    if not tok:
        tok = secrets.token_urlsafe(32)
        session['_csrf'] = tok
    return tok


def check_csrf():
    expected = session.get('_csrf')
    sent = request.form.get('csrf_token', '')
    if not expected or not sent or not hmac.compare_digest(expected, sent):
        abort(400)


app.jinja_env.globals['csrf_token'] = csrf_token


# Clean URLs. Each section maps to a folder in content/ (kept with the same names as the
# S2 folder, so copying a new Lab across is a plain file copy):
#   /guides/maths   /guides/science   /guides/overview.pdf
#   /maths/<topic-slug>   /science/<topic-slug>   /more/<slug>
SECTIONS = {
    'guides': '00 Curriculum & Syllabus',
    'maths': '01 Maths',
    'science': '03 Science',
    'n5-maths': '04 National 5 Maths',
    'social-subjects': '05 Social Subjects',
    'more': '',
}
FIXED_SLUGS = {
    'S2 Mathematics Curriculum Guide.html': 'maths',
    'S2 Science Curriculum Guide.html': 'science',
    'National 5 Mathematics Curriculum Guide.html': 'n5-maths',
    'S2 Social Subjects Curriculum Guide.html': 'social-subjects',
    'S2 Curriculum Overview.pdf': 'overview.pdf',
}
SUBJECTS = [
    # (section, label, emoji, guide slug, guide_title)
    ('maths', 'Maths', '📐', 'maths', 'S2/S3 Maths curriculum guide'),
    ('science', 'Science', '🧪', 'science', 'S2/S3 Science curriculum guide'),
    ('social-subjects', 'Social Subjects', '🌍', 'social-subjects', 'S2/S3 Social Subjects curriculum guide'),
    ('n5-maths', 'National 5 Maths', '🎓', 'n5-maths', 'National 5 Maths curriculum guide'),
]
KEY_RE = re.compile(r'const PAGE\s*=\s*\{"key":\s*"([^"]+)"')
GUIDE_LABS_RE = re.compile(r'var LABS=(\[.*?\]);')
CODED_LAB = re.compile(r'^(?:MNU |MTH |SCN |SOC |N5-[A-Z]\d+[ ,]).+ Lab\.html$')
_key_cache = {}
_index_cache = {}
_guide_meta_cache = {}


def slugify(name):
    if name in FIXED_SLUGS:
        return FIXED_SLUGS[name]
    base = re.sub(r' Lab$', '', name[:-5])
    if CODED_LAB.match(name):
        base = base.split(' - ')[-1]          # topic only: "signs-and-rates-of-reaction"
    base = base.replace('&', ' and ').replace("'", '')
    return re.sub(r'[^a-z0-9]+', '-', base.lower()).strip('-')


def section_index(section):
    """{slug: filename} and {filename: slug} for one section, cached until the folder changes."""
    d = os.path.join(CONTENT_DIR, SECTIONS[section])
    try:
        st = os.stat(d).st_mtime
    except OSError:
        return {}, {}
    hit = _index_cache.get(section)
    if hit and hit[0] == st:
        return hit[1], hit[2]
    by_slug, by_file = {}, {}
    for n in sorted(os.listdir(d)):
        if n.startswith('.') or not os.path.isfile(os.path.join(d, n)):
            continue
        if os.path.splitext(n)[1].lower() not in SERVE_EXT:
            continue
        if section == 'more' and not n.endswith('.html'):
            continue
        sl = slugify(n)
        if sl in by_slug:                     # clash: fall back to the full file name
            sl = re.sub(r'[^a-z0-9]+', '-', n[:-5].lower()).strip('-')
        by_slug[sl], by_file[n] = n, sl
    _index_cache[section] = (st, by_slug, by_file)
    return by_slug, by_file


def page_url(section, filename):
    return f'/{section}/{section_index(section)[1].get(filename, quote(filename))}'


def page_key(path):
    st = os.stat(path).st_mtime
    hit = _key_cache.get(path)
    if hit and hit[0] == st:
        return hit[1]
    with open(path, encoding='utf-8', errors='ignore') as fh:
        m = KEY_RE.search(fh.read())
    _key_cache[path] = (st, m.group(1) if m else None)
    return _key_cache[path][1]


def guide_metadata(guide_slug):
    """Return {lab_filename: metadata_dict} from a curriculum guide's embedded LABS JSON."""
    by_slug, _ = section_index('guides')
    filename = by_slug.get(guide_slug)
    if not filename:
        return {}
    path = os.path.join(CONTENT_DIR, SECTIONS['guides'], filename)
    try:
        st = os.stat(path).st_mtime
    except OSError:
        return {}
    hit = _guide_meta_cache.get(path)
    if hit and hit[0] == st:
        return hit[1]
    meta = {}
    with open(path, encoding='utf-8', errors='ignore') as fh:
        m = GUIDE_LABS_RE.search(fh.read())
    if m:
        try:
            for item in json.loads(m.group(1)):
                if isinstance(item, dict) and item.get('f'):
                    meta[item['f']] = item
        except ValueError:
            pass
    _guide_meta_cache[path] = (st, meta)
    return meta


def parse_json(v, default):
    try:
        x = json.loads(v)
    except Exception:
        return default
    return x if isinstance(x, type(default)) else default


def count_indices(v, limit=0):
    items = parse_json(v, [])
    if limit > 0:
        return len({i for i in items if isinstance(i, int) and not isinstance(i, bool) and 0 <= i < limit})
    return len(items)


def list_labs(section):
    d = os.path.join(CONTENT_DIR, SECTIONS[section])
    out = []
    if not os.path.isdir(d):
        return out
    for name in sorted(os.listdir(d)):
        if not CODED_LAB.match(name):
            continue
        codes, _, rest = name[:-len(' Lab.html')].partition(' - ')
        area, _, topic = rest.partition(' - ')
        out.append({'file': name, 'codes': codes, 'area': area, 'topic': topic or area,
                    'url': page_url(section, name), 'key': page_key(os.path.join(d, name))})
    return out


# ---------------------------------------------------------------- auth
@app.route('/register', methods=['GET', 'POST'])
def register():
    if not ALLOW_SIGNUP:
        abort(404)
    if request.method == 'POST':
        check_csrf()
        username = request.form.get('username', '').strip().lower()
        name = request.form.get('display_name', '').strip()[:100]
        pw = request.form.get('password', '')
        if not re.fullmatch(r'[a-z0-9_.-]{3,40}', username):
            flash('Usernames are 3 to 40 letters, numbers, dots, dashes or underscores.')
        elif len(pw) < 6:
            flash('Passwords need at least 6 characters.')
        elif pw != request.form.get('password2', ''):
            flash('The two passwords do not match.')
        elif User.query.filter_by(username=username).first():
            flash('That username is taken. Try another.')
        else:
            u = User(username=username, display_name=name or username,
                     password_hash=generate_password_hash(pw))
            db.session.add(u)
            db.session.commit()
            session.clear()
            session.permanent = True
            session['uid'] = u.id
            csrf_token()
            return redirect(url_for('home'))
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    nxt = request.values.get('next', '')
    if request.method == 'POST':
        check_csrf()
        u = User.query.filter_by(username=request.form.get('username', '').strip().lower()).first()
        if u and check_password_hash(u.password_hash, request.form.get('password', '')):
            session.clear()
            session.permanent = True
            session['uid'] = u.id
            csrf_token()
            u.last_active_at = datetime.now(timezone.utc).replace(tzinfo=None)
            db.session.commit()
            return redirect(safe_next(nxt))
        flash('Wrong username or password.')
    return render_template('login.html', next=nxt, allow_signup=ALLOW_SIGNUP)


@app.route('/logout', methods=['POST'])
def logout():
    check_csrf()
    session.clear()
    return render_template('logged_out.html')


@app.route('/account', methods=['GET', 'POST'])
@login_required
def account():
    u = current_user()
    if request.method == 'POST':
        check_csrf()
        if not check_password_hash(u.password_hash, request.form.get('current', '')):
            flash('Your current password is not right.')
        elif len(request.form.get('new', '')) < 6:
            flash('New passwords need at least 6 characters.')
        else:
            u.password_hash = generate_password_hash(request.form['new'])
            db.session.commit()
            flash('Password changed.')
    return render_template('account.html', user=u)


# ---------------------------------------------------------------- pages
@app.route('/')
@login_required
def home():
    u = current_user()
    rows = {p.key: p for p in Progress.query.filter_by(user_id=u.id).all()}
    subjects = []
    for section, label, emoji, guide, guide_title in SUBJECTS:
        meta_by_file = guide_metadata(guide)
        labs = list_labs(section)
        if section == 'n5-maths' and meta_by_file:
            order = {fn: idx for idx, fn in enumerate(meta_by_file)}
            labs.sort(key=lambda L: (order.get(L['file'], 999), L['file']))
        for L in labs:
            k = L['key']
            meta = meta_by_file.get(L['file'], {})
            L['section'] = section
            nc = int(meta.get('nc') or 0)
            L['ticked'] = count_indices(rows[k + '-check'].value, nc) if k and k + '-check' in rows else 0
            L['ticked_total'] = nc
            if section in ('maths', 'n5-maths'):
                np_ = int(meta.get('np') or 0)
                prac = parse_json(rows[k + '-prac'].value, {}) if k and k + '-prac' in rows else {}
                prac_sec = prac.get('sec') if isinstance(prac.get('sec'), list) else []
                L['prac'] = min(len(prac_sec), np_) if np_ > 0 else len(prac_sec)
                L['prac_total'] = np_
                mast = parse_json(rows[k + '-mast'].value, {}) if k and k + '-mast' in rows else {}
                try:
                    best = float(mast.get('best') or 0)
                except (TypeError, ValueError):
                    best = 0.0
                L['mast'] = min(100, max(0, round(best)))
            else:
                nf = int(meta.get('nf') or 0)
                L['known'] = count_indices(rows[k + '-known'].value, nf) if k and k + '-known' in rows else 0
                L['known_total'] = nf
                answers = meta.get('a') if isinstance(meta.get('a'), list) else []
                cloze = parse_json(rows[k + '-cloze'].value, {}) if k and k + '-cloze' in rows else {}
                if answers:
                    L['gaps'] = sum(1 for i, ans in enumerate(answers) if cloze.get(str(i)) == ans)
                    L['gaps_total'] = len(answers)
                else:
                    L['gaps'] = len(cloze)
                    L['gaps_total'] = 0
            page_id = L['url'].lstrip('/')
            extra_keys = (f'll-quiz:{page_id}', f'll-pq:{page_id}')
            stamps = [p.updated_at for kk, p in rows.items()
                      if p.updated_at and ((k and kk.startswith(k + '-')) or kk in extra_keys)]
            L['last'] = max(stamps) if stamps else None
        started = [L for L in labs if L['last']]
        subjects.append({'section': section, 'label': label, 'emoji': emoji, 'labs': labs,
                         'started': len(started), 'guide_url': f'/guides/{guide}',
                         'guide_title': guide_title})
    recent = sorted((L for s in subjects for L in s['labs'] if L['last']), key=lambda L: L['last'], reverse=True)[:4]
    extras = [(f[:-5], f'/more/{sl}') for sl, f in section_index('more')[0].items()]
    return render_template('home.html', user=u, subjects=subjects, recent=recent, extras=extras,
                           overview_url='/guides/overview.pdf')


INJECT_HEAD = '<link rel="stylesheet" href="/static/inject.css?v=5"><script>window.__LL={data};</script><script src="/static/sync.js?v=3"></script>'
INJECT_BAR = ('<div id="ll-bar" role="navigation"><a href="/">🏠 Learn Lab</a>'
              '<span id="ll-status">Signed in as <b>{name}</b> · progress saves automatically</span>'
              '<form class="ll-logout-form" method="post" action="/logout">'
              '<input type="hidden" name="csrf_token" value="{csrf}">'
              '<button type="submit" class="ll-logout">Sign out</button></form>'
              '<button type="button" id="ll-close" class="ll-close" aria-label="Hide signed-in bar" title="Hide until needed">×</button></div>')


# Links inside the copied pages still use the S2 folder layout; point them at the clean URLs.
LINK_REWRITES = [
    ('../01%20Maths/', '/maths/'),
    ('../03%20Science/', '/science/'),
    ('../04%20National%205%20Maths/', '/n5-maths/'),
    ('../05%20Social%20Subjects/', '/social-subjects/'),
]


@app.route('/<section>/<path:name>')
@login_required
def page(section, name):
    if section not in SECTIONS or '/' in name:
        abort(404)
    by_slug, by_file = section_index(section)
    if name not in by_slug:
        if name in by_file:                   # old-style file-name link from inside a page
            return redirect(f'/{section}/{by_file[name]}')
        abort(404)
    path = safe_join(CONTENT_DIR, SECTIONS[section], by_slug[name]) if SECTIONS[section] else safe_join(CONTENT_DIR, by_slug[name])
    if not path or not os.path.isfile(path):
        abort(404)
    if not path.endswith('.html'):
        return send_file(path)
    u = current_user()
    html = open(path, encoding='utf-8', errors='replace').read()
    for old, new in LINK_REWRITES:
        html = html.replace(old, new)
    data = {'user': u.id, 'page': f'{section}/{name}',
            'progress': {p.key: p.value for p in Progress.query.filter_by(user_id=u.id).all()}}
    blob = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    head = INJECT_HEAD.replace('{data}', blob)
    m = re.search(r'<head[^>]*>', html, re.I)
    html = html[:m.end()] + head + html[m.end():] if m else head + html
    name_ = (u.display_name or u.username).replace('<', '&lt;')
    bar = INJECT_BAR.replace('{name}', name_).replace('{csrf}', csrf_token())
    i = html.lower().rfind('</body>')
    html = html[:i] + bar + html[i:] if i >= 0 else html + bar
    resp = app.response_class(html, mimetype='text/html')
    resp.headers['Cache-Control'] = 'no-store'
    return resp


# ---------------------------------------------------------------- progress API
MAX_VALUE = 16 * 1024
MAX_KEYS = 2000
ACTIVE_UPDATE_INTERVAL = timedelta(minutes=15)


def _upsert_progress(user_id, items, now):
    """Atomic batch upsert using native ON CONFLICT on Postgres and SQLite."""
    if not items:
        return
    dialect = db.engine.dialect.name
    rows = [{'user_id': user_id, 'key': k, 'value': v, 'updated_at': now} for k, v in items.items()]
    if dialect == 'postgresql':
        stmt = postgresql.insert(Progress).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=['user_id', 'key'],
            set_={'value': stmt.excluded.value, 'updated_at': now},
            where=Progress.value != stmt.excluded.value,
        )
        db.session.execute(stmt)
    elif dialect == 'sqlite':
        stmt = sqlite.insert(Progress).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=['user_id', 'key'],
            set_={'value': stmt.excluded.value, 'updated_at': now},
            where=Progress.value != stmt.excluded.value,
        )
        db.session.execute(stmt)
    else:
        existing = {p.key: p for p in Progress.query.filter(
            Progress.user_id == user_id, Progress.key.in_(list(items))
        ).all()}
        for k, v in items.items():
            if k in existing:
                if existing[k].value != v:
                    existing[k].value = v
                    existing[k].updated_at = now
            else:
                db.session.add(Progress(user_id=user_id, key=k, value=v, updated_at=now))


@app.route('/api/progress', methods=['GET'])
@login_required
def get_progress():
    u = current_user()
    return jsonify({p.key: p.value for p in Progress.query.filter_by(user_id=u.id).all()})


@app.route('/api/progress', methods=['POST'])
@login_required
def save_progress():
    # JSON body + custom header: a cross-site form cannot send either without a CORS preflight.
    if request.headers.get('X-LearnLab') != '1' or not request.is_json:
        abort(400)
    u = current_user()
    body = request.get_json(silent=True) or {}
    sets = body.get('set') or {}
    dels = body.get('del') or []
    if not isinstance(sets, dict) or not isinstance(dels, list):
        abort(400)

    valid_dels = {k for k in dels if isinstance(k, str) and 0 < len(k) <= 200}
    valid_sets = {
        k: v for k, v in sets.items()
        if isinstance(k, str) and isinstance(v, str)
        and 0 < len(k) <= 200 and len(v) <= MAX_VALUE
        and k not in valid_dels
    }

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    if valid_dels:
        Progress.query.filter(
            Progress.user_id == u.id, Progress.key.in_(valid_dels)
        ).delete(synchronize_session=False)

    if valid_sets:
        current_total = db.session.query(func.count(Progress.id)).filter_by(user_id=u.id).scalar() or 0
        existing_keys = {
            row[0] for row in db.session.query(Progress.key).filter(
                Progress.user_id == u.id, Progress.key.in_(list(valid_sets))
            ).all()
        }
        slots_left = max(0, MAX_KEYS - current_total)
        to_upsert = {}
        for k, v in valid_sets.items():
            if k in existing_keys:
                to_upsert[k] = v
            elif slots_left > 0:
                to_upsert[k] = v
                slots_left -= 1
        _upsert_progress(u.id, to_upsert, now)

    if not u.last_active_at or (now - u.last_active_at) >= ACTIVE_UPDATE_INTERVAL:
        u.last_active_at = now
    db.session.commit()

    total_keys = db.session.query(func.count(Progress.id)).filter_by(user_id=u.id).scalar() or 0
    return jsonify(ok=True, keys=total_keys)


@app.route('/healthz')
def healthz():
    return 'ok'


@app.cli.command('create-tables')
def create_tables():
    """Create tables without migrations (handy for a quick local SQLite run)."""
    db.create_all()
    print('Tables created.')


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.getenv('PORT', 5002)), debug=os.getenv('APP_ENV') == 'development')
