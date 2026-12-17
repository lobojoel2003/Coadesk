from django.urls import path

from . import views

app_name = "guidelines"

urlpatterns = [
    path("", views.index, name="index"),
    path("<str:number>/", views.section_detail, name="section"),
]
