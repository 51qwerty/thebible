# Who's who and family trees

`content/people/theographic/` holds every person in Theographic Bible Metadata (CC BY-SA 4.0), at the commit the maps use
(`config/people.json`). `scripts/people.py` makes it from `sources/people/` and the map's verse and place tables.

## Check

`python3 scripts/verify/people.py` reads the source files again: 3,068 people, 8,927 family links, 28,272 verse
references and 9,895 person-chapter pairs, 0 differences (2026-12-24). It compares names, titles, other names, sex, years,
places, groups, family links and verses. The facts themselves are Theographic's and were not checked against Scripture.

## What the site changes

- Easton's dictionary text in the people table is left out; the library has Easton's on its own.
- Years are shown as BC and AD (the source counts 1 BC as year 0).
- Jesus: the source lists Joseph as his father. The site labels Joseph "legal father" and points to Matthew 1:18–25 and
  Luke 1:34–35; 3:23. The data is unchanged.

## Known faults in the source, kept as they are

From `data-quality/issues.yaml` at the pinned commit:

- DQ-0014: the other names of Jesus and God include common words.
- DQ-0099, DQ-0100: some verses are tagged to the wrong person of the same name (both kings Joash, both Jehorams and others).
- DQ-0101, DQ-0102: some verses and a few named people are missing.
- DQ-0104: likely duplicate records (Huram and Hiram, Rahab and Rachab and others).
- DQ-0105: some marriages have no partner link.
- DQ-0106: "Portius" for Porcius; Carchemish (2 Chronicles 35:20) is listed as a person.
