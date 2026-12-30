from kit import check, expect


@check("The Sinaiticus text of an Old Testament verse is shown, with a link to its photographs")
def psalm(site):
    site.open("#Ps.23.1&o=codex-sinaiticus-text")
    pane = site.pane("manuscript")
    expect(pane).to_contain_text("Greek 22:1")  # its own Greek number beside the English one
    expect(pane).to_contain_text("ποιμ")
    expect(pane.locator("a[href*='codexsinaiticus.org/en/manuscript.aspx?book=26&chapter=1&']")).to_be_visible()
