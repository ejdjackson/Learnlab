# Learn Lab

A small web app that puts the S2 Maths and Science pages behind a login and saves each learner's progress to a database.

Built on the same stack as CMP: **Flask, Flask-SQLAlchemy, Postgres (psycopg 3), Flask-Migrate, werkzeug password hashing, Docker Compose locally, gunicorn in production.**

## Run it

```bash
cd "/Users/ed/Library/CloudStorage/Dropbox/00 Claude/15 Learnlab"
docker info >/dev/null 2>&1 || open -a Docker
docker compose -p learnlab up -d --build
```

Open http://localhost:5002 and create an account. Stop with `docker compose -p learnlab down` (add `-v` only to delete all accounts and progress).

Ports 5002 (web) and 5434 (Postgres) are used so it can run next to CMP (5001 and 5433).

## How it fits together

- **Homepage** (`/`): links to the Maths and Science curriculum guides, every coded Lab with that learner's progress, and "carry on where you left off".
- **Pages and URLs:** the pages live in `content/`, copies of the S2 guides, the coded Labs and the two extra guides, in the same folder layout as S2. They get clean URLs:
  - `/guides/maths`, `/guides/science`, `/guides/overview.pdf`
  - `/maths/<topic>` and `/science/<topic>`, e.g. `/maths/rounding-and-estimating`, `/science/signs-and-rates-of-reaction` (the topic part of the file name)
  - `/more/trigonometry`, `/more/earth-forces-interactive-guide`
  The page files are not edited. Links inside them that use file names are pointed at these URLs as the page is served (old file-name links redirect to the clean URL).
- **File-based saving removed from the copies:** progress saves to the account automatically, so the Labs' "Save your progress" banner, Save / Load buttons, "Finished for today?" tips, the progress-file dialog and its JavaScript, and the guides' "Load progress files / Choose a folder" buttons have been taken out of the copies in `content/` by `tools/strip_file_saving.py`. The originals in S2 still have them and still work on their own.
- **Adding or updating a Lab:** copy the new or changed file from the S2 folder into the matching `content/` subfolder (same file name), then run `python3 tools/strip_file_saving.py` to take out the file-saving parts. It appears on the homepage on the next page load, at `/maths/<topic>` or `/science/<topic>`.
- **Progress**: the S2 pages are not edited. As a page is served, the app injects the learner's saved progress into the browser's localStorage before the page's own scripts run, plus `static/sync.js`, which sends every change back to `/api/progress`. That covers:
  - "I can" ticks, flashcards known, fill-the-gaps answers (`<key>-check`, `-known`, `-cloze`),
  - Maths practice and mastery scores (`-prac`, `-mast`),
  - quick-check answers and Maths "Check yourself" typed answers (the Labs don't save these themselves, so `sync.js` records and replays them),
  - anything the curriculum guides store (loaded progress files).
  Because the guides read the same keys, their progress donuts fill in from the account automatically.
- Switching accounts in the same browser clears the old learner's data from the browser first; signing out clears it too.

## Database

Two tables: `user` and `progress` (one row per user per saved key). Migrations live in `migrations/`; the web container runs `flask db upgrade` on start. After a model change:

```bash
docker compose -p learnlab exec web flask db migrate -m "what changed"
docker compose -p learnlab exec web flask db upgrade
```

## Settings (`.env`)

See `env.example.txt`. `.env` holds a generated `SECRET_KEY` and the local Postgres password; never commit it. Set `ALLOW_SIGNUP=false` once everyone has an account.

## Deploying (e.g. Render, like CMP)

The `Dockerfile` runs migrations then gunicorn. The host needs `DATABASE_URL`, `SECRET_KEY` and `SESSION_COOKIE_SECURE=true`. The pages in `content/` are built into the image, so nothing else is needed.

## Not done yet

- No password reset by email (CMP's uses SMTP). Passwords can be changed on the Account page; a forgotten one needs resetting in the database.
- No Google sign-in.
