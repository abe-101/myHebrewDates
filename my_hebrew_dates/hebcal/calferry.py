import logging
from typing import TYPE_CHECKING

import requests
from django.conf import settings
from django.contrib.sites.models import Site
from django.urls import reverse

if TYPE_CHECKING:
    from .models import Calendar

logger = logging.getLogger(__name__)


def ping_calferry(calendar: Calendar) -> None:
    """
    Ask CalFerry to read this calendar's feed again now.
    """
    if not settings.CALFERRY_PING_URL:
        return
    domain = Site.objects.get_current().domain.lower()
    path = reverse("hebcal:calendar_file", args=[calendar.uuid])
    try:
        requests.post(
            settings.CALFERRY_PING_URL,
            data={"url": f"https://{domain}{path}"},
            timeout=2,
        ).raise_for_status()
    except requests.RequestException as error:
        # Not logger.exception: its traceback would send the private feed link to Sentry
        logger.error("CalFerry ping failed: %s", error)  # noqa: TRY400
