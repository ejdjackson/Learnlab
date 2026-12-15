import json
import os
import re
from datetime import datetime, timedelta, timezone

import pytest

# Force an isolated in-memory SQLite DB before importing app.py
os.environ['DATABASE_URL'] = 'sqlite:///:memory:'
os.environ['SECRET_KEY'] = 'test-secret-key'
os.environ['ALLOW_SIGNUP'] = 'true'
os.environ['SESSION_COOKIE_SECURE'] = 'false'

import app as learnlab  # noqa: E402

CSRF_RE = re.compile(r'name="csrf_token"\s+value="([^"]+)"')


@pytest.fixture
def client():
    learnlab.app.config['TESTING'] = True
    learnlab.ALLOW_SIGNUP = True
    with learnlab.app.app_context():
        learnlab.db.drop_all()
        learnlab.db.create_all()
        with learnlab.app.test_client() as c:
            yield c
        learnlab.db.session.remove()
        learnlab.db.drop_all()


def get_csrf(client, path='/login'):
    r = client.get(path)
    assert r.status_code == 200
    m = CSRF_RE.search(r.get_data(as_text=True))
    assert m, f'No csrf_token found on {path}'
    return m.group(1)


def register_and_login(client, username='alice', password='password123', display_name='Alice'):
    tok = get_csrf(client, '/register')
    r = client.post('/register', data={
        'csrf_token': tok,
        'username': username,
        'display_name': display_name,
        'password': password,
        'password2': password,
    }, follow_redirects=False)
    assert r.status_code == 302
    assert r.headers['Location'] == '/'
    return r


# ---------------------------------------------------------------- auth & CSRF
def test_healthz(client):
    r = client.get('/healthz')
    assert r.status_code == 200
    assert r.data == b'ok'


def test_auth_redirects_when_logged_out(client):
    assert client.get('/').status_code == 302
    assert client.get('/guides/maths').status_code == 302
    assert client.get('/api/progress').status_code == 401


def test_register_login_logout_and_csrf(client):
    # Missing CSRF on register fails with 400
    r = client.post('/register', data={'username': 'bob', 'password': 'password123', 'password2': 'password123'})
    assert r.status_code == 400

    # Valid registration signs user in
    register_and_login(client, 'alice', 'password123', 'Alice')
    home_html = client.get('/').get_data(as_text=True)
    assert 'Hi Alice' in home_html

    # GET /logout is rejected (405) and keeps session alive
    assert client.get('/logout').status_code == 405
    assert client.get('/').status_code == 200

    # POST /logout without CSRF fails (400)
    assert client.post('/logout').status_code == 400

    # POST /logout with valid CSRF signs user out
    m = CSRF_RE.search(home_html)
    assert m
    r = client.post('/logout', data={'csrf_token': m.group(1)})
    assert r.status_code == 200
    assert 'signed out' in r.get_data(as_text=True).lower()
    assert client.get('/').status_code == 302

    # Login without CSRF fails (400)
    assert client.post('/login', data={'username': 'alice', 'password': 'password123'}).status_code == 400

    # Login with valid CSRF succeeds; open redirect is blocked
    tok = get_csrf(client, '/login')
    r = client.post('/login', data={
        'csrf_token': tok,
        'username': 'alice',
        'password': 'password123',
        'next': '//evil.example.com',
    })
    assert r.status_code == 302
    assert r.headers['Location'] == '/'


def test_password_change_requires_csrf(client):
    register_and_login(client)
    assert client.post('/account', data={'current': 'password123', 'new': 'newpass456'}).status_code == 400

    tok = get_csrf(client, '/account')
    r = client.post('/account', data={'csrf_token': tok, 'current': 'password123', 'new': 'newpass456'})
    assert r.status_code == 200
    assert 'Password changed.' in r.get_data(as_text=True)

    # Logout and confirm new password works
    client.post('/logout', data={'csrf_token': tok})
    tok2 = get_csrf(client, '/login')
    r = client.post('/login', data={'csrf_token': tok2, 'username': 'alice', 'password': 'newpass456'})
    assert r.status_code == 302


def test_allow_signup_disabled(client):
    learnlab.ALLOW_SIGNUP = False
    assert client.get('/register').status_code == 404


# ---------------------------------------------------------------- content routing
def test_pages_clean_urls_redirects_and_injection(client):
    register_and_login(client)

    # Guides
    r = client.get('/guides/maths')
    assert r.status_code == 200
    body = r.get_data(as_text=True)
    assert 'window.__LL=' in body
    assert 'll-logout-form' in body
    assert 'id="ll-close"' in body
    assert 'name="csrf_token"' in body
    assert '../01%20Maths/' not in body
    assert r.headers.get('Cache-Control') == 'no-store'

    # PDF overview
    pdf = client.get('/guides/overview.pdf')
    assert pdf.status_code == 200
    assert pdf.mimetype == 'application/pdf'

    # Clean Lab URL (Third Level & Fourth Level SCN 4-01a)
    lab = client.get('/science/signs-and-rates-of-reaction')
    assert lab.status_code == 200
    assert 'window.__LL=' in lab.get_data(as_text=True)

    for slug, code, key in [
        ('interdependence-food-webs-and-adaptation', 'SCN 4-01a', 'biodiv4'),
        ('natural-and-artificial-plant-propagation', 'SCN 4-02a', 'prop4'),
        ('aerobic-respiration', 'SCN 4-02b', 'resp4'),
        ('nitrogen-cycle-and-fertilisers', 'SCN 4-03a', 'nitro4'),
        ('risks-and-benefits-of-energy-sources', 'SCN 4-04a', 'enrisk4'),
        ('fossil-fuels', 'SCN 4-04b', 'fossil4'),
        ('pressure-and-gases', 'SCN 4-05a', 'press4'),
        ('carbon-cycle-and-atmospheric-balance', 'SCN 4-05b', 'carb4'),
        ('telescopes-and-observing-the-universe', 'SCN 4-06a', 'tele4'),
        ('speed-time-graphs', 'SCN 4-07a', 'stgraph4'),
        ('acceleration-and-transport-safety', 'SCN 4-07b', 'safety4'),
        ('electromagnets-and-super-magnets', 'SCN 4-08a', 'emag4'),
        ('density', 'SCN 4-08b', 'dens4'),
        ('resistance', 'SCN 4-09a', 'res4'),
        ('electronic-input-and-output-devices', 'SCN 4-09b', 'elecdev4'),
        ('designing-electronic-systems', 'SCN 4-09c', 'logic4'),
        ('electrochemical-series', 'SCN 4-10a', 'echem4'),
        ('developments-in-chemical-cells', 'SCN 4-10b', 'cells4'),
        ('sound-signals', 'SCN 4-11a', 'sound4'),
        ('electromagnetic-radiation', 'SCN 4-11b', 'emrad4'),
        ('homeostasis', 'SCN 4-12a', 'homeo4'),
        ('learned-behaviour', 'SCN 4-12b', 'behav4'),
        ('cell-division-and-stem-cells', 'SCN 4-13a', 'stem4'),
        ('microorganisms-and-enzymes-in-industry', 'SCN 4-13b', 'biotech4'),
        ('ethics-of-controversial-procedures', 'SCN 4-13c', 'ethics4'),
        ('life-cycles-and-growth', 'SCN 4-14a', 'lifecyc4'),
        ('sexual-and-asexual-reproduction', 'SCN 4-14b', 'repro4'),
        ('dominant-and-recessive-alleles', 'SCN 4-14c', 'alleles4'),
        ('bonding-structure-and-properties', 'SCN 4-15a', 'bond4'),
        ('novel-materials', 'SCN 4-16a', 'novel4'),
        ('conservation-of-mass', 'SCN 4-16b', 'mass4'),
        ('crude-oil-and-hydrocarbons', 'SCN 4-17a', 'crude4'),
        ('environmental-sampling-and-pollution', 'SCN 4-18a', 'pollut4'),
        ('energy-changes-in-reactions', 'SCN 4-19a', 'exoend4'),
        ('metal-reactivity-extraction-and-corrosion', 'SCN 4-19b', 'metals4'),
        ('new-developments-in-science-and-their-impact', 'SCN 4-20a', 'newsci4'),
        ('critical-analysis-of-topical-science', 'SCN 4-20b', 'crit4'),
    ]:
        lab4 = client.get(f'/science/{slug}')
        assert lab4.status_code == 200, slug
        body4 = lab4.get_data(as_text=True)
        assert 'window.__LL=' in body4
        assert code in body4
        assert key in body4

    for slug, code, key in [
        ('significant-figures-tolerance-powers-and-scientific-notation', 'MNU 4-01a', 'maths-4-number'),
        ('fractions-percentages-and-proportion', 'MNU 4-07a', 'maths-4-frac'),
        ('net-income-budgets-credit-and-maths-in-work', 'MNU 4-09a', 'maths-4-money'),
        ('time-zones-speed-surface-area-and-volume', 'MNU 4-10a', 'maths-4-measure'),
        ('gradient-and-straight-lines', 'MTH 4-13b', 'maths-4-lines'),
        ('factorising-equations-and-inequalities', 'MTH 4-14b', 'maths-4-eq'),
        ('circle-angles-similarity-transformations-and-symmetry', 'MTH 4-17a', 'maths-4-shape'),
        ('correlation-averages-charts-and-probability', 'MNU 4-20a', 'maths-4-data'),
    ]:
        mlab = client.get(f'/maths/{slug}')
        assert mlab.status_code == 200, slug
        mbody = mlab.get_data(as_text=True)
        assert 'window.__LL=' in mbody
        assert code in mbody
        assert key in mbody

    # Social Subjects Guide & Modern USA (JFK) Lab
    socg = client.get('/guides/social-subjects')
    assert socg.status_code == 200
    socg_body = socg.get_data(as_text=True)
    assert 'window.__LL=' in socg_body
    assert 'S2 Social Subjects Curriculum Guide' in socg_body
    assert 'SOC 3-01a' in socg_body
    assert 'SOC 4-22a' in socg_body
    assert '../05%20Social%20Subjects/' not in socg_body

    soclab = client.get('/social-subjects/jfk-civil-rights-and-modern-america')
    assert soclab.status_code == 200
    soclab_body = soclab.get_data(as_text=True)
    assert 'window.__LL=' in soclab_body
    assert 'modern-usa-jfk' in soclab_body
    assert 'SOC 3-06a' in soclab_body

    # Modern USA (People & Immigration) Lab, built from the class jotter
    pplab = client.get('/social-subjects/people-immigration-and-life-in-america')
    assert pplab.status_code == 200
    pplab_body = pplab.get_data(as_text=True)
    assert 'window.__LL=' in pplab_body
    assert 'modern-usa-people' in pplab_body
    assert 'SOC 3-03a' in pplab_body
    assert 'modern-usa-people' in socg_body

    # National 5 Maths Guide & first 5 Labs
    n5g = client.get('/guides/n5-maths')
    assert n5g.status_code == 200
    n5g_body = n5g.get_data(as_text=True)
    assert 'window.__LL=' in n5g_body
    assert '../04%20National%205%20Maths/' not in n5g_body

    for slug, code, key in [
        ('surds-indices-and-scientific-notation', 'N5-N1', 'n5-maths-1-surds'),
        ('percentages-and-fractions', 'N5-N4', 'n5-maths-2-pctfrac'),
        ('brackets-factorising-and-completing-the-square', 'N5-A1', 'n5-maths-3-factor'),
        ('algebraic-fractions-and-changing-the-subject', 'N5-A4', 'n5-maths-4-algfrac'),
        ('straight-lines-inequations-and-simultaneous-equations', 'N5-A6', 'n5-maths-5-lines'),
    ]:
        n5lab = client.get(f'/n5-maths/{slug}')
        assert n5lab.status_code == 200, slug
        n5body = n5lab.get_data(as_text=True)
        assert 'window.__LL=' in n5body
        assert code in n5body
        assert key in n5body

    # Old filename link redirects to clean slug
    redir = client.get('/science/SCN%203-19a%20-%20Chemical%20Changes%20-%20Signs%20and%20Rates%20of%20Reaction%20Lab.html')
    assert redir.status_code == 302
    assert redir.headers['Location'] == '/science/signs-and-rates-of-reaction'

    # Path traversal / unknown section rejected
    assert client.get('/science/../app.py').status_code == 404
    assert client.get('/unknown/foo').status_code == 404


# ---------------------------------------------------------------- progress API
def test_progress_upsert_delete_and_limits(client):
    register_and_login(client)
    hdr = {'X-LearnLab': '1'}

    # Missing header rejected
    assert client.post('/api/progress', json={'set': {'a': '1'}}).status_code == 400

    # Insert & read back
    r = client.post('/api/progress', headers=hdr, json={'set': {'k1': '[0,1]', 'k2': '{"a":1}'}})
    assert r.status_code == 200
    assert r.get_json() == {'ok': True, 'keys': 2}
    assert client.get('/api/progress').get_json() == {'k1': '[0,1]', 'k2': '{"a":1}'}

    # Upsert update + idempotent repeat (same value does not bump updated_at)
    with learnlab.app.app_context():
        old_time = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=1)
        row = learnlab.Progress.query.filter_by(key='k1').first()
        row.updated_at = old_time
        learnlab.db.session.commit()

    r = client.post('/api/progress', headers=hdr, json={'set': {'k1': '[0,1]', 'k2': '{"a":2}'}})
    assert r.status_code == 200
    assert client.get('/api/progress').get_json() == {'k1': '[0,1]', 'k2': '{"a":2}'}
    with learnlab.app.app_context():
        assert learnlab.Progress.query.filter_by(key='k1').first().updated_at == old_time

    # Delete
    r = client.post('/api/progress', headers=hdr, json={'del': ['k1']})
    assert r.status_code == 200
    assert r.get_json() == {'ok': True, 'keys': 1}
    assert client.get('/api/progress').get_json() == {'k2': '{"a":2}'}

    # Oversized value rejected (MAX_VALUE = 16 KB)
    big = 'x' * (learnlab.MAX_VALUE + 1)
    client.post('/api/progress', headers=hdr, json={'set': {'huge': big}})
    assert 'huge' not in client.get('/api/progress').get_json()


def test_progress_enforces_max_keys_but_allows_updates(client, monkeypatch):
    monkeypatch.setattr(learnlab, 'MAX_KEYS', 3)
    register_and_login(client)
    hdr = {'X-LearnLab': '1'}

    r = client.post('/api/progress', headers=hdr, json={'set': {'a': '1', 'b': '2', 'c': '3', 'd': '4'}})
    assert r.status_code == 200
    data = client.get('/api/progress').get_json()
    assert len(data) == 3
    assert 'd' not in data

    # Updating an existing key still works even at MAX_KEYS
    r = client.post('/api/progress', headers=hdr, json={'set': {'a': 'updated', 'e': 'ignored'}})
    assert r.status_code == 200
    data = client.get('/api/progress').get_json()
    assert data['a'] == 'updated'
    assert 'e' not in data


def test_last_active_at_is_throttled(client):
    register_and_login(client)
    hdr = {'X-LearnLab': '1'}

    with learnlab.app.app_context():
        u = learnlab.User.query.filter_by(username='alice').first()
        recent = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=2)
        u.last_active_at = recent
        learnlab.db.session.commit()

    # Within 15-minute window: last_active_at should NOT change
    client.post('/api/progress', headers=hdr, json={'set': {'k': '1'}})
    with learnlab.app.app_context():
        u = learnlab.User.query.filter_by(username='alice').first()
        assert u.last_active_at == recent

        # Make it stale (> 15 minutes)
        stale = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=20)
        u.last_active_at = stale
        learnlab.db.session.commit()

    # Now it SHOULD update
    client.post('/api/progress', headers=hdr, json={'set': {'k': '2'}})
    with learnlab.app.app_context():
        u = learnlab.User.query.filter_by(username='alice').first()
        assert u.last_active_at > stale


# ---------------------------------------------------------------- homepage progress
def test_homepage_maths_and_science_progress_and_recent(client):
    register_and_login(client)
    hdr = {'X-LearnLab': '1'}

    # Look up one Science Lab's actual first correct cloze answer from the guide metadata
    sci_meta = learnlab.guide_metadata('science')
    rates_meta = sci_meta['SCN 3-19a - Chemical Changes - Signs and Rates of Reaction Lab.html']
    first_ans = rates_meta['a'][0]

    # Save Maths progress (-check, -prac, -mast), Science progress (-check, -known, -cloze),
    # and quick-check-only progress on another Maths Lab (ll-pq:...)
    client.post('/api/progress', headers=hdr, json={'set': {
        'maths-algebra-check': json.dumps([0, 1, 2]),
        'maths-algebra-prac': json.dumps({'sec': ['s1', 's2', 's3']}),
        'maths-algebra-mast': json.dumps({'best': 85}),
        'n5-maths-1-surds-check': json.dumps([0, 1, 2, 3]),
        'n5-maths-1-surds-prac': json.dumps({'sec': ['N5-N1#0', 'N5-N1#1']}),
        'n5-maths-1-surds-mast': json.dumps({'best': 90}),
        'rates-check': json.dumps([0, 1]),
        'rates-known': json.dumps([0, 1, 2, 3]),
        'rates-cloze': json.dumps({'0': first_ans, '1': '__wrong__'}),
        'll-pq:maths/rounding-and-estimating': json.dumps({'v': {'q1': '42'}, 'marked': 1}),
    }})

    html = client.get('/').get_data(as_text=True)

    # Maths Lab renders ticked/total, practice/total, and mastery % (NOT flashcards/gaps)
    maths_meta = learnlab.guide_metadata('maths')[
        'MTH 3-13a, 3-14a, 3-15a, 3-15b - Algebra - Sequences, Expressions and Equations Lab.html'
    ]
    assert f"✓ 3/{maths_meta['nc']} ticked" in html
    assert f"🧮 3/{maths_meta['np']} practice" in html
    assert "🏆 85% mastery" in html

    # National 5 Maths Lab renders Maths-style progress on homepage
    assert "✓ 4/8 ticked" in html
    assert "🧮 2/12 practice" in html
    assert "🏆 90% mastery" in html

    # Science Lab renders ticked/total, known/total, and correct test/total
    assert f"✓ 2/{rates_meta['nc']} ticked" in html
    assert f"🃏 4/{rates_meta['nf']} known" in html
    assert f"✏️ 1/{len(rates_meta['a'])} test" in html

    # Lab with only ll-pq activity still counts as started (listed with a strip, not folded away)
    started_part = html.split('not started</summary>')[0]
    assert 'Rounding and Estimating' in started_part



# ---------------------------------------------------------------- section strips + activity
def test_homepage_section_strips(client):
    register_and_login(client)
    hdr = {'X-LearnLab': '1'}
    client.post('/api/progress', headers=hdr, json={'set': {
        # Section 1 of the Rates Lab fully passed, section 4 half, section 2 intro only
        'rates-secican': json.dumps({'s0a': 1, 's0b': 1, 's3a': 1}),
        'rates-intro': json.dumps({'s1b0': 'heat'}),
        'rates-testdone': 'true',
    }})
    html = client.get('/').get_data(as_text=True)
    assert 'class="tabs"' in html and 'href="/activity"' in html
    # one block per section, plus Test / Cards / I can
    strip = html.split('Signs and Rates of Reaction')[1].split('</div>\n  </div>')[0]
    blocks = re.findall(r'class="blk ([dp]?)" style="--f:(\d+)%" href="([^"]+)"[^>]*>([^<]+)<', strip)
    labels = [b[3] for b in blocks]
    assert labels == ['S1', 'S2', 'S3', 'S4', 'S5', 'Test', 'Cards', 'I can']
    cls = dict((b[3], b[0]) for b in blocks)
    assert cls['S1'] == 'd' and cls['S2'] == 'p' and cls['S3'] == '' and cls['S4'] == 'p' and cls['Test'] == 'd'
    assert blocks[0][2].endswith('#signs')
    # Labs not started are folded into a summary per subject
    assert 'not started</summary>' in html


def test_activity_log_and_view(client):
    register_and_login(client)
    hdr = {'X-LearnLab': '1'}
    client.post('/api/progress', headers=hdr, json={'set': {'rates-secican': json.dumps({'s0a': 1})}})
    client.post('/api/progress', headers=hdr, json={'set': {'rates-secican': json.dumps({'s0a': 1, 's0b': 1}),
                                                            'rates-fcstate': json.dumps({'x': 1})}})
    # unchanged value: no new activity row
    client.post('/api/progress', headers=hdr, json={'set': {'rates-secican': json.dumps({'s0a': 1, 's0b': 1})}})
    with learnlab.app.app_context():
        acts = learnlab.Activity.query.order_by(learnlab.Activity.id).all()
        assert [a.key for a in acts] == ['rates-secican', 'rates-secican']   # fcstate is not tracked
        assert acts[0].old_value is None and acts[1].old_value == json.dumps({'s0a': 1})
    html = client.get('/activity').get_data(as_text=True)
    assert 'Last 8 weeks' in html
    assert 'Signs and Rates of Reaction' in html
    assert 'Section 1 done' in html
    assert 'Section 1: 1 &#34;I can&#34; check passed' in html or 'Section 1: 1 "I can" check passed' in html
    assert 'class="lv1 today"' in html or 'lv1 today' in html
    # school topics list links the taught topic to its Labs
    assert 'Chemical reactions and rates' in html


def test_activity_requires_login(client):
    r = client.get('/activity')
    assert r.status_code == 302


def test_side_menu_on_app_and_lab_pages(client):
    # no menu before signing in
    assert 'll-nav' not in client.get('/login').get_data(as_text=True)
    register_and_login(client)
    home = client.get('/').get_data(as_text=True)
    assert '<html lang="en-GB" class="ll-has-nav">' in home
    assert 'id="ll-nav"' in home and '/static/nav.js' in home
    assert re.search(r'href="/" title="Home" aria-current="page"', home)
    for s in ('maths', 'science', 'social-subjects', 'n5-maths'):
        assert f'href="/guides/{s}"' in home
    act = client.get('/activity').get_data(as_text=True)
    assert 'href="/activity" title="Activity" aria-current="page"' in act
    # injected into Labs and guides, with the subject highlighted
    lab = client.get('/science/signs-and-rates-of-reaction').get_data(as_text=True)
    assert lab.count('id="ll-nav"') == 1 and '/static/nav.css' in lab
    assert re.search(r'<html[^>]*class="[^"]*ll-has-nav', lab)
    assert lab.index('id="ll-nav"') < lab.lower().rindex('</body>')
    # hierarchy: Science open, its area open, the Lab open with the Lab's own sections
    assert re.search(r'<details class="ll-tree ll-subj" data-key="science" open>', lab)
    assert not re.search(r'data-key="maths" open', lab)
    assert re.search(r'data-key="science-chemical-changes" open>', lab)
    assert re.search(r'<summary class="ll-branch ll-leaf" aria-current="page"[^>]*>.*?Signs and Rates of Reaction', lab, re.S)
    assert '<a class="ll-leaf ll-sec" href="#' in lab
    assert 'href="/science/' in lab and 'href="/maths/' in lab   # other Labs listed as links
    guide = client.get('/guides/maths').get_data(as_text=True)
    assert 'href="/guides/maths" aria-current="page">Curriculum guide' in guide
    assert 'data-key="maths" open>' in guide and 'll-sec' not in guide
    # collapsed state comes from the cookie, so there is no flash on load
    client.set_cookie('ll_nav', 'min')
    assert 'class="ll-has-nav ll-nav-min"' in client.get('/').get_data(as_text=True)
    assert re.search(r'<html[^>]*ll-nav-min', client.get('/science/signs-and-rates-of-reaction').get_data(as_text=True))


# ---------------------------------------------------------------- subject progress pages
def test_subject_progress_pages(client):
    register_and_login(client)
    hdr = {'X-LearnLab': '1'}
    client.post('/api/progress', headers=hdr, json={'set': {'rates-secican': json.dumps({'s0a': 1, 's0b': 1})}})
    for section in ('maths', 'science', 'n5-maths', 'social-subjects'):
        r = client.get(f'/progress/{section}')
        assert r.status_code == 200, section
        html = r.get_data(as_text=True)
        assert 'Go To Lab' in html and 'class="strip"' in html
        assert f'href="/progress/{section}" aria-current="page"' in html   # side menu marks it
    html = client.get('/progress/science').get_data(as_text=True)
    assert html.count('class="lab-row') == len(learnlab.list_labs('science'))   # every Lab, started or not
    assert 'Last worked on' in html and 'Not started' in html
    assert client.get('/progress/nope').status_code == 404


def test_guides_link_to_progress_and_say_go_to_lab(client):
    register_and_login(client)
    for slug, section in (('maths', 'maths'), ('science', 'science'), ('n5-maths', 'n5-maths'),
                          ('social-subjects', 'social-subjects')):
        html = client.get(f'/guides/{slug}').get_data(as_text=True)
        assert 'Open Lab' not in html, slug
        assert f'href="/progress/{section}"' in html, slug
        assert 'id="lpTot"' in html   # hidden stand-in the guide script still writes to
