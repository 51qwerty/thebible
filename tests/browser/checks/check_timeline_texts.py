import re

from kit import check, expect


def open_timeline(site, words, track="manuscript"):
    """The timeline with the entry of these words on this line open, or None when the data has no manuscripts."""
    item = site.items("timeline")[0]
    if not any(t["id"] == "manuscript" for t in item.get("tracks") or []):
        return None
    site.open(f"#John.3.16&o={item['id']}")
    site.study_full()
    pane = site.pane("timeline")
    expect(pane.locator(".tlev").first).to_be_visible()  # the events have arrived
    pane.locator("input[type=search]").fill(words)
    pane.locator(f".tlrows button:has(.tldot[data-k={track}])", has_text=words).first.click()
    return pane


@check("The timeline shows when a manuscript was written, with the source of each date, and opens the manuscript")
def manuscript(site):
    pane = open_timeline(site, "Codex Sinaiticus")
    if not pane:
        return
    expect(pane.locator(".tltrack[data-k=manuscript]")).to_have_count(1)
    detail = pane.locator(".tldetail")
    expect(detail).to_contain_text("AD 350")
    expect(detail.locator(".tlquotes li").first).to_contain_text("Source:")
    detail.get_by_role("button", name=re.compile("^Codex Sinaiticus")).first.click()
    expect(site.pane("manuscript")).to_be_visible()


@check("A translation on the timeline names what it was made from, and leads there")
def translation(site):
    pane = open_timeline(site, "Wycliffe Bible", "translation")
    if not pane:
        return
    detail = pane.locator(".tldetail")
    expect(detail).to_contain_text("What it was made from")
    detail.get_by_role("button", name=re.compile("Vulgate")).first.click()
    expect(detail.locator(".tltext")).to_contain_text("Vulgate")
    expect(detail).to_contain_text("Used for:")


@check("The source of a date on the timeline opens at its article in the dictionary")
def source(site):
    pane = open_timeline(site, "Codex Sinaiticus")
    if not pane:
        return
    pane.locator(".tlquotes .link", has_text="Tyndale Open Bible Dictionary").first.click()
    expect(site.page.locator("#panes article.entry h3").first).to_contain_text("Manuscripts and Text of the")


@check("The lines of manuscripts, translations and printed texts can be shown and hidden")
def lines(site):
    pane = open_timeline(site, "Codex Sinaiticus")
    if not pane:
        return
    for track, shown in (("manuscript", 1), ("translation", 1), ("edition", 0)):
        line = pane.locator(f".tltrack[data-k={track}]")
        expect(line).to_have_count(shown)
        pane.locator(f".tlkey[data-k={track}]").click()
        expect(line).to_have_count(1 - shown)
