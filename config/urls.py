"""URL configuration for the smarthr360-career-sim service."""

from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def healthz(request):
    return JsonResponse({"status": "ok", "service": "smarthr360-career-sim"})


urlpatterns = [
    # Prometheus metrics (observability)
    path('', include('django_prometheus.urls')),
    path('admin/', admin.site.urls),
    path('healthz/', healthz, name='healthz'),

    # Platform REST APIs (RS256 JWT)
    path('api/career/', include('simulateur_parcours.api.urls')),

    # Legacy template UI of the career simulator
    path('', include('simulateur_parcours.urls')),
]
