from django.urls import path

from . import views

app_name = "applications"

urlpatterns = [
    # Public
    path("apply/", views.apply, name="apply"),
    path("apply/preview/", views.preview, name="preview"),
    path("track/<uuid:token>/", views.track, name="track"),
    path("track/<uuid:token>/certificate/", views.track_certificate, name="track_certificate"),
    path("verify/", views.verify, name="verify_lookup"),
    path("verify/<str:certificate_number>/", views.verify, name="verify"),
    # Staff
    path("staff/applications/", views.application_list, name="list"),
    path("staff/applications/<str:number>/", views.application_detail, name="detail"),
    path("staff/applications/<str:number>/start/", views.start_review, name="start_review"),
    path("staff/applications/<str:number>/track/", views.override_track, name="override_track"),
    path("staff/applications/<str:number>/track/clear/", views.clear_override, name="clear_override"),
    path("staff/applications/<str:number>/refresh/", views.refresh_analysis, name="refresh"),
    path("staff/applications/<str:number>/report/", views.edit_report, name="edit_report"),
    path("staff/applications/<str:number>/report/print/", views.report_print, name="report_print"),
    path(
        "staff/applications/<str:number>/report/regenerate/",
        views.regenerate_report,
        name="regenerate_report",
    ),
    path("staff/applications/<str:number>/citations/add/", views.add_citation, name="add_citation"),
    path(
        "staff/applications/<str:number>/citations/<int:pk>/",
        views.update_citation,
        name="update_citation",
    ),
    path(
        "staff/applications/<str:number>/citations/<int:pk>/remove/",
        views.remove_citation,
        name="remove_citation",
    ),
    path("staff/applications/<str:number>/approve/", views.approve, name="approve"),
    path("staff/applications/<str:number>/schedule/", views.schedule, name="schedule"),
    path("staff/applications/<str:number>/withdraw/", views.withdraw, name="withdraw"),
    path("staff/applications/<str:number>/certificate/", views.staff_certificate, name="certificate"),
    path("staff/inspections/", views.inspection_list, name="inspections"),
    path("staff/inspections/<int:pk>/", views.inspection_update, name="inspection_update"),
    path("staff/inspections.ics", views.inspections_ics, name="inspections_ics"),
]
