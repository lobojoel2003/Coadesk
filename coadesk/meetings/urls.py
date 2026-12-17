from django.urls import path

from . import views

app_name = "meetings"

urlpatterns = [
    path("meetings/", views.public_list, name="public_list"),
    path("meetings/<int:pk>/", views.public_detail, name="public_detail"),
    path("staff/meetings/", views.meeting_list, name="list"),
    path("staff/meetings/new/", views.meeting_create, name="create"),
    path("staff/meetings/<int:pk>/", views.meeting_detail, name="detail"),
    path("staff/meetings/<int:pk>/edit/", views.meeting_edit, name="edit"),
    path(
        "staff/meetings/<int:pk>/items/<int:item_pk>/outcome/",
        views.record_outcome,
        name="record_outcome",
    ),
    path(
        "staff/meetings/<int:pk>/items/<int:item_pk>/remove/",
        views.remove_item,
        name="remove_item",
    ),
    path("staff/meetings/<int:pk>/minutes/draft/", views.draft_minutes, name="draft_minutes"),
    path("staff/meetings/<int:pk>/minutes/", views.save_minutes, name="save_minutes"),
]
