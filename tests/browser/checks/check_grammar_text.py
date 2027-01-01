from kit import check, expect


@check("A typed grammar book says it may contain errors, shows its text and links each page image")
def typed(site):
    site.open("#John.3.16&o=grammar-trench")
    site.study_full()
    pane = site.pane("guide")
    expect(pane.locator(".basis").first).to_contain_text("typed from page images by software")
    pane.locator(".plist button").nth(2).click()
    expect(pane).to_contain_text("NEITHER of these words occurs more than once")
    link = pane.locator("a.scanpage").first
    expect(link).to_contain_text("Page")
    assert link.get_attribute("href").startswith("https://iiif.archive.org/image/")
