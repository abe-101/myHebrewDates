import logging
from datetime import date
from http import HTTPStatus

import pytest
from django.urls import reverse
from icalendar import Calendar as ICalendar

MISSING_UUID = "00000000-0000-0000-0000-000000000000"

pytestmark = pytest.mark.django_db


@pytest.fixture
def feed_url():
    return reverse("hebcal:calendar_file", args=[MISSING_UUID])


def test_feed_tells_the_subscriber_the_calendar_was_deleted(client, feed_url):
    response = client.get(feed_url)

    assert response.status_code == HTTPStatus.OK
    assert response["Content-Type"] == "text/calendar"
    assert response["Cache-Control"] == "max-age=3600"
    feed = ICalendar.from_ical(response.content)
    assert feed["X-WR-CALNAME"] == "Deleted calendar"
    [event] = feed.events
    assert event["SUMMARY"] == "This calendar was deleted"
    assert "remove this subscription" in str(event["DESCRIPTION"])


@pytest.mark.usefixtures("hebrew")
def test_notice_is_the_same_in_every_language(client, feed_url, settings):
    plain = client.get(feed_url)
    hebrew = client.get(feed_url, headers={"accept-language": "he"})

    assert hebrew.content == plain.content
    assert hebrew["Content-Language"] == settings.LANGUAGE_CODE


def test_one_all_day_notice_follows_today(client, feed_url, frozen_clock):
    frozen_clock.move_to("2026-03-10 12:00:00 +0000")
    [first] = ICalendar.from_ical(client.get(feed_url).content).events
    frozen_clock.move_to("2026-03-11 12:00:00 +0000")
    [second] = ICalendar.from_ical(client.get(feed_url).content).events

    assert first.start == date(2026, 3, 10)
    assert first.end == date(2026, 3, 11)
    assert second.start == date(2026, 3, 11)
    assert first["UID"] == second["UID"]


def test_notice_is_unchanged_within_a_day(client, feed_url, frozen_clock):
    """
    Cloudflare caches the feed by URL alone, so the date must not follow the
    time zone kept in a browser's session.
    """
    frozen_clock.move_to("2026-03-10 08:00:00 +0000")
    before = client.get(feed_url)
    client.post(reverse("tz_detect__set"), {"timezone": "Asia/Tokyo"})
    frozen_clock.move_to("2026-03-10 20:00:00 +0000")
    after = client.get(feed_url)

    assert after.wsgi_request.timezone_active
    assert after.content == before.content


def test_fetch_is_logged_at_info(client, feed_url, caplog):
    caplog.set_level(logging.INFO)

    client.get(feed_url)

    [line] = [r for r in caplog.records if r.funcName == "calendar_file"]
    assert line.levelno == logging.INFO
    assert line.getMessage() == "Deleted calendar feed requested"


def test_fetch_is_captured_apart_from_normal_feed_fetches(
    client,
    feed_url,
    monkeypatch,
):
    captured = []
    monkeypatch.setattr(
        "posthog.capture",
        lambda event, **kwargs: captured.append((event, kwargs)),
    )

    client.get(feed_url, headers={"user-agent": "Google-Calendar-Importer"})

    assert captured == [
        (
            "deleted_calendar_fetched",
            {
                "distinct_id": MISSING_UUID,
                "properties": {
                    "$process_person_profile": False,
                    "calendar_uuid": MISSING_UUID,
                    "client": "google",
                },
                "disable_geoip": True,
            },
        ),
    ]


def test_page_of_a_missing_calendar_is_404(client):
    url = reverse("hebcal:calendar_detail", args=[MISSING_UUID])
    assert client.get(url).status_code == HTTPStatus.NOT_FOUND


def test_malformed_feed_id_is_404(client):
    assert client.get("/calendars/not-an-id.ics").status_code == HTTPStatus.NOT_FOUND
