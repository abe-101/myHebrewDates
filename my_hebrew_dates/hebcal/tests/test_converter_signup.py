import re

from django.core import mail
from django.urls import reverse

from my_hebrew_dates.hebcal.models import Calendar

PASSWORD = "a-long-test-passphrase"  # noqa: S105


def test_date_from_the_converter_is_filled_in_after_signing_up(client, db):
    client.get(reverse("converter"), {"day": 23, "month": 2})

    client.post(
        reverse("account_signup"),
        {
            "email": "new@example.com",
            "username": "new",
            "password1": PASSWORD,
            "password2": PASSWORD,
        },
    )
    [confirm_path] = re.findall(
        r"/accounts/confirm-email/\S+",
        str(mail.outbox[0].body),
    )
    client.post(confirm_path)
    client.post(reverse("account_login"), {"login": "new", "password": PASSWORD})
    response = client.post(
        reverse("hebcal:calendar_new"),
        {"name": "Family", "timezone": "America/New_York"},
        follow=True,
    )

    calendar = Calendar.objects.get()
    assert response.redirect_chain[0][0] == (
        reverse("hebcal:hebrew_date_new", args=[calendar.uuid]) + "?day=23&month=2"
    )
    assert response.context["form"].initial == {"day": "23", "month": "2"}


def test_converter_date_is_used_for_one_calendar_only(client, user):
    client.force_login(user)
    client.get(reverse("converter"), {"day": 23, "month": 2})
    data = {"name": "Family", "timezone": "America/New_York"}

    client.post(reverse("hebcal:calendar_new"), data)
    second = client.post(reverse("hebcal:calendar_new"), data)

    newest = Calendar.objects.latest("pk")
    assert second.url == reverse("hebcal:calendar_edit", args=[newest.uuid])


def test_converter_date_is_not_kept_for_someone_with_a_calendar(client, user):
    Calendar.objects.create(name="Family", owner=user)
    client.force_login(user)

    client.get(reverse("converter"), {"day": 23, "month": 2})

    assert "converter_date" not in client.session
