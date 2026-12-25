from datetime import date
from datetime import timedelta

import pytest
from icalendar import Alarm
from icalendar import Calendar
from icalendar import Event

from my_hebrew_dates.hebcal.tests.conftest import DEFAULT_ALARM
from my_hebrew_dates.hebcal.utils import generate_ical

NISAN = 1
EVENING_BEFORE = timedelta(hours=-5)
FRIDAY_9_AM = timedelta(hours=-15)

# 14, 15 and 16 Nisan 5789
FRIDAY = date(2029, 3, 30)
SATURDAY = date(2029, 3, 31)
SUNDAY = date(2029, 4, 1)


def alarms_on(ical, day):
    [event] = [
        event
        for event in Calendar.from_ical(ical).walk("VEVENT")
        if isinstance(event, Event) and event.start == day
    ]
    return [
        (alarm.TRIGGER, str(alarm["DESCRIPTION"]))
        for alarm in event.walk("VALARM")
        if isinstance(alarm, Alarm)
    ]


@pytest.mark.usefixtures("pinned_hebrew_dates")
class TestShabbatReminder:
    @pytest.mark.parametrize(
        ("event_type", "label"),
        [("🎂", "Birthday"), ("💍", "Anniversary"), ("🕯️", "Yartzeit")],
    )
    def test_saturday_date_also_reminds_on_friday(
        self,
        make_calendar,
        event_type,
        label,
    ):
        calendar = make_calendar(events=[(NISAN, 15, event_type, "Rivka")])

        assert alarms_on(generate_ical(calendar), SATURDAY) == [
            (DEFAULT_ALARM, f"Rivka's {label} is today!"),
            (FRIDAY_9_AM, f"Rivka's {label} is tomorrow, on Shabbat!"),
        ]

    @pytest.mark.parametrize(("day", "english_date"), [(14, FRIDAY), (16, SUNDAY)])
    def test_other_days_keep_one_reminder(self, make_calendar, day, english_date):
        calendar = make_calendar(events=[(NISAN, day, "🎂", "Rivka")])

        assert alarms_on(generate_ical(calendar), english_date) == [
            (DEFAULT_ALARM, "Rivka's Birthday is today!"),
        ]

    def test_friday_reminder_ignores_the_chosen_time(self, make_calendar):
        calendar = make_calendar(events=[(NISAN, 15, "🎂", "Rivka")])

        ical = generate_ical(calendar, alarm_trigger=EVENING_BEFORE)

        assert [trigger for trigger, _ in alarms_on(ical, SATURDAY)] == [
            EVENING_BEFORE,
            FRIDAY_9_AM,
        ]
