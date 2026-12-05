from django.urls import include, path

from . import views

app_name = "study"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("broadcasts/", include("study.broadcast_urls")),
    path("daily-kanji/", include("study.daily_kanji_urls")),
    path("lookup/", views.kanji_lookup, name="kanji_lookup"),
    path("<slug:section_key>/", views.entries, name="list"),
    path("<slug:section_key>/new/", views.edit_entry, name="create"),
    path("<slug:section_key>/<int:pk>/", views.detail, name="detail"),
    path("<slug:section_key>/<int:pk>/edit/", views.edit_entry, name="edit"),
    path("<slug:section_key>/<int:pk>/review/", views.review, name="review"),
    path("<slug:section_key>/<int:pk>/delete/", views.delete_entry, name="delete"),
]
