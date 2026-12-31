import re

from kit import check, expect


def menu(site, ref):
    site.open(f"#{ref}&o=kjv")
    site.verse(ref).locator("button.num").click()
    box = site.page.locator(".menu[role=menu]")
    expect(box).to_be_visible()
    return box


def item(box, name):
    return box.get_by_role("menuitem", name=re.compile(name))


@check("A verse shows who cites it, confessions first, and opens the place")
def cited(site):
    item(menu(site, "Rom.3.28"), r"^Cited in \(\d+\)").click()
    box = site.page.locator("dialog.joined")
    expect(box.locator("h4").first).to_contain_text("Confessions and catechisms")
    box.locator("li button").first.click()
    expect(site.page.locator("dialog.joined")).to_have_count(0)
    site.study_full()
    expect(site.pane("guide")).to_be_visible()


@check("A church father listed under a verse opens at its place")
def father(site):
    item(menu(site, "Rom.3.28"), r"^Cited in \(\d+\)").click()
    box = site.page.locator("dialog.joined")
    section = box.locator("section", has=site.page.locator("h4", has_text="Church fathers"))
    section.locator("li button").first.click()
    site.study_full()
    expect(site.pane("background").locator(".bgtext button.link").first).to_be_attached()


@check("Every sermon on a verse is in one list")
def sermons(site):
    item(menu(site, "John.3.16"), r"^All sermons on this verse, one list \(\d+\)").click()
    site.page.locator("dialog.joined li button").first.click()
    site.study_full()
    expect(site.pane("sermon").locator("article.sermon h2")).to_be_visible()


@check("A verse offers its manuscripts")
def verse_manuscripts(site):
    box = menu(site, "John.3.16")
    expect(item(box, r"^Manuscripts \(\d+\)")).to_be_visible()


@check("A verse leads to the people in it")
def verse_people(site):
    box = menu(site, "Gen.12.4")
    item(box, r"^People in this verse \(\d+\)").click()
    box.get_by_role("menuitem").nth(1).click()
    site.study_full()
    expect(site.pane("people").locator("h3", has_text="Family tree")).to_be_visible()


@check("A verse leads to its events on the timeline")
def verse_events(site):
    box = menu(site, "Gen.12.4")
    item(box, r"^On the timeline \(\d+\)").click()
    box.get_by_role("menuitem").nth(1).click()
    site.study_full()
    expect(site.pane("timeline").locator(".tltext")).to_be_visible()


@check("A manuscript code has its name and date")
def sigla(site):
    site.open("#John.18.31&o=cntr-transcriptions")
    site.study_full()
    names = site.pane("manuscript").locator("details.sigla")
    names.locator("summary").click()
    expect(names).to_contain_text("Papyrus P52")
    expect(names).to_contain_text("AD 110")


@check("A story can be found by its name")
def story(site):
    site.open("#John.3.16&o=kjv")
    site.go_to("prodigal son")
    site.page.locator("dialog .found button", has_text="The Parable of the Prodigal Son").first.click()
    expect(site.verse("Luke.15.11")).to_be_visible()


@check("A Bible story links its passage")
def obs(site):
    site.open("#John.3.16&o=book-obs-es")
    site.study_full()
    pane = site.pane("guide")
    for _ in range(3):  # the title page, the introduction, the first story
        pane.get_by_role("button", name=re.compile("Next|Siguiente")).click()
    pane.get_by_role("button", name=re.compile(r"1-2$")).click()
    expect(site.verse("Gen.1.1")).to_be_visible()


@check("A topic page leads on to sermons and dictionaries")
def topic(site):
    site.open("#John.3.16&o=find-help")
    site.study_full()
    pane = site.pane("guide")
    pane.locator("button.link", has_text="Worry").first.click()
    expect(pane.locator(".related")).to_contain_text("Sermons on these passages")


@check("A new reader is shown where to start")
def new_reader(site):
    site.open()
    site.page.get_by_role("button", name="New to the Bible?").click()
    sheet = site.page.locator("dialog")
    for name in ("Coming to Christ", "Read a Gospel", "Bible Stories", "All of Grace"):
        expect(sheet).to_contain_text(name)
