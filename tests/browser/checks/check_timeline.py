import re

from kit import check, expect


def open_timeline(site):
    items = site.items("timeline")
    assert items, "the site has no Timeline"
    site.open(f"#John.3.16&o={items[0]['id']}")
    site.study_full()
    pane = site.pane("timeline")
    expect(pane.locator(".tlev").first).to_be_visible()  # the events have arrived
    return pane


@check("The timeline shows Bible events beside world history, and an event leads to its verses")
def verses(site):
    pane = open_timeline(site)
    for track in ("bible", "empire", "world", "church"):
        expect(pane.locator(f".tltrack[data-k={track}]")).to_have_count(1)
    pane.locator("input[type=search]").fill("Exodus from Egypt")
    pane.locator(".tlrows button").first.click()
    detail = pane.locator(".tldetail")
    expect(detail).to_contain_text("BC")
    expect(pane.locator(".tlev[aria-current=true]")).to_contain_text("Exodus from Egypt")
    detail.get_by_role("button", name=re.compile("^Exodus")).first.click()
    expect(site.page.locator('#panes .verse[data-ref^="Exod."]').first).to_be_visible()


@check("A church history event on the timeline opens its chapter in the Library")
def history(site):
    pane = open_timeline(site)
    pane.locator("input[type=search]").fill("Council of Nicaea, 325")
    pane.locator(".tlrows button").first.click()
    pane.locator(".tldetail li button").first.click()
    expect(site.pane("background").locator(".bgtext")).to_contain_text("Nicaea")


@check("The timeline can be moved to a year and made closer")
def year(site):
    pane = open_timeline(site)
    box = pane.locator("input[type=search]")
    box.fill("586 BC")
    box.press("Enter")
    expect(pane.locator(".tltrack[data-k=empire]")).to_contain_text("The Babylonian Empire")
    wide = pane.locator(".tlline").evaluate("n => n.clientWidth")
    pane.get_by_role("button", name="Show fewer years").click()
    assert pane.locator(".tlline").evaluate("n => n.clientWidth") > wide, "the line did not get longer"


@check("Each chronology on the timeline has its own line, and a Bible year shows the verse it is counted from")
def chronologies(site):
    pane = open_timeline(site)
    hales = pane.locator(".tlkey", has_text="Hales")
    expect(pane.locator(".tltrack[data-k=hales]")).to_have_count(0)
    hales.click()
    expect(pane.locator(".tltrack[data-k=hales]")).to_have_count(1)
    hales.click()
    expect(pane.locator(".tltrack[data-k=hales]")).to_have_count(0)
    box = pane.locator("input[type=search]")
    box.fill("Exodus from Egypt")
    pane.locator(".tlrows button").first.click()
    expect(pane.locator(".tldetail")).to_contain_text("479 years before")
    expect(pane.locator(".tldetail")).to_contain_text("1 Kings 6:1")
    box.fill("IN the beginning God created")
    pane.locator(".tlrows button").first.click()
    expect(pane.locator(".tldetail")).to_contain_text("4004 BC")
    expect(pane.locator(".tldetail")).to_contain_text("Ussher")
