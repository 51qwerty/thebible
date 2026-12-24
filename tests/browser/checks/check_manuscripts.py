from kit import check, expect


@check("A manuscript page picture loads from the library that holds it")
def facsimile(site):
    site.open("#John.3.16&o=bezae-facsimile")
    picture = site.pane("manuscript").locator("img").first
    picture.scroll_into_view_if_needed()
    expect(picture).to_be_visible()
    # the pictures come from the library that holds them, not from this site
    site.page.wait_for_function("() => [...document.querySelectorAll('.pane.t-manuscript img')].some(i => i.naturalWidth > 0)")
