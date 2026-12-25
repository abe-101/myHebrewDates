# ruff: noqa: RUF001, DJ001
import uuid
import zoneinfo
from functools import cache

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext
from django.utils.translation import gettext_noop

from my_hebrew_dates.core.models import TimeStampedModel

from .hebrew_date import hebrew_to_english_dict
from .hebrew_date import is_valid_hebrew_date

LONG_MONTH_DAY = 30


class HebrewMonthEnum(models.IntegerChoices):
    NISAN = 1, "ניסן"
    IYAR = 2, "אייר"
    SIVAN = 3, "סיון"
    TAMMUZ = 4, "תמוז"
    AV = 5, "אב"
    ELUL = 6, "אלול"
    TISHREI = 7, "תשרי"
    CHESHVAN = 8, "חשון"
    KISLEV = 9, "כסלו"
    TEVET = 10, "טבת"
    SHEVAT = 11, "שבט"
    ADAR_A = 12, "אדר א׳"
    ADAR_B = 13, "אדר ב׳"


class HebrewDayEnum(models.IntegerChoices):
    ALEPH = 1, "א"
    BET = 2, "ב"
    GIMEL = 3, "ג"
    DALET = 4, "ד"
    HE = 5, "ה"
    VAV = 6, "ו"
    ZAYIN = 7, "ז"
    CHET = 8, "ח"
    TET = 9, "ט"
    YUD = 10, "י"
    YUD_ALEPH = 11, "יא"
    YUD_BET = 12, "יב"
    YUD_GIMEL = 13, "יג"
    YUD_DALET = 14, "יד"
    TET_VAV = 15, "טו"
    TET_ZAYIN = 16, "טז"
    YUD_ZAYIN = 17, "יז"
    YUD_CHET = 18, "יח"
    YUD_TET = 19, "יט"
    KAF = 20, "כ"
    KAF_ALEPH = 21, "כא"
    KAF_BET = 22, "כב"
    KAF_GIMEL = 23, "כג"
    KAF_DALET = 24, "כד"
    KAF_HE = 25, "כה"
    KAF_VAV = 26, "כו"
    KAF_ZAYIN = 27, "כז"
    KAF_CHET = 28, "כח"
    KAF_TET = 29, "כט"
    LAMED = 30, "ל"


@cache
def get_timezone_choices() -> tuple[tuple[str, str], ...]:
    """
    Build the timezone choices from the system tz database.

    Passed to the field as a callable rather than an evaluated tuple so
    the list is resolved at runtime. Django serialises an evaluated
    tuple into the migration, which made every tzdata update produce
    another AlterField (see migrations 0004, 0007 and 0008).

    Cached because Django re-runs a callable every time it iterates the
    field's choices - twice per form render, and again on validation -
    and scanning the tz database costs about 5ms a call. The list only
    changes when tzdata does, which needs a restart to pick up anyway.
    """
    timezones = set(zoneinfo.available_timezones())
    timezones.discard("Factory")
    timezones.discard("localtime")
    return tuple((name, name) for name in sorted(timezones, key=str.lower))


class Calendar(TimeStampedModel):
    name = models.CharField(max_length=255)
    uuid = models.UUIDField(default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
    )

    timezone = models.CharField(
        "Timezone",
        choices=get_timezone_choices,
        max_length=250,
        default="America/New_York",
        help_text="Select the timezone that matches your local time. This ensures your events show up at the correct times.",  # noqa: E501
    )
    calendar_file_str = models.TextField(blank=True, null=True)
    family_link = models.UUIDField(
        null=True,
        blank=True,
        unique=True,
        editable=False,
        help_text="Secret in the link where relatives send their own dates.",
    )

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("hebcal:calendar_edit", kwargs={"uuid": self.uuid})


class BaseHebrewDate(TimeStampedModel):
    name = models.CharField(
        max_length=64,
        help_text="Enter the name of the person associated with this event.",
    )
    month = models.IntegerField(
        choices=HebrewMonthEnum,
        help_text="Select the month of the event according to the Hebrew calendar.",
    )
    day = models.IntegerField(
        choices=HebrewDayEnum,
        help_text="Select the day of the event according to the Hebrew calendar.",
    )

    # These labels stay English in the calendar feed and in analytics. The
    # portal translates them where it shows them.
    EVENT_CHOICES = [
        ("🎂", gettext_noop("Birthday")),
        ("💍", gettext_noop("Anniversary")),
        ("🕯️", gettext_noop("Yartzeit")),
    ]
    event_type = models.CharField(
        max_length=20,
        choices=EVENT_CHOICES,
        help_text="Choose the type of event, such as a Birthday, Anniversary, "
        "or Yartzeit.",
    )

    class Meta:
        abstract = True

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if self.month is None or self.day is None:
            return
        if self.month not in HebrewMonthEnum.values:
            # An unknown month is already reported by the choices validator.
            return
        if not is_valid_hebrew_date(self.month, self.day):
            month_name = HebrewMonthEnum(self.month).label
            msg = gettext("There is no day %(day)s in %(month)s.")
            raise ValidationError(
                {
                    "day": ValidationError(
                        msg,
                        code="invalid_hebrew_date",
                        params={"day": self.day, "month": month_name},
                    ),
                },
            )

    def get_hebrew_date(self):
        hebrew_month = self.get_month_display()
        hebrew_day = self.get_day_display()
        return f"{hebrew_day} {hebrew_month}"

    def get_formatted_name(self):
        name = " ".join(word.capitalize() for word in self.name.split())
        event_type = dict(self.EVENT_CHOICES).get(self.event_type)
        if event_type is None:
            return gettext("%(name)s's") % {"name": name}
        return gettext("%(name)s's %(event_type)s") % {
            "name": name,
            "event_type": gettext(event_type),
        }


class HebrewDate(BaseHebrewDate):
    calendar = models.ForeignKey(
        "hebcal.Calendar",
        on_delete=models.CASCADE,
        related_name="calendarOf",
        help_text="Select the calendar to which this event belongs.",
    )

    def get_absolute_url(self):
        return reverse("hebcal:calendar_edit", kwargs={"uuid": self.calendar.uuid})

    def get_english_dates(self):
        hebrew_str = f"{self.month}-{self.day}"
        return hebrew_to_english_dict.get(hebrew_str)

    @staticmethod
    def _month_to_rfc(month: int) -> int | str:
        """
        Convert the application's month numbering to RFC 7529 month numbering.
        """
        mapping = {
            1: 7,  # Nisan -> 7
            2: 8,  # Iyar -> 8
            3: 9,  # Sivan -> 9
            4: 10,  # Tammuz -> 10
            5: 11,  # Av -> 11
            6: 12,  # Elul -> 12
            7: 1,  # Tishrei -> 1
            8: 2,  # Cheshvan -> 2
            9: 3,  # Kislev -> 3
            10: 4,  # Tevet -> 4
            11: 5,  # Shevat -> 5
            12: "5L",  # Adar I -> 5L (leap month)
            13: 6,  # Adar II -> 6
        }
        result = mapping.get(month, month)
        return result if isinstance(result, (int, str)) else month

    def get_rfc7529_month(self) -> int | str:
        """
        Get the month number according to RFC 7529 specification.
        """
        return self._month_to_rfc(self.month)

    def get_rfc7529_skip(self) -> str:
        """
        Pick the SKIP that keeps the event in the right Hebrew month.

        RFC 7529 defaults to SKIP=OMIT, which drops the occurrence entirely in
        years where the date does not exist. Adar I is absent from every
        non-leap year, and RFC 7529 section 4.3.3 moves such an anniversary
        FORWARD into Adar. Day 30 is absent from short Cheshvan and Kislev,
        where moving BACKWARD to the 29th stays in the intended month.
        """
        if self.month == HebrewMonthEnum.ADAR_A:
            return "FORWARD"
        if self.day == LONG_MONTH_DAY:
            return "BACKWARD"
        return ""


class SuggestedDate(BaseHebrewDate):
    """
    A date a relative sent in. It has its own table, so that it cannot reach
    the feed before the owner adds it.
    """

    calendar = models.ForeignKey(
        "hebcal.Calendar",
        on_delete=models.CASCADE,
        related_name="suggested_dates",
    )


@receiver(post_delete, sender=HebrewDate)
def touch_calendar_on_date_delete(sender, instance, **kwargs):
    """
    A deleted date leaves no row to carry the change, so the calendar's
    modified moves instead and the feed's LAST-MODIFIED follows it. An
    update rather than save() does nothing when the calendar is the thing
    being deleted.
    """
    Calendar.objects.filter(pk=instance.calendar_id).update(modified=timezone.now())
