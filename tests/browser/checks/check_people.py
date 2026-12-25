from kit import check, expect


@check("A person can be found and their family tree viewed")
def david(site):
    collections = site.items("people")
    assert collections, "the site has no People and Family Trees"
    site.open(f"#John.3.16&o={collections[0]['id']}")
    site.study_full()
    pane = site.pane("people")
    box = pane.locator("input[type=search]")
    expect(pane.locator(".plist button").first).to_be_visible()  # the names have arrived; before that, Enter does nothing
    box.fill("David")
    box.press("Enter")
    expect(pane.locator(".family")).to_be_visible()
    expect(pane.locator(".family")).to_contain_text("Jesse")
    expect(pane.locator(".family")).to_contain_text("Solomon")
