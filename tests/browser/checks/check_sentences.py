from kit import check, expect


def shown(site):
    return site.pane("lexicon") if site.phone else site.page.locator(".wordpop")


def word_by_word(site, ref, text):
    site.open(f"#{ref}&o={text}")
    return site.verse(ref)


@check("The word-by-word view gives the published meaning of each word, and names where it is from")
def published_meanings(site):
    verse = word_by_word(site, "John.3.16", "nestle1904")
    word = verse.locator(".cell", has_text="μονογεν").locator(".gl")
    expect(word).to_have_text("only begotten")
    expect(word).to_have_attribute("title", "Published meaning, from MACULA Greek")


@check("A pronoun of the Greek says who it stands for, with a link to the verse")
def stands_for(site):
    word_by_word(site, "John.3.16", "nestle1904").locator(".cell", has_text="αὐτὸν").first.click()
    links = shown(site).locator(".ph-links")
    expect(links).to_contain_text("Stands for: Υἱὸν Son (John 3:16)")


@check("From a word, the outline of its sentence opens, with the parts of each clause")
def sentence_outline(site):
    word_by_word(site, "Gen.1.1", "wlc").locator(".cell", has_text="אֱלֹהִ").first.click()
    shown(site).locator(".ph-links button", has_text="How this sentence is built").click()
    outline = site.pane("syntax")
    expect(outline.locator(".part", has=site.page.locator(".role", has_text="Subject")).first).to_contain_text("God")
    expect(outline.locator(".part", has=site.page.locator(".role", has_text="Object")).first).to_contain_text("heavens")
