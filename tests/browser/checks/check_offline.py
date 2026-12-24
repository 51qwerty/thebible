from kit import check, expect


@check("A chapter already read is still there with no connection", offline_copy=True)
def reload_offline(site):
    site.open("#John.3.16&o=kjv")
    expect(site.verse("John.3.16")).to_be_visible()
    # wait until the offline copy of the app and the chapter just read are both stored
    site.page.wait_for_function("""async () => {
        await navigator.serviceWorker.ready;
        const found = async (part) => { for (const name of await caches.keys()) {
            if ((await (await caches.open(name)).keys()).some((r) => r.url.includes(part))) return true; } return false; };
        return await found('data/shell.json') && await found('data/text/kjv/');
    }""", timeout=120_000)
    site.page.context.set_offline(True)
    site.page.reload()
    expect(site.verse("John.3.16")).to_contain_text("For God so loved the world")
