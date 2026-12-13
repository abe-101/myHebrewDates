from django.urls import reverse


def test_today_shows_the_hebrew_date_in_title_and_page(client, db):
    content = client.get(reverse("hebrew_date_today")).content.decode()

    assert "Today's Hebrew Date: 16 Sivan 5786" in content
    assert "ט״ז סיון תשפ״ו" in content  # noqa: RUF001
    assert "Monday, June 1, 2026" in content


def test_today_shows_tonights_date_and_parsha(client, db):
    content = client.get(reverse("hebrew_date_today")).content.decode()

    assert "17 Sivan 5786" in content
    assert "Beha&#x27;aloscha" in content
    assert "In Israel: Shelach" in content


def test_today_lists_upcoming_holidays_once_each(client, db):
    content = client.get(reverse("hebrew_date_today")).content.decode()

    assert "Thursday, July 2, 2026" in content
    assert "Saturday, September 12, 2026" in content
    assert "Sunday, September 13, 2026" not in content


def test_today_moves_with_the_clock(client, db, frozen_clock):
    frozen_clock.move_to("2026-12-06 12:00:00 +0000")

    content = client.get(reverse("hebrew_date_today")).content.decode()

    assert "26 Kislev 5787" in content
    assert "Chanuka" in content


def test_today_has_faq_markup_and_is_in_the_sitemap(client, db):
    content = client.get(reverse("hebrew_date_today")).content.decode()

    assert '"@type": "FAQPage"' in content
    assert reverse("hebrew_date_today") in client.get("/sitemap.xml").content.decode()


def test_every_page_links_to_today(client, db):
    content = client.get(reverse("converter")).content.decode()

    assert f'href="{reverse("hebrew_date_today")}"' in content
