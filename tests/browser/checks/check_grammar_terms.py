from kit import check, expect


@check("The parsing of a Greek verb explains its terms from a published primer")
def terms(site):
    site.open("#John.3.16&o=nestle1904")
    site.verse("John.3.16").locator(".cell", has_text="πησεν").first.click()
    if not site.phone:
        site.page.locator(".wordpop button", has_text="Study the Hebrew or Greek").click()
    terms = site.pane("lexicon").locator("details.terms")
    terms.locator("summary").click()
    expect(terms).to_contain_text("The Aorists indicate a single act at a definite time")
    expect(terms).to_contain_text("Greek in a Nutshell")
