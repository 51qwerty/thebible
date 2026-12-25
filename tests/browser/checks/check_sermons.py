from kit import check, expect


@check("A sermon can be found by its passage and read")
def spurgeon(site):
    site.open("#John.3.16&o=spurgeon")
    site.study_full()
    pane = site.pane("sermon")
    pane.locator("input[type=search]").fill("John 3:16")
    pane.locator("ul.list button").first.click()
    expect(pane.locator("article.sermon p").nth(2)).to_be_visible()


@check("Every sermon collection lists its sermons")
def collections(site):
    for item in site.items("sermon"):
        site.open(f"#John.3.16&o={item['id']}")
        expect(site.pane("sermon").locator("ul.list button").first, f"{item['id']} lists no sermons").to_be_visible()
