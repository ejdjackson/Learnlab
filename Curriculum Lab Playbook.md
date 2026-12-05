# Curriculum Lab Playbook

How to turn any syllabus (a school subject, a professional exam, a certification) into a set of interactive self-study pages with progress tracking. Written 3 December 2026 from the S2 project, where it was used for Scottish S2 Maths and Science.

Hand this file to a new Claude project. Part 1 is for you (the person). Part 2 onwards is for Claude.

---

## Part 1: For you, getting started

### What you end up with

1. **A syllabus map**: one overview document, plus one guide per paper or subject, listing every learning outcome with its official code.
2. **One interactive "Lab" page per outcome** (or small group of outcomes): explanations beside hands-on models, quick checks, an "I can" checklist, flashcards, a final test and, for exams, exam-style practice. Each page saves the learner's progress.
3. **A syllabus guide page**: one line per outcome, a link to its Lab, and three progress donuts (I can, flashcards, test) filled from the learner's saved progress files. This is the "how far through am I?" dashboard.

### Steps

1. Create a new Claude project and give it a folder (for example a Dropbox folder on your computer) where finished files should go.
2. Upload this playbook to the project files. Optionally also upload the `lab-starter` folder that sits beside it (the reusable page builder). If you do not, Claude can rebuild it from Part 4.
3. Paste the **project instructions** below into the project settings.
4. Start the first thread with the **opening prompt** below, filled in.
5. Approve the syllabus map and the first example Lab page before Claude makes the rest. Then just say **"Next 3"** each time you want more pages.

### Project instructions (paste into project settings)

```
This project turns the [EXAM / SYLLABUS NAME] syllabus into interactive self-study pages for [LEARNER NAME].
Follow "Curriculum Lab Playbook.md" in the project files. It is the standing method.
- Working documents are Markdown (.md). HTML only for Lab pages and the syllabus guide page.
- Finished files go to [FOLDER PATH ON MY COMPUTER], in the subfolders the playbook names.
- Every learning outcome keeps its official code. File names start with that code.
- One Lab page per outcome (or a small group of related outcomes), built with the lab-starter builder.
- Build pages in batches of 3 in syllabus order. When I say "Next 3", build the next three.
- After each batch, add the new pages to the syllabus guide page and rebuild it.
- Use only the official syllabus and reputable sources. Check facts that may have changed (syllabus year, exam format, rules, rates, standards) on the web before writing.
- UK spelling. Plain, direct explanations.
- Save lasting facts (folder paths, decisions, what is built, what is next) to project memory.
```

### Opening prompt (first thread)

```
I want to study for [EXAM NAME, e.g. "ACCA Financial Reporting (FR)" / "CompTIA Security+ SY0-701" / "ICAEW Law"], exam session [DATE].
The official syllabus / study guide is [URL or "attached"].
I am [brief background: e.g. "working full-time, about 6 hours a week, already know basic bookkeeping"].
Please follow the Curriculum Lab Playbook in the project files:
1. Research the current syllabus and exam format, and write the overview and syllabus guide as Markdown.
2. Propose how to split the syllabus into Lab pages (one per learning outcome or small group), in study order.
3. Build ONE example Lab page so I can approve the style before you do the rest.
```

### Memory to seed (optional)

If the project has a memory, Claude will create it. To give it a head start, ask Claude in the first thread to save:

- The finished-files folder path and subfolder names.
- "Documents as Markdown; Lab pages and guide as HTML."
- "Lab file naming: `<code(s)> - <Area> - <Topic> Lab.html`."
- "Work in batches of 3 in syllabus order; keep a dated build log with what is next."

---

## Part 2: For Claude, the method

Work in four stages. Each stage ends with something the person can review. Do not start stage 3 at scale until the person has approved one example page.

### Stage 1: Research and map the syllabus

1. Find the **official, current** syllabus and exam specification on the web (the awarding body's own site first). Note the version or exam window it applies to, and any announced changes. Never rely on memory for this.
2. Record the **structure**: papers or sections, their weightings, the learning outcomes and their official codes (for example ACCA "B2(c)", CompTIA "2.3", CIPD "1.2", ICAEW "LO 3a"). If the syllabus has no codes, invent a stable scheme (`A1`, `A2`, `B1`...) and say so.
3. Record the **exam format**: question types (multiple choice, multiple response, number entry, case study, essay, constructed response, performance-based), time, pass mark, open or closed book, calculator rules, any provided formulae or tables.

### Stage 2: Write the documents (Markdown)

**Overview** (`00 Syllabus/<Exam> Overview.md`):
- At a glance table: awarding body, exam, version, sessions, format, pass mark, weightings.
- How the syllabus is organised, and what changes are coming.
- A "Documents" index table, updated as guides are added.
- Sources with links.

**Syllabus guide**, one per paper or subject (`00 Syllabus/<Exam> <Paper> Guide.md`). Use this template:
1. At a glance.
2. Outcomes table: area, code, outcome in brief, what the learner must be able to do, weighting or examinability, and a "Lab" tracker column.
3. Suggested study order (blocks of related outcomes, with rough hours).
4. How it is assessed: question styles per area, command words, common traps.
5. Links between outcomes (prerequisites).
6. Sources.

Get the person's approval of the first guide's format before writing others.

### Stage 3: Build Lab pages

**Unit:** one Lab page per learning outcome, or a small group (2 to 4) that are taught together. Agree the split with the person and list it in study order in the guide.

**File name:** `<code(s)> - <Area> - <Topic> Lab.html`, for example `B2(c) - Financial Statements - Leases Lab.html` or `2.3 - Threats - Application Attacks Lab.html`. Several codes: `B2(a), B2(b) - ...`. Codes first so the folder sorts in syllabus order.

**Page anatomy** (the builder supplies the starred parts automatically):

| Part | What it is |
| --- | --- |
| Coloured header* | Area kicker, title, one-line pitch, fact chips, a save-progress banner with Save and Load buttons, decorative SVG art. Each area gets its own colour gradient and accent. |
| Sticky section menu* | Numbered links to every section, built from the sections present. |
| Topic sections (3 to 6) | Each is numbered automatically and tagged with its outcome code(s). Each has a short plain-English lead paragraph, then one or more **cards** with a hands-on model and notes beside it. |
| Interactive models | The heart of the page. Sliders (every slider gets − and + buttons* that repeat when held), toggle buttons (`.seg`, single-select, tinted so they stand out), click-or-drag sorters, step-through worked examples, live calculators, timelines, diagrams that redraw as inputs change. |
| Quick checks | A few multiple-choice rows per section, each row its own card, instant feedback with a one-line reason. Picking a new answer clears the old mark. |
| Watch out boxes | Common mistakes and exam traps, next to the content they belong to. |
| Exam-style practice (exams only) | See below. |
| "I can" checklist* | One tickable statement per skill, each tagged with its code. |
| Flashcards* | Flip cards grouped by section, shuffle, "only ones I don't know yet", known/unknown marking. Aim for 20 to 35 per page. |
| Final test: Fill the gaps* | One paragraph per section with drop-down gaps (`[[right|wrong|wrong|wrong]]`), marked when the learner checks. |
| Progress saving* | Ticks, known cards and test answers save in the browser (localStorage), and to a JSON file via Save progress (`<key>-progress.json`), with a copy/paste code as a fallback. A reminder to save at the end of every session appears in the header, under the flashcards and under the test. |
| Footer | Outcome wording and links to related outcomes, sources, related Lab pages. |
| Light and dark themes* | Theme button plus system preference. Works at phone width (390px). |

**Adapting for professional exams.** Add these where they fit:
- **Exam-style practice section** before the checklist: questions written in the exam's own formats (multiple response, number entry, scenario-based, short written answers with a model answer revealed after attempting). Mark automatically where possible. Mark these as "in the style of" the exam; never copy real past papers or paid question banks.
- **Worked examples** that step through a calculation or a scenario one line at a time.
- **Command words** (explain, calculate, evaluate, discuss) and what a good answer looks like for each.
- **Formulae, standards, rules or thresholds** that must be memorised go into flashcards. Anything with a date (tax rates, standard numbers, legislation, framework versions) must be checked on the web for the exam session in question and the version noted in the footer.
- **Weighting chip** in the header (for example "≈ 15% of the exam") so the learner knows how much it matters.

**Quality checks before delivering each page:**
- Load it in a headless browser (Playwright): no page errors, every model responds, Save progress produces a file, Load progress restores ticks, cards and test answers, a reload keeps progress, and the layout holds at 390px wide.
- Facts match the official syllabus version. Sources listed in the footer.
- Element ids in your page do not clash with ids the kit uses (for example `pop` is the test drop-down).

**Batches of 3.** After the example page is approved, build three pages at a time in study order. After each batch: deliver them, update the guide page (below), update the build log in memory with the date, file names and the **next 3**, and stop. When the person says "Next 3", carry on.

### Stage 4: The syllabus guide page (HTML dashboard)

Build an HTML version of each syllabus guide with:
- **One line per outcome**: code, outcome in brief, and on the right an **Open Lab** link (relative link to the Lab file in its subject folder) or "no Lab yet".
- **Three progress donuts per line**: I can (blue, % of checklist ticked), Flashcards (orange, % of cards marked known), Test (pink, % of gaps correct). When a Lab covers several outcomes, each of its lines shows the same Lab's donuts.
- An **overall panel** with the averages across all Labs.
- **Load progress files** (multi-select) and **Choose a folder** buttons that read every `*-progress.json`, match each to its Lab by the file name or the `page` field, and remember what was loaded in the guide's own localStorage. Fall back to same-browser localStorage if the Lab was used in the same browser. A Clear button.
- Filters (by area, "has a Lab") and a search box.

How the donuts are calculated: the generator reads each built Lab page (headless browser) to get its key, number of checklist items, number of flashcards and the correct answer for every gap, and embeds that metadata in the guide. The progress JSON looks like `{ "page": "...", "version": 1, "saved": "<ISO time>", "check": {...}, "known": {...}, "cloze": {...} }`, so the guide counts ticked checks, known cards and gaps whose chosen answer equals the correct one.

Generate the guide HTML from the Markdown guide with a small Python script, so it can be rebuilt whenever the .md or the list of Labs changes. Rebuild it after every batch.

---

## Part 3: Folder layout

On the person's computer (adjust names to the exam):

```
<Exam>/
  00 Syllabus/            overview .md, guides .md, guide .html dashboards
  01 <Paper or Area>/     "<code> - <Area> - <Topic> Lab.html" pages
  02 <Paper or Area>/
  Progress/               (suggested) where the learner keeps *-progress.json files
```

In the Claude project files (the working copies):

```
syllabus/                 .md documents and the guide generator script
labs/
  kit/                    shared CSS and JS (from lab-starter)
  build.py
  pages/<slug>/           config.json, body.html, models.js, data.js, style.css
  html/                   built pages, then copied to the computer with the long file names
playbook/                 this file
```

---

## Part 4: The lab-starter builder

A copy of the builder used in the S2 project sits next to this file in `lab-starter/`. It is plain Python 3 with no dependencies.

```
lab-starter/
  build.py              python3 build.py <slug> [...]  ->  html/<out>
  kit/                  base.css, extra.css (look and feel), helpers.js ($, $$, theme, sliders),
                        core.js (steppers), bar.js, sorter.js, quiz.js (quick checks),
                        engine.js (checklist, flashcards, fill the gaps, save/load progress),
                        shared.html (checklist, flashcards, test sections), modal.html
  pages/example/        a complete Science page (Signs and Rates of Reaction) to copy
```

Each page folder holds:

| File | Contents |
| --- | --- |
| `config.json` | `key` (localStorage prefix), `name`, `file` (progress file name), `out` (built file name), `kicker`, `title`, `sub`, `chips` (HTML), `gradient` and `accentCss` (colours), `art` (SVG), `nav` (list of [section id, menu label], must match the section ids in body.html plus `checklist`, `flashcards`, `test`), `links` (outcome wording), `sources`, `footer`, `related` (list of [file name, title, published URL or ""]), `checkIntro` (one sentence above the I can list, e.g. "These are based on the ACCA FR syllabus outcomes.") |
| `body.html` | The topic sections: `<section class="topic" id="...">` with `<span class="sec-num">01</span>` (renumbered automatically), `.tags` for codes, `.lead`, `.card`, `.grid2`, `.seg`, `.info` etc. Copy patterns from the example. |
| `models.js` | The JavaScript for that page's models and `quiz(el, [qz(question, right, [wrong, ...], why), ...])` quick checks. |
| `data.js` | `FLASHCARDS = [[section, question, answer], ...]`, `PAGE_PARAS = [{h: heading, x: text with [[right|wrong|wrong|wrong]] gaps}, ...]`, `PAGE_CHECK = [[I can statement, code], ...]`. |
| `style.css` | Optional extra CSS for this page. |

To start a new page: copy `pages/example` to `pages/<slug>`, change `config.json`, rewrite the sections, models and data, run `python3 build.py <slug>`, test, then copy `html/<out>` to the computer folder with the long file name.

If an exam needs an extra shared section (such as exam-style practice with typed answers), add it to the kit once (a new section in `shared.html` or a helper in a new kit file that `build.py` includes) rather than rewriting it on every page. The S2 Maths pages did this with a "Check yourself" typed-answer section.

If the starter folder is not available, rebuild the same parts from the anatomy table in Part 2.

---

## Part 5: Lessons from the S2 project

These were the person's corrections along the way. Build them in from the start.

- Approve one example before making many. The first Science page set the standard for all 30 that followed.
- Codes at the front of every file name, so folders sort in syllabus order and the guide can link to them.
- Every slider needs − and + buttons; fine control with a mouse or touch is hard.
- Toggle buttons must stand out from the background, and only one option per toggle can be selected.
- Quick-check rows are separate cards, not a dense list.
- Say clearly, in several places, that progress must be saved at the end of every session before closing the browser. Browser storage alone is not reliable.
- One line per outcome in the guide is easier to scan than big tables.
- Keep a dated build log (file names, published links if any, and the next 3) in project memory so a new thread can carry on without asking.
- Keep generators and builders, not just outputs, so pages and the guide can be rebuilt after a shared fix (for example a style change applied to all pages at once).
