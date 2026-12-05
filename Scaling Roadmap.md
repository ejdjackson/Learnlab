# Learn Lab — Scaling & Architecture Roadmap

A practical guide to scaling **Learn Lab** from a small group to **100,000+ users**, including what to upgrade, **when** to upgrade, and the pros and cons of staying simple versus re-architecting early.

---

## Executive Summary: Should You Upgrade Below 1,000 Users?

**No — for under 1,000 users, keeping the current architecture is genuinely better.**

The core stack (**Flask + Postgres + Gunicorn**) is already capable of reaching 100,000 users without a rewrite. The current single-container, server-injected design has huge practical advantages while the user base is small:

- **Zero changes to the 48 HTML pages:** Because [app.py](app.py) injects `window.__LL` into `<head>` before each Lab's scripts run, the existing Labs read `localStorage` synchronously on page load with zero flicker and no modifications to the Lab builder.
- **Fast content updates:** Adding or updating a Lab is a plain file copy into `content/` plus `python3 tools/strip_file_saving.py`.
- **Minimal ops & cost:** One web service + one Postgres database (~£15–£30/month on Render/Fly/Railway). No Redis, no PgBouncer, no CDN cache invalidation, and ~390 lines of easy-to-debug Python.

Upgrading early to a 100k-scale architecture (CDN + client-side hydration, PgBouncer, Redis, multi-replica orchestration, JSONB migrations) adds operational overhead, slows down feature development, and introduces subtle sync/caching bugs **before you have the traffic to benefit from it**.

The smart strategy is:
1. Apply a small set of **"Do Now" hygiene fixes** (safe at any scale, zero extra infrastructure).
2. Keep the current simple architecture through **1,000 users**.
3. Trigger each infrastructure upgrade only when you approach the user counts or **operational metrics** listed below.

> **Important note on user counts vs. concurrency:** Registered user count alone rarely breaks an app—**concurrent spikes** do. For a school study tool (Scottish S2 Maths & Science), 1,000 home learners studying spread out over the week is trivial load, whereas 1,000 pupils all logging in at **09:00 Monday morning** is a sharp burst. Use both user counts *and* the operational triggers below.

---

## Quick Decision Matrix by User Base

| Stage | Registered Users | Typical Peak Concurrency | Recommended Architecture | Rough Infra Cost |
| :--- | :--- | :--- | :--- | :--- |
| **Tier 0** | **< 100** | 1–15 | Current setup + "Do Now" code hygiene fixes | £0–£15 / mo |
| **Tier 1** | **100 – 1,000** | 15–100 | Keep current architecture; tune Gunicorn, add gzip, rate limiting, password reset/SSO, monitoring | £15–£40 / mo |
| **Tier 2** | **1,000 – 10,000** | 100–500 | Multiple web replicas, PgBouncer, Redis (rate limits), in-memory HTML cache, scoped Lab progress injection, separate migration step | £60–£180 / mo |
| **Tier 3** | **10,000 – 100,000+** | 500–3,000+ | CDN for static Lab HTML + async client/edge hydration, `JSONB` per-lab progress schema, autoscaling web tier, managed HA Postgres | £250–£700 / mo |

---

## Keeping It Simple (< 1,000 Users) vs. Upgrading Early: Pros & Cons

| Dimension | Keeping Current Setup (< 1,000 users) | Upgrading Early to 100k Architecture |
| :--- | :--- | :--- |
| **Development speed** | **Pro:** Tiny codebase (`app.py` + `sync.js`). New features ship in hours. | **Con:** Every feature must account for caching, multi-replica state, and async hydration. |
| **Lab page compatibility** | **Pro:** `<head>` injection populates `localStorage` *before* Lab scripts run, so all 44 Labs and 2 Guides work untouched. | **Con:** Moving HTML to a CDN forces async progress loading, which means either editing the Lab kit to wait for progress before rendering, re-running render hooks, or adding a Cloudflare Worker. |
| **Operational burden** | **Pro:** 2 moving parts (web + Postgres). Easy to run identically in local Docker Compose. | **Con:** 5+ moving parts (CDN, load balancer, multiple web containers, Redis, PgBouncer, Postgres, separate release jobs). |
| **Page load UX** | **Pro:** Instant progress display on first paint (no "empty checklist then pop-in"). | **Con (if client-fetched):** Brief loading state or pop-in unless handled carefully.<br>**Pro (at scale):** Much faster static asset delivery globally via CDN. |
| **Hosting cost** | **Pro:** ~£15–£30/month. | **Con:** £100–£500+/month well before revenue or usage justifies it. |
| **Failure modes** | **Con:** Single container can stall during a sudden login burst (`-w 2`); uncached ~92 KB pages burn app CPU/egress once traffic climbs. | **Pro:** Absorbs school-bell login spikes, DDoS/bot bursts, and tens of millions of progress rows smoothly. |

---

## Tier 0: "Do Now" Fixes (Any Scale, Even < 100 Users)

These are **code-only improvements**—no new servers, no added complexity—that fix real bugs and eliminate the nastiest failure modes before anyone hits them.

### 1. Replace `SELECT`-all with Postgres `ON CONFLICT` upserts in `/api/progress`
- **Current code:** [app.py](app.py) (`save_progress`) loads every `Progress` row for the user into Python (`Progress.query.filter_by(user_id=u.id).all()`), loops over them, and updates `user.last_active_at` on every single 800 ms debounced save.
- **Problem:** Two open tabs saving a new key simultaneously can race on `uq_progress_user_key` and trigger a 500 `IntegrityError`. It also does unnecessary read/write work on every tick.
- **Upgrade:** Use SQLAlchemy's `postgresql.insert(...).on_conflict_do_update(...)` (with a clean SQLite fallback if needed locally), delete removed keys with a targeted `DELETE ... WHERE user_id = :uid AND key IN (...)`, and only update `user.last_active_at` on login or if >15 minutes stale.
- **Pros:** Eliminates race conditions, cuts DB I/O dramatically, zero extra infrastructure.
- **Cons:** Slightly more verbose SQLAlchemy code than the current 15-line loop (~25 lines).

### 2. Tighten progress key/value caps
- **Current code:** `MAX_KEYS = 5000` and `MAX_VALUE = 256 * 1024` allows up to **~1.28 GB per account**.
- **Upgrade:** Lower to realistic ceilings (e.g., `MAX_KEYS = 500`, `MAX_VALUE = 16 * 1024`) — a real learner across all 44 Labs uses ~200 keys of a few hundred bytes each.
- **Pros:** Prevents accidental infinite loops or malicious accounts from filling your database disk.
- **Cons:** None, as long as limits stay comfortably above actual Lab/Guide usage (verify largest real key first).

### 3. Fix Maths homepage progress & activity tracking
- **Current code:** `home()` and [templates/home.html](templates/home.html) count `-known` and `-cloze` for all subjects, but Maths Labs store `-prac` and `-mast` instead. Also, quick-check (`ll-quiz:...`) and Maths "Check yourself" (`ll-pq:...`) activity isn't reflected in "Carry on where you left off".
- **Upgrade:** Display Practice/Mastery stats for Maths Labs (and ideally totals/percentages using metadata from the guides).
- **Pros:** Fixes a visible user-facing bug immediately.
- **Cons:** None.

### 4. Security & engineering basics
- Add **CSRF protection** on `/login`, `/register`, and `/account` (e.g., Flask-WTF or a simple session token), and switch `/logout` to `POST`.
- Initialize **Git** and add a lightweight **`pytest` suite** covering auth, clean URL redirects, link rewrites, and `/api/progress`.
- Enable automated daily Postgres backups on your hosting provider.

---

## Tier 1: 100 – 1,000 Users (First School or Public Soft Launch)

### Trigger Conditions
Upgrade to Tier 1 when **any** of these apply:
- Registered users exceed **~100**, or you onboard a whole school/year group.
- You expect **20+ learners logging in within the same minute** (e.g., start of a class).
- You can no longer reset forgotten passwords manually in Postgres.

### Recommended Upgrades

#### 1. Tune Gunicorn concurrency + enable HTTP compression
- **Change:** Move from `gunicorn -w 2` in [Dockerfile](Dockerfile) to a threaded worker setup such as `gunicorn -w 4 --threads 4` (sized to vCPU count: roughly `2 * cores + 1` workers, or fewer workers with threads for I/O-bound requests). Ensure your host/reverse proxy (Render, Cloudflare, Nginx) serves **gzip or brotli** compression — text-heavy ~92 KB HTML pages shrink by **~75–80%** (~20 KB on the wire).
- **Pros:** Absorbs simultaneous classroom logins without request queueing; cuts page load time and egress bandwidth ~4×.
- **Cons:** Slightly higher RAM usage per container (~250–400 MB instead of ~150 MB).

#### 2. Add rate limiting on auth and API endpoints
- **Change:** Add rate limiting (Cloudflare WAF rules or `Flask-Limiter`) on `/login` (e.g., 10 attempts/minute per IP+username), `/register`, and `/api/progress`.
- **Why it matters:** Werkzeug's password hashing (`scrypt`) is intentionally CPU-expensive. Without rate limiting, even a single credential-stuffing script can pin your web CPU at 100% and knock out real learners.
- **Pros:** Protects availability and stops bot signups.
- **Cons:** Needs careful thresholds if an entire school shares one NAT IP address (rate-limit per `(IP, username)` or higher IP burst limits for school networks!).

#### 3. Self-service password reset, SSO, or Teacher/Admin reset
- **Change:** Add email-based password reset (via Resend/Postmark/SES) **or** SSO (Google / Microsoft / Scottish Glow), plus optionally a lightweight admin/teacher role for resetting student passwords.
- **Pros:** Removes manual DB intervention; SSO also eliminates password fatigue for 13-year-olds.
- **Cons:** Requires storing email addresses (increases GDPR surface area) or registering OAuth apps; email deliverability needs DNS setup (SPF/DKIM).

#### 4. Basic observability & UK GDPR / Children's Code readiness
- **Change:** Add error tracking (e.g., Sentry free tier), uptime pings on `/healthz`, a clear privacy notice, and a self-service **"Delete my account"** button on `/account` (the DB already has `ON DELETE CASCADE` on `progress.user_id`).
- **Why it matters:** S2 pupils in Scotland are ~13 years old, so opening beyond family/friends engages UK GDPR and the ICO Children's Code.
- **Pros:** Clean compliance foundation; you learn about production errors before users email you.
- **Cons:** Small amount of non-coding product/legal work.

---

## Tier 2: 1,000 – 10,000 Users (Multi-School / Public Growth)

### Trigger Conditions
Upgrade to Tier 2 when **any** of these apply:
- Registered users pass **~1,000–2,000**, or concurrent active users exceed **~100**.
- Web container CPU stays > 60% during school hours, or p95 page latency exceeds **~400–500 ms**.
- You need **2+ web replicas** for availability or throughput.
- Postgres active connections regularly exceed **50%** of your plan's `max_connections`.

### Recommended Upgrades

#### 1. Cache preprocessed HTML in memory & scope injected progress per Lab
- **Change:** All 48 HTML files in `content/` total only **4.3 MB** uncompressed. Load and pre-apply `LINK_REWRITES` into an in-memory dictionary (keyed by mtime or at startup) instead of calling `open(path).read()` + regex on every request.
- Additionally, when serving an individual Lab page, only query and inject the keys for *that* Lab (typically 3–5 rows instead of 200+ rows). Keep full-user injection for the two Curriculum Guides (which display donuts for all Labs).
  - *Implementation note:* Update [static/sync.js](static/sync.js) lines 16–20 so that `toPush` only syncs local keys matching the current page's prefix (otherwise `sync.js` would treat un-injected keys from other Labs still in `localStorage` as "unsaved" and re-POST them).
- **Pros:** Drops disk I/O to zero, cuts per-page Postgres transfer by ~95%, keeps synchronous `<head>` injection (still zero flicker and no changes to the 44 Labs!).
- **Cons:** Uses ~5–10 MB RAM per worker; requires a small, careful update to `sync.js`.

#### 2. Move migrations out of container startup (`CMD`)
- **Change:** Remove `flask db upgrade &&` from [Dockerfile](Dockerfile)'s `CMD` and run it in a dedicated **pre-deploy / release command** (Render, Fly, GitHub Actions, or Kubernetes init job).
- **Pros:** Safe multi-replica deploys with zero Alembic lock collisions.
- **Cons:** One extra line in your deployment config.

#### 3. Add PgBouncer & tune SQLAlchemy pools
- **Change:** Put **PgBouncer** (transaction pooling mode) in front of Postgres (many managed Postgres hosts like Supabase, Neon, DigitalOcean, and Render/AWS RDS Proxy offer this built-in), and set conservative per-worker SQLAlchemy pool sizes (`pool_size=3, max_overflow=5`).
- **Pros:** Lets 10+ web workers/containers safely share a modest Postgres instance without hitting `too many clients`.
- **Cons:** Another component/connection string to configure; note that transaction pooling disables session-level Postgres features (Learn Lab doesn't use any).

#### 4. Add Redis for shared rate limiting & drop redundant DB lookups
- **Change:** Back `Flask-Limiter` with a small managed Redis so rate limits work across multiple replicas. Also cache `display_name` in Flask's signed session cookie (or Redis) so `current_user()` doesn't execute `SELECT * FROM user` on every 800 ms progress save. Drop the redundant `ix_progress_user_id` index (since `uq_progress_user_key (user_id, key)` already indexes leading `user_id` lookups).
- **Pros:** Cuts DB query volume roughly in half on write-heavy sessions; consistent rate limiting across replicas.
- **Cons:** Adds Redis as a dependency (~£10–£15/month); if a user is deleted/banned, cookie-only auth remains valid until expiry unless you check a short TTL or revocation set in Redis.

---

## Tier 3: 10,000 – 100,000+ Users (National / Large Consumer Scale)

### Trigger Conditions
Upgrade to Tier 3 when **any** of these apply:
- Registered users pass **~10,000–20,000**, or peak concurrency exceeds **~500 users**.
- Static HTML egress bandwidth or Flask app-server count becomes a noticeable cost driver (100k users × 10 page views/week × 25 KB gzipped ≈ **100+ GB/month** of HTML egress alone, growing fast with heavy revision).
- The `progress` table exceeds **~5–10 million rows** and `VACUUM`/index maintenance starts impacting write latency.

### Recommended Upgrades

#### 1. Decouple static Lab HTML onto a CDN + client/edge hydration
- **Change:** Serve the 48 HTML files directly from a **CDN** (Cloudflare, CloudFront + S3, or Nginx behind Cloudflare) with long-lived immutable caching (`Cache-Control: public, max-age=31536000, immutable` using content-hashed URLs or purge-on-deploy).
- There are two clean ways to hydrate learner progress once HTML is on a CDN:
  - **Option A — Async client hydration:** `sync.js` calls `GET /api/progress?prefix=<key>` on load, populates `localStorage`, and triggers a lightweight `window.__llHydrated()` re-render hook added to the Lab kit (requires rebuilding Labs once from `lab-starter`).
  - **Option B — Edge injection (Cloudflare Worker):** Keep the Labs' synchronous `<head>` assumption intact by caching the static HTML at the edge and injecting progress at the CDN edge—higher complexity, zero Lab HTML changes.
- **Pros:** App servers stop serving static HTML altogether (often an **80–90% drop** in app-server load and egress cost); sub-50 ms HTML delivery anywhere in the UK/world.
- **Cons:** Meaningful engineering change; Option A requires updating the shared Lab kit and rebuilding the HTML pages, plus handling logged-out redirects and loading states cleanly. **Do not do this before Tier 3** unless bandwidth bills force it.

#### 2. Compact `progress` storage to 1 `JSONB` row per `(user_id, lab_key)`
- **Current math at 100k users:** ~200 keys/user × 100k users = **~20 million rows** in `progress` (each row carries Postgres tuple header + B-tree index overhead).
- **Change:** Group each Lab's keys (`check`, `known`, `cloze`, `prac`, `mast`, `quiz`, `pq`) into a single `JSONB` document per `(user_id, lab_key)` — at most 44 rows per user (**~4.4 million rows** at 100k users) — or even per `(user_id, subject)`.
- **Pros:** ~4–5× smaller table and indexes, faster homepage/guide loads (1 query returns compact structured data), much less Postgres `VACUUM` churn.
- **Cons:** Requires a data migration and partial JSONB merge logic (`jsonb_set` / `||`) so concurrent updates to different keys inside the same Lab don't overwrite each other.

#### 3. Production HA infrastructure & multi-tenancy
- **Change:** Horizontal autoscaling for stateless Flask containers (2–6+ instances across availability zones), managed Postgres with **point-in-time recovery (PITR)** and automated failover, APM/metrics dashboards (request latency, DB query times, PgBouncer pool saturation), and—if growing through schools—a `school` / `class` tenancy model so teachers can manage cohorts without open public registration.
- **Pros:** High availability during exam season (April–June), predictable capacity planning, enterprise/school readiness.
- **Cons:** Higher monthly spend (£250–£700/month) and ongoing DevOps maintenance.

---

## Summary Checklist: What to Do Right Now vs. Later

1. **Right now (< 100 users):** Keep the current Flask + Postgres + `<head>` injection setup. Only do the **Tier 0 code hygiene fixes** (`ON CONFLICT` upserts, tighten `MAX_KEYS`/`MAX_VALUE`, fix Maths homepage stats, add CSRF + Git + `pytest`).
2. **At ~100–1,000 users:** Stay on the exact same architecture. Add **Gunicorn tuning, gzip, rate limiting, password reset/SSO, Sentry, and account deletion**.
3. **At ~1,000–10,000 users:** Add **in-memory HTML caching + scoped Lab progress injection, separate release migrations, PgBouncer, and Redis**.
4. **At ~10,000–100,000+ users:** Move **static Lab HTML to a CDN**, compact progress to **per-lab `JSONB`**, and move to **autoscaled web replicas + HA Postgres**.
