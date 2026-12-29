from http import HTTPStatus

import pytest
import requests
from django.contrib.sites.models import Site
from django.urls import reverse

from my_hebrew_dates.hebcal.models import Calendar
from my_hebrew_dates.hebcal.models import HebrewDate
from my_hebrew_dates.users.tests.factories import UserFactory

PING_URL = "https://calferry.example/feed-changed/"
DATE_FORM = {"name": "Moshe", "month": 11, "day": 15, "event_type": "🎂"}

pytestmark = pytest.mark.django_db


@pytest.fixture
def calendar(client, settings):
    settings.CALFERRY_PING_URL = PING_URL
    calendar = Calendar.objects.create(name="Family", owner=UserFactory.create())
    client.force_login(calendar.owner)
    return calendar


@pytest.fixture
def pings(monkeypatch):
    sent = []

    def fake_post(url, data, timeout):
        sent.append((url, data["url"]))
        response = requests.Response()
        response.status_code = 202
        return response

    monkeypatch.setattr("requests.post", fake_post)
    return sent


@pytest.mark.parametrize("change", ["add", "edit", "delete", "settings"])
def test_each_change_sends_the_feed_link_after_the_commit(
    client,
    calendar,
    pings,
    django_capture_on_commit_callbacks,
    change,
):
    hebrew_date = HebrewDate.objects.create(calendar=calendar, **DATE_FORM)
    date_args = [calendar.uuid, hebrew_date.pk]
    url, data = {
        "add": (reverse("hebcal:hebrew_date_new", args=[calendar.uuid]), DATE_FORM),
        "edit": (reverse("hebcal:hebrew_date_edit", args=date_args), DATE_FORM),
        "delete": (reverse("hebcal:delete_hebrew_date_htmx", args=date_args), {}),
        "settings": (
            reverse("hebcal:update_calendar", args=[calendar.pk]),
            {"name": "Renamed", "timezone": "America/New_York"},
        ),
    }[change]

    with django_capture_on_commit_callbacks(execute=True):
        client.post(url, data, headers={"HX-Request": "true"})
        assert pings == []

    domain = Site.objects.get_current().domain.lower()
    assert pings == [(PING_URL, f"https://{domain}/calendars/{calendar.uuid}.ics")]


def test_a_failed_ping_is_logged_as_an_error_without_the_feed_link(
    client,
    calendar,
    monkeypatch,
    caplog,
    django_capture_on_commit_callbacks,
):
    def fake_post(url, data, timeout):
        response = requests.Response()
        response.status_code = 503
        return response

    monkeypatch.setattr("requests.post", fake_post)

    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(
            reverse("hebcal:hebrew_date_new", args=[calendar.uuid]),
            DATE_FORM,
        )

    assert response.status_code == HTTPStatus.FOUND
    assert calendar.calendarOf.count() == 1
    [record] = [r for r in caplog.records if r.name.endswith("calferry")]
    assert record.levelname == "ERROR"
    assert "503" in record.getMessage()
    assert str(calendar.uuid) not in record.getMessage()


def test_no_ping_without_a_ping_url(
    client,
    calendar,
    pings,
    settings,
    django_capture_on_commit_callbacks,
):
    settings.CALFERRY_PING_URL = ""

    with django_capture_on_commit_callbacks(execute=True):
        client.post(reverse("hebcal:hebrew_date_new", args=[calendar.uuid]), DATE_FORM)

    assert pings == []
