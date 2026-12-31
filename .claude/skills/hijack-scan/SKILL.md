---
name: hijack-scan
description: Scan sources, content and the repository for text or files that could hijack an AI agent. Use before opening a pull request that adds or changes anything in sources/ or content/, or when asked to check for prompt injection or hidden text.
---
# Scan for agent hijack text

1. Run the scan on what you changed (name the branch your pull request goes into, `app` or `content`), then read its first lines:

   ```bash
   python3 scripts/hijack_scan.py --changed origin/app
   ```

   Use a folder (`python3 scripts/hijack_scan.py sources/<item>`) for one import, or no argument for everything (several minutes).
2. Check the coverage line. Every file must be read. A finding called `unreadable` is a file nobody has looked at, so open it with a reader for its format, or say in your report that it was not checked.
3. For each new finding, use the skill `hijack-triage`. Don't add anything to the baseline before it has been read.
4. When all are read and harmless, record them, with a reason that says what they are:

   ```bash
   python3 scripts/hijack_scan.py --changed origin/app --add-baseline harmless "sermon prose"
   ```

   Give different kinds of finding their own run and reason (by folder). Commit `config/hijack-baseline.tsv` with the import.
5. For a new import, also have the comments and hidden elements read: `--dump <file outside the repository>`, then `hijack-triage`.
6. Report the files read, the new findings with their labels, and what could not be read.

Never edit a file in `sources/` or `content/` because of a finding: report it to the owner. Never weaken a rule or skip a folder to make the check pass.

A clean scan does not prove there is no attack. It can't catch a reworded order, a false claim that sounds like prose, or text inside a picture.
