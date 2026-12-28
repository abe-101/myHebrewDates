from typing import cast

from crispy_forms.helper import FormHelper
from django import forms
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from .hebrew_date import hebrew_date_from_english_input
from .models import Calendar
from .models import HebrewDate
from .models import HebrewDayEnum
from .models import HebrewMonthEnum
from .models import SuggestedDate

# The names pyluach uses, in this app's month order. Translate each one to the
# month as HebrewMonthEnum labels it, so the month then shows once.
MONTH_NAMES = [
    pgettext_lazy("Hebrew month", "Nissan"),
    pgettext_lazy("Hebrew month", "Iyar"),
    pgettext_lazy("Hebrew month", "Sivan"),
    pgettext_lazy("Hebrew month", "Tammuz"),
    pgettext_lazy("Hebrew month", "Av"),
    pgettext_lazy("Hebrew month", "Elul"),
    pgettext_lazy("Hebrew month", "Tishrei"),
    pgettext_lazy("Hebrew month", "Cheshvan"),
    pgettext_lazy("Hebrew month", "Kislev"),
    pgettext_lazy("Hebrew month", "Teves"),
    pgettext_lazy("Hebrew month", "Shevat"),
    pgettext_lazy("Hebrew month", "Adar 1"),
    pgettext_lazy("Hebrew month", "Adar 2"),
]
MONTH_HELP = _("Adar I and Adar II are the same month in years with one Adar.")


def day_choices():
    return [
        ("", gettext("Day")),
        *[(day, f"{day} ({label})") for day, label in HebrewDayEnum.choices],
    ]


def month_choices():
    choices: list[tuple[int | str, str]] = [("", gettext("Month"))]
    for month, label in HebrewMonthEnum.choices:
        name = str(MONTH_NAMES[month - 1])
        choices.append((month, label if name == label else f"{name} ({label})"))
    return choices


class CalendarForm(forms.ModelForm):
    class Meta:
        model = Calendar
        fields = ["name", "timezone"]
        labels = {"name": _("Name"), "timezone": _("Timezone")}
        help_texts = {
            "timezone": _(
                "Select the timezone that matches your local time. This ensures "
                "your events show up at the correct times.",
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_tag = False


class HebrewDateForm(forms.ModelForm):
    class Meta:
        model = HebrewDate
        fields = ["name", "event_type", "day", "month"]
        labels = {
            "name": _("Name"),
            "event_type": _("What is it?"),
            "day": _("Day"),
            "month": _("Month"),
        }
        help_texts = {
            "name": _("As it should appear in the calendar, like “Savta Rivka”."),
            "event_type": "",
            "day": "",
            "month": MONTH_HELP,
        }
        widgets = {"event_type": forms.RadioSelect}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cast("forms.ChoiceField", self.fields["event_type"]).choices = [
            ("🎂", "🎂 " + gettext("Birthday")),
            ("💍", "💍 " + gettext("Anniversary")),
            ("🕯️", "🕯️ " + gettext("Yahrzeit")),
        ]
        cast("forms.ChoiceField", self.fields["day"]).choices = day_choices()
        cast("forms.ChoiceField", self.fields["month"]).choices = month_choices()


def initial_from_query(params):
    initial: dict[str, object] = {
        field: params[field] for field in HebrewDateForm.Meta.fields if field in params
    }
    from_english = hebrew_date_from_english_input(
        params.get("english_date", ""),
        after_sunset="after_sunset" in params,
    )
    if from_english:
        initial["month"], initial["day"] = from_english
    return initial


class SuggestedDateForm(HebrewDateForm):
    leave_this_empty = forms.CharField(required=False)

    class Meta(HebrewDateForm.Meta):
        model = SuggestedDate  # type: ignore[assignment]


class HebrewDateLookupForm(forms.ModelForm):
    class Meta:
        model = HebrewDate
        fields = ["day", "month"]
        labels = {"day": _("Day"), "month": _("Month")}
        help_texts = {"day": "", "month": MONTH_HELP}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cast("forms.ChoiceField", self.fields["day"]).choices = day_choices()
        cast("forms.ChoiceField", self.fields["month"]).choices = month_choices()
