# ruff: noqa: COM812, I001, RUF005
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth.decorators import login_not_required
from django.contrib import admin
from django.urls import include, path
from django.views import defaults as default_views
from django.views.generic import TemplateView
from django.views.i18n import set_language
from django.views.generic.base import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from health_check.views import HealthCheckView
from rest_framework.authtoken.views import obtain_auth_token
from django.contrib.sitemaps.views import sitemap
from my_hebrew_dates.core.decorators import english_only
from my_hebrew_dates.core.sitemaps import StaticViewSitemap
from my_hebrew_dates.hebcal.converter_views import converter_view
from my_hebrew_dates.hebcal.converter_views import today_view
from my_hebrew_dates.hebcal.hebrew_date import hebrew_to_english_dict

sitemaps = {
    "static": StaticViewSitemap,
}


urlpatterns = [
    path(
        "",
        login_not_required(
            english_only(
                TemplateView.as_view(
                    template_name="pages/home.html",
                    extra_context={"example_dates": hebrew_to_english_dict["2-23"]},
                )
            )
        ),
        name="home",
    ),
    path(
        "hebrew-date-converter/",
        login_not_required(english_only(converter_view)),
        name="converter",
    ),
    path(
        "hebrew-date-today/",
        login_not_required(english_only(today_view)),
        name="hebrew_date_today",
    ),
    path(
        "guides/",
        login_not_required(
            english_only(TemplateView.as_view(template_name="pages/guides/index.html"))
        ),
        name="guides",
    ),
    path(
        "guides/hebrew-birthday/",
        login_not_required(
            english_only(
                TemplateView.as_view(template_name="pages/guides/hebrew_birthday.html")
            )
        ),
        name="guide_hebrew_birthday",
    ),
    path(
        "guides/google-calendar-hebrew-birthdays/",
        login_not_required(
            english_only(
                TemplateView.as_view(template_name="pages/guides/google_calendar.html")
            )
        ),
        name="guide_google_calendar",
    ),
    path(
        "guides/iphone-hebrew-birthdays/",
        login_not_required(
            english_only(TemplateView.as_view(template_name="pages/guides/iphone.html"))
        ),
        name="guide_iphone",
    ),
    path(
        "guides/android-hebrew-birthdays/",
        login_not_required(
            english_only(
                TemplateView.as_view(template_name="pages/guides/android.html")
            )
        ),
        name="guide_android",
    ),
    path(
        "guides/outlook-hebrew-birthdays/",
        login_not_required(
            english_only(
                TemplateView.as_view(template_name="pages/guides/outlook.html")
            )
        ),
        name="guide_outlook",
    ),
    path(
        "guides/hebrew-anniversary/",
        login_not_required(
            english_only(
                TemplateView.as_view(template_name="pages/guides/anniversary.html")
            )
        ),
        name="guide_anniversary",
    ),
    path(
        "guides/yahrzeit-reminder/",
        login_not_required(
            english_only(
                TemplateView.as_view(template_name="pages/guides/yahrzeit.html")
            )
        ),
        name="guide_yahrzeit",
    ),
    path(
        "about/",
        login_not_required(
            english_only(TemplateView.as_view(template_name="pages/about.html"))
        ),
        name="about",
    ),
    path(
        "robots.txt",
        login_not_required(
            TemplateView.as_view(template_name="robots.txt", content_type="text/plain")
        ),
    ),
    path(
        "favicon.png",
        login_not_required(
            RedirectView.as_view(url="/static/images/favicon.png", permanent=True)
        ),
    ),
    path(
        "favicon.ico",
        login_not_required(
            RedirectView.as_view(
                url="static/images/favicons/favicon.ico", permanent=True
            )
        ),
    ),
    path(
        "sitemap.xml",
        login_not_required(sitemap),
        {"sitemaps": sitemaps},
        name="django.contrib.sitemaps.views.sitemap",
    ),
    path("tz_detect/", include("tz_detect.urls")),
    path("i18n/setlang/", login_not_required(set_language), name="set_language"),
    path(settings.ADMIN_URL, admin.site.urls),
    path("users/", include("my_hebrew_dates.users.urls", namespace="users")),
    path("accounts/", include("allauth.urls")),
    path("calendars/", include("my_hebrew_dates.hebcal.urls", namespace="hebcal")),
    path(
        "ht/",
        login_not_required(
            HealthCheckView.as_view(
                checks=["health_check.checks.Database", "health_check.checks.Cache"]
            )
        ),
        name="health_check",
    ),
    # Media files
    *static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT),
]

# API URLS
urlpatterns += [
    # API base url
    path("api/", include("config.api_router")),
    # DRF auth token
    path("api/auth-token/", obtain_auth_token),
    path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="api-schema"),
        name="api-docs",
    ),
]

if settings.DEBUG:
    # This allows the error pages to be debugged during development, just visit
    # these url in browser to see how these error pages look like.
    urlpatterns += [
        path(
            "400/",
            default_views.bad_request,
            kwargs={"exception": Exception("Bad Request!")},
        ),
        path(
            "403/",
            default_views.permission_denied,
            kwargs={"exception": Exception("Permission Denied")},
        ),
        path(
            "404/",
            default_views.page_not_found,
            kwargs={"exception": Exception("Page not Found")},
        ),
        path("500/", default_views.server_error),
        path("__reload__/", include("django_browser_reload.urls")),
    ]
    if "debug_toolbar" in settings.INSTALLED_APPS:
        import debug_toolbar

        urlpatterns = [path("__debug__/", include(debug_toolbar.urls))] + urlpatterns
