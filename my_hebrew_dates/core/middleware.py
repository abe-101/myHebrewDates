"""
https://github.com/encode/django-rest-framework/discussions/9503#discussioncomment-10487612
"""

import re

from django.conf import settings
from django.contrib.auth.middleware import LoginRequiredMiddleware
from django.utils import timezone
from tz_detect.middleware import TimezoneMiddleware


class CustomLoginRequiredMiddleware(LoginRequiredMiddleware):
    def __init__(self, get_response=None):
        self.get_response = get_response
        self.open_urls = [re.compile(url) for url in settings.OPEN_URLS]
        super().__init__(get_response)

    def process_view(self, request, view_func, view_args, view_kwargs):
        for url in self.open_urls:
            if url.match(request.path):
                return None  # Pass through, no login required
        return super().process_view(request, view_func, view_args, view_kwargs)


class VisitorTimezoneMiddleware(TimezoneMiddleware):
    def process_request(self, request):
        # Reading the session adds "Vary: Cookie", which would stop Cloudflare
        # from caching the feed. Feed fetches carry no session cookie.
        if request.session.session_key:
            super().process_request(request)
        else:
            timezone.deactivate()
