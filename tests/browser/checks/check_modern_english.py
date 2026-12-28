from kit import check, expect


@check("The Majority Standard, Literal Standard and Free Bible versions open at a passage")
def opens(site):
    for text, words in (("msb", "God so loved the world"), ("lsv", "God so loved the world"), ("fbv", "God loved the world")):
        site.open(f"#John.3.16&o={text}")
        expect(site.verse("John.3.16")).to_be_visible()


@check("The Free Bible Version shows a psalm's title")
def title(site):
    site.open("#Ps.3.1&o=fbv")
    expect(site.page.locator("#panes .pane.t-bible").first).to_contain_text("A psalm of David")
