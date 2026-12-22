# Licensed Bibles through API.Bible and YouVersion

Research only, 2026-12-22. Nothing here is built. No keys were requested or used, and no authenticated call was made.

The owner has been granted access, through API.Bible (American Bible Society) and the YouVersion Platform, to Bibles that Biblica licenses. The site may not hold that text in the app or the repository. It may load it through the APIs. This document says what that allows when the only code is JavaScript in the reader's browser.

## How reliable this document is

On 2026-12-22 the research environment could not open the providers' pages directly (DNS failure for `docs.api.bible`, `care.api.bible`, `api.bible`, `developers.youversion.com`). Everything below comes from search-result summaries of the official pages, and from third-party code and issue threads. Each claim carries one of these marks.

| Mark | Meaning |
|---|---|
| **S** | A search summary of an official provider page. Probably right, but the page was not read in full. |
| **T** | Third party only (GitHub issues, review sites, SDK mirrors). Treat as a lead. |
| **?** | Not found. Ask the provider, or test with the owner's key. |

Before any work starts, someone with the keys must read the pages in "Sources read" and settle every **?**. The terms that bind the site are the ones in the owner's own agreement with Biblica, API.Bible and YouVersion, which this research did not see.

## Verdict

A "remote Bible" is feasible as a read-only text source: reading, scrolling, chapter navigation, a verse menu with copy and share, highlights and notes that store only references, cross-references and commentary keyed by verse, reading plans, and the press-and-hold word lookup. It is not feasible as a full citizen of the site. Site-wide and regex search, Strong's and word-by-word views, "Make available offline", the service-worker cache, and any export or print that embeds verse text either cannot work or need written permission. The larger problem is the key. With no Worker script, the key sits in public JavaScript, every reader shares one quota, and neither provider documents a way to lock a key to our domain. Two designs avoid that without a server: each reader supplies a key of their own, or YouVersion's public-client sign-in is used. Both need the providers' agreement. Browser access (CORS) is unverified for both APIs and is the first thing to test.

## 1. Endpoints

| Item | API.Bible | YouVersion Platform |
|---|---|---|
| Base URL | `https://rest.api.bible/v1` (**S**; older docs and third parties use `api.scripture.api.bible`) | `https://api.youversion.com/v1` (**S**) |
| Bible list | `GET /bibles` with filters for language, name, abbreviation and ids (**S**) | `GET /bibles`; `language_ranges[]` is required, or the call returns 422 (**T**) |
| One Bible, with copyright | `GET /bibles/{id}` (**S**) | `GET /bibles/{id}`; `copyright` is filled only here, not in the list (**T**). The schema also has `promotional_content` (**S**) |
| Books, chapters | `/bibles/{id}/books`, `/books/{book}/chapters`, `/chapters/{chapter}` (**S**) | `/bibles/{id}/index`, `/bibles/{id}/books/{book}/chapters/{chapter}` (**S**) |
| Verse, passage, range | `/verses/{verseId}`, `/passages/{passageId}`; a range is two ids joined by a hyphen, for example `JHN.3.1-JHN.3.16` (**S**) | `/passages/{passage_id}`, for example `GEN.1.1` (**T**) |
| Id style | USFM-like book codes: `GEN.1.1`, `JHN.3.16`, intros as `GEN.intro` (**S**) | Same style (**S**) |
| Formats | `content-type=html` (default), `json`, `text` (**S**). USX is not named in what was found (**?**) | `format=html` or `text`; the default is disputed (**T**); headings and notes come only in HTML (**S**) |
| Verse numbers | Included in HTML as markup; `include-verse-numbers`, `include-chapter-numbers`, `include-verse-spans` exist (**T**); defaults not confirmed | In the HTML (**S**); plain text without markers is unconfirmed (**?**) |
| Footnotes, cross-references | `include-notes` (default false) adds footnotes, endnotes, study notes and cross-references; `include-titles` defaults true (**S**) | Notes only in HTML (**S**) |
| Parallel Bibles in one call | `parallels=` a list of Bible ids (**T**) | **?** |
| Search | `GET /bibles/{id}/search?query=`; wildcards `?` and `*`; `limit`, `offset`, `sort`, `range`, `fuzziness` (**T**); one Bible per call; returns verse references with plain text (**T**) | **?** |
| Size limits | A passage is capped at 200 verses (**S**); the older docs also say 500 consecutive verses (**S**) | **?** |
| Rate limits | See below | Per App Key, enforced at the edge; a 429 carries `Retry-After` (**S**); the numbers are **?** |
| Versioning | Path `/v1`; FUMS has its own `fums-version=3` (**S**) | Path `/v1` (**S**) |
| Which Bibles we may use | Only the ones in our grant, shown by `GET /bibles` with our key and the dashboard (**?**) | Only the ones in our publisher agreements (**?**) |

Rate limits for API.Bible disagree between pages. The older rate-limit page says 5,000 queries per day and 500 consecutive verses; the newer plan pages say 5,000 calls a month on Starter and 150,000 on Pro, with overage at $1 per 1,000 and a default overage limit of zero (**S**, conflicting). Which plan the owner's grant sits on is **?**. At the free tier, 5,000 calls is a handful of readers' evenings, because every uncached chapter is one call and every search is one call.

## 2. Authentication and browser access

| Question | API.Bible | YouVersion Platform |
|---|---|---|
| How the credential is sent | `api-key: <key>` request header (**S**) | `X-YVP-App-Key: <key>` request header, not `Authorization` (**T**) |
| Key kind | Private key tied to the account (**S**) | App Key from platform.youversion.com. One skill guide calls it not secret; the React SDK docs say treat it as sensitive (**T**, conflicting) |
| Official advice on browsers | The Books, Bibles and Search guides say not to use the key in client-side JavaScript (**S**) | The JS SDK guidance says server-side or build time; the core package lists browsers as a supported environment (**T**, conflicting) |
| Restrict a key to our domain | Not documented in anything found (**?**) | Not documented (**?**). The OAuth redirect URI must be registered (**S**), which restricts sign-in, not content calls |
| What readers can see | The key, in the network panel, for any key we ship | The same |
| Login for the reader | None for content (**S**) | None for content with an App Key (**T**). "Sign in with YouVersion" is OAuth 2.0 with PKCE, a public client with no secret, for user data such as highlights (**S**) |
| CORS from a browser | **?** The `api-key` header forces a preflight, so the server must answer `Access-Control-Allow-Headers: api-key`. Not documented in anything found | **?** One report says a 429 response had no CORS header (**T**), so a rate-limited call fails opaquely in a browser |
| Works with no server | Only by placing the key in public JavaScript | Same, plus PKCE sign-in needs no server |

What this means for the owner's rule (no Worker script, no R2, no paid plan):

- A hidden key needs code that runs on a server we control. On Cloudflare that is a Worker or a Pages Function. The rule rules that out. So any key in the site is public, and anyone can copy it, burn the quota, or use it elsewhere. If neither provider can restrict a key by origin, the providers must accept that risk in writing.
- One shared key means one shared quota for every reader. Plan for the cap being reached.
- Alternative A, reader's own key: Settings has a "Use my API.Bible key" field, stored in `localStorage`. No secret is shipped and the quota is per reader. API.Bible's free keys are for non-commercial use (**S**) and each reader would accept the terms themselves. Ask whether this fits the owner's grant, since the grant was made to the site.
- Alternative B, reader signs in to YouVersion: no key issue for user data, but content calls still use the App Key.
- Origins to test for CORS, from the owner's machine with the key set in the shell only: the stage `*.workers.dev` host, the production `*.workers.dev` host, any custom domain, and `http://localhost:8000`. Probe:

      curl -si -X OPTIONS "https://rest.api.bible/v1/bibles" \
        -H "Origin: https://<our-origin>" \
        -H "Access-Control-Request-Method: GET" \
        -H "Access-Control-Request-Headers: api-key" | head -20

  Repeat for `https://api.youversion.com/v1/bibles` with `x-yvp-app-key`. Then repeat with a real `GET` and a key, and read `Access-Control-Allow-Origin`. If the header names only specific origins, our origins must be registered.

## 3. Terms that matter

The owner's grant may differ from the public terms. These are the public ones.

| Topic | API.Bible | YouVersion Platform |
|---|---|---|
| Caching | Allowed, and "recommended" (**S**, Express Licensing FAQ). Cached content must be refreshed at least every 30 days; 14 days is the recommendation (**S**; the older FAQ says 14). No notice is sent when text changes (**S**). Cached data stays under 500 consecutive verses (**S**) | Conflicting: the error-code page tells developers to cache to stay under rate limits (**T**); other projects avoid permanent copies (**T**). Per-publisher (**T**) |
| Offline storage, service worker, localStorage, IndexedDB | Not addressed in anything found (**?**). A third-party review says downloading whole Bibles needs written consent (**T**) | **?** |
| Altering text | Modification of content is not permitted (**S**) | **?** |
| Format | Copyrighted content is for use only in the format provided (text or audio) (**S**) | **?** |
| Attribution | Show each version's copyright with the text, on the About or Settings page, plus a short citation (for example "NASB") after quoted text; the Terms give a citation form with "Used by permission" and "All rights reserved" (**S**). A translation's own rules may be stricter (**T**) | Always show the version's attribution with the text; the SDK refetches version metadata on each call so it stays current (**S**) |
| Usage reporting | FUMS is part of the license for web display (**S**). See below | **?** |
| Redistribution, sub-licensing | Sub-licensing is not permitted (**S**) | Per translation (**T**) |
| Commercial use | Defined broadly: ads, sponsorship, freemium, paid access. Needs approval or an express license (**S**) | Reported: ads or paid features can end access (**T**) |
| Side by side with other texts, search, highlight, annotate, export, print, send to other services | None of these is addressed in anything found (**?**). Express-license and per-version rules decide | **?** |
| AI | Training on copyrighted content, and sending it to an LLM as prompt context, are prohibited (**S**) | Conditions apply (**T**) |
| Splitting text into words in our script | **?** (read-only DOM use is probably acceptable, since the text is not changed; ask) | **?** |

### FUMS (API.Bible)

Sources: https://docs.api.bible/guides/fair-use, https://docs.api.bible/resources/fair-use, https://care.api.bible/article/417-understanding-fums (all **S**).

- Add `fums-version=3` to each scripture request. The response `meta` then holds `fumsToken`. Older pages show `fumsId` and `fumsv2.min.js`; use v3.
- In a browser, load `https://pkg.api.bible/fumsV3.min.js`, then call `fums("trackView", fumsToken)` when the text is shown. An array of tokens is allowed. Optional: `fums("config", { userId })`.
- Without a script: a GET to `https://fums.api.bible/f3` with parameters `t` (token), `dId`, `sId`, `uId`. The docs offer it for apps not accessed through a browser (**S**). Whether a browser app may use it is **?**.
- The docs say no names, emails or other personal data are collected (**S**). The reader's browser still contacts a third party, so our privacy statement must say so.
- Ad blockers may block the tracker. Whether that breaches the license is **?**.
- Our CSP has `script-src 'self'`, so the script is blocked until a host is added. A beacon image to `fums.api.bible` already passes `img-src https:`.
- Whether cached text must report again each time it is displayed is **?**.

## 4. Feature by feature

Legend: **Works**, **Limits** (works, with a limit or a condition), **No** (cannot, or must be blocked).

| Feature | Verdict | Notes |
|---|---|---|
| Reading, scrolling, chapter navigation | Limits | One call per chapter (`getChapter` in `site/js/core/data.js`), memory-cached for the session. Needs a connection, a working key, quota, and CORS. Infinite scroll multiplies calls; load only when near the viewport. FUMS call per view |
| Side by side, line by line | Limits | Technically the same as other texts, since the viewer joins versions by verse number. Whether the terms allow our text next to other texts is **?**. Ask |
| Compare: word by word diff (`align.js`, `variants.js`) | Limits | Only reads the text in memory. Treat as processing the text; ask |
| Verse menu: copy, share | Limits | `quoted()` in `site/js/viewers/select.js` copies "text, reference, version". It must add the copyright line and respect the quote limit (**?**; the 500 verses figure is for display). Share links carry only references and are fine |
| Highlights | Works | Stored as references, no text |
| Notes | Works | Notes store references and the reader's words |
| Notes export (Markdown includes verse text) | No, unless permitted | Export is a copy that leaves the page and the 30-day rule. Export references and notes only for remote texts, or get permission |
| Search, site-wide | No | The site scans local book files. Scanning a remote text means downloading all of it, which caching rules and quota forbid |
| Search, per text | Limits | Use the provider's search (API.Bible: one Bible per call, wildcards, paged). Results are verse references plus plain text. Costs one call per query and page. The folding, `"phrase"`, `a | b` and highlight logic in `site/js/core/text.js` can run on the returned verses only |
| Search, regex-like | No | The provider's wildcards (`?`, `*`) are the nearest. Our own regex only works on what is already loaded |
| Concordance, Strong's links | No | None of the documented content carries Strong's numbers, lemmas or morphology. Only HTML structure: verse spans, headings, words of Jesus, notes (**T**; confirm in a sample response). So no word-by-word, no original-word click, no "other verses that use this word" |
| English-to-original matching (reverse lookup from KJV renderings) | No | Needs tagged text. The site's labelled "possible" matching is KJV-only |
| Word definition on tap (`wordpop.js`) | Limits | Without tags, a tap on a remote word can only act like an untagged version: dictionary by plain word and language |
| Press and hold lookup (`holdlookup.js`, `wordlookup.js`) | Works, if allowed | Needs only plain words and `lang` on the host element. All dictionaries are local static data, so no text is sent anywhere. Set `lang` on the rendered chapter. Ask whether reading a word under the pointer counts as "processing" |
| Cross references (site's own, by verse) | Works | They are our data keyed by KJV verse; the verse numbers must map (see versification) |
| Provider notes and cross-references (`include-notes`) | Limits | Part of the content; shown with it; subject to the same terms |
| Commentary, study notes keyed by verse | Works | As long as the verse mapping is right |
| Offline mode, "Make available offline" (`site/js/ui/offline.js`) | No | Not offered. Terms are silent on offline; a 30-day refresh cannot be guaranteed offline. A remote text shows "Needs a connection" |
| Service worker cache (`site/sw.js`) | No (keep out) | Today only `?v=` hash URLs under `/data/` are stored (`crossData`, `immutable`), and any other cross-origin request falls through. API URLs match neither, so the worker already leaves them alone. Keep it so. A change to cache them needs the providers' written permission and a 30-day expiry |
| Printing, handouts (`print.js`, `handout.js`) | Limits | Print is a display on paper; whether it is allowed is **?**. Print the copyright line with it |
| Reading plans (`plans.js`) | Works | A plan is references; text loads on open |
| Library entry | Works | Needs a new label; see section 5 |
| Sources pane (`sources.js`) | Works | Show the provider, the grant, the live copyright text, and "loaded at read time, not stored here" |
| Verse numbering | Limits | See below |
| Red-letter | Limits | HTML marks words of Jesus (**T**); the site's own `red.json` does not apply |
| Hebrew and Greek originals | N/A | Not part of these grants |

### Versification

API.Bible gives each verse two ids: `id`, numbered by that translation, and `orgId`, numbered by one standard versification that API.Bible maps every translation to (**S**, https://docs.api.bible/resources/referencing-verses). Passage calls take `use-org-id`, and a Bible can carry `mappedVerses` for renumbered ids (**S**). Psalm superscriptions are the example: counted as verse 1 in the standard, and not counted in many English translations. The standard's name is not stated in anything found (**?**); it is not necessarily KJV.

The site uses KJV numbering everywhere and converts in `scripts/versify.py` at build time. A remote text cannot be converted at build time, so each remote item needs a declared scheme in the manifest (for example `"numbering": "english"`) and a conversion at fetch time. For English-numbered Bibles such as the NIV this is the identity for almost every verse. Verses a translation omits (for example Matthew 17:21) arrive empty and should show as absent, as the viewer already does for a `null` verse. Non-English Bibles in the grant (Spanish, Portuguese, others) need a check per text against the table in `versify.py`. Use `orgId` only if the standard turns out to match one the script knows.

## 5. Design sketch

### Manifest item

A new type, `remote`, alongside `bible`. It carries no data files and no `h` hash:

    { "id": "niv-live", "type": "remote", "provider": "apibible", "bibleId": "<from the owner's grant>",
      "name": "...", "short": "NIV", "lang": "en", "numbering": "english", "books": ["Gen", "..."],
      "license": "Licensed by Biblica; loaded at read time", "fums": true }

No key appears in the manifest or the repo. The key is supplied outside the commit: a build-time variable into a generated file such as `site/config.local.js` that is not committed, or a reader's own key from `localStorage`. A key written into the deployed files is still public to readers; the repo rule is the only thing it satisfies.

### Code

| File | Change |
|---|---|
| New `site/js/core/remote.js` | Provider adapters: build the URL, send the header, fetch a chapter, convert provider HTML to the site's verse list (array of strings, 1-based by KJV number), sanitize, return `meta.fumsToken`. Timeout, one retry, `Retry-After` handling, a per-session memory cache, and a request queue limited to a few calls a second |
| `site/js/core/data.js` | In `hasBook`, `getBook`, `getChapter`, `getRed`, `getNative`, `getExtra`, `getXrefs`: if `item(id).type === 'remote'`, call `remote.js`. `isText` must include `remote`. `getBook` must not go through `dataFetch` or `bundles.js`. Return `null` for a failed chapter so the viewer shows its existing "not available" state |
| `site/js/viewers/bible.js` | Show copyright under each remote chapter; send FUMS after render; a clear "Needs a connection" message; no word-tagging, so no click-to-Strong's |
| `site/js/viewers/select.js` | `quoted()` appends the copyright line for a remote text and enforces the permitted quote size |
| `site/js/core/notesexport.js`, `site/js/viewers/notes.js` | Skip verse text for remote items unless permitted |
| `site/js/viewers/handout.js`, `site/js/viewers/print.js` | Add the copyright; block if the terms say so |
| `site/js/ui/offline.js` | `offlineSection` and `filesOf`: leave remote items out |
| `site/js/ui/versions.js`, `site/js/ui/library.js` | List remote items under Bible Versions with a "Live" label |
| `site/js/viewers/sources.js` | A group "Licensed, loaded live": provider, license, copyright text, quota notice. The existing groups assume a license field and a stored text |
| `site/sw.js` | No change needed. Add a test that an API URL is never cached |
| `site/index.html` | CSP, below |
| `scripts/build.py`, `config/sources.json`, `NOTICE.md` generation | Accept the `remote` type with no data, record the license note without text; keep `stage.py` and the lock file out of it |
| `tests/` | Remote adapter with a recorded fixture (written by hand, not copied from a licensed text); CSP test; SW passthrough |

### CSP

Today: `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; ...`. There is no `connect-src`, so `fetch` to other origins is blocked by `default-src`. Add only the hosts used:

    connect-src 'self' https://rest.api.bible https://api.youversion.com https://fums.api.bible
    script-src 'self' https://pkg.api.bible        (only if the FUMS script is used)
    style-src 'self' 'unsafe-inline' <YouVersion CSS host>   (only if its Bible stylesheet is used; **?**)
    font-src 'self' <YouVersion font host>                    (**?**)

Add the minimum, and drop `script-src` if the beacon is acceptable. Provider HTML must be sanitized (allow-list of tags and classes) before it enters the page, because `script-src 'self'` does not stop injected markup that changes the page or leaks data.

### Errors and offline

Show a one-line state inside the pane, not a toast: "Needs a connection" (offline), "This text is busy; try again later" (429, with the `Retry-After` time), "This text isn't available right now" (401, 403, 5xx, or CORS). A failure never blocks the other panes. Never fall back to stale cached text beyond 30 days. If a memory or `Cache Storage` copy is ever allowed, store a timestamp and delete after 30 days.

### Library wording

"Live Bibles. These are loaded from the publisher's service each time you read them. They are not stored on this site, they need a connection, and they are not part of Make available offline. Copyright and permission are shown with each text. Search covers one text at a time. Word study links are not available for them." Each item shows its copyright text exactly as the provider returns it.

## 6. Effort and risk

Hours of Claude's working time. Testing with real keys is the owner's.

| Part | Hours |
|---|---|
| First spike: CORS and response shapes for the owner's two keys | 1 to 2 (needs the owner's key) |
| `remote.js` adapters for both providers, HTML to verses, sanitizing | 6 to 8 |
| Manifest type, build validation, data.js branches | 3 to 4 |
| FUMS and CSP | 2 |
| Copyright display, quote limits, export and print rules | 3 |
| Per-text search through the provider | 3 |
| Versification per remote text | 2 to 3 |
| Library, Sources, error and offline states | 3 |
| Tests and documentation | 3 to 4 |
| Reader-supplied key option (Settings, storage, validation) | 2 to 3 |
| Total | about 25 to 33 |

Risks, in order:

1. CORS may not allow browser calls. Then the design does not work without a server, and the owner's rule would have to change or a provider would have to allow our origins.
2. A public key, one quota. Copying or heavy use can exhaust it. No domain lock is documented.
3. The terms may forbid pieces we assumed (side by side, word processing, export, print, any storage).
4. Providers change the API; there is no change notice for text, and the HTML class names are not a stable contract (**?**).
5. Third-party requests (FUMS) change the site's privacy statement.

## 7. What needs a decision or written permission

| Item | Who |
|---|---|
| Browser calls with a key in public JavaScript, with no domain restriction | API.Bible, YouVersion (and the owner) |
| Reader-supplied keys under the owner's grant | API.Bible, YouVersion |
| Quota plan, and what happens at the limit | Owner, API.Bible |
| Any caching beyond memory (including `localStorage`, `Cache Storage`, the service worker) and any offline use | Biblica, API.Bible, YouVersion |
| Side-by-side display and word-by-word comparison with other texts | Biblica |
| Splitting text into words in our script, press-and-hold lookup | Biblica |
| Copy, share and quote limits | Biblica |
| Notes export and handout or print with verse text | Biblica |
| Per-text search through our own scan | Not offered; provider search only |
| FUMS beacon without the script; behaviour for cached views | API.Bible |
| Exact copyright and citation text for each Bible | Biblica |
| Whether the grant covers a custom domain and the workers.dev hosts | API.Bible, YouVersion |
| Privacy statement wording for third-party calls | Owner |

## 8. Questions to send the providers

1. Do `rest.api.bible` and `api.youversion.com` return `Access-Control-Allow-Origin` and `Access-Control-Allow-Headers: api-key` (and `x-yvp-app-key`) for browser calls from our origins? Do error and 429 responses carry CORS headers?
2. Can a key be limited to named origins or referrers? If not, is a public key in a static site acceptable?
3. May each reader use their own free key inside our site?
4. What are the quotas on our plan, per key and per time, and is there a way to see usage?
5. Which of these are allowed for each Bible in our grant: browser caching (memory, `localStorage`, `Cache Storage`, service worker), offline use, prefetching a chapter ahead, and for how long?
6. Is the 500-verse limit about display, about cache, or both? Does it count across cached chapters?
7. May our scripts read the text to split it into words, and may we show it next to other texts, compare it word by word, highlight, annotate, print, and export notes that include verses?
8. Exactly what copyright and citation text must each Bible show, where, and how is it kept current?
9. Is the FUMS beacon (`fums.api.bible/f3`) acceptable instead of the script from `pkg.api.bible`? Must a cached view report again?
10. Does the content carry any word tags (Strong's, lemma, morphology) for any Bible in our grant, in any format (USX, JSON)?
11. Which versification does `orgId` use, and which mapping applies to each of our Bibles?
12. Does YouVersion's Bible content need the reader to sign in in any case, and what are its rate limits per App Key?
13. How are changes to the text, or the withdrawal of a Bible, announced?

## Sources read

All read as search summaries on 2026-12-22, not as full pages (see the top of this document).

- API.Bible docs: https://docs.api.bible/ , https://docs.api.bible/guides/passages , https://docs.api.bible/guides/search , https://docs.api.bible/guides/fair-use , https://docs.api.bible/resources/fair-use , https://docs.api.bible/resources/referencing-verses , https://docs.api.bible/quick-start/rate-limiting , https://docs.api.bible/quick-start/authentication , https://docs.api.bible/common-questions , https://docs.api.bible/your-account/plans-pricing
- API.Bible help center: https://care.api.bible/article/401-caching-content , https://care.api.bible/article/396-licensing-policies-quick-reference , https://care.api.bible/article/405-express-licensing-faqs , https://care.api.bible/article/404-how-api-bible-handles-verse-queries , https://care.api.bible/article/417-understanding-fums , https://care.api.bible/article/386-what-if-i-want-to-train-ai-with-a-copyright-bible
- API.Bible terms: https://api.bible/terms-and-conditions , https://api.bible/faq
- YouVersion: https://developers.youversion.com/api/bibles , https://developers.youversion.com/guides/display-bible-html , https://developers.youversion.com/error-codes , https://developers.youversion.com/sign-in-apis , https://developers.youversion.com/sdks/javascript
- Third party (leads only): https://dev.to/arvavit/4-footguns-integrating-youversions-new-platform-api-and-a-clean-verse-of-the-day-2087 , https://github.com/youversion/platform-sdk-react , https://github.com/eugenius1/bible-version-sync/pull/43
