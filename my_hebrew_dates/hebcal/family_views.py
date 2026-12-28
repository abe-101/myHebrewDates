from typing import TYPE_CHECKING
from uuid import uuid4

import posthog
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import gettext
from django.views.decorators.http import require_POST

from my_hebrew_dates.hebcal.forms import SuggestedDateForm
from my_hebrew_dates.hebcal.forms import initial_from_query
from my_hebrew_dates.hebcal.models import Calendar

if TYPE_CHECKING:
    from uuid import UUID

    from django.http import HttpRequest

MAX_WAITING_DATES = 50


@require_POST
def family_link_view(request: HttpRequest, uuid: UUID):
    calendar = get_object_or_404(Calendar, owner=request.user, uuid=uuid)
    # save() would move the calendar's modified time, which is part of the feed
    Calendar.objects.filter(pk=calendar.pk).update(
        family_link=None if "turn_off" in request.POST else uuid4(),
    )
    return redirect(
        reverse("hebcal:calendar_edit", args=[calendar.uuid], fragment="family-link"),
    )


def suggest_date_view(request: HttpRequest, family_link: UUID):
    calendar = get_object_or_404(Calendar, family_link=family_link)

    if request.method == "POST":
        form = SuggestedDateForm(request.POST)
        if form.is_valid():
            sent_url = reverse(
                "hebcal:suggest_date",
                args=[family_link],
                query={"sent": 1},
            )
            if form.cleaned_data["leave_this_empty"]:
                return redirect(sent_url)
            if calendar.suggested_dates.count() < MAX_WAITING_DATES:
                suggested = form.save(commit=False)
                suggested.calendar = calendar
                suggested.save()
                posthog.capture(
                    "family_date_sent",
                    distinct_id=str(calendar.uuid),
                    properties={
                        "$process_person_profile": False,
                        "calendar_uuid": str(calendar.uuid),
                        "event_type": suggested.get_event_type_display(),
                    },
                )
                return redirect(sent_url)
            form.add_error(
                None,
                gettext(
                    "This calendar has too many dates waiting. Ask its owner to go "
                    "through them, then try again.",
                ),
            )
    else:
        form = SuggestedDateForm(initial=initial_from_query(request.GET))

    context = {
        "calendar": calendar,
        "form": form,
        "sent": "sent" in request.GET,
        "english_date": request.GET.get("english_date", ""),
        "after_sunset": "after_sunset" in request.GET,
    }
    return render(request, "hebcal/suggest_date.html", context)


@require_POST
def remove_suggested_date_view(request: HttpRequest, uuid: UUID, suggested_pk: int):
    calendar = get_object_or_404(Calendar, owner=request.user, uuid=uuid)
    get_object_or_404(calendar.suggested_dates, pk=suggested_pk).delete()
    return redirect("hebcal:calendar_edit", uuid=calendar.uuid)
