from kit import check, expect


@check("Typing in the Library filter narrows the list, by title or by author")
def filtering(site):
    site.open("#John.3.16&o=kjv")
    library = site.library()
    box = library.get_by_role("searchbox", name="Filter the library")
    box.fill("pilgrim")
    expect(library.get_by_role("button", name="Pilgrim's Progress").first).to_be_visible()
    expect(library.get_by_role("button", name="King James Version")).to_have_count(0)
    box.fill("bunyan")  # the author, who is not in every title
    expect(library.get_by_role("button", name="The Holy War").first).to_be_visible()
    box.fill("zzzz no such work")
    expect(library.get_by_text("Nothing matches that.")).to_be_visible()
