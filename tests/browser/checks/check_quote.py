from kit import check, expect


def added(site):
    site.open("#John.3.16&o=handout")
    return site.page.locator("#panes .hitems li").first


@check("A commentary paragraph can be added to a handout, with its credit")
def commentary(site):
    site.open("#John.3.16&o=mhenry")
    site.study_full()
    pane = site.pane("commentary")
    pane.get_by_role("button", name="Add to handout").first.click()
    pick = pane.get_by_role("button", name="Add this paragraph").first
    words = pick.evaluate("b => b.nextElementSibling.textContent").strip()
    pick.click()
    expect(site.page.get_by_text("Added to").first).to_be_visible()
    pane.get_by_role("button", name="Done").first.click()
    entry = added(site)
    expect(entry).to_contain_text(words[:80])
    expect(entry).to_contain_text("Matthew Henry")
    paper = site.page.locator("#panes .paper")  # what is printed and exported
    expect(paper).to_contain_text("Quoted works")
    expect(paper).to_contain_text("Public Domain")


@check("A sermon paragraph can be added to a handout")
def sermon(site):
    site.open("#John.3.16&o=spurgeon")
    site.study_full()
    pane = site.pane("sermon")
    pane.locator("input[type=search]").fill("John 3:16")
    pane.locator("ul.list button").first.click()
    pane.get_by_role("button", name="Add to handout").click()
    pane.get_by_role("button", name="Add this paragraph").first.click()
    expect(site.page.get_by_text("Added to").first).to_be_visible()
    expect(added(site)).to_contain_text("Spurgeon")


@check("A study note can be added to a handout")
def study_note(site):
    site.open("#John.3.16&o=tyndale-notes")
    site.study_full()
    pane = site.pane("notes")
    pane.get_by_role("button", name="Add to handout").first.click()
    every = pane.get_by_role("button", name="Add all")
    if every.count():  # a note of one paragraph is added at once
        every.first.click()
    expect(site.page.get_by_text("Added to").first).to_be_visible()
    expect(added(site)).to_contain_text("Tyndale")
