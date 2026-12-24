# Hosting growth: options beyond 20,000 files

This page compares ways to host the site as it grows to several GB, and recommends one. It was written on 2026-12-16 for hosting task C1 ("base address per content item"). It doesn't change any hosting decision. Related pages: [Hosting design](HOSTING_DESIGN.md), [Hosting](HOSTING.md), [Storage](STORAGE.md).

## Recommendation

1. **Do the bundling (C2) first and stay on one Workers Free Worker per environment.** After bundling, one Worker probably holds 5 to 15 GB of packed data. That is likely several years of growth for text works.
2. **Add the per-item base address (C1) as a small manifest field, but don't spread content over more Workers yet.** The field costs little: `dataUrl()` already applies one `dataBase` to every data file. It keeps every option below open without moving files.
3. **When a trigger in [Revisit this decision](#revisit-this-decision) fires, add one more Worker pair (stage and prod) for a whole class of content, such as `media`.** Don't spread single items over many Workers.
4. **Don't host large image sets or map tiles yourself if you can link to the holder.** Images are the content most likely to exceed the file limit.
5. **Choose the final web address before the prod launch.** Notes, highlights, and offline copies are stored per origin. A custom domain costs about $11 a year (see [Domain](#domain)).

This keeps the cost at $0, or about $11 a year with a custom domain. Traffic can't create a bill, because static asset requests on Workers Free are free and unmetered and the plan has nothing to bill.

## Starting point

Measured on a packed build in the main checkout (older content than today's, 61 items):

| Measure | Value |
|---|---|
| Files | 13,829 (68 app files, the rest in `site/data/`) |
| Size of `site/data/` | 256 MB |
| Median file size | 6 KB |
| Files over 1 MB | 10 |
| Largest file | 4.8 MB |
| Largest groups | commentary 5,300 files (48 MB), text 4,229 (73 MB), dictionaries 2,553 (38 MB) |

Built data is about a fifth of the raw size: `content/` and `sources/` together are about 1.25 GB. "Several GB" of raw sources is therefore likely about 1 to 2 GB once built and packed, unless images are added.

## Verified limits and prices

Checked on 2026-12-16. Direct page fetches failed in this environment (DNS errors), so the figures come from search-engine excerpts of the official pages listed. Read the live page before you act on a figure. **Unverified** means no official source was found.

| Fact | Value | Source |
|---|---|---|
| Static asset files per Worker version | 20,000 Free; 100,000 Paid | [Workers limits](https://developers.cloudflare.com/workers/platform/limits/) |
| Static asset file size | 25 MiB | [Workers limits](https://developers.cloudflare.com/workers/platform/limits/) |
| Workers per account | 100 Free; 500 Paid | [Workers limits](https://developers.cloudflare.com/workers/platform/limits/) |
| Worker requests | 100,000 a day on Free (Error 1027 when exceeded; resets at 00:00 UTC) | [Workers limits](https://developers.cloudflare.com/workers/platform/limits/) |
| Static asset requests | "free and unlimited"; requests that invoke the Worker script are billed as Workers requests | [Static assets billing](https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/) |
| `run_worker_first` on Free | matching requests always invoke the script and get 429 once the free quota is used | [Static assets billing](https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/) |
| Workers Paid | $5 a month minimum; 10 million requests a month, then $0.30 a million | [Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/) |
| Workers spending limit | Paid accounts only, beta (third-party sources date it 2026-11-13); covers Workers requests and CPU, not R2 or KV; "not an exact maximum bill" | [Workers spend management](https://developers.cloudflare.com/workers/platform/spend-management/), [Billing spend management](https://developers.cloudflare.com/billing/manage/spend-management/) |
| Cloudflare Pages Free | 20,000 files per site, 25 MiB per file, 100 projects per account (separate from Workers), static requests free | [Pages limits](https://developers.cloudflare.com/pages/platform/limits/), [Pages changelog 2026-01-23](https://developers.cloudflare.com/changelog/post/2026-01-23-pages-file-limit-increase/) |
| R2 | free each month: 10 GB-month, 1 million Class A, 10 million Class B operations; then $0.015 per GB-month, $4.50 and $0.36 a million operations; egress free. `r2.dev` is rate limited and not for production | [R2 pricing](https://developers.cloudflare.com/r2/pricing/), [R2 public buckets](https://developers.cloudflare.com/r2/buckets/public-buckets/) |
| GitHub Pages | published site at most 1 GB; soft 100 GB a month of bandwidth | [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) |
| GitLab Pages (GitLab.com) | site at most 1 GB | [GitLab.com settings](https://docs.gitlab.com/user/gitlab_com/) |
| Netlify Free | 300 credits a month; projects pause when credits run out (pausing is stated by third parties) | [Netlify credit plans](https://docs.netlify.com/manage/accounts-and-billing/billing/billing-for-credit-based-plans/credit-based-pricing-plans/) |
| Vercel Hobby | non-commercial use only; paused when over the included usage | [Vercel Hobby](https://vercel.com/docs/plans/hobby) |
| Backblaze B2 | first 10 GB stored free; free egress to Cloudflare and other partners; daily spending caps per category | [B2 pricing](https://www.backblaze.com/cloud-storage/pricing), [B2 caps and alerts](https://www.backblaze.com/docs/cloud-storage-data-caps-and-alerts) |
| Bunny Storage and CDN | $1 a month minimum; CDN from about $0.01 per GB in Europe and North America; monthly bandwidth limits per zone | [Bunny storage](https://bunny.net/pricing/storage/), [Bunny CDN](https://bunny.net/pricing/cdn/) |

### The 100,000 requests a day limit

The docs say static asset requests are "free and unlimited", and that the daily limit applies to requests that invoke a Worker script. They don't say in so many words that asset requests are excluded from the 100,000 count; that is the plain reading, and the `run_worker_first` note supports it. The site has no script, so the limit shouldn't apply. **To confirm:** after the first busy day, check that the dashboard shows no Worker invocations and no Error 1027.

### Terms on many Workers

The [Self-Serve Subscription Agreement](https://www.cloudflare.com/terms/) forbids use that "violates or is intended to circumvent Service-specific usage limits, quotas, or other restrictions", and scripts that "produce multiple accounts". No rule specific to Workers was found. Using a few Workers within the published cap of 100 to hold different parts of one site is a normal use of the quota. Dozens of Workers that exist only to get past the per-Worker file limit could be read as circumvention. **Unverified:** how Cloudflare reads this. Keep the number of Workers small, use one account, and ask Cloudflare before you go past about ten.

## Options compared

Costs are per year and leave out the domain (see [Domain](#domain)). "Reversal" marks an option that needs the owner to reverse the decision of 2026-12-16 (Workers Free, no Worker script, no R2).

| Option | Limits | Cost per year | Denial of wallet | Reversal |
|---|---|---|---|---|
| A. Bundling, one Worker per environment | 20,000 files, 25 MiB each | $0 | Not possible: no bill on Free | No |
| B. A plus a few more Workers, base address per item | 20,000 files per Worker, 100 Workers (50 pairs) | $0 | Not possible | No |
| C. Cloudflare Pages projects as extra stores | 20,000 files per project, 100 projects | $0 | Not possible | No, but a second product |
| D. R2 behind a custom domain | none that matter | $0 up to 10 GB and the free operations, then about $0.18 per GB a year plus operations | **No hard cap.** Cache misses, including ones forced by random query strings, become billable reads. The Workers spending limit doesn't cover R2 | Yes |
| E. Workers Paid | 100,000 files per Worker | $60 minimum | Static assets stay free. Spending limit is beta and not exact | Yes; over budget with a domain ($71) |
| F. GitHub Pages | 1 GB per site; soft 100 GB a month | $0 | No bill. GitHub can throttle or ask you to move | No (it was the interim host) |
| G. Netlify Free or Vercel Hobby | traffic-metered quotas | $0 | No bill, but heavy traffic pauses the site until the next month | Yes (new host) |
| H. Backblaze B2 behind Cloudflare | 10 GB free; 2,500 free download calls a day | $0 to a few dollars | Hard daily caps exist, but at $0 the site stops after the free calls | Yes |
| I. Bunny Storage and CDN | none that matter | from $12, plus traffic | Bandwidth limits per zone. Prepaid billing is **unverified** | Yes |

### A. Bundling alone

- **Headroom:** after C2, file count is about (app files) + (a few index files per item) + (packed size ÷ average bundle size). With 500 items at 3 small files each, 20,000 files hold about 17 GB packed at a 1 MB average, or about 4.5 GB at 0.25 MB. A whole-Bible commentary drops from about 1,500 files to about 20 to 40. The current content would need about 1,500 to 3,000 files.
- **In works:** the large works in [CONTENT_PLAN.md](CONTENT_PLAN.md), step 4, total well under 2 GB packed. They fit with room to spare. Text alone is unlikely to fill a Worker for several years at the current pace.
- **What breaks it:** images and map tiles. 5 GB of 200 KB images is 25,000 files, and images don't bundle well.
- **Manageability:** unchanged. One atomic deploy per environment, `release.sh` rollback, one origin, no CORS, and the service worker works as now.
- **Cost of bundling:** a reader may download more than they asked for. C2 already limits bundles to cases where that's small.

### B. More Workers with a base address per item (the C1 proposal)

- **Limits:** 20,000 files per Worker; 100 Workers per account, so 50 stage and prod pairs. Each pair doubles the file budget.
- **Deploys and atomic releases:** each Worker deploys atomically, but a release over several Workers doesn't. To stay safe:
  - Put the item hash in the path, not only in `?v=`, so a file never changes under one URL.
  - Deploy data Workers first and the app Worker (with the manifest) last.
  - Keep the previous release's item versions on each data Worker, so an old app and a one-step rollback still find their files. This costs files only for items that changed.
- **Stage and prod:** every data Worker needs a stage twin. The deploy workflow runs wrangler once per Worker, in order.
- **Rollback:** `release.sh prod --ref` rebuilds and redeploys every part. `wrangler rollback` per Worker is faster but must be done in the right order.
- **CORS and origins:** each Worker has its own host name, so data requests are cross-origin. Add `Access-Control-Allow-Origin: *` with a `_headers` file in each data Worker. `site/sw.js` already caches cross-origin `https` data files that carry `?v=`. **Unverified:** whether Workers routes on a custom domain can map paths such as `/media/*` to a second assets-only Worker on the same origin, and whether such requests stay free.
- **Cache:** unchanged per Worker; static assets are cached by Cloudflare.
- **Lock-in and migration:** low. The per-item base address is portable: it can point at another Worker, Pages, R2, or any static host later.
- **Verdict:** sound as a fallback, and cheap to prepare. Use it for a whole class of content, not for single items, so the number of Workers stays small.

### C. Cloudflare Pages projects

Same 20,000-file limit and free static requests, with a separate cap of 100 projects. It adds a second product and deploy tool for no gain over option B. Use it only if the Workers cap ever binds.

### D. R2 behind a custom domain (needs a reversal)

Cheap and practically unlimited, but it fails the hard requirement. R2 bills per operation and has no hard spending cap. A Cloudflare cache rule that ignores query strings and a rate-limiting rule reduce the risk but don't remove it. Activating R2 requires a payment method (**unverified** in this review). Migration from option B is easy: change the item's base address.

### E. Workers Paid (needs a reversal)

Raises the limit to 100,000 files per Worker, and static assets stay free. But $60 a year plus about $11 for a domain is over the $50 budget, and the account would then be billable for anything that invokes a script.

### F. GitHub Pages and GitLab Pages

Free and unbillable, but limited to 1 GB per site, which "several GB" exceeds. Several repositories could each serve one part at `<user>.github.io/<repo>/` (one origin). That would be a misuse of a service meant for project sites, and the history of large data repositories would grow without limit. Keep these as an emergency fallback only.

### G. Netlify, Vercel, and similar free hosts

They can't bill you on the free plans, but their quotas are metered by traffic, so an attacker can take the site offline for the rest of the month. Vercel Hobby also forbids commercial use. Cloudflare's static assets aren't metered, so they're strictly better here.

### H and I. Low-cost storage and CDNs

Backblaze B2 offers hard daily caps, and Bunny offers bandwidth limits per zone. Either way cost grows with traffic up to the cap, and then the site stops. Neither is free at several GB with real traffic. Consider them only for a large image collection that can't be linked to and doesn't fit option B.

### Other ideas

- **Link to holders:** manuscript and map images held by libraries often have IIIF or tile services. Linking costs no files, if each holder's terms allow it.
- **Range requests in one large file** (for example PMTiles for map tiles): one file replaces thousands. **Unverified:** that Workers static assets serve HTTP range requests. Files still can't exceed 25 MiB, so a large set needs splitting.
- **Internet Archive:** suitable as a public backup of public-domain sources, not as the site's host.

## Domain

A custom domain is optional: `workers.dev` works for $0. To use the owner's Porkbun domain with a Worker, point the domain's name servers at a Cloudflare Free zone and keep the registration at Porkbun. A `.com` renews at about $11.08 a year at Porkbun (third-party snapshot of 2026-10-02 at [domainoffer.net](https://domainoffer.net/tld/com/porkbun); **unverified** on Porkbun's own pages, and the owner's TLD isn't known here). Check the renewal price in the Porkbun account.

| Plan | Total per year |
|---|---|
| Options A or B on `workers.dev` | $0 |
| Options A or B with the Porkbun domain | about $11 |
| Option E with the domain | about $71, over budget |

## Revisit this decision

Review this page when any of these happens:

- A Worker passes 15,000 files (75%) after bundling. Then add one Worker pair for a class of content (option B).
- Images or map tiles are planned that would add more than about 2,000 files, or that can't be linked to.
- A file needs to be larger than 25 MiB.
- Cloudflare changes static asset pricing or limits, or begins counting asset requests against the 100,000 daily limit.
- Cloudflare objects to the use of several Workers, or the plan would need more than about ten.
- Cloudflare offers a hard, exact spending cap that covers R2, or the budget rises above about $75 a year. Then reconsider options D and E.
- Releases over several Workers start to fail or drift apart.
