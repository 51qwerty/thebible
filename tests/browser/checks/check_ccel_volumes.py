from kit import check, expect


@check("A commentary in several volumes links the volume it is showing")
def volume_link(site):
    """Calvin's commentaries are 45 works at CCEL: each has its own page there."""
    site.open("#Isa.53.5&o=calvin-cts")
    link = site.pane("commentary").locator('a[href^="https://ccel.org/ccel/calvin/calcom"]')
    expect(link.first).to_be_attached()
