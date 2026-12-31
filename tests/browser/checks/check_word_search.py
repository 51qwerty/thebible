from kit import check, expect


@check("Where else a word is used lists verses, the total, and more on request")
def where_else(site):
    site.open("#Ps.23.1&o=wlc,strongs" if not site.phone else "#Ps.23.1&o=wlc")
    site.verse("Ps.23.1").locator(":is(.w, .cell)", has_text="יְהוָ֥ה").first.click()
    pane = site.pane("lexicon")
    pane.locator("button", has_text="Where else is this word used?").first.click()
    expect(pane.locator(".summary")).to_contain_text("occurrences", timeout=60_000)
    rows = pane.locator("ul.hits > li")
    expect(rows).to_have_count(50)
    expect(rows.first).to_contain_text("Gen")
    pane.locator("button", has_text="more of").click()
    expect(rows).to_have_count(100)
