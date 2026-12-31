from kit import check, expect


@check("The later Greek manuscripts of a verse of Paul are shown, one line each")
def romans(site):
    site.open("#Gal.2.20&o=igntp-transcriptions")
    pane = site.pane("manuscript")
    expect(pane).to_contain_text("Greek manuscripts of Romans, Galatians")
    expect(pane.locator("p.line .tag", has_text="1739").first).to_be_attached()
    expect(pane).to_contain_text("ζω δε ουκετι")  # verse 20; the chapter is shown
