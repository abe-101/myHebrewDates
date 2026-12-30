import logging
from datetime import date
from datetime import timedelta
from typing import TYPE_CHECKING
from typing import cast

import posthog
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.contrib.sites.models import Site
from django.db import transaction
from django.http.response import HttpResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils import translation
from django.utils.http import content_disposition_header
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import cache_control
from django.views.decorators.http import conditional_page
from django.views.decorators.http import require_POST
from django.views.generic.edit import DeleteView
from django_htmx_modal_forms import HtmxModalUpdateView

from my_hebrew_dates.hebcal.calferry import ping_calferry
from my_hebrew_dates.hebcal.decorators import requires_htmx
from my_hebrew_dates.hebcal.forms import CalendarForm
from my_hebrew_dates.hebcal.forms import HebrewDateForm
from my_hebrew_dates.hebcal.hebrew_date import hebrew_date_from_english_input
from my_hebrew_dates.hebcal.models import Calendar
from my_hebrew_dates.hebcal.models import HebrewDate
from my_hebrew_dates.hebcal.utils import generate_deleted_calendar_ical
from my_hebrew_dates.hebcal.utils import generate_ical
from my_hebrew_dates.hebcal.utils import generate_ical_experimental

if TYPE_CHECKING:
    from uuid import UUID

    from django.http import HttpRequest

    from my_hebrew_dates.users.models import User

# Setup logger
logger = logging.getLogger(__name__)


def calendar_list_view(request):
    user_owned_calendars = Calendar.objects.filter(owner=request.user)

    if not user_owned_calendars.exists():
        return redirect("hebcal:calendar_new")

    context = {
        "calendar_list": user_owned_calendars,
        "domain_name": Site.objects.get_current().domain,
    }

    return render(request, "hebcal/calendar_list.html", context)


def calendar_detail_view(request: HttpRequest, uuid: UUID):
    calendar = get_object_or_404(Calendar, uuid=uuid)

    context = {
        "calendar": calendar,
        "domain_name": Site.objects.get_current().domain,
        "alarm_time": 9,
    }
    return render(request, "hebcal/calendar_detail.html", context)


def create_calendar_view(request: HttpRequest):
    if request.method == "POST":
        form = CalendarForm(request.POST)
        if form.is_valid():
            calendar = form.save(commit=False)
            calendar.owner = request.user
            calendar.save()
            messages.success(
                request,
                gettext("%(name)s created successfully.") % {"name": calendar.name},
            )
            logger.info(
                "user: %s created Calendar: %s (%s)",
                request.user,
                calendar.name,
                calendar.uuid,
            )
            posthog.capture(
                "calendar_created",
                distinct_id=str(request.user.pk),
                properties={"calendar_uuid": str(calendar.uuid)},
            )
            converter_date = request.session.pop("converter_date", None)
            if converter_date:
                return redirect(
                    reverse(
                        "hebcal:hebrew_date_new",
                        args=[calendar.uuid],
                        query=converter_date,
                    ),
                )
            return redirect("hebcal:calendar_edit", uuid=calendar.uuid)
        messages.error(request, gettext("Please correct the errors in the form."))
        logger.warning(
            "user: %s attempted to create a calendar with invalid form data. "
            "Errors: %s",
            request.user,
            form.errors,
        )
    else:
        form = CalendarForm()

    context = {
        "form": form,
    }
    return render(request, "hebcal/calendar_new.html", context)


class CalendarUpdateModalView(  # type: ignore[misc]
    LoginRequiredMixin,
    SuccessMessageMixin,
    HtmxModalUpdateView,
):
    model = Calendar
    modal_size = "md"
    form_class = CalendarForm
    detail_template_name = "hebcal/_calendar_name.html"
    success_message = _("Calendar settings saved")
    login_url = reverse_lazy("users:redirect")

    def get_modal_title(self):
        return gettext("Calendar settings")

    def get_queryset(self):
        return Calendar.objects.filter(owner=cast("User", self.request.user))

    def form_valid(self, form):
        response = super().form_valid(form)
        transaction.on_commit(lambda: ping_calferry(self.object))
        posthog.capture(
            "calendar_updated",
            distinct_id=str(self.request.user.pk),
            properties={
                "calendar_uuid": str(self.object.uuid),
                "changed_fields": form.changed_data,
            },
        )
        return response


def calendar_edit_view(request: HttpRequest, uuid: UUID):
    calendar = get_object_or_404(Calendar, owner=request.user, uuid=uuid)
    search_query = request.GET.get("search", "")

    hebrew_dates = calendar.calendarOf.all()
    if search_query:
        hebrew_dates = hebrew_dates.filter(name__icontains=search_query)

    today = timezone.localdate()
    upcoming = []
    for hebrew_date in hebrew_dates:
        english_dates = hebrew_date.get_english_dates() or []
        next_date = next(
            (english_date for english_date in english_dates if english_date >= today),
            None,
        )
        upcoming.append((next_date, hebrew_date))
    upcoming.sort(key=lambda pair: pair[0] or date.max)

    context = {
        "calendar": calendar,
        "hebrew_dates": upcoming,
        "search_query": search_query,
        "is_new": calendar.created > timezone.now() - timedelta(days=30),
    }
    return render(request, "hebcal/calendar_edit.html", context)


def hebrew_date_form_view(request: HttpRequest, uuid: UUID, pk: int | None = None):
    calendar = get_object_or_404(Calendar, owner=request.user, uuid=uuid)
    hebrew_date = None
    if pk is not None:
        hebrew_date = get_object_or_404(HebrewDate, calendar=calendar, pk=pk)

    if request.method == "POST":
        form = HebrewDateForm(request.POST, instance=hebrew_date)
        if form.is_valid():
            saved = form.save(commit=False)
            saved.calendar = calendar
            saved.save()
            transaction.on_commit(lambda: ping_calferry(calendar))
            logger.info(
                "user: %s saved HebrewDate: %s (%s)",
                request.user,
                saved.name,
                saved.pk,
            )
            posthog.capture(
                "hebrew_date_added" if hebrew_date is None else "hebrew_date_edited",
                distinct_id=str(request.user.pk),
                properties={
                    "calendar_uuid": str(calendar.uuid),
                    "event_type": saved.get_event_type_display(),
                },
            )
            if hebrew_date is None:
                messages.success(
                    request,
                    gettext("Added %(name)s.") % {"name": saved.get_formatted_name()},
                )
            else:
                messages.success(
                    request,
                    gettext("Saved %(name)s.") % {"name": saved.get_formatted_name()},
                )
            if "add_another" in request.POST:
                return redirect("hebcal:hebrew_date_new", uuid=calendar.uuid)
            return redirect("hebcal:calendar_edit", uuid=calendar.uuid)
    else:
        initial: dict[str, object] = {
            field: request.GET[field]
            for field in ("name", "event_type", "day", "month")
            if field in request.GET
        }
        from_english = hebrew_date_from_english_input(
            request.GET.get("english_date", ""),
            after_sunset="after_sunset" in request.GET,
        )
        if from_english:
            month, day = from_english
            initial.update({"month": month, "day": day})
        form = HebrewDateForm(instance=hebrew_date, initial=initial)

    context = {
        "calendar": calendar,
        "hebrew_date": hebrew_date,
        "form": form,
        "english_date": request.GET.get("english_date", ""),
        "after_sunset": "after_sunset" in request.GET,
    }
    return render(request, "hebcal/hebrew_date_form.html", context)


@require_POST
@requires_htmx
def delete_hebrew_date_htmx(request: HttpRequest, uuid: UUID, pk: int):
    calendar = get_object_or_404(Calendar, owner=request.user, uuid=uuid)
    hebrew_date = get_object_or_404(HebrewDate, calendar=calendar, pk=pk)
    formatted_name = hebrew_date.get_formatted_name()
    hebrew_date.delete()
    transaction.on_commit(lambda: ping_calferry(calendar))
    logger.info(
        "user: %s deleted HebrewDate: %s (%s)",
        request.user,
        hebrew_date.name,
        pk,
    )
    posthog.capture(
        "hebrew_date_deleted",
        distinct_id=str(request.user.pk),
        properties={
            "calendar_uuid": str(calendar.uuid),
            "event_type": hebrew_date.get_event_type_display(),
        },
    )
    messages.success(request, gettext("Removed %(name)s.") % {"name": formatted_name})
    return HttpResponse()


class CalendarDeleteView(LoginRequiredMixin, DeleteView):
    model = Calendar
    success_url = reverse_lazy("hebcal:calendar_list")
    login_url = reverse_lazy("users:redirect")
    template_name = "hebcal/calendar_delete.html"
    object: Calendar  # type annotation for the object
    slug_field = "uuid"
    slug_url_kwarg = "uuid"

    def get_queryset(self):
        return Calendar.objects.filter(owner=cast("User", self.request.user))

    def form_valid(self, form):
        response = super().form_valid(form)
        posthog.capture(
            "calendar_deleted",
            distinct_id=str(self.request.user.pk),
            properties={"calendar_uuid": str(self.object.uuid)},
        )
        return response


@conditional_page
@cache_control(max_age=60 * 60)
def calendar_file(request, uuid: UUID):
    user_agent = request.headers.get("user-agent", "")
    alarm_trigger_hours = request.GET.get("alarm") or "9"
    try:
        alarm_trigger = timedelta(hours=int(alarm_trigger_hours))
    except ValueError:
        logger.warning("Invalid alarm trigger value: %s", alarm_trigger_hours)
        alarm_trigger = timedelta(hours=9)

    client = "other"
    if user_agent.startswith("CalFerry/"):
        client = "calferry"
    elif user_agent.startswith("Google-Calendar-Importer"):
        client = "google"
    elif "dataaccessd" in user_agent or "CalendarAgent" in user_agent:
        client = "apple"
    elif user_agent.startswith("Microsoft"):
        client = "outlook"
    elif user_agent.startswith("Mozilla"):
        client = "browser"

    calendar = Calendar.objects.filter(uuid=uuid).prefetch_related("calendarOf").first()
    if calendar is None:
        logger.info("Deleted calendar feed requested")
        posthog.capture(
            "deleted_calendar_fetched",
            distinct_id=str(uuid),
            properties={
                "$process_person_profile": False,
                "calendar_uuid": str(uuid),
                "client": client,
            },
            disable_geoip=True,
        )
        response = HttpResponse(
            generate_deleted_calendar_ical(uuid),
            content_type="text/calendar",
        )
        response.headers["Content-Language"] = settings.LANGUAGE_CODE
        return response

    logger.info(
        "Calendar file requested for %s User-Agent %s, Alarm: %s",
        calendar.name,
        user_agent,
        alarm_trigger,
    )
    experimental = request.GET.get("experimental", "").lower() not in {"", "0", "false"}

    posthog.capture(
        "feed_fetched",
        distinct_id=str(calendar.uuid),
        properties={
            "$process_person_profile": False,
            "calendar_uuid": str(calendar.uuid),
            "client": client,
            "alarm_hours": int(alarm_trigger.total_seconds() // 3600),
            "experimental": experimental,
            "date_count": len(calendar.calendarOf.all()),
        },
        disable_geoip=True,
    )

    with translation.override(settings.LANGUAGE_CODE):
        if experimental:
            calendar_str = generate_ical_experimental(
                model_calendar=calendar,
                alarm_trigger=alarm_trigger,
            )
        else:
            calendar_str = generate_ical(
                model_calendar=calendar,
                alarm_trigger=alarm_trigger,
            )

    response = HttpResponse(calendar_str, content_type="text/calendar")
    # LocaleMiddleware only sets this when the view has not.
    response.headers["Content-Language"] = settings.LANGUAGE_CODE
    response["Content-Disposition"] = content_disposition_header(
        as_attachment=True,
        filename=f"{calendar.name}.ics",
    )

    return response


@requires_htmx
def update_calendar_links_htmx(request: HttpRequest, uuid: UUID):
    alarm_time = request.GET.get("alarm", "9")  # Default to 9 AM

    # Fetch the specific calendar by UUID
    calendar = get_object_or_404(Calendar, uuid=uuid)
    domain_name = Site.objects.get_current().domain

    context = {
        "calendar": calendar,
        "domain_name": domain_name,
        "alarm_time": alarm_time,
    }
    return render(request, "hebcal/_calendar_links.html", context)
