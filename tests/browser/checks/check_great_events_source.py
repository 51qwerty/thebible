import re

from kit import check, expect


@check("An article of the Great Events opened from the timeline credits and links its source, and offers no second copy")
def source(site):
    items = site.items("timeline")
    assert items, "the site has no Timeline"
    site.open(f"#John.3.16&o={items[0]['id']}")
    site.study_full()
    pane = site.pane("timeline")
    expect(pane.locator(".tlev").first).to_be_visible()
    pane.locator("input[type=search]").fill("defeated by Miltiades")
    pane.locator(".tlrows button").first.click()
    links = pane.locator(".tldetail")
    expect(links.locator("li button", has_text=re.compile("Great Events"))).to_have_count(1)
    expect(links.locator("li a", has_text=re.compile("Great Events"))).to_have_count(0)
    links.locator("li button", has_text=re.compile("Great Events")).click()
    expect(site.page.locator('#panes a[href="https://www.gutenberg.org/ebooks/16352"]').first).to_be_visible()
