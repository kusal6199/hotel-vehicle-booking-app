from django.urls import path
from . import views

urlpatterns = [
    path("session/", views.session),
    path("register/", views.register),
    path("login/", views.sign_in),
    path("logout/", views.sign_out),
    path("dashboard/", views.dashboard),
    path("access/<str:role>/", views.role_access),
]
