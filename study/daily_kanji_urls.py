from django.urls import path

from . import daily_kanji_views as views

app_name = "daily_kanji"
urlpatterns = [
    path("", views.entries, name="list"),
    path("new/", views.create, name="create"),
    path("new/single/", views.create_one, name="create_one"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/edit/", views.edit, name="edit"),
    path("<int:pk>/delete/", views.delete, name="delete"),
    path("<int:pk>/examples/new/", views.example_form, name="example_create"),
    path("<int:pk>/examples/<int:example_pk>/edit/", views.example_form, name="example_edit"),
    path("<int:pk>/examples/<int:example_pk>/delete/", views.example_delete, name="example_delete"),
    path("test/", views.test, name="test"),
]
