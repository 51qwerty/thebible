from kit import check, expect


@check("Symbols that a book prints as small pictures show beside its words")
def pictures_show(site):
    if not any(i["id"] == "ccel-swete-greek-ot" for i in site.items("guide")):
        return  # the book is not in this build yet
    site.open("#Gen.1.1&o=ccel-swete-greek-ot")
    pane = site.pane("guide")
    expect(pane).to_be_visible()
    site.study_full()
    part = pane.locator("summary", has_text="Part I.").first
    if part.count():
        part.click()
    pane.get_by_role("button", name="Chapter III. The Hexapla", exact=False).first.click()
    picture = pane.locator("img.glyph").first
    picture.scroll_into_view_if_needed()
    expect(picture).to_be_visible()
    assert picture.evaluate("i => i.complete && i.naturalWidth > 0"), "the picture did not load"
    expect(pane.locator("sup").first).to_be_attached()
    assert "{img|" not in pane.inner_text() and "{^|" not in pane.inner_text(), "a mark is printed as words"
