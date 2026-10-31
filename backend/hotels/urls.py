from django.urls import path
from . import views

urlpatterns = [
    path("", views.HotelList.as_view()),
    path("<int:pk>/", views.HotelDetail.as_view()),
    path("<int:hotel_id>/rooms/", views.RoomList.as_view()),
    path("<int:hotel_id>/rooms/<int:pk>/", views.RoomDetail.as_view()),
]
