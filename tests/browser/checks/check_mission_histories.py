from kit import check, expect

BOOKS = ("book-livingstone-slessor", "book-judson-life", "book-underwood-korea")


@check("Mission histories are found under Church Fathers and History")
def missions_listed(site):
    items = {i["id"]: i for i in site.items("guide")}
    missing = [b for b in BOOKS if b not in items]
    assert not missing, f"the site is missing {missing}"
    site.open()
    library = site.library()
    header = library.locator('button.gh[data-k="church"]')
    if header.get_attribute("aria-expanded") == "false":
        header.click()
    section = library.locator("section.group").filter(has=site.page.locator('button.gh[data-k="church"]'))
    for book in BOOKS:
        expect(section.get_by_text(items[book]["name"], exact=False)).to_have_count(1)
