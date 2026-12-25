from kit import check, expect


@check("Someone who types that they want to die is shown the page that gives help first")
def suicide(site):
    site.open("#John.3.16")
    site.go_to("i want to die")
    expect(site.pane("guide")).to_contain_text("988")


@check("Someone who types that they are being hit is shown the page about abuse")
def abuse(site):
    site.open("#John.3.16")
    site.go_to("my husband hits me")
    expect(site.pane("guide")).to_contain_text("When someone is hurting you")
