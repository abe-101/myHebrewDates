from http import HTTPStatus

import pytest
from django.conf import settings
from django.urls import reverse

HEBREW_CATALOG = settings.BASE_DIR / "locale" / "he" / "LC_MESSAGES" / "django.mo"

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


def test_hebrew_is_offered_only_with_a_compiled_catalog():
    assert ("he" in dict(settings.LANGUAGES)) == HEBREW_CATALOG.exists()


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
        assert '<html lang="he"' in response.content.decode()

    def test_portal_follows_the_language_cookie(self, client, user):
        client.force_login(user)
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = "he"

        response = client.get(reverse("users:detail", args=[user.username]))

        assert response["Content-Language"] == "he"

    @pytest.mark.parametrize("name", MARKETING_PAGES)
    def test_marketing_pages_stay_english(self, client, db, name):
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = "he"

        response = client.get(reverse(name))

        assert response.status_code == HTTPStatus.OK
        assert response["Content-Language"] == "en"
        assert '<html lang="en"' in response.content.decode()
        assert 'name="language"' not in response.content.decode()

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
