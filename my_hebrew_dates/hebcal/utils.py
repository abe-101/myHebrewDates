# ruff: noqa: S324
from base64 import urlsafe_b64encode
from datetime import UTC
from datetime import datetime
from datetime import timedelta
from hashlib import sha1
from typing import TYPE_CHECKING

from django.urls import reverse
from icalendar import Alarm
from icalendar import Calendar
from icalendar import Event
from icalendar import vDuration

if TYPE_CHECKING:
    from uuid import UUID

    from my_hebrew_dates.hebcal.models import Calendar as ModelCalendar

# Constants
MYHEBREWDATES_URL = "https://myhebrewdates.com"
EVENT_NOTE = (
    "Sync any calendar link to Google Calendar → "
    "https://calferry.com/?utm_source=myhebrewdates"
)
# Raise this when the text of every event changes, so calendar apps replace their copies
EVENT_SEQUENCE = 1
MYHEBREWDATES_DOMAIN = "@myhebrewdates.com"
# The feed view caches for an hour, so asking clients to come back sooner is pointless
FEED_REFRESH_INTERVAL = timedelta(hours=6)
SATURDAY = 5
# Counted from midnight at the start of Saturday
FRIDAY_9_AM = timedelta(hours=-15)


def new_feed_calendar(model_calendar: ModelCalendar) -> Calendar:
    newcal = Calendar.new(
        prodid="-//MyHebrewDates.com//Hebrew Calendar Events//EN",
        calscale="GREGORIAN",  # Required for Google Calendar
        method="PUBLISH",
        name=model_calendar.name,
        description="Hebrew calendar events created by MyHebrewDates.com",
        color="royalblue",
        last_modified=max(
            [model_calendar.modified]
            + [hebrew_date.modified for hebrew_date in model_calendar.calendarOf.all()],
        ),
    )
    # Calendar.new() always adds a random UID, which would change on every fetch
    del newcal["UID"]
    # Calendar.new(refresh_interval=...) omits the VALUE=DURATION that RFC 7986 requires
    newcal.add(
        "refresh-interval",
        FEED_REFRESH_INTERVAL,
        parameters={"value": "DURATION"},
    )
    # Apple Calendar may read this rather than COLOR; it is royalblue in hex
    newcal.add("x-apple-calendar-color", "#4169E1")
    # Outlook and Apple Calendar read the older X-PUBLISHED-TTL, not REFRESH-INTERVAL
    newcal.add("x-published-ttl", vDuration(FEED_REFRESH_INTERVAL))
    # No VTIMEZONE needed: all-day events (VALUE=DATE) have no time component
    newcal.add("x-wr-timezone", model_calendar.timezone)
    return newcal


def generate_deleted_calendar_ical(uuid: UUID) -> str:
    midnight = datetime.now(tz=UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    today = midnight.date()
    newcal = Calendar.new(
        prodid="-//MyHebrewDates.com//Hebrew Calendar Events//EN",
        calscale="GREGORIAN",
        method="PUBLISH",
        name="Deleted calendar",
        last_modified=midnight,
    )
    # Calendar.new() always adds a random UID, which would change on every fetch
    del newcal["UID"]

    event = Event()
    event.add("summary", "This calendar was deleted")
    event.add(
        "description",
        "This calendar no longer exists on MyHebrewDates.com. "
        "You can remove this subscription from your calendar app.",
    )
    event.add("dtstamp", midnight)
    event.add("last-modified", midnight)
    # The event moves to a new date each day, so its sequence must rise each day
    event.add("sequence", today.toordinal())
    event.add("dtstart", today, parameters={"value": "DATE"})
    event.add("dtend", today + timedelta(days=1), parameters={"value": "DATE"})
    event.add("uid", f"deleted-{uuid}{MYHEBREWDATES_DOMAIN}")
    event.add("transp", "TRANSPARENT")
    newcal.add_component(event)
    return newcal.to_ical().decode("utf8")


def generate_ical(
    model_calendar: ModelCalendar,
    alarm_trigger: timedelta = timedelta(hours=9),
) -> str:
    newcal = new_feed_calendar(model_calendar)
    calendar_url = MYHEBREWDATES_URL + reverse(
        "hebcal:calendar_detail",
        kwargs={"uuid": model_calendar.uuid},
    )

    events = []

    # Identical dates share a start and UID, so only the pk can order them
    for hebrew_date in sorted(model_calendar.calendarOf.all(), key=lambda d: d.pk):
        for eng_date in hebrew_date.get_english_dates():
            event_hash = sha1(
                (
                    hebrew_date.event_type
                    + hebrew_date.name
                    + hebrew_date.get_hebrew_date()
                ).encode("utf-8"),
            ).digest()
            uid = (
                eng_date.isoformat()
                + urlsafe_b64encode(event_hash).decode("ascii")
                + MYHEBREWDATES_DOMAIN
            )
            event = Event()
            title = (
                f"{hebrew_date.get_hebrew_date()} | "
                f"{hebrew_date.event_type} {hebrew_date.name}"
            )
            event.add("summary", title)

            event.add("description", f"{title}\n\n{EVENT_NOTE}")
            event.add("url", calendar_url)

            # Critical for Google Calendar: DTSTAMP, LAST-MODIFIED, and SEQUENCE
            event.add("dtstamp", hebrew_date.modified)
            event.add("last-modified", hebrew_date.modified)
            event.add("sequence", EVENT_SEQUENCE)

            # Use VALUE=DATE to mark as all-day event (no time component)
            event.add("dtstart", eng_date, parameters={"value": "DATE"})
            # For all-day events, DTEND should be the next day (RFC 5545)
            event.add(
                "dtend",
                eng_date + timedelta(days=1),
                parameters={"value": "DATE"},
            )
            event.add("uid", uid)
            event.add("transp", "TRANSPARENT")
            event.add("status", "CONFIRMED")
            event.add("class", "PUBLIC")
            event.add(
                "categories",
                ["Hebrew Date", str(hebrew_date.get_event_type_display())],
            )

            # Microsoft compatibility
            event.add("x-microsoft-cdo-alldayevent", "TRUE")
            event.add("x-microsoft-cdo-busystatus", "FREE")

            alarm_desc = (
                f"{hebrew_date.name}'s {hebrew_date.get_event_type_display()} is today!"
            )
            alarm = Alarm.new_display(
                description=alarm_desc,
                trigger=alarm_trigger,
            )
            event.add_component(alarm)

            # Many subscribers do not use a phone on Shabbat
            if eng_date.weekday() == SATURDAY:
                friday_alarm = Alarm.new_display(
                    description=(
                        f"{hebrew_date.name}'s "
                        f"{hebrew_date.get_event_type_display()} "
                        "is tomorrow, on Shabbat!"
                    ),
                    trigger=FRIDAY_9_AM,
                )
                event.add_component(friday_alarm)

            events.append(event)

    sorted_events = sorted(events, key=lambda e: (e.start, e.uid))

    for event in sorted_events:
        newcal.add_component(event)

    ical_str = newcal.to_ical()
    return ical_str.decode("utf8")


def generate_ical_experimental(
    model_calendar: ModelCalendar,
    alarm_trigger: timedelta = timedelta(hours=9),
) -> str:
    newcal = new_feed_calendar(model_calendar)
    calendar_url = MYHEBREWDATES_URL + reverse(
        "hebcal:calendar_detail",
        kwargs={"uuid": model_calendar.uuid},
    )

    events = []

    # Identical dates share a start and UID, so only the pk can order them
    for hebrew_date in sorted(model_calendar.calendarOf.all(), key=lambda d: d.pk):
        event_hash = sha1(
            (
                hebrew_date.event_type
                + hebrew_date.name
                + hebrew_date.get_hebrew_date()
                + "rrule"
            ).encode("utf-8"),
        ).digest()
        eng_date = hebrew_date.get_english_dates()[0]
        uid = (
            eng_date.isoformat()
            + urlsafe_b64encode(event_hash).decode("ascii")
            + MYHEBREWDATES_DOMAIN
        )
        event = Event()
        title = (
            f"{hebrew_date.get_hebrew_date()} | "
            f"{hebrew_date.event_type} {hebrew_date.name}"
        )
        event.add("summary", title)
        event.add("description", f"{title}\n\n{EVENT_NOTE}")
        event.add("url", calendar_url)

        # Critical for Google Calendar: DTSTAMP, LAST-MODIFIED, and SEQUENCE
        event.add("dtstamp", hebrew_date.modified)
        event.add("last-modified", hebrew_date.modified)
        event.add("sequence", EVENT_SEQUENCE)

        # Use VALUE=DATE to mark as all-day event (no time component)
        event.add("dtstart", eng_date, parameters={"value": "DATE"})
        # For all-day events, DTEND should be the next day (RFC 5545)
        event.add(
            "dtend",
            eng_date + timedelta(days=1),
            parameters={"value": "DATE"},
        )
        event.add("transp", "TRANSPARENT")
        event.add("status", "CONFIRMED")
        event.add("class", "PUBLIC")
        event.add("uid", uid)
        event.add(
            "categories",
            ["Hebrew Date", str(hebrew_date.get_event_type_display())],
        )

        # Microsoft compatibility
        event.add("x-microsoft-cdo-alldayevent", "TRUE")
        event.add("x-microsoft-cdo-busystatus", "FREE")

        alarm_desc = (
            f"{hebrew_date.name}'s {hebrew_date.get_event_type_display()} is today!"
        )
        alarm = Alarm.new_display(
            description=alarm_desc,
            trigger=alarm_trigger,
        )
        event.add_component(alarm)
        rrule = {
            "rscale": "hebrew",
            "freq": "yearly",
            "bymonth": hebrew_date.get_rfc7529_month(),
            "bymonthday": hebrew_date.day,
        }
        skip = hebrew_date.get_rfc7529_skip()
        if skip:
            rrule["skip"] = skip
        event.add("rrule", rrule)

        events.append(event)

    sorted_events = sorted(events, key=lambda e: (e.start, e.uid))

    for event in sorted_events:
        newcal.add_component(event)

    ical_str = newcal.to_ical()
    return ical_str.decode("utf8")
