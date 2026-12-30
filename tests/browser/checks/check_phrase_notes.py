from kit import check, expect


def shown(site):
    return site.pane("lexicon") if site.phone else site.page.locator(".wordpop")


def phrase(site):
    """The note; the small popup of a wide screen has it folded."""
    note = shown(site).locator(".ph-note")
    if not site.phone:
        note.locator("summary").click()
    return note


@check("Tapping a word of the Greek shows the note on its phrase, and what kind of figure it is")
def greek_phrase(site):
    site.open("#John.3.16&o=nestle1904")
    site.verse("John.3.16").locator(".cell", has_text="σμον").first.click()
    note = phrase(site)
    expect(note).to_contain_text("Metonymy")
    expect(note).to_contain_text("refers to the people who live in it")
    expect(note).to_contain_text("Written for Bible translators")
    note.locator("button", has_text="All notes on this verse").click()
    expect(site.pane("notes")).to_contain_text("refers to the people who live in it")


@check("Tapping an English word shows the note, and says that the match is made by computer")
def english_phrase(site):
    site.open("#John.3.16&o=kjv")
    site.verse("John.3.16").locator(".w", has_text="world").first.click()
    note = phrase(site)
    expect(note).to_contain_text("σμον")
    expect(note).to_contain_text("matched by computer")


@check("An old word of the King James Version shows its old sense")
def old_word(site):
    site.open("#1Thess.4.15&o=kjv")
    site.verse("1Thess.4.15").locator(".w", has_text="prevent").first.click()
    expect(shown(site).locator(".ph-old").first).to_contain_text("Go before; precede.")
