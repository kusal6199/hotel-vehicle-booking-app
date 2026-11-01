from django.urls import path
from .views import BookingDetail, BookingList, CurrentPolicy, HotelBooking, VehicleBooking
from payments.views import CancelBookingView, DemoPaymentView

urlpatterns = [path("policy/", CurrentPolicy.as_view()), path("", BookingList.as_view()), path("<int:pk>/", BookingDetail.as_view()), path("hotel/", HotelBooking.as_view()), path("vehicle/", VehicleBooking.as_view()), path("<int:booking_id>/demo-payment/", DemoPaymentView.as_view()), path("<int:booking_id>/cancel/", CancelBookingView.as_view())]
