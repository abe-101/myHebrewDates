import re
from html import unescape
from urllib.parse import parse_qs
from urllib.parse import urlsplit

from django.contrib.sites.models import Site
from django.urls import reverse

from my_hebrew_dates.hebcal.models import Calendar
from my_hebrew_dates.hebcal.models import HebrewDate


def test_owner_sees_settings_tabs_and_sharing(client, user):
    calendar = Calendar.objects.create(name="Family", owner=user)
    client.force_login(user)

    content = client.get(
        reverse("hebcal:calendar_detail", args=[calendar.uuid]),
    ).content.decode()

    assert "Calendar settings" in content
    assert reverse("hebcal:calendar_edit", args=[calendar.uuid]) in content
    assert "Share with your family" in content
    assert 'data-share-title="Family"' in content


def test_family_member_sees_only_how_to_subscribe(client, user):
    calendar = Calendar.objects.create(name="Family", owner=user)

    content = client.get(
        reverse("hebcal:calendar_detail", args=[calendar.uuid]),
    ).content.decode()

    assert "Choose your calendar app" in content
    assert "Calendar settings" not in content
    assert reverse("hebcal:calendar_edit", args=[calendar.uuid]) not in content
    assert "Share with your family" not in content


def test_list_copies_the_page_family_should_open(client, user):
    calendar = Calendar.objects.create(name="Family", owner=user)
    client.force_login(user)

    content = client.get(reverse("hebcal:calendar_list")).content.decode()

    domain = Site.objects.get_current().domain.lower()
    share_url = reverse("hebcal:calendar_detail", args=[calendar.uuid])
    assert f'data-copy="https://{domain}{share_url}"' in content
    assert 'data-share-title="Family"' in content


def test_calferry_opens_with_the_repeating_feed_and_the_chosen_reminder(client, user):
    calendar = Calendar.objects.create(name="Family", owner=user)
    domain = Site.objects.get_current().domain.lower()
    feed_url = (
        f"https://{domain}{reverse('hebcal:calendar_file', args=[calendar.uuid])}"
    )

    page = client.get(reverse("hebcal:calendar_detail", args=[calendar.uuid]))
    changed = client.get(
        reverse("hebcal:update_calendar_links_htmx", args=[calendar.uuid]),
        {"alarm": "-5"},
        headers={"hx-request": "true"},
    )

    for response, alarm in [(page, "9"), (changed, "-5")]:
        [href] = re.findall(
            r'href="(https://calferry\.com/c/add/[^"]*)"',
            response.content.decode(),
        )
        address = urlsplit(unescape(href))
        assert address.netloc + address.path == "calferry.com/c/add/"
        assert parse_qs(address.query) == {
            "url": [f"{feed_url}?alarm={alarm}&experimental=1"],
            "utm_source": ["myhebrewdates"],
        }


HEBREW_CALENDAR_LOCALE = "fullcalendar@7.1.5/locales/he/global.min.js"


def test_preview_loads_the_hebrew_calendar_locale_in_hebrew(client, user, hebrew):
    calendar = Calendar.objects.create(name="Family", owner=user)
    url = reverse("hebcal:calendar_detail", args=[calendar.uuid])

    hebrew_page = client.get(url, headers={"accept-language": "he"})
    english_page = client.get(url)

    assert HEBREW_CALENDAR_LOCALE in hebrew_page.content.decode()
    assert HEBREW_CALENDAR_LOCALE not in english_page.content.decode()


NEXT_STEP = "Subscribe once and every date shows up in your calendar app"


def test_new_calendar_with_a_date_points_to_subscribing(client, user):
    calendar = Calendar.objects.create(name="Family", owner=user)
    client.force_login(user)
    url = reverse("hebcal:calendar_edit", args=[calendar.uuid])

    empty = client.get(url).content.decode()
    HebrewDate.objects.create(
        calendar=calendar,
        name="Rivka",
        month=2,
        day=23,
        event_type="🎂",
    )
    with_date = client.get(url).content.decode()

    assert NEXT_STEP not in empty
    assert NEXT_STEP in with_date


def test_older_calendar_does_not_nag_about_subscribing(client, user, frozen_clock):
    calendar = Calendar.objects.create(name="Family", owner=user)
    HebrewDate.objects.create(
        calendar=calendar,
        name="Rivka",
        month=2,
        day=23,
        event_type="🎂",
    )
    frozen_clock.move_to("2026-07-02 12:00:00 +0000")
    client.force_login(user)

    content = client.get(
        reverse("hebcal:calendar_edit", args=[calendar.uuid]),
    ).content.decode()

    assert NEXT_STEP not in content


def test_android_is_pointed_to_calferry_first(client, user):
    calendar = Calendar.objects.create(name="Family", owner=user)

    content = client.get(
        reverse("hebcal:calendar_detail", args=[calendar.uuid]),
    ).content.decode()

    [suggested] = re.findall(
        r'data-suggest="android"\s+data-ph-capture-attribute-calendar-action="(\w+)"',
        content,
    )
    assert suggested == "open_in_calferry"
