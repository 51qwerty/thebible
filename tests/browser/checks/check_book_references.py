from kit import check, expect


@check("A Scripture reference in a theology book opens the passage")
def book_reference(site):
    site.open("#Gen.1&o=ccel-schmid-theology")
    site.study_full()
    pane = site.pane("guide")
    pane.get_by_role("button", name="Next").click()  # the first page
    link = pane.locator("p button.link")
    for _ in range(8):  # the opening pages may name no passage
        expect(pane.locator("p").first).to_be_attached()
        site.page.wait_for_timeout(500)
        if link.count():
            break
        pane.get_by_role("button", name="Next").click()
    expect(link.first).to_be_visible()
    expect(pane).not_to_contain_text("{")
    link.first.click()
    expect(site.page.locator("#panes .verse.focus").first).to_be_attached()


@check("A Scripture reference in a church father opens the passage")
def father_reference(site):
    site.open("#Gen.1&o=ccel-anf")
    site.study_full()
    pane = site.pane("background")
    pane.get_by_role("combobox", name="Book").select_option("1")  # Clement of Rome, in the first volume
    link = pane.locator(".bgtext button.link")
    expect(link.first).to_be_attached()
    expect(pane.locator(".bgtext")).not_to_contain_text("{")
    link.first.scroll_into_view_if_needed()
    link.first.click()
    expect(site.page.locator("#panes .verse.focus").first).to_be_attached()
