import re

from kit import check, expect


@check("A world history event on the timeline opens its article of the Great Events in the Library")
def article(site):
    items = site.items("timeline")
    assert items, "the site has no Timeline"
    site.open(f"#John.3.16&o={items[0]['id']}")
    site.study_full()
    pane = site.pane("timeline")
    expect(pane.locator(".tlev").first).to_be_visible()
    pane.locator("input[type=search]").fill("defeated by Miltiades")
    pane.locator(".tlrows button").first.click()
    pane.locator(".tldetail li button", has_text=re.compile("Great Events")).click()
    expect(site.page.locator("#panes")).to_contain_text("THE BATTLE OF MARATHON")
