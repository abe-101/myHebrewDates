from functools import wraps

from django.conf import settings
from django.utils import translation


def english_only(view):
    """
    Serve a page that is not translated yet in English, without the language
    switcher, whatever language the visitor chose. Remove it from a page once
    that page is translated.
    """

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        request.english_only = True
        with translation.override(settings.LANGUAGE_CODE):
            response = view(request, *args, **kwargs)
            # A TemplateResponse renders after the view returns, which would
            # be outside the override.
            if hasattr(response, "render"):
                response.render()
        response.headers["Content-Language"] = settings.LANGUAGE_CODE
        return response

    return wrapper
