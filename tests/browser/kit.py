"""What a browser check is written with: the @check decorator and the Site a check is given. See README.md.

Only add to this file. Existing checks rely on what is here, so don't change what a name does."""
try:
    from playwright.sync_api import expect  # noqa: F401  (checks import it from here)
except ImportError:  # not set up: the checks can still be listed and loaded
    expect = None

SIZES = {
    "phone": {"viewport": {"width": 390, "height": 844}, "has_touch": True, "is_mobile": True},
    "desktop": {"viewport": {"width": 1280, "height": 800}},
}
CHECKS = []  # every @check found, in the order loaded


def check(title, sizes=("phone", "desktop"), offline_copy=False, locale="en-US"):
    """Register a check. It runs once for each size, in a new browser with nothing saved.
    title: one plain sentence saying what a reader can do, shown in the results.
    offline_copy: let the site install its offline copy (service worker); otherwise it is blocked so nothing is stale."""
    def register(fn):
        CHECKS.append({"id": f"{fn.__module__}.{fn.__name__}", "title": title, "sizes": tuple(sizes), "fn": fn,
                       "offline_copy": offline_copy, "locale": locale})
        return fn
    return register


class Site:
    """One visit to the site. `page` is the Playwright page, for anything not covered here."""

    def __init__(self, page, base, size):
        self.page, self.base, self.size = page, base, size
        self.phone = size == "phone"

    def open(self, address=""):
        """Load the site at an address such as "#John.3.16&o=bsb" (a passage, then what to open)."""
        self.page.goto("about:blank")  # so a change of address alone still loads the page afresh
        self.page.goto(self.base + address)
        expect(self.page.locator("#panes > :is(.pane, .welcome):visible").first).to_be_visible()
        expect(self.page.locator("#panes > p.muted")).to_have_count(0)  # "Loading…" is gone
        return self

    def pane(self, kind):
        """A panel by its kind: bible, sermon, manuscript, lexicon, people, map, guide, about ..."""
        return self.page.locator(f"#panes .pane.t-{kind}").first

    def verse(self, ref):
        """A verse in a Bible panel, e.g. "John.3.16"."""
        return self.page.locator(f'#panes .verse[data-ref="{ref}"]').first

    def go_to(self, reference):
        """Type a passage in the "Go to a passage" box; on a phone it is inside the Books dialog."""
        if self.phone:
            self.page.locator("header.top button", has_text="▾").first.click()
            box = self.page.locator("dialog .picker-goto input")
        else:
            box = self.page.locator("#ref")
        box.fill(reference)
        box.press("Enter")

    def study_full(self):
        """Phone only: pull the study area (sermons, dictionaries, maps ...) up to the whole screen."""
        if not self.phone:
            return
        for _ in range(3):
            if self.page.locator('body[data-study="full"]').count():
                return
            self.page.locator(".sb-handle").click()
            self.page.wait_for_timeout(500)
        expect(self.page.locator('body[data-study="full"]')).to_have_count(1)

    def library(self):
        """The Library, opened first on a phone. Returns its locator."""
        lib = self.page.locator("#library")
        if not lib.is_visible():
            self.page.locator("#libbtn:visible").first.click()
        expect(lib).to_be_visible()
        return lib

    def manifest(self):
        """The site's list of everything it holds (data/manifest.json)."""
        response = self.page.request.get(self.base + "data/manifest.json")
        assert response.ok, f"data/manifest.json returned HTTP {response.status}"
        return response.json()

    def items(self, *types):
        return [i for i in self.manifest()["items"] if i["type"] in types]
