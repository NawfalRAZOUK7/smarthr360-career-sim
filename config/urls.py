"""URL configuration for the smarthr360-career-sim service."""

from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def healthz(request):
    return JsonResponse({"status": "ok", "service": "smarthr360-career-sim"})


urlpatterns = [
    path('admin/', admin.site.urls),
    path('healthz/', healthz, name='healthz'),

    # Legacy template UI + future APIs of the career simulator
    path('', include('simulateur_parcours.urls')),
]
