import pytest
from django.urls import reverse


def test_today_shows_the_hebrew_date(client, db):
    content = client.get(reverse("hebrew_date_today")).content.decode()

    assert "16 Sivan 5786" in content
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


def test_search_snippet_has_no_date_that_can_go_stale(client, db):
    content = client.get(reverse("hebrew_date_today")).content.decode()

    title = content.split("<title>")[1].split("</title>")[0]
    description = content.split('name="description"')[1].split("/>")[0]
    assert "Hebrew Date Today" in title
    assert "5786" not in title
    assert "5786" not in description


def test_sunset_change_names_its_day(client, db):
    content = client.get(reverse("hebrew_date_today")).content.decode()

    assert "From sunset on Monday, June 1" in content
    assert "tonight" not in content


def test_today_stays_english_for_hebrew_users(client, db, hebrew):
    response = client.get(
        reverse("hebrew_date_today"),
        headers={"Accept-Language": "he"},
    )

    assert response.headers["Content-Language"] == "en"
    assert '<html lang="en"' in response.content.decode()


@pytest.mark.parametrize(
    ("visitor_date", "english", "hebrew"),
    [
        ("2026-05-31", "Sunday, May 31, 2026", "15 Sivan 5786"),
        ("2026-06-02", "Tuesday, June 2, 2026", "17 Sivan 5786"),
    ],
)
def test_today_uses_the_date_where_the_visitor_is(
    client,
    db,
    visitor_date,
    english,
    hebrew,
):
    content = client.get(
        reverse("hebrew_date_today"),
        {"date": visitor_date},
    ).content.decode()

    assert f'data-rendered-date="{visitor_date}"' in content
    assert f'<p class="lead text-body-secondary mb-0">{english}</p>' in content
    assert f"<strong>{hebrew}</strong>" in content


@pytest.mark.parametrize("not_today", ["2026-05-30", "2026-06-03", "2026-02-30", "x"])
def test_today_ignores_a_date_that_is_today_nowhere(client, db, not_today):
    content = client.get(
        reverse("hebrew_date_today"),
        {"date": not_today},
    ).content.decode()

    assert 'data-rendered-date="2026-06-01"' in content
