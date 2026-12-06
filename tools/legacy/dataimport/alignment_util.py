"""Shared word-alignment algorithm for version_word_alignment producers.

Used by scripts/migrate_kjv_alignment.py (KJV junction migration) and
scripts/dataimport/importers/tagged_osis.py (tagged OSIS importer).

Spec: docs/superpowers/specs/2026-06-11-bible-widget-alignment-design.md
(nth-occurrence rule, untranslated dedup).
"""


def nth_occurrence_align(
    entries: list[tuple[int, int, int]],
    owa: list[tuple[int, int]],
) -> tuple[list[tuple[int, int, int]], list[int]]:
    """Pair translation word groups with canonical token positions.

    The nth-occurrence rule: iterating *entries* in translation word order,
    each entry claims the lowest unconsumed canonical position carrying the
    same Strong's number. Canonical positions left unclaimed are returned as
    untranslated, deduplicated by position (dual Strong's tagging can put
    two OWA rows at one position — emitting both would violate the
    _vwa_unique constraint on (verse, orig_start, source)).

    Args:
        entries: [(strongs_id, trans_start, trans_end), ...] in translation
                 word-position order.
        owa:     [(position, strongs_id), ...] in canonical position order.

    Returns:
        (aligned, untranslated) where
        aligned      = [(orig_position, trans_start, trans_end), ...] in
                       entry order, and
        untranslated = [orig_position, ...] deduplicated, in *owa* iteration
                       order — callers MUST pass *owa* sorted by position for
                       the sorted-output guarantee to hold.
        Both empty when *owa* is empty (caller skips the verse).
    """
    if not owa:
        return [], []

    consumed: set[int] = set()
    aligned: list[tuple[int, int, int]] = []
    for strongs_id, trans_start, trans_end in entries:
        match = next(
            (pos for pos, sid in owa
             if sid == strongs_id and pos not in consumed),
            None)
        if match is None:
            continue
        consumed.add(match)
        aligned.append((match, trans_start, trans_end))

    untranslated: list[int] = []
    for pos, _sid in owa:
        if pos not in consumed:
            consumed.add(pos)
            untranslated.append(pos)

    return aligned, untranslated
