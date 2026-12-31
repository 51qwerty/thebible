from kit import check, expect


@check("A lexicon article without a Strong's number can be found and read")
def unnumbered_article(site):
    site.open("#John.3.16&o=bsb,abbott-smith")
    site.study_full()
    pane = site.pane("lexica")
    pane.locator("input[type=search]").fill("APPENDIX A")
    pane.locator(".plist button").first.click()
    expect(pane.locator("article")).to_contain_text("irregular verbs", ignore_case=True)
    expect(pane.locator("article .sn")).to_have_count(0)  # it has no number to show


@check("Calvin's printed table of matters opens the comment on a verse")
def calvin_table(site):
    site.open("#John.1&o=bsb,calvin")
    site.study_full()
    pane = site.pane("commentary")
    table = pane.locator("details", has=site.page.locator("summary", has_text="Table of matters"))
    table.locator("summary").click()
    first = table.locator("button.link").first
    chapter_verse = first.inner_text()  # as printed, e.g. "8. 15"
    first.click()
    chapter, verse = [int(x) for x in chapter_verse.replace(".", " ").split()[:2]]
    expect(pane.locator(".ws h2")).to_have_text(f"John {chapter}:{verse}")
    expect(pane.locator("article").first).to_be_visible()  # the comment on it
