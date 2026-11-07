from django.urls import path
from .views import BookingDetail, BookingList, CurrentPolicy, HotelBooking, VehicleBooking, HotelPreview, VehiclePreview, DashboardSummary, FinancialReport
from payments.views import CancelBookingView, CancellationPreviewView, DemoPaymentView
from .views import CompleteBooking

urlpatterns = [path("policy/", CurrentPolicy.as_view()), path("", BookingList.as_view()), path("<int:pk>/", BookingDetail.as_view()), path("hotel/", HotelBooking.as_view()), path("vehicle/", VehicleBooking.as_view()), path("preview/hotel/", HotelPreview.as_view()), path("preview/vehicle/", VehiclePreview.as_view()), path("<int:booking_id>/demo-payment/", DemoPaymentView.as_view()), path("<int:booking_id>/cancellation-preview/", CancellationPreviewView.as_view()), path("<int:booking_id>/cancel/", CancelBookingView.as_view())]
urlpatterns += [path('<int:booking_id>/complete/', CompleteBooking.as_view())]
urlpatterns += [path('dashboard/', DashboardSummary.as_view())]
urlpatterns += [path('report/', FinancialReport.as_view())]
