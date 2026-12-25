# Testing the site with one command

```bash
scripts/test_site.sh setup                       # once: installs the test browser (asks for your password)
scripts/test_site.sh stage --url https://...     # first time: give the stage address; it is remembered
scripts/test_site.sh stage                       # from then on
scripts/test_site.sh prod                        # production (its address is worked out from stage's)
```

It runs, in order:

1. the tests of the code in your folder (`tests/test_*.py`, `tests/*.test.mjs`) and the source and licence check;
2. `scripts/smoke_test.py` against the address;
3. the browser checks in `checks/`, each at phone and desktop size, starting with nothing saved.

It ends with `RESULT: PASS`, `FAIL` or `INCOMPLETE` (something could not run). A failed browser check leaves a screenshot in `test-results/`.

Stage's "STAGE" badge is hidden while the checks run, because production has none.

The checks come from your folder, so test stage from the commit stage was built from (usually an up-to-date `main`). The run says so when the two differ.

Other ways to run it:

```bash
scripts/test_site.sh stage -k sermon             # only the browser checks about sermons
scripts/test_site.sh stage --size phone          # only the phone size
scripts/test_site.sh --list                      # what is checked
scripts/test_site.sh local                       # site/ in this folder, after scripts/build.py
```

The setup is for Debian or Ubuntu and keeps everything in `~/.cache/thebible-test`. Node is only needed for the JavaScript tests and the few Python tests that run them; without it they are reported as not run.

Leave the folder alone while it runs: if it is switched or updated meanwhile, the result is INCOMPLETE and the run should be repeated.

## Adding a test

Add a new file, `checks/check_<subject>.py`. It is found by itself; no list to edit, and no other check to touch.

```python
from kit import check, expect


@check("A map can be opened")                  # what a reader can do; shown in the results
def opens(site):                               # runs once on a phone, once on a desktop
    site.open("#John.3.16&o=starter")
    expect(site.pane("map")).to_be_visible()
```

`site` is described in `kit.py`; `site.page` is the [Playwright page](https://playwright.dev/python/docs/api/class-page) for anything else.
Every check also fails on a script error, a missing file, a stray "null" or "undefined" on the page, or a page wider than the screen.

Rules that keep old tests working as the site grows:

- One subject to a file. A new feature gets a new file, not more steps in an old check.
- In `kit.py`, only add. Don't change what an existing name does.
- Test what a reader sees, and don't count things that will grow (the number of Bibles, sermons or sections).
- Change an old check only when the behaviour it checks was changed on purpose.

Tests of the code itself are added the same way: a new `tests/test_<name>.py` or `tests/<name>.test.mjs`.
