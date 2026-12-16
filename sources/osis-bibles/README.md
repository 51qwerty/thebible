# OSIS Bibles: the originals of kjv, asv, web, ylt and darby

`en/*.xml.gz` are the five OSIS files the site's first Bible texts were made from. `scripts/originals.py` converts
them into `content/bible/<id>/text.json`; their SHA-256 (uncompressed) is in `config/originals.json`.

## Where they come from

Copied from the old application this site replaces. On 2026-12-15 each was found byte-identical to
`en/<name>.xml` of https://github.com/lookitscook/osis-bibles at commit
`b9f3dbec9f28c2f206d619551acb3b2b201e50da` (2013-11-04). Later commits there change some header fields.

## Rights

The upstream README says the licence of each translation is in the `<rights>` tag of its file. They read:
"We believe that this Bible is found in the Public Domain" (kjv, asv, web, darby; some with the final full stop
missing) and "PD" (ylt). That is the publisher's statement. The upstream MIT licence covers its "other files",
which are not copied here.

Each header names "FREE BIBLE SOFTWARE GROUP" (WEB: "FREE BIBEL SOFTWARE GROUP") as publisher and an Unbound Bible
(Biola University) address as its source. Which printed edition or revision each text follows is not stated and has
not been established.

## Where the site differs

* Placeholders ("dummy verses inserted by amos", "empty verses content detected by amos") are never published. WEB
  Luke 17:36, Acts 8:37, 15:34 and 24:7 are left out, as omitted verses are.
* ASV 1 Samuel 17:20 is a placeholder in the source; the wording used is in `config/originals.json`.
* Darby's file numbers some verses as the Hebrew and Greek do, leaving empty verses. They are dropped and the rest
  of the chapter numbered as the KJV does.
* Runs of white space become one space.
