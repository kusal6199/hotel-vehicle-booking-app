from django.urls import path
from .views import VehicleDetail, VehicleList

urlpatterns = [
    path("", VehicleList.as_view()),
    path("<int:pk>/", VehicleDetail.as_view()),
]
