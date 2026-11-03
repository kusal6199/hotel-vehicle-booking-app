from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse
from django.urls import include, path

from . import catalog


def health(request):
    return JsonResponse({"status": "ok"})

urlpatterns = [path("admin/", admin.site.urls), path("api/health/", health), path("api/auth/", include("accounts.urls")), path("api/administration/", include("accounts.administration_urls")), path("api/hotels/", include("hotels.urls")), path("api/vehicles/", include("vehicles.urls")), path("api/bookings/", include("bookings.urls")), path("api/conversations/", include("negotiations.urls"))]
urlpatterns += [
    path('api/reviews/', include('reviews.urls')),
    path("api/browse/hotels/", catalog.HotelList.as_view()),
    path("api/browse/hotels/<int:pk>/", catalog.HotelDetail.as_view()),
    path("api/browse/vehicles/", catalog.VehicleList.as_view()),
    path("api/browse/vehicles/<int:pk>/", catalog.VehicleDetail.as_view()),
]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
