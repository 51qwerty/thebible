from kit import check, expect


@check("A first visit offers a language, and Spanish can be chosen and used")
def spanish(site):
    site.open()
    expect(site.page.locator(".welcome")).to_be_visible()
    site.page.locator("#langpick").select_option("es")
    site.page.locator("#langbar button").click()
    expect(site.page.locator("html")).to_have_attribute("lang", "es")
    site.go_to("Juan 3,16")
    expect(site.verse("John.3.16")).to_contain_text("Dios")
    site.page.reload()
    expect(site.page.locator("html")).to_have_attribute("lang", "es")
    expect(site.verse("John.3.16")).to_contain_text("Dios")


@check("Arabic lays the page out right to left")
def arabic(site):
    site.open()
    site.page.locator("#langpick").select_option("ar")
    site.page.locator("#langbar button").click()
    expect(site.page.locator("html")).to_have_attribute("dir", "rtl")
