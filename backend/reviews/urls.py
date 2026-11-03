from django.urls import path
from .views import BookingReview, PublicReviews

urlpatterns = [path('bookings/<int:booking_id>/', BookingReview.as_view()), path('<str:kind>/<int:pk>/', PublicReviews.as_view())]
