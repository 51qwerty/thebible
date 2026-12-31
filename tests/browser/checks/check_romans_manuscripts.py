from kit import check, expect


@check("The Greek manuscripts of Romans are shown a chapter at a time")
def romans(site):
    site.open("#Rom.8.1&o=igntp-transcriptions")
    pane = site.pane("manuscript")
    expect(pane.locator("p.line .tag", has_text="1739").first).to_be_attached()
    expect(pane.locator("p.line").first).to_be_attached()
    site.open("#Rom.16.1&o=igntp-transcriptions")
    expect(site.pane("manuscript")).to_contain_text("φοιβην")
