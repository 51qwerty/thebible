from kit import check, expect


@check("A printed edition of a manuscript is offered for a verse and says it is printed")
def amiatinus(site):
    site.open("#John.3.16&o=amiatinus-edition")
    pane = site.pane("manuscript")
    expect(pane).to_contain_text("printed edition")
    expect(pane).to_contain_text("not photographs of the manuscript")
    picture = pane.locator("img").first
    picture.scroll_into_view_if_needed()
    expect(picture).to_be_visible()
    site.page.wait_for_function("() => [...document.querySelectorAll('.pane.t-manuscript img')].some(i => i.naturalWidth > 0)")
