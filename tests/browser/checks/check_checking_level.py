from kit import check, expect

NOTE = "of 3, as listed by the publisher (1 is the lowest, 3 the highest)"


@check("A Bible story book says its checking level on its contents and on a story")
def level(site):
    for book, level_of in (("book-obs-ar", 1), ("book-obs-en", 3)):
        site.open(f"#John.3.16&o={book}")
        site.study_full()
        pane = site.pane("guide")
        note = pane.get_by_text(f"Checking level {level_of} {NOTE}")
        expect(note).to_be_visible()
        pane.get_by_role("button", name="Next").click()
        expect(pane.locator(".guide h2")).to_be_visible()
        expect(note).to_be_visible()
