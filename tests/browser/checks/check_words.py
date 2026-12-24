from kit import check, expect


def hold(site, word):
    word.scroll_into_view_if_needed()
    box = word.bounding_box()
    site.page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    site.page.mouse.down()
    site.page.wait_for_timeout(900)  # longer than the hold the site waits for
    site.page.mouse.up()


@check("Pressing and holding a word defines it")
def define(site):
    site.open("#John.3.16&o=kjv")
    hold(site, site.verse("John.3.16").locator(".w", has_text="loved").first)
    shown = site.pane("lexicon") if site.phone else site.page.locator(".wordpop")
    expect(shown).to_contain_text("love", ignore_case=True)
    expect(shown).to_contain_text("Webster" if not site.phone else "affection", ignore_case=True)


@check("The Hebrew or Greek behind a word can be looked up")
def original(site):
    site.open("#John.3.16&o=bsb,strongs" if not site.phone else "#John.3.16&o=bsb")
    site.verse("John.3.16").locator(".w", has_text="God").first.click()
    expect(site.pane("lexicon")).to_contain_text("G2316")
