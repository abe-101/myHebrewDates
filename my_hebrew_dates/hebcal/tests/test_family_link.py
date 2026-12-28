from http import HTTPStatus
from uuid import uuid4

import pytest
from django.urls import reverse

from my_hebrew_dates.hebcal.models import Calendar
from my_hebrew_dates.hebcal.models import HebrewDate
from my_hebrew_dates.hebcal.models import SuggestedDate
from my_hebrew_dates.users.tests.factories import UserFactory

RIVKA = {"name": "Rivka", "event_type": "🎂", "day": 23, "month": 2}


@pytest.fixture
def calendar(user):
    return Calendar.objects.create(name="Family", owner=user, family_link=uuid4())


@pytest.fixture
def family_url(calendar):
    return reverse("hebcal:suggest_date", args=[calendar.family_link])


@pytest.fixture
def suggestion(calendar):
    return SuggestedDate.objects.create(calendar=calendar, **RIVKA)


def test_relative_can_send_a_date_without_an_account(client, calendar, family_url):
    page = client.get(family_url).content.decode()
    response = client.post(family_url, RIVKA, follow=True)

    assert "Add your dates to" in page
    assert response.status_code == HTTPStatus.OK
    assert "Make your own calendar" in response.content.decode()
    assert calendar.suggested_dates.get().name == "Rivka"


def test_sent_date_stays_out_of_the_feed_until_it_is_added(
    client,
    user,
    calendar,
    suggestion,
):
    feed_url = reverse("hebcal:calendar_file", args=[calendar.uuid])
    add_url = reverse("hebcal:suggested_date_add", args=[calendar.uuid, suggestion.pk])

    waiting = client.get(feed_url).content.decode()
    client.force_login(user)
    client.post(add_url, RIVKA)
    added = client.get(feed_url).content.decode()

    assert "Rivka" not in waiting
    assert "Rivka" in added
    assert not SuggestedDate.objects.exists()


def test_owner_sees_waiting_dates_and_can_correct_one(
    client,
    user,
    calendar,
    suggestion,
):
    client.force_login(user)
    add_url = reverse("hebcal:suggested_date_add", args=[calendar.uuid, suggestion.pk])

    dates_page = client.get(
        reverse("hebcal:calendar_edit", args=[calendar.uuid]),
    ).content.decode()
    form = client.get(add_url).context["form"]
    client.post(add_url, RIVKA | {"name": "Savta Rivka"})

    assert "1 date waiting for you" in dates_page
    assert add_url in dates_page
    assert form.initial == RIVKA
    assert calendar.calendarOf.get().name == "Savta Rivka"


def test_owner_can_remove_a_waiting_date(client, user, calendar, suggestion):
    client.force_login(user)

    client.post(
        reverse("hebcal:suggested_date_remove", args=[calendar.uuid, suggestion.pk]),
    )

    assert not SuggestedDate.objects.exists()
    assert not HebrewDate.objects.exists()


def test_relative_sees_nobody_elses_dates(client, calendar, family_url):
    SuggestedDate.objects.create(calendar=calendar, **RIVKA | {"name": "Dovid"})
    HebrewDate.objects.create(calendar=calendar, **RIVKA | {"name": "Zeide"})

    content = client.get(family_url).content.decode()

    assert "Dovid" not in content
    assert "Zeide" not in content
    assert str(calendar.uuid) not in content


def test_owner_can_replace_the_link_and_turn_it_off(client, user, calendar, family_url):
    client.force_login(user)
    settings_url = reverse("hebcal:family_link", args=[calendar.uuid])

    client.post(settings_url)
    calendar.refresh_from_db()
    new_url = reverse("hebcal:suggest_date", args=[calendar.family_link])
    old_link = client.get(family_url)
    new_link = client.get(new_url)
    client.post(settings_url, {"turn_off": ""})
    calendar.refresh_from_db()

    assert old_link.status_code == HTTPStatus.NOT_FOUND
    assert new_link.status_code == HTTPStatus.OK
    assert client.get(new_url).status_code == HTTPStatus.NOT_FOUND
    assert calendar.family_link is None


def test_changing_the_link_leaves_the_feed_alone(
    client,
    user,
    calendar,
    frozen_clock,
):
    HebrewDate.objects.create(calendar=calendar, **RIVKA)
    feed_url = reverse("hebcal:calendar_file", args=[calendar.uuid])
    before = client.get(feed_url).content
    client.force_login(user)
    frozen_clock.move_to("2026-06-01 13:00:00 +0000")

    client.post(reverse("hebcal:family_link", args=[calendar.uuid]))

    assert client.get(feed_url).content == before


def test_the_subscribe_link_does_not_accept_dates(client, calendar):
    url = reverse("hebcal:suggest_date", args=[calendar.uuid])

    assert client.post(url, RIVKA).status_code == HTTPStatus.NOT_FOUND


def test_only_the_owner_can_handle_dates_and_the_link(client, calendar, suggestion):
    client.force_login(UserFactory())
    args = [calendar.uuid, suggestion.pk]

    responses = [
        client.post(reverse("hebcal:suggested_date_add", args=args), RIVKA),
        client.post(reverse("hebcal:suggested_date_remove", args=args)),
        client.post(reverse("hebcal:family_link", args=[calendar.uuid])),
    ]

    assert {r.status_code for r in responses} == {HTTPStatus.NOT_FOUND}
    assert SuggestedDate.objects.exists()


def test_bots_that_fill_the_hidden_field_are_ignored(client, family_url):
    response = client.post(
        family_url,
        RIVKA | {"leave_this_empty": "https://spam.example"},
    )

    assert response.status_code == HTTPStatus.FOUND
    assert not SuggestedDate.objects.exists()


def test_a_full_waiting_list_takes_no_more_dates(client, calendar, family_url):
    SuggestedDate.objects.bulk_create(
        SuggestedDate(calendar=calendar, **RIVKA) for _ in range(50)
    )

    response = client.post(family_url, RIVKA)

    assert "too many dates waiting" in response.content.decode()
    assert calendar.suggested_dates.count() == 50  # noqa: PLR2004


def test_impossible_date_is_explained(client, family_url):
    response = client.post(family_url, RIVKA | {"day": 30, "month": 2})

    assert "There is no day 30 in" in response.content.decode()
    assert not SuggestedDate.objects.exists()


def test_relative_can_start_from_the_english_date(client, family_url):
    form = client.get(family_url, {"english_date": "2026-06-01"}).context["form"]

    assert form.initial == {"month": 3, "day": 16}
