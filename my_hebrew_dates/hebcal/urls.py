from django.contrib.auth.decorators import login_not_required
from django.urls import path

from my_hebrew_dates.hebcal.family_views import family_link_view
from my_hebrew_dates.hebcal.family_views import remove_suggested_date_view
from my_hebrew_dates.hebcal.family_views import suggest_date_view
from my_hebrew_dates.hebcal.views import CalendarDeleteView
from my_hebrew_dates.hebcal.views import CalendarUpdateModalView
from my_hebrew_dates.hebcal.views import calendar_detail_view
from my_hebrew_dates.hebcal.views import calendar_edit_view
from my_hebrew_dates.hebcal.views import calendar_file
from my_hebrew_dates.hebcal.views import calendar_list_view
from my_hebrew_dates.hebcal.views import create_calendar_view
from my_hebrew_dates.hebcal.views import delete_hebrew_date_htmx
from my_hebrew_dates.hebcal.views import hebrew_date_form_view
from my_hebrew_dates.hebcal.views import update_calendar_links_htmx

app_name = "hebcal"

urlpatterns = [
    path("<uuid:uuid>/edit/", calendar_edit_view, name="calendar_edit"),
    path("<uuid:uuid>/dates/new/", hebrew_date_form_view, name="hebrew_date_new"),
    path(
        "<uuid:uuid>/dates/<int:pk>/edit/",
        hebrew_date_form_view,
        name="hebrew_date_edit",
    ),
    path(
        "<uuid:uuid>/suggested/<int:suggested_pk>/add/",
        hebrew_date_form_view,
        name="suggested_date_add",
    ),
    path(
        "<uuid:uuid>/suggested/<int:suggested_pk>/remove/",
        remove_suggested_date_view,
        name="suggested_date_remove",
    ),
    path("<uuid:uuid>/family-link/", family_link_view, name="family_link"),
    path(
        "family/<uuid:family_link>/",
        login_not_required(suggest_date_view),
        name="suggest_date",
    ),
    path(
        "<int:pk>/update-calendar-modal/",
        view=CalendarUpdateModalView.as_view(),
        name="update_calendar",
    ),
    path(
        "<uuid:uuid>/delete-hebrew-date-htmx/<int:pk>/",
        delete_hebrew_date_htmx,
        name="delete_hebrew_date_htmx",
    ),
    path("<uuid:uuid>/delete/", CalendarDeleteView.as_view(), name="calendar_delete"),
    path("new/", create_calendar_view, name="calendar_new"),
    path("", calendar_list_view, name="calendar_list"),
    path(
        "<uuid:uuid>/",
        login_not_required(calendar_detail_view),
        name="calendar_detail",
    ),
    path(
        "<uuid:uuid>.ical",
        login_not_required(calendar_file),
        name="legacy_calendar_file",
    ),
    path("<uuid:uuid>.ics", login_not_required(calendar_file), name="calendar_file"),
    path(
        "update-calendar-links-htmx/<uuid:uuid>/",
        login_not_required(update_calendar_links_htmx),
        name="update_calendar_links_htmx",
    ),
]
