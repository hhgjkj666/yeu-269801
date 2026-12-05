from django.urls import path

from . import views

app_name = "games"

urlpatterns = [
    path("", views.index, name="index"),
    path("random/", views.random_game, name="random"),
    path("submit/", views.submit, name="submit"),
    path("submit/done/<int:pk>/", views.submit_done, name="submit_done"),
    path("help/", views.help_page, name="admin_help"),
    path("healthz/", views.healthz, name="healthz"),
    path("g/<str:slug>/", views.detail, name="detail"),
    path("g/<str:slug>/play/", views.play, name="play"),
    path("g/<str:slug>/like/", views.like, name="like"),
    path("g/<str:slug>/download/", views.download, name="download"),
    path("g/<str:slug>/source/", views.source, name="source"),
]
