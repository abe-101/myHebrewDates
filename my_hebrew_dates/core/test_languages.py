import gettext
import re
from http import HTTPStatus

import pytest
from django.conf import settings
from django.urls import reverse

HEBREW_CATALOG = settings.BASE_DIR / "locale" / "he" / "LC_MESSAGES" / "django.mo"

BOOTSTRAP_BANNER = (
    settings.APPS_DIR / "static" / "scss" / "bootstrap" / "mixins" / "_banner.scss"
)
BOOTSTRAP_VERSION = re.findall(r" v(\d+\.\d+\.\d+) ", BOOTSTRAP_BANNER.read_text())[0]
BOOTSTRAP_CDN = f"cdn.jsdelivr.net/npm/bootstrap@{BOOTSTRAP_VERSION}/dist"

MARKETING_PAGES = [
    "home",
    "converter",
    "guides",
    "guide_google_calendar",
    "guide_iphone",
    "guide_outlook",
    "guide_anniversary",
    "guide_yahrzeit",
    "about",
]


def html_tag(content: str) -> dict[str, str]:
    start = content.index("<html")
    tag = content[start : content.index(">", start)]
    return dict(re.findall(r'([\w-]+)="([^"]*)"', tag))


def test_hebrew_is_offered_only_with_a_compiled_catalog():
    assert ("he" in dict(settings.LANGUAGES)) == HEBREW_CATALOG.exists()


@pytest.mark.skipif(not HEBREW_CATALOG.exists(), reason="No Hebrew catalog yet")
def test_hebrew_translations_are_safe_in_html_attributes():
    """
    Django does not escape translated text, and much of it goes into attributes
    such as title="…". Hebrew acronyms need the gershayim ״, not an ASCII quote.
    """
    with HEBREW_CATALOG.open("rb") as catalog:
        translations = gettext.GNUTranslations(catalog)._catalog  # type: ignore[attr-defined]  # noqa: SLF001

    unsafe = {
        str(msgid): msgstr
        for msgid, msgstr in translations.items()
        if msgid and ('"' in msgstr or ("<" in msgstr and "<" not in str(msgid)))
    }

    assert unsafe == {}


def test_switcher_is_hidden_while_english_is_the_only_language(client, db, settings):
    settings.LANGUAGES = [("en", "English")]

    response = client.get(reverse("account_login"))

    assert 'name="language"' not in response.content.decode()


@pytest.mark.usefixtures("hebrew")
class TestWithHebrew:
    def test_portal_follows_a_hebrew_browser(self, client, db):
        response = client.get(
            reverse("account_login"),
            headers={"accept-language": "he"},
        )

        assert response["Content-Language"] == "he"
        assert html_tag(response.content.decode())["lang"] == "he"

    def test_portal_follows_the_language_cookie(self, client, user):
        client.force_login(user)
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = "he"

        response = client.get(reverse("users:detail", args=[user.username]))

        assert response["Content-Language"] == "he"

    @pytest.mark.parametrize("name", MARKETING_PAGES)
    def test_marketing_pages_stay_english(self, client, db, name):
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = "he"

        response = client.get(reverse(name))

        content = response.content.decode()
        assert response.status_code == HTTPStatus.OK
        assert response["Content-Language"] == "en"
        assert html_tag(content)["lang"] == "en"
        assert html_tag(content)["dir"] == "ltr"
        assert 'name="language"' not in content

    def test_switcher_offers_hebrew_on_portal_pages(self, client, db):
        response = client.get(reverse("account_login"))

        content = response.content.decode()
        assert 'name="language"' in content
        assert 'value="he"' in content
        assert "עברית" in content

    def test_switching_returns_to_the_same_page(self, client, db):
        page = reverse("account_login") + "?next=/calendars/"

        response = client.post(
            reverse("set_language"),
            {"language": "he", "next": page},
        )

        assert response.status_code == HTTPStatus.FOUND
        assert response["Location"] == page
        assert client.cookies[settings.LANGUAGE_COOKIE_NAME].value == "he"

    def test_hebrew_pages_are_right_to_left(self, client, db):
        response = client.get(
            reverse("account_login"),
            headers={"accept-language": "he"},
        )

        content = response.content.decode()
        assert html_tag(content)["lang"] == "he"
        assert html_tag(content)["dir"] == "rtl"
        assert f"{BOOTSTRAP_CDN}/css/bootstrap.rtl.min.css" in content
        assert f"{BOOTSTRAP_CDN}/js/bootstrap.bundle.min.js" in content

    def test_english_pages_are_left_to_right(self, client, db):
        response = client.get(reverse("account_login"))

        content = response.content.decode()
        assert html_tag(content)["lang"] == "en"
        assert html_tag(content)["dir"] == "ltr"
        assert "bootstrap.rtl" not in content
        assert f"{BOOTSTRAP_CDN}/js/bootstrap.bundle.min.js" in content


def test_copy_buttons_get_their_labels_from_the_page(client, db):
    content = client.get(reverse("account_login")).content.decode()

    assert 'data-copied-label="Copied"' in content
    assert 'data-copy-failed-label="Copy failed"' in content
