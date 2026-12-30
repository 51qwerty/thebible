from kit import check, expect

BOOK = "scan-alexander-family-worship"


@check("A scanned book says it may contain errors and links each page to its image")
def scanned(site):
    assert BOOK in [i["id"] for i in site.items("guide")], "the site has no scanned book"
    site.open(f"#John.3.16&o={BOOK}")
    site.study_full()
    pane = site.pane("guide")
    expect(pane.locator(".basis").first).to_contain_text("read from page images by software")
    pane.locator(".plist button").nth(1).click()
    expect(pane.locator(".basis").first).to_be_visible()
    link = pane.locator("a.scanpage").first
    expect(link).to_contain_text("Image of page")
    assert link.get_attribute("href").startswith("https://iiif.archive.org/image/")
