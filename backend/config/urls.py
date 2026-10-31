from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse
from django.urls import include, path


def health(request):
    return JsonResponse({"status": "ok"})

urlpatterns = [path("admin/", admin.site.urls), path("api/health/", health), path("api/auth/", include("accounts.urls")), path("api/hotels/", include("hotels.urls")), path("api/vehicles/", include("vehicles.urls"))]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
