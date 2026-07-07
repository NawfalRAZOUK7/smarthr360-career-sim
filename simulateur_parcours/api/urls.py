from django.urls import path

from .demo import ResetDemoDataView
from .views import (
    CareerProfileView,
    CompareAPIView,
    PositionDetailView,
    PositionListView,
    SimulateAPIView,
    SimulationHistoryView,
    SkillsGapAPIView,
)

urlpatterns = [
    path("positions/", PositionListView.as_view(), name="career-positions"),
    path("positions/<int:pk>/", PositionDetailView.as_view(), name="career-position-detail"),
    path("profile/", CareerProfileView.as_view(), name="career-profile"),
    path("skills-gap/", SkillsGapAPIView.as_view(), name="career-skills-gap"),
    path("simulate/", SimulateAPIView.as_view(), name="career-simulate"),
    path("compare/", CompareAPIView.as_view(), name="career-compare"),
    path("simulations/", SimulationHistoryView.as_view(), name="career-simulations"),
    path("demo-data/reset/", ResetDemoDataView.as_view(), name="career-demo-reset"),
]
