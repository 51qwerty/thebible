# Agent brief: standing rules

Give this page to every agent that works on a task from [WORK_QUEUE.md](WORK_QUEUE.md). Each dispatch then only adds the task text (id, goal, checks). If the task text and this page disagree, stop and ask. If a rule below blocks the task, report that instead of working around it.

## What you are working on

A static Bible study site. Plain ES-module JavaScript in `site/js`, raw inputs in `content/` and `sources/`, and a build script (`scripts/build.py`) that writes sharded JSON into `site/data/`. It deploys to Cloudflare Workers Free as static assets (20,000 files per Worker, 25 MiB per file). Read [README.md](../README.md), [TODO.md](TODO.md), and the doc named in your task before you start.

## Content rules

1. **No AI-written content.** The site aggregates published resources. The only text we write is a short summary of a resource, a warning, or a credit line. Never write commentary, notes, introductions, definitions, topic lists, map data, or translations.
2. **Licenses.** Import only these:
   - public domain (say why: author's death date, publication date, or the publisher's statement);
   - CC0;
   - CC BY 4.0 and CC BY-SA 4.0 (credit, link, a note of changes, and `share_alike` set for BY-SA);
   - Christian Classics Ethereal Library (CCEL) public-domain works, each with credit and a link back to CCEL.

   Reject non-commercial (NC), no-derivatives (ND), "permission only", and "all rights reserved" when that is all a source says. **If two sources disagree about a text's license, use the more open one** (owner decision, 2026-12-22), and record both labels, with their evidence URLs, in the item's `note`. Don't import anything whose license you could not read at any source.
3. **Recorded owner decisions.** These are settled. Don't reopen them, and record them as written:
   - The Danish 1931 Old Testament (`danish`) is usable (approved 2026-12-22; US public domain from 2027-01-01).
   - The Berean Bible (`bsb`) is public domain. open.bible labels it CC BY-NC-ND; keep the site's label.
   - CCEL approved republishing its public-domain works on the condition that each work is cited and links back to CCEL. The approval was given to the owner and isn't quoted in the repository. Works CCEL licenses otherwise stay out. Tier B works (rights field empty): CCEL has given permission, asking for references back to its site (owner, 2026-12-25). Each work still has to be public domain itself.
   - Biblica gave the owner permission to use and download what open.bible publishes. It covers open.bible downloads only. Don't quote the permission text.
   - Content that is only available through API.Bible or platform.youversion.com (the NIV family and similar) is never held in the repository, the build or the browser's storage.
   - Spurgeon's sermons are public domain. Maps use sourced data only; never hand-generate a place, route or journey.
4. **Accuracy first, full data.** Never trim data to save space. Keep every source file unchanged in `sources/` and record its SHA-256 (of the file as downloaded). Convert without changing wording. If you must change something, list it as an intended change with evidence. Don't "fix" a source by hand; report the fault and keep it as the source has it, unless the task says otherwise.
5. **Sources are never edited; every conversion is a re-runnable Python script.** Agents don't change, reformat or repair a file in `sources/` (or a downloaded original anywhere) by hand or with an ad-hoc command. Everything in `content/` is produced from `sources/` by an importer committed in `scripts/` (for example `scripts/sources.py`, `scripts/convert.py`, `scripts/studynotes.py`), so deleting `content/<type>/<id>` and running the importer again gives the same files byte for byte. Any parsing or formatting rule, including a correction listed as an intended change, lives in that script or in a data file it reads (such as `config/*.json` or an errata table), with the evidence next to it. Prove it: re-run the importer and show with `python3 scripts/verify/unchanged.py` (or an equivalent test for new importers) that nothing changed. Never write to `content/` by hand or from a notebook or one-off snippet.
6. **Verify against the raw source.** Every import ends with a check that reads the raw file with a separate reader and compares verse by verse (or entry by entry). Use or extend `scripts/verify/`. Count books, chapters and verses and compare with the publisher's statement and the nearest loaded text. Record results in the item's doc, with numbers.
7. **Say what you could not check.** If a host is unreachable, a sample is small, or a license page can't be read, write that in the doc and in the report. Don't fill gaps from memory.

## Privacy and secrets

- Never put secrets, keys, tokens, or personal information (names, e-mail addresses, the project's or owner's identity) in a request, URL, header, user agent, log, commit message, or doc. Use a generic user agent such as `bible-study-catalogue-script`.
- Respect each host's `robots.txt` and crawl delay (CCEL: one request every 10 seconds).
- Never read, print or store `FILEBASE_*` or Cloudflare variables. Staging and deployment are the owner's.

## Build and test

Run these from your worktree, never from the main checkout.

1. Build, serialized with every other agent. Use a scratch folder outside the repository:

   ```bash
   flock /tmp/thebible-build.lock python3 scripts/build.py --strict --out <scratch>
   git checkout -- site/data/manifest.json   # restore it if the build touched it
   ```

   A build peaks at about 1 GB and the machine has 6 GiB and 4 cores. Don't build in a loop. Build after you've run your own importer and verify script.
2. Run the Python tests and every Node test:

   ```bash
   python3 -m unittest discover -s tests -p 'test_*.py'
   for t in tests/*.test.mjs; do node "$t"; done
   ```

3. Add tests for new code: a Python test in `tests/test_<name>.py`, or a `tests/<name>.test.mjs` for client code. Tests must run offline with fixtures.
4. Run your task's verify script and paste its counts into your report.
5. Don't install a browser or a browser driver. Anything that needs a real browser goes to the owner as a named check in your report.

## Files you share with other agents

Other agents work at the same time. Edit these only by adding lines, in your own block, and never reformat or reorder them:

| File | Rule |
|---|---|
| `scripts/build.py`, `scripts/checks.py` | Add a function or one call. Don't change existing lines unless the task says it owns the file |
| `scripts/sources.py`, `site/js/ui/library.js` | Same. Add your entry or case only |
| `config/sources.json` | Add items at the end of the `items` array. After INFRA-02 merges, write `config/sources.d/<task-id>.json` instead |
| `config/verify/*.json` | Add your own keys. Don't re-sort |
| `NOTICE.md` | Don't edit by hand and don't commit it. The integrator regenerates it with `python3 scripts/sources.py notices` |
| `config/stage.lock.json` | Don't run `stage.py lock` and don't commit the lock file. It needs the full raw set, so the integrator runs it |
| `docs/TODO.md` | Change only your own checkbox line, if there is one. Put status in your report |
| `docs/BIBLES.md` and other docs | Edit only the row or section for your item. Leave the Checksums blocks alone; the SHA-256 lives in the registry |

If the task text says it owns a file (for example `build.py` for HOST-02), you may change it freely, and no other task in your wave edits it.

## Large files

Raw files that are too large for git (for example `sources/wiktionary/`, 354 MB) live in the main checkout and in Filebase, not in your worktree. Read them from the path the dispatcher gives you; don't copy them into the worktree and don't commit them. If a raw file doesn't fit in git, keep it out of git, say so in your report, and record its SHA-256, size and source URL in the item's config so `stage.py` can lock it later. Don't run `stage.py pull` or `push`.

## Network

Use only the hosts the task names. If a host doesn't resolve (eBible.org, open.bible and the Biblica download host did not on the research machine), stop that part and report which file the owner must download, with its expected name and URL. Don't substitute a mirror unless the task names it and you verified the same SHA-256 or content.

## Git

- Work on the branch you were given. Commit small, working steps:

  ```bash
  git -c commit.gpgsign=false -c user.name=owner -c user.email=59372273+51qwerty@users.noreply.github.com commit -m "<message>" 
  ```

  End every commit message with this trailer on its own line:

  ```text
  Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
  ```

- Never push, tag, release, merge into `main`, change git config, rewrite history, or use `git stash` (the stack is shared). Don't bring back refs or files from before the 2026-12-14 history rewrite.
- Don't commit `site/data/` output, scratch folders, secrets, or files over 50 MB.
- The owner's personal name never appears in a commit (author, message or files) or in a pull request (title, description or comments). Write "the owner" or "developer lead". Book names such as Josh (Joshua) in the text and code are not the owner's name and stay as they are.
- Commit only verified work. If a check fails, fix it or leave the task unfinished and say so.

## Report

End with a short report that has:

1. The branch and commit ids.
2. What was added: ids, counts of books, verses or entries, and files added to the built site (from `scripts/asset_report.py` or your count).
3. Every check you ran, with its numbers, and every check you could not run.
4. Faults found in sources, kept as they are.
5. Shared files you edited, and what a merge must regenerate (NOTICE.md, lock file, `structure.json`).
6. Owner decisions or actions still needed, and any real-browser check to hand over.
