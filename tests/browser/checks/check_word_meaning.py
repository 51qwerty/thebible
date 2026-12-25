from kit import check, expect


@check("Tapping a word of the King James Version says which Greek word may be behind it", sizes=("desktop",))
def quick_meaning(site):
    site.open("#John.3.16&o=kjv")
    site.verse("John.3.16").locator(".w", has_text="loved").first.click()
    shown = site.page.locator(".wordpop")
    expect(shown).to_contain_text("ἀγαπάω")
    expect(shown).to_contain_text("strong hint")


@check("A word late in the lexicon's list is still matched to the verse's own Greek")
def late_word(site):
    site.open("#John.1.1&o=kjv")
    site.verse("John.1.1").locator(".w", has_text="Word").first.click()
    if not site.phone:
        expect(site.page.locator(".wordpop")).to_contain_text("λόγος")
        site.page.locator(".wordpop button", has_text="Study").click()
    pane = site.pane("lexicon")
    expect(pane).to_contain_text("G3056")
    expect(pane).not_to_contain_text("ἔπω")


@check("A Bible dictionary entry reads as words, without the marks of its file")
def readable(site):
    site.open("#John.3.1&o=kjv")
    word = site.verse("John.3.1").locator(".w", has_text="Nicodemus").first
    word.scroll_into_view_if_needed()
    box = word.bounding_box()
    site.page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    site.page.mouse.down()
    site.page.wait_for_timeout(900)  # longer than the hold the site waits for
    site.page.mouse.up()
    shown = site.pane("lexicon") if site.phone else site.page.locator(".wordpop")
    expect(shown).to_contain_text("conqueror")
    expect(shown).not_to_contain_text("{John")
    expect(shown).not_to_contain_text("*conqueror")
