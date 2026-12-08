# Strong's Word Junction Mapping Evaluation

**Date:** 2026-03-12
**Branch:** `jdm/biblestudy_osisjson`
**File under review:** `scripts/dataimport/importers/strongs_junction.py`

---

## 1. Root Cause — Why Position-Based Alignment Fails

The current importer uses a **position-based 1-to-1 alignment** strategy: it collects Strong's IDs from
Hebrew `<w>` elements in document order (positions 0, 1, 2, …) and maps each to the KJV English word at
the same ordinal position in `bible_word`.

This is fundamentally broken because **Hebrew word count != KJV word count** at the verse level, and
because **word order differs significantly** between the two languages.

### Genesis 1:1 — Concrete Example

KJV text: *In the beginning God created the heaven and the earth.* → **10 English words**

morphhb `<w>` elements: **7 Hebrew word tokens**

| Hebrew pos | morphhb lemma | Strong's ID | Hebrew word text | What English word(s) it maps to (correct) |
|---|---|---|---|---|
| 0 | `b/7225` | H7225 | בְּ/רֵאשִׁ֖ית | "In the beginning" (KJV words 1, 2, 3) |
| 1 | `1254 a` | H1254 | בָּרָ֣א | "created" (KJV word 5) |
| 2 | `430` | H430 | אֱלֹהִ֑ים | "God" (KJV word 4) |
| 3 | `853` | H853 | אֵ֥ת | (direct object marker — untranslated in KJV) |
| 4 | `d/8064` | H8064 | הַ/שָּׁמַ֖יִם | "the heaven" (KJV words 6, 7) |
| 5 | `c/853` | H853 | וְ/אֵ֥ת | "and" + untranslated marker (KJV word 8) |
| 6 | `d/776` | H776 | הָ/אָֽרֶץ | "the earth" (KJV words 9, 10) |

**What position-based alignment actually stores:**

| Hebrew pos | Strong's ID | KJV word at same pos | KJV word text | Correct? |
|---|---|---|---|---|
| 0 | H7225 | pos 0 | "In" | Wrong (H7225 = "beginning", not "In") |
| 1 | H1254 | pos 1 | "the" | Wrong (H1254 = "created") |
| 2 | H430 | pos 2 | "beginning" | Wrong (H430 = "God") |
| 3 | H853 | pos 3 | "God" | Wrong (H853 is untranslated) |
| 4 | H8064 | pos 4 | "created" | Wrong (H8064 = "heaven") |
| 5 | H853 | pos 5 | "the" | Wrong |
| 6 | H776 | pos 6 | "heaven" | Wrong (H776 = "earth") |
| — | — | pos 7–9 ("and the earth") | unmapped | Missing |

Every single mapping for Gen 1:1 is wrong under the current strategy.

### Why the mismatch is structural (not a one-verse anomaly)

Three independent sources of misalignment compound each other:

1. **Compound Hebrew words expand to multiple English words.** The Hebrew token `b/7225`
   (בְּרֵאשִׁית — "in [the] beginning") translates as THREE KJV words: "In", "the", "beginning".
   The prefix `ב` (bet = "in/with/by") and the lack of a separate definite article in Hebrew mean
   one source position covers three target positions.

2. **Hebrew untranslated function words have no KJV equivalent.** The direct object marker `אֵת`
   (H853) appears twice in Gen 1:1 but is untranslated in KJV. Its two source positions consume
   KJV slots that don't correspond to any English word.

3. **Hebrew and English word order differs.** Hebrew VSO (verb–subject–object) vs. English SVO means
   the verb (H1254 "created") appears before the subject (H430 "God") in Hebrew, but after it in
   English KJV ("God created").

---

## 2. morphhb Compound Lemma Format

### Prefix codes (before `/` in compound lemmas)

These are **morphological prefix codes**, not Strong's numbers. They represent inseparable Hebrew
particles that attach to the following root word:

| Code | Hebrew letter | Meaning | Example lemma | Notes |
|---|---|---|---|---|
| `b` | בְּ (bet) | "in", "with", "by" | `b/7225` | Preposition; sometimes mapped to H1119 |
| `c` | וְ (waw) | "and", "but", "also" | `c/853` | Conjunctive waw |
| `d` | הַ (he) | "the" (definite article) | `d/8064` | Definite article; no Strong's number |
| `k` | כְּ (kaf) | "as", "like" | `k/3651` | Comparative preposition |
| `l` | לְ (lamed) | "to", "for" | `l/430` | Preposition |
| `m` | מִ (mem) | "from" | `m/776` | Preposition |
| `s` | שֶׁ (shin) | "which", "that" | `s/1254` | Relative particle |

Multiple prefixes stack: `c/d/776` = waw + definite article + H776.

**The prefix codes are NOT Strong's numbers.** They are stripped by `_parse_lemma`, which takes only
the numeric portion after the final `/`.

### Trailing letter qualifiers (after the number)

A trailing letter after a space disambiguates between multiple roots sharing the same Strong's number:

| Lemma | Meaning |
|---|---|
| `1254 a` | H1254, root sense A (בָּרָא = "to create") |
| `1254 b` | H1254, root sense B (בָּרָא = "to cut down") |
| `7363 b` | H7363, alternate root sense |
| `5921 a` | H5921, alternate usage |

The letter qualifier **must be stripped** when looking up `bible_strongs.strongs_id`. The integer ID
alone is the canonical key.

### The `strong:H####` format (osmhb.xml)

The `sourceMaterials/osis-bibles/he/osmhb.xml` file uses SWORD-style lemma encoding:

```
strong:H7225    → H7225 → int 7225  (positive Hebrew)
strong:H0430    → H0430 → int 430   (leading zeros stripped by int())
strong:G2316    → G2316 → int -2316 (negative Greek)
```

This format does NOT use compound prefixes — each `<w>` has exactly one `strong:H####` lemma, and
the Hebrew prefix letters are merged into the word text rather than encoded in the lemma.

### osmhb vs. morphhb comparison for Gen 1:1

| Source | `<w>` count | Prefix encoding |
|---|---|---|
| morphhb | 7 | Lemma encodes prefix: `b/7225`, `d/8064`, etc. |
| osmhb | 7 | Prefix folded into word text; lemma is `strong:H7225` only |

Both have 7 elements for Gen 1:1 — same fundamental count mismatch with KJV's 10 words.

---

## 3. What the Current Importer Actually Stores

The importer's `_import_ot` method does this for each verse:

```python
for pos, strongs_id in enumerate(strongs_list):
    if pos >= len(kjv_word_ids):
        break
    word_id = kjv_word_ids[pos]   # position in KJV words, not semantic alignment
    batch.append({'strongs_id': strongs_id, 'word_id': word_id, 'word_end_id': word_id})
```

`kjv_word_ids[pos]` is the KJV word at the SAME ORDINAL as the Hebrew source word. This is wrong
whenever (a) the Hebrew and KJV word counts differ, or (b) word order differs.

**Gen 1:1 actual vs. expected storage:**

| strongs_word_junction row | strongs_id | word_id (KJV pos) | KJV word at that pos | Should be |
|---|---|---|---|---|
| 1 | 7225 | pos 0 = "In" | "In" | "beginning" (pos 2) |
| 2 | 1254 | pos 1 = "the" | "the" | "created" (pos 4) |
| 3 | 430 | pos 2 = "beginning" | "beginning" | "God" (pos 3) |
| 4 | 853 | pos 3 = "God" | "God" | untranslated (no KJV word) |
| 5 | 8064 | pos 4 = "created" | "created" | "heaven" (pos 6) |
| 6 | 853 | pos 5 = "the" | "the" | untranslated conjunctive |
| 7 | 776 | pos 6 = "heaven" | "heaven" | "earth" (pos 9) |

KJV positions 7, 8, 9 ("and", "the", "earth") receive no Strong's mapping at all.

**Expected Gen 1:1 correct mappings** (derived from osmhb word order + KJV text):

| Strong's | KJV word | KJV pos (0-based) | Notes |
|---|---|---|---|
| H7225 | "beginning" | 2 | "In" and "the" are from the ב prefix |
| H1254 | "created" | 4 | VSO→SVO reorder |
| H430 | "God" | 3 | |
| H853 | (unmapped) | — | Direct object marker, no KJV equivalent |
| H8064 | "heaven" | 6 | "the" is from the ה prefix |
| H853 | (unmapped) | — | Second occurrence, waw+marker |
| H776 | "earth" | 9 | "the" is from the ה prefix |

---

## 4. NT Gap

The NT Strong's situation is entirely different from the OT:

- `sourceMaterials/osis-bibles/de/elb1871strnt.xml` is the **German Elberfelder 1871** New Testament.
  It is a German translation, not an English KJV source.
- Its `<w>` elements do carry `lemma='strong:H####'` annotations (Greek numbers mislabelled with
  H-prefix), but these map to German word positions in a German text — not KJV English positions.
- There is **no KJV NT with word-level Strong's** in the available source materials.
- The current NT importer attempts to align Elberfelder German Strong's positions to KJV English
  word positions, which is doubly wrong: wrong language, wrong word order.

---

## 5. Fix Strategy A — Quick: Correct Lemma Parsing Only

**Scope:** Fix `_parse_lemma()` so all morphhb/osmhb lemma formats are parsed correctly. Do NOT
change the positional alignment logic.

**What this fixes:**
- Ensures `b/7225` correctly yields `[7225]` and NOT `[b, 7225]`
- Ensures `1254 a` yields `[1254]` and NOT `[1254, a_letter]`
- Ensures `strong:H0430` yields `[430]` (already works via `int()`)
- Ensures `_extract_verse_strongs_from_file` collects all IDs from a `<w>` with multiple lemmas

**What this does NOT fix:** The positional misalignment. Gen 1:1 will still have 7 Hebrew positions
mapped to the first 7 of 10 KJV words, all in wrong positions.

**Current status of `_parse_lemma`:** The existing implementation already handles all morphhb formats
correctly (confirmed by manual testing). The `.extend(ids)` call in `_extract_verse_strongs_from_file`
already collects all IDs. No functional bugs exist in lemma parsing as of the current codebase.

**Benefit of Strategy A alone:** Near-zero improvement for alignment accuracy, but ensures data
integrity — no phantom Strong's numbers injected from prefix letter codes being misread as integers.

---

## 6. Fix Strategy B — Proper OT: KJV+Strong's Tagged Source

The only correct fix for OT word-level alignment is a source file that has **KJV English words
already tagged with their Strong's numbers** — so we map English→Strong's directly, with no
cross-language alignment needed.

### Recommended sources

**Option B1: OSHB/Open Scriptures KJV with Strong's**
- URL: `https://github.com/openscriptures/strongs` or `https://www.crosswire.org/sword/modules/desc/kjvs`
- The Crosswire SWORD `KJVS` module (King James Version with Strong's) contains every KJV word
  tagged with its Strong's number.
- Import strategy: parse SWORD module → each English word is a `<w>` with `lemma="strong:H####"` or
  `lemma="strong:G####"` → exact 1-to-1 mapping to `bible_word` rows.

**Option B2: eBible.org KJV with Strong's**
- URL: `https://ebible.org/Scriptures/eng-kjv_usfm.zip`
- USFM format with Strong's markers on individual words.

**Option B3: STEPBible TTESV / TOTHT dataset**
- URL: `https://github.com/STEPBible/STEPBible-Data`
- The `TOTHT` (Translators Amalgamated OT Hebrew Text) dataset maps Hebrew morphology to KJV
  translation with word-by-word Strong's alignment including explicit multi-word spans.

**Recommended approach for implementation:**

```
1. Download OSHB KJVS SWORD module or STEPBible TOTHT
2. Write a new importer: scripts/dataimport/importers/kjv_strongs.py
3. Parse English KJV words from source, each tagged with Strong's
4. Look up matching bible_word row by (version_id, book_id, chapter, verse, word_position)
5. Insert strongs_word_junction row: (strongs_id, word_id, word_end_id=word_id)
6. For multi-word spans (e.g., "the beginning" ← H7225): word_end_id = last word's id
```

This is the ONLY approach that produces semantically correct Strong's-to-KJV-word links.

---

## 7. Fix Strategy C — NT: Greek NT with Strong's

For the NT, the correct approach is a Greek source with Strong's (not the German Elberfelder):

### Recommended sources

**Option C1: Tischendorf 8th Edition Greek NT with Strong's**
- URL: `https://github.com/morphgnt/tischendorf`
- Contains Greek words tagged with Strong's G-numbers.
- Problem: Still Greek→English alignment, not KJV-native tagging.

**Option C2: SBLGNT (Society of Biblical Literature Greek NT)**
- URL: `https://github.com/morphgnt/sblgnt`
- Modern critical text; Strong's alignment requires a separate mapping table.

**Option C3: OpenText.org Syntactically Analyzed Greek NT**
- Rich morphological data but no Strong's.

**Option C4: STEPBible TNTG (Translators NT Greek)**
- URL: `https://github.com/STEPBible/STEPBible-Data`
- The `TNTG` dataset maps Greek morphology to English KJV with word-by-word Strong's alignment.
- This is the **recommended NT source** — same provider as TOTHT for the OT, consistent format.

**Option C5: Crosswire SWORD `KJVS` module (NT portion)**
- The KJVS module covers both OT and NT; the NT portion carries G-prefixed Strong's.
- Simplest option if already downloading for OT.

### NT alignment note

Unlike the OT (where Hebrew `<w>` count per verse ≈ Greek `<w>` count per verse due to similar
morphological density), the NT Greek-to-KJV alignment has smaller word count gaps because both
Greek and English are more analytical languages than Hebrew.  However, word order and untranslated
particles remain a source of misalignment — so a KJV-native source is still preferred.

---

## 8. Immediate Action — Fix `_parse_lemma()` and Update Importer

### Current status of `_parse_lemma`

After reviewing the source and testing all morphhb lemma patterns, the **current `_parse_lemma`
implementation is already functionally correct** for all documented input formats:

| Input | Expected | Actual result |
|---|---|---|
| `"b/7225"` | `[7225]` | `[7225]` |
| `"1254 a"` | `[1254]` | `[1254]` |
| `"430"` | `[430]` | `[430]` |
| `"d/8064"` | `[8064]` | `[8064]` |
| `"c/853"` | `[853]` | `[853]` |
| `"c/d/776"` | `[776]` | `[776]` |
| `"430b"` | `[430]` | `[430]` |
| `"strong:H7225"` | `[7225]` | `[7225]` |
| `"strong:H0430"` | `[430]` | `[430]` |
| `"strong:G2316"` | `[-2316]` | `[-2316]` |
| `"strong:H976"` negate=True | `[-976]` | `[-976]` |

The `_extract_verse_strongs_from_file` function already uses `.extend(ids)` (not `.append(ids[0])`),
so multi-ID lemma attributes are correctly handled.

### What SHOULD be improved (non-breaking)

1. **Add a docstring note** to `_parse_lemma` explicitly documenting that prefix codes (`b`, `c`,
   `d`, `k`, `l`, `m`, `s`) are morphological markers, not Strong's numbers, and are intentionally
   discarded.

2. **Add a `_MORPHHB_PREFIX_CODES` constant** to make the stripping rule auditable without reading
   the regex.

3. **Add a warning log** when a compound lemma has a prefix code not in the known set, to detect
   any future source format changes.

4. **Update the module docstring** to document the NT gap clearly — the Elberfelder file has NO
   word-level data, and NT alignment is currently wrong by design.

### Known limitation to document in code

Add this comment to `_import_ot` at the alignment loop:

```python
# KNOWN LIMITATION: Hebrew word position i does not correspond to KJV English
# word position i.  Compound Hebrew words (e.g., b/7225 = "in the beginning")
# expand to multiple English words, and Hebrew VSO word order differs from
# English SVO.  This position-based mapping is a best-effort approximation.
# For accurate alignment, replace this with a KJV+Strong's tagged source
# (e.g., Crosswire SWORD KJVS module or STEPBible TOTHT/TNTG datasets).
# See: 2026_03_12_strongs_mapping_evaluation.md, Section 6 (Strategy B).
```

---

## Summary Table

| Strategy | Scope | Effort | Alignment accuracy |
|---|---|---|---|
| A: Fix lemma parser | Parse compound lemmas correctly | Already done | No change (parser was correct) |
| B: KJV+Strong's source (OT) | Replace positional alignment | High (new download + importer) | Correct |
| C: Greek NT+Strong's source | Replace NT Elberfelder usage | High (new download + importer) | Correct |
| Immediate: Add warning log | Detect unknown prefix codes | Low | No change |

**Recommended immediate steps:**
1. Add the `# KNOWN LIMITATION` comment to `_import_ot` alignment loop
2. Add a warning log for unrecognized morphhb prefix codes in `_parse_lemma`
3. Open a ticket/note for Strategy B (STEPBible TOTHT OT) and Strategy C (STEPBible TNTG NT)
4. Do NOT re-run the junction import until a proper source is available
