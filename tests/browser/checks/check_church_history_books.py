from kit import check, expect


@check("A church history book is found under Church Fathers and History, not under Books")
def listed_with_church_history(site):
    wanted = [i for i in site.items("guide") if i.get("category") == "Church history"]
    assert wanted, "the site has no church history books"
    site.open()
    library = site.library()
    for key, count in (("church", 1), ("books", 0)):
        header = library.locator(f'button.gh[data-k="{key}"]')
        if header.get_attribute("aria-expanded") == "false":
            header.click()
        section = library.locator("section.group").filter(has=site.page.locator(f'button.gh[data-k="{key}"]'))
        for _ in range(50): # language groups start minimized, so open them to see what they hold
            closed = section.locator('button.lh2[aria-expanded="false"]')
            if closed.count() == 0:
                break
            closed.first.click()
        expect(section.get_by_text(wanted[0]["name"], exact=False)).to_have_count(count)
