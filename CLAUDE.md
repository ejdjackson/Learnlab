# Working notes: keep the detail outside the chat

Claude Code compacts long sessions automatically. It replaces the older part of the conversation with a summary. Summaries drop exact references, file paths, commit hashes and the reasons for decisions. **Anything that exists only in the chat may be lost at any time.** So write it down as you go, not at the end.

## Where to write

Use the note that already belongs to the work. Create one only if none exists.

| Work | Note |
|---|---|
| Conor's learning (topics, jotter photos, syllabus, progress) | `conor-progress.md` in the Learn Lab project memory |
| Building or changing the Learn Lab website | `working-notes/<yyyy-mm-dd>-<short-topic>.md` in the Learn Lab project memory |
| Anything else | `working-notes/<yyyy-mm-dd>-<short-topic>.md` in the Learn Lab project memory |

If the session has no access to the Learn Lab project memory (for example plain Claude Code run in this folder), write the note to `working-notes/<yyyy-mm-dd>-<short-topic>.md` in this folder instead, and say so.

Tell Ed which note you are using in your first reply that uses it.

## What to record

Keep a **Working state** section at the top of the note, under the Status line, and update it in place (don't keep appending):

- **Last updated:** date and time
- **Done:** what is finished and checked
- **Next step:** the exact next action
- **Open questions for Ed**

Everywhere else in the note, record:

1. **Ed's decisions** in his own words, with the date: what he chose, what he rejected, and why.
2. **Exact references.** File paths in Dropbox, page names and URLs (e.g. `/science/signs-and-rates-of-reaction`), Lab and SCN/MTH codes, artifact or Claude Doc links, and commit hashes.
3. **Evidence for each check.** What was run or looked at (e.g. `pytest`, a page loaded at http://localhost:5002, a jotter photo), the result, and pass or fail. Give the path of any output file instead of pasting it.
4. **What was ruled out and why**, so it isn't investigated again.
5. **Changes made.** Each file changed (including copies refreshed in `content/` and any run of `tools/strip_file_saving.py`), and the commit hash.

## When to write

- Straight after Ed makes a decision.
- Straight after any check gives a result.
- Before producing anything large, such as a full test run, a batch of Lab upgrades or a long summary of jotter pages. Save large outputs to a file and bring only the relevant lines into the chat.
- Before ending each turn, if anything above changed.

## After a compaction, or when starting a new session on existing work

1. Read the note's Working state, then the parts of the note you need, **before** doing anything else.
2. Take references and decisions from the note, never from the compaction summary. If the two differ, the note wins. Tell Ed.
3. If something you need isn't in the note, say so. Don't reconstruct it from memory.

## Keep it safe and tidy

- Conor is a child. Keep personal details to what the work needs: his name, year group (S2), topics and progress. Nothing beyond that in notes, code, test data or commits. Refer to jotter photos by their Dropbox path rather than describing personal content in them.
- Never copy `.env` values (secret key, database password) or learner account details into a note.
- Notes are working records, not the final record. When a piece of work is finished, make sure what matters is in the README, the commit message or `conor-progress.md`, and set the note's Status to finished.
- At a natural break in a long session (e.g. one batch of Labs done), suggest Ed runs `/compact` with focus instructions, once the note is up to date.
