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
from .views_mobility import MobilityView
from .views_succession import SuccessionView

urlpatterns = [
    path("positions/", PositionListView.as_view(), name="career-positions"),
    path("positions/<int:pk>/", PositionDetailView.as_view(), name="career-position-detail"),
    path("profile/", CareerProfileView.as_view(), name="career-profile"),
    path("skills-gap/", SkillsGapAPIView.as_view(), name="career-skills-gap"),
    path("simulate/", SimulateAPIView.as_view(), name="career-simulate"),
    path("compare/", CompareAPIView.as_view(), name="career-compare"),
    path("mobility/", MobilityView.as_view(), name="career-mobility"),
    path("succession/", SuccessionView.as_view(), name="career-succession"),
    path("simulations/", SimulationHistoryView.as_view(), name="career-simulations"),
    path("demo-data/reset/", ResetDemoDataView.as_view(), name="career-demo-reset"),
]
