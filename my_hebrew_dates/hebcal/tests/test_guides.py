import re

import pytest
from django.urls import reverse

GUIDES = [
    "guides",
    "guide_google_calendar",
    "guide_iphone",
    "guide_android",
    "guide_outlook",
    "guide_yahrzeit",
    "guide_anniversary",
    "guide_hebrew_birthday",
]


@pytest.mark.parametrize("name", GUIDES)
def test_guide_is_public_and_in_the_sitemap(client, db, name):
    response = client.get(reverse(name))

    assert response.status_code == 200  # noqa: PLR2004
    assert reverse(name) in client.get("/sitemap.xml").content.decode()


@pytest.mark.parametrize("name", GUIDES[1:])
def test_guide_has_breadcrumb_markup(client, db, name):
    content = client.get(reverse(name)).content.decode()

    assert '"@type": "BreadcrumbList"' in content
    assert f"https://myhebrewdates.com{reverse(name)}" in content


@pytest.mark.parametrize("name", ["home", "guide_google_calendar"])
def test_slow_google_answer_links_to_calferry(client, db, name):
    content = client.get(reverse(name)).content.decode()

    links = re.findall(r'<a href="(https://calferry\.com/[^"]*)">', content)
    assert "https://calferry.com/?utm_source=myhebrewdates" in links
    assert (
        "https://calferry.com/guides/google-calendar-ical-not-updating/"
        "?utm_source=myhebrewdates"
    ) in links


@pytest.mark.parametrize("name", GUIDES)
def test_guide_stays_english_for_hebrew_users(client, db, hebrew, name):
    response = client.get(reverse(name), headers={"Accept-Language": "he"})

    assert response.headers["Content-Language"] == "en"


@pytest.mark.parametrize(
    ("name", "words"),
    [
        ("guide_google_calendar", "Hebrew Birthdays in Google Calendar"),
        ("guide_iphone", "Hebrew Calendar to iPhone"),
    ],
)
def test_guide_title_leads_with_what_people_search_for(client, db, name, words):
    content = client.get(reverse(name)).content.decode()

    title = content.split("<title>")[1].split("</title>")[0].strip()
    assert words in title[:60]


def test_google_guide_compares_the_free_way_with_calferry(client, db):
    content = client.get(reverse("guide_google_calendar")).content.decode()

    [table] = re.findall(r"<table.*?</table>", content, re.DOTALL)
    assert re.findall(r'<th scope="row">(.*?)</th>', table) == [
        "Changes show",
        "Set up on",
        "Future years",
        "How it works",
    ]
    assert "Paid" in table
    assert "$" not in table
