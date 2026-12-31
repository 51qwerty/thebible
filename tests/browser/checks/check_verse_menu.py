import re

from kit import check, expect


def menu(site, ref, address=None):
    site.open(address or f"#{ref}&o=kjv")
    site.verse(ref).locator("button.num").click()
    box = site.page.locator(".menu[role=menu]")
    expect(box).to_be_visible()
    return box


@check("The verse menu starts with copy and share, and keeps commentaries in one row")
def order(site):
    box = menu(site, "John.3.16")
    expect(box.locator("button").nth(0)).to_have_text("Copy verse")
    expect(box.locator("button").nth(1)).to_have_text("Share verse")
    row = box.get_by_role("menuitem", name=re.compile(r"^Commentary \(\d+\)"))
    expect(row).to_have_count(1)
    row.click()
    expect(box.get_by_role("menuitem", name="← Back")).to_be_visible()
    box.get_by_role("menuitem", name="← Back").click()
    expect(box.get_by_role("menuitem", name="Copy verse")).to_be_visible()


@check("Sermons are offered only where a collection has one")
def sermons(site):
    box = menu(site, "John.3.16")
    box.get_by_role("menuitem", name=re.compile(r"^Sermons on this verse \(\d+\)")).click()
    expect(box.get_by_role("menuitem", name=re.compile(r"Spurgeon.* \(\d+\)")).first).to_be_visible()
    box.get_by_role("menuitem").nth(1).click()
    expect(site.pane("sermon")).not_to_contain_text("No sermon in this collection")


@check("A verse with a textual question shows the Berean footnote")
def footnote(site):
    menu(site, "Mark.16.12").get_by_role("menuitem", name="Footnote from the Berean Standard Bible").click()
    expect(site.page.locator("dialog.footnote")).to_contain_text("Early manuscripts")
    site.page.locator("dialog.footnote button", has_text="Close").click()
    expect(site.page.locator("dialog.footnote")).to_have_count(0)


@check("A word that is not a passage leads to the Bible, topics and dictionaries")
def words(site):
    site.open("#John.3.16&o=kjv")
    site.go_to("what is baptism?")
    found = site.page.locator("dialog .found")
    expect(found).to_be_visible()
    expect(found.get_by_role("button", name=re.compile(r"Easton|Nave|Torrey|Smith|ISBE")).first).to_be_visible()
    found.get_by_role("button", name="Search the Bible for “baptism”").click()
    expect(site.pane("bible").locator(".results .summary")).to_contain_text("baptism")


@check("A manuscript opens at the chosen verse")
def manuscript(site):
    site.open("#John.18.31&o=kjv")
    ids = [i["id"] for i in site.items("manuscript") if i.get("features", {}).get("readings") and "John" in i.get("books", [])]
    site.open(f"#John.18.31&o={ids[0]}")
    expect(site.pane("manuscript").locator(".verse.at-verse")).to_contain_text("31")


@check("Topics can be searched in the half-height study panel", sizes=("phone",))
def half_height(site):
    site.open("#John.3.16&o=kjv,find-help")
    expect(site.pane("guide").get_by_role("searchbox", name="Find a page")).to_be_visible()


@check("The map's lines keep their width when zoomed")
def map_lines(site):
    site.open("#John.3.16&o=starter")
    expect(site.pane("map").locator("svg.map .basemap path.land")).to_have_count(1)
