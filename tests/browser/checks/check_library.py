from kit import check, expect


def open_language_groups(section):
    """Every language group starts minimized, so open them before looking for an entry."""
    for _ in range(50):
        closed = section.locator('button.lh2[aria-expanded="false"]')
        if closed.count() == 0:
            return
        closed.first.click()


@check("Every section of the Library opens its first entry")
def every_section(site):
    """Reads the sections from the Library itself, so a new one is covered without any change here."""
    site.open()
    sections = [b.get_attribute("data-k") for b in site.library().locator("button.gh").all()]
    assert sections, "the Library has no sections"
    broken = []
    for key in sections:
        site.open()
        site.page.evaluate("localStorage.clear()")
        site.open()
        library = site.library()
        header = library.locator(f'button.gh[data-k="{key}"]')
        if header.get_attribute("aria-expanded") == "false":
            header.click()
        section = library.locator("section.group").filter(has=site.page.locator(f'button.gh[data-k="{key}"]'))
        open_language_groups(section)
        entry = section.locator('button[data-k^="it:"], button[data-k^="book:"]').first
        name = entry.inner_text().split("\n")[0]
        try:
            entry.click()
            body = site.page.locator("#panes .pane .pbody").last
            expect(body).not_to_be_empty()
            expect(body).not_to_contain_text("Loading")
            expect(body.locator(".muted", has_text="could not be")).to_have_count(0)
        except AssertionError:
            broken.append(f"{key}: {name}")
    assert not broken, "these did not open: " + ", ".join(broken)
