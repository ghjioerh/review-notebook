from django.urls import path

from . import daily_kanji_views as views

app_name = "daily_kanji"
urlpatterns = [
    path("", views.entries, name="list"),
    path("new/", views.create, name="create"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/edit/", views.edit, name="edit"),
    path("<int:pk>/delete/", views.delete, name="delete"),
    path("test/", views.test, name="test"),
]
