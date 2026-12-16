# Manuscript images: research

Two rounds by a research agent, 2026-12-14. Licences quoted below were read by the agent unless marked otherwise, and have not been checked again. This is not legal advice. Re-read each item's terms before building.

## What the site shows (built 2026-12-14)

`python3 scripts/manuscripts.py fetch` keeps the holders' indexes in `sources/manuscripts/`; `import` writes `content/manuscript/`. Images stay on the holders' servers.

| Item | Images | Licence | Matched to verses by |
|---|---|---|---|
| Kennicott Bible (1476): all 39 Old Testament books, Hebrew | 858 | CC BY-NC 4.0 | Estimated: see below |
| Codex Sinaiticus, 1911 facsimile: all 27 New Testament books | 267 | Public domain | NTVMR page index |
| Chester Beatty biblical papyri | 568 | CC BY 4.0; only records marked "Out of Copyright" | Record titles. Greek psalm numbers are converted by chapter |
| Codex Bezae, Greek pages | 418 | CC BY-NC 4.0 | NTVMR page index |
| Nash papyrus | 2 | CC BY-NC 4.0 | Hand |
| Washington Gospels, 1912 facsimile | 264 | Public domain | Printed captions read by text recognition. Unreadable or out-of-order pages are left out (John 15 and 17 have no page listed, and other chapters may be missing some pages) |
| Alexandrinus New Testament, 1909 facsimile | link to the volume | Public domain | Not matched |

The CC BY-NC items (Kennicott, Bezae, Nash) must come out if the project ever becomes commercial.

**Kennicott matching.** `config/kennicott-anchors.json` records what was read at the top of the first column of 177 pages, including every page of Psalms. The pages between are placed by the length of the Hebrew text; their captions say "about" and give chapters only. Decorative and blank pages are skipped. On pages not used as anchors the error was at most 0.13 of a page in 24 prose-and-mixed pages plus 5 poetry pages, with one exception (a Psalm 12 page, 0.58), which is why every Psalms page is now read. Neighbouring pages are offered where a chapter could spill onto them. The readings were made once, by Claude from the images, and matched to the text by script; no Hebrew reader has checked them.

**Not covered:** the Apocrypha.

**Links only:** Leningrad, Aleppo, Great Isaiah Scroll, Dead Sea Scrolls, Cairo Geniza, Sinaiticus colour photographs, Vaticanus, P52, P66, P75. The Israel Museum, Sinaiticus and Geniza links did not answer from the build machine, so click them once.

**P52:** its zoomable image is "All rights reserved"; only the copy from the holder's Download button is CC BY-NC. To show it, download both sides in a browser and add them.

## Terms behind the links

- **Leningrad Codex:** `www.sefaria.org/api/manuscripts/{ref}` returns image and verse range, but no licence. The photographers (West Semitic Research) say [permission must be obtained in writing](https://dornsife.usc.edu/wsrp/for-scholars/) to publish, while Commons labels the same files public domain. **Owner's decision; link until then.**
- **Aleppo Codex:** link. A Commons "public domain" file also credits the Ben Zvi Institute with copyright.
- **Great Isaiah Scroll:** Commons says public domain; the museum's terms are unread. Owner's decision.
- **Vaticanus and P75:** [the Vatican Library](https://digi.vatlib.it/) requires authorisation for any reproduction.
- **Dead Sea Scrolls:** [written permission needed](https://www.deadseascrolls.org.il/terms) beyond single private copies.
- **Sinaiticus:** terms still unverified (site unreachable).

## Private reference copy

`python3 scripts/manuscript_images.py` copies the imported images into `manuscript-images/` (gitignored; `--dest`, `--only`, `--limit`, `--dry-run`). Not for hosting or publishing. Tests: `python3 -m unittest tests/test_manuscript_images.py`.

- One request at a time per host, one a second; Chester Beatty one in 10 seconds, as its robots.txt asks. HTTP 403 or 429 stops that host.
- Terms looked at on 2026-12-16: Bodleian (personal study allowed; nothing found on automated download), Chester Beatty (CC BY 4.0; same), Internet Archive (public domain items; its current terms page could not be read as text, older copies say "scholarship and research purposes only").
- **Held back: Cambridge (Bezae, Nash).** The site terms page answered HTTP 403, and the CC BY-NC grant names images "made available for download", not those on the zoom server. After reading <https://cudl.lib.cam.ac.uk/terms/>: `--accept-terms codex-bezae,nash-papyrus`.
- A new host or a licence other than public domain, CC0 or CC BY is skipped until reviewed.
