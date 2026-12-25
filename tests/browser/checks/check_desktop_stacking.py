from kit import check, expect


def verse_menu(site):
    site.open("#John.3.16&o=kjv")
    site.verse("John.3.16").locator("button.num").click()
    menu = site.page.locator(".menu[role=menu]")
    expect(menu).to_be_visible()
    return menu


@check("The whole verse menu is on the screen", sizes=("desktop",))
def menu_fits(site):
    box = verse_menu(site).bounding_box()
    height = site.page.viewport_size["height"]
    assert box["y"] >= 0 and box["y"] + box["height"] <= height, f"the menu runs from {box['y']:.0f} to {box['y'] + box['height']:.0f} of {height}"


@check("A panel that was used does not cover the top bar when the page scrolls", sizes=("desktop",))
def top_bar(site):
    site.open("#John.3.16&o=kjv")
    site.page.locator("#panes .pane .phead").first.click()
    site.page.evaluate("document.querySelector('#panes').style.minHeight = '3000px'; window.scrollTo(0, 150)")
    covered = site.page.evaluate("""() => {
      const box = document.querySelector('#ref'), r = box.getBoundingClientRect();
      return document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2) !== box;
    }""")
    assert not covered, "something lies over the passage box"
