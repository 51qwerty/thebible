from kit import check, expect


def parsing(site, ref, text, word):
    site.open(f"#{ref}&o={text}")
    site.verse(ref).locator(".cell", has_text=word).first.click()
    if not site.phone:
        site.page.locator(".wordpop button", has_text="Study the Hebrew or Greek").click()
    books = site.pane("lexicon").locator("details.grammar-books")
    books.locator("summary").click()
    return books


@check("A Greek verb's parsing opens Burton at its tense, on the printed page")
def burton(site):
    books = parsing(site, "John.3.16", "nestle1904", "πησεν")
    books.locator("button", has_text="Burton: The Aorist Indicative").click()
    link = site.page.locator("a.scanpage", has_text="Page 16")
    expect(link).to_have_attribute("href", "https://iiif.archive.org/image/iiif/3/syntaxofmoodsten0000edew%2Fsyntaxofmoodsten0000edew_jp2.zip%2Fsyntaxofmoodsten0000edew_jp2%2Fsyntaxofmoodsten0000edew_0042.jp2/full/max/0/default.jpg")


@check("A Greek word's lookup lists what Trench says about it")
def trench(site):
    expect(parsing(site, "John.3.16", "nestle1904", "πησεν")).to_contain_text("Trench: § xii. ἀγαπάω, φιλέω")


@check("A Hebrew verb's parsing lists the sections of Gesenius on its stem")
def gesenius(site):
    expect(parsing(site, "Gen.1.1", "wlc", "בָּרָ")).to_contain_text("Gesenius: § 43.")
