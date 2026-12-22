"""C1 on the awkward shapes real sites take. A wrong finding is worse than "needs human review"."""

import pytest

from fixture_sites import serve_pages
from test_scans import DPDP, finish, start

NOTICE = "<h1>Privacy policy</h1><p>We collect your name and phone number to deliver your order.</p>"
BANNER = "<div>We use cookies to improve this site.</div>"
SHOP = "<h1>Handmade rugs</h1><p>Woven in Bhadohi.</p>"


def c1(client, pages, host="127.0.0.1"):
    """'finding', 'passed', or the reason C1 was not assessed."""
    with serve_pages(pages) as url:
        scan = finish(client, start(client, url.replace("127.0.0.1", host)))
    assert scan["status"] == "complete", scan["log"]
    for outcome in ("findings", "passed", "notAssessed"):
        for check in scan[outcome]:
            if check["id"] == "c1":
                return {"findings": "finding", "passed": "passed"}.get(outcome) or check["reason"]
    raise AssertionError("C1 has no outcome")


def footer(links):
    return f"{SHOP}<footer>{links}</footer>"


@pytest.mark.parametrize(
    "link",
    [
        '<a href="/p"><img alt="Privacy Policy" src="data:,"></a>',
        '<a href="/p" title="Privacy Policy"><svg></svg></a>',
        '<a href="/p">निजता नीति</a>',
        '<a href="/p">প্রাইভেসি: গোপনী\u09dfতা নীতি</a>',
        '<a href="/p">ਪਰਦੇਦਾਰੀ ਨੀਤੀ</a>',
        '<x-footer></x-footer><script>document.querySelector("x-footer").attachShadow({mode: "open"})'
        '.innerHTML = `<a href="/p">Privacy</a>`</script>',
        '<nav id="n"></nav><script>setTimeout(() => n.innerHTML = `<a href="/p">Privacy</a>`, 2000)</script>',
    ],
    ids=["image", "title", "hindi", "bengali", "punjabi", "shadow-dom", "added-late"],
)
def test_notice_links_are_recognised(client, link):
    assert c1(client, {"/": SHOP + '<a href="/about">About</a>' + link, "/p": NOTICE}) == "passed"


def test_a_notice_behind_a_legal_page_is_found_despite_a_long_footer(client):
    categories = "".join(f'<a href="/c{i}">Category {i}</a>' for i in range(12))
    pages = {"/": footer(categories + '<a href="/legal">Legal</a>'), "/legal": '<a href="/p">Privacy</a>', "/p": NOTICE}
    assert c1(client, pages | {f"/c{i}": SHOP for i in range(12)}) == "passed"


def test_a_notice_served_with_a_404_status_is_read(client):
    assert c1(client, {"/": footer('<a href="/p">Privacy</a>'), "/p": (404, NOTICE)}) == "passed"


@pytest.mark.parametrize("heading", ["<h3>Privacy policy</h3>", "<div>Privacy policy</div>", "<h1>How we use your information</h1>"])
def test_a_possible_notice_with_a_404_status_goes_to_review(client, heading):
    page = heading + "<p>We collect your name and phone number to deliver your order.</p>"
    assert c1(client, {"/": footer('<a href="/p">Privacy</a>'), "/p": (404, page)}) == "unclear"


@pytest.mark.parametrize("status", [200, 404])
@pytest.mark.parametrize(
    "heading",
    ["<h2>We value your privacy</h2>", '<h2 style="display: none">Privacy policy</h2>', "<h2>Privacy Preference Center</h2>"],
    ids=["banner", "hidden", "preferences"],
)
def test_a_consent_banner_does_not_make_a_page_a_notice(client, heading, status):
    page = f"<h1>Page not found</h1>{heading}<p>We and our partners process personal data.</p>"
    assert c1(client, {"/": footer('<a href="/p">Privacy</a>'), "/p": (status, page)}) == "unclear"


def test_a_notice_hosted_elsewhere_counts_only_when_it_names_the_site(client):
    for text, expected in ((NOTICE + "This is the policy of Localhost.", "passed"), (NOTICE, "unclear")):
        with serve_pages({"/p": text}) as other:
            assert c1(client, {"/": footer(f'<a href="{other}/p">Privacy</a>')}, host="localhost") == expected


def test_a_captcha_vendors_policy_is_not_the_sites_own(client):
    page = footer('Protected by reCAPTCHA. <a href="https://policies.google.com/privacy">Privacy</a>')
    assert c1(client, {"/": page}) == "finding"


@pytest.mark.parametrize(
    "pages",
    [
        {"/": footer('<button>Privacy Policy</button> <a href="/about">About</a>'), "/about": SHOP},
        {"/": footer('<a href="#">Privacy</a>')},
        {"/": footer('<a href="/p">Privacy</a>'), "/p": "<h1>Page not found</h1>"},
        {"/": footer('<a href="/p">Privacy glass for windows</a>'), "/p": "<h1>Frosted glass</h1>"},
        {"/": footer('<a href="/p">Privacy</a>'), "/p": f"<h1>Page not found</h1>{BANNER}"},
        {"/": footer('<a href="/p">Privacy glass</a>'), "/p": "<h1>Privacy glass</h1><p>We use toughened glass.</p>"},
        {"/": footer('<a href="https://legal.example.com/all">Legal and policies</a>')},
        {"/": footer('<a href="/p">Privacy</a>'), "/p": (302, "/")},
        {"/": ""},
        {"/": '<h1>Just a moment...</h1><p>Checking your browser.</p><a href="https://example.com">Help</a>'},
    ],
    ids=["button", "pop-up", "soft-404", "product", "soft-404-with-banner", "product-we-use", "policies-elsewhere", "redirects-home", "blank", "bot-check"],
)
def test_what_cannot_be_decided_goes_to_review(client, pages):
    assert c1(client, pages) == "unclear"


def test_a_pop_up_link_is_still_undecided_after_a_redirect_to_another_host(client):
    with serve_pages({"/": footer('<a href="#">Privacy</a>')}) as www:
        assert c1(client, {"/": (302, www + "/")}) == "unclear"


def test_a_missing_page_with_a_cookie_banner_is_still_missing(client):
    pages = {"/": footer('<a href="/p">Privacy</a>'), "/p": (404, f"<h1>Page not found</h1>{BANNER}")}
    assert c1(client, pages) == "finding"


@pytest.mark.parametrize("address", ["/legal", "/info/7"])
def test_a_legal_page_that_fails_to_load_leaves_the_check_open(client, address):
    assert c1(client, {"/": footer(f'<a href="{address}">Legal</a>'), address: (500, "Error")}) == "unreachable"


@pytest.mark.parametrize(
    "extra",
    ['<svg width="9" height="9"><a href="/x"><text>x</text></a></svg>', '<p id="s"></p><script>s.textContent = "\\ud83d cut \\0"</script>'],
    ids=["svg-link", "half-an-emoji"],
)
def test_odd_content_does_not_stop_the_scan(client, extra):
    assert c1(client, {"/": extra + footer('<a href="/p">Privacy</a>'), "/p": NOTICE}) == "passed"


def test_a_malformed_link_does_not_stop_the_scan(client):
    page = footer('<a href="http://[your-domain]/x">Offers</a> <a href="/p">Privacy</a>')
    assert c1(client, {"/": page, "/p": NOTICE}) == "passed"


@pytest.mark.parametrize("url", ["http://not an address", "https://example..com", "https://-", "https://"])
def test_malformed_host_names_are_rejected(client, url):
    assert client.post("/api/scans", json={"url": url, "lawIds": DPDP}).status_code == 422
