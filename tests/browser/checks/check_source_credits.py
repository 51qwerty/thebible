from kit import check, expect


@check("Every entry under Sources and licenses names its license and shows where it came from")
def sources_and_licenses(site):
    site.open("#John.3.16&o=bsb,sources")
    site.study_full()
    pane = site.pane("about")
    expect(pane.locator(".src").first).to_be_attached()
    faults = pane.evaluate("""(p) => [...p.querySelectorAll('.src')].flatMap((a) => {
      const out = [];
      if ([...a.querySelectorAll('a')].some((x) => !x.textContent.trim())) out.push(a.dataset.id + ': a link with no text');
      if (![...a.querySelectorAll('strong')].some((s) => s.textContent.startsWith('License'))) out.push(a.dataset.id + ': no license');
      if (/Source:\\s*scripts\\//.test(a.textContent)) out.push(a.dataset.id + ': a script is named as the source');
      return out;
    })""")
    assert not faults, f"{len(faults)} faults, first: {faults[:5]}"
    for ident in ("rae1914", "wiktionary-es"):
        if pane.locator(f"#src-{ident}").count():
            expect(pane.locator(f"#src-{ident} a[href^='http']").first).not_to_be_empty()
