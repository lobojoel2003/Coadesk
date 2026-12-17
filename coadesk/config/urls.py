from django.conf import settings
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path, re_path
from django.views.static import serve

admin.site.site_header = "Coadesk administration"
admin.site.site_title = "Coadesk"
admin.site.index_title = "Commission records"

urlpatterns = [
    path("", include("coadesk.core.urls")),
    path("", include("coadesk.applications.urls")),
    path("", include("coadesk.meetings.urls")),
    path("properties/", include("coadesk.properties.urls")),
    path("guidelines/", include("coadesk.guidelines.urls")),
    path("decisions/", include("coadesk.archive.urls")),
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/password/", auth_views.PasswordChangeView.as_view(), name="password_change"),
    path(
        "accounts/password/done/",
        auth_views.PasswordChangeDoneView.as_view(),
        name="password_change_done",
    ),
    path("admin/", admin.site.urls),
]

if settings.COADESK_SERVE_MEDIA:
    prefix = settings.MEDIA_URL.lstrip("/")
    urlpatterns += [
        re_path(rf"^{prefix}(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    ]
