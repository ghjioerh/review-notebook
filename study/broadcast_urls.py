from django.urls import path

from . import broadcast_views as views

app_name = "broadcasts"
urlpatterns = [
    path("", views.broadcast_list, name="list"),
    path("new/", views.broadcast_form, name="create"),
    path("<int:pk>/", views.broadcast_detail, name="detail"),
    path("<int:pk>/edit/", views.broadcast_form, name="edit"),
    path("<int:pk>/delete/", views.broadcast_delete, name="delete"),
    path("<int:pk>/notes/new/", views.note_form, name="note_create"),
    path("<int:pk>/notes/<int:note_pk>/edit/", views.note_form, name="note_edit"),
    path("<int:pk>/notes/<int:note_pk>/delete/", views.note_delete, name="note_delete"),
]
