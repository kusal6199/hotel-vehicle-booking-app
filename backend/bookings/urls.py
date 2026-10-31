from django.urls import path
from .views import BookingDetail, BookingList, HotelBooking, VehicleBooking

urlpatterns = [path("", BookingList.as_view()), path("<int:pk>/", BookingDetail.as_view()), path("hotel/", HotelBooking.as_view()), path("vehicle/", VehicleBooking.as_view())]
