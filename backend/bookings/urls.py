from django.urls import path
from .views import BookingDetail, BookingList, CurrentPolicy, HotelBooking, VehicleBooking, HotelPreview, VehiclePreview, DashboardSummary, FinancialReport, RoomAvailability, Checkout
from payments.views import CancelBookingView, CancellationPreviewView, DemoPaymentView, EsewaStartView, EsewaCheckView
from .views import CompleteBooking

urlpatterns = [path("policy/", CurrentPolicy.as_view()), path("", BookingList.as_view()), path("<int:pk>/", BookingDetail.as_view()), path("hotel/", HotelBooking.as_view()), path("vehicle/", VehicleBooking.as_view()), path("preview/hotel/", HotelPreview.as_view()), path("preview/vehicle/", VehiclePreview.as_view()), path("<int:booking_id>/demo-payment/", DemoPaymentView.as_view()), path("<int:booking_id>/cancellation-preview/", CancellationPreviewView.as_view()), path("<int:booking_id>/cancel/", CancelBookingView.as_view())]
urlpatterns += [path('<int:booking_id>/complete/', CompleteBooking.as_view())]
urlpatterns += [path('dashboard/', DashboardSummary.as_view())]
urlpatterns += [path('report/', FinancialReport.as_view())]
urlpatterns += [path('<int:booking_id>/esewa/start/', EsewaStartView.as_view()), path('esewa/<uuid:transaction_uuid>/check/', EsewaCheckView.as_view())]
urlpatterns += [path('rooms/<int:room_id>/availability/', RoomAvailability.as_view())]
urlpatterns += [path('checkout/<str:kind>/', Checkout.as_view())]
