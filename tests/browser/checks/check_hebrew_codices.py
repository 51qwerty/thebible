from kit import check, expect


@check("A Hebrew codex page is offered for a chapter, with its picture")
def sassoon(site):
    site.open("#Isa.1.1&o=sassoon-1053")
    expect(site.pane("manuscript")).to_contain_text("Isaiah 1")
    picture = site.pane("manuscript").locator("img").first
    picture.scroll_into_view_if_needed()
    expect(picture).to_be_visible()
    site.page.wait_for_function("() => [...document.querySelectorAll('.pane.t-manuscript img')].some(i => i.naturalWidth > 0)")
