from kit import check, expect


@check("A link opens its verse")
def link(site):
    site.open("#John.3.16&o=kjv")
    expect(site.verse("John.3.16")).to_contain_text("For God so loved the world")


@check("A typed passage is found")
def typed(site):
    site.open("#John.3.16&o=kjv")
    site.go_to("Psalm 23")
    expect(site.verse("Ps.23.1")).to_contain_text("shepherd")


@check("A Psalm keeps its title")
def psalm_title(site):
    site.open("#Ps.23.1&o=kjv")
    expect(site.pane("bible")).to_contain_text("A Psalm of David")


@check("The Books button leads to a chapter")
def books(site):
    site.open("#John.3.16&o=kjv")
    site.page.locator("header.top button:visible", has_text="▾" if site.phone else "Books").first.click()
    dialog = site.page.locator("dialog")
    dialog.locator("summary", has_text="Old Testament").click()
    dialog.locator('button[data-book="Gen"]').click()
    dialog.get_by_role("button", name="Genesis chapter 1", exact=True).click()
    expect(site.verse("Gen.1.1")).to_contain_text("In the beginning")


@check("The browser's translator is told to leave Scripture alone")
def not_translated(site):
    for bible, verse, text in (("kjv", "John.3.16", ".line"), ("wlc", "Gen.1.1", ".orig"), ("sblgnt", "John.3.16", ".orig")):
        site.open(f"#{verse}&o={bible}")
        words = site.verse(verse).locator(text)
        expect(words.first).to_be_visible()
        # each piece of Bible text is marked itself, or holds only marked words
        exposed = site.verse(verse).evaluate("""(verse, text) => {
            const kept = (e) => e.closest('[translate]')?.getAttribute('translate') === 'no';
            const walk = document.createTreeWalker(verse, NodeFilter.SHOW_TEXT);
            const out = [];
            for (let n = walk.nextNode(); n; n = walk.nextNode()) {
                const e = n.parentElement;
                if (n.textContent.trim() && e.closest(text) && !kept(e)) out.push(n.textContent.trim());
            }
            return out;
        }""", text)
        assert not exposed, f"{bible} {verse}: the browser may translate {exposed[:5]}"
