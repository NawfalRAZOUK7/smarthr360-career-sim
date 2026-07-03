from django.urls import path

from .demo import ResetDemoDataView
from .views import SkillsGapAPIView

urlpatterns = [
    path("skills-gap/", SkillsGapAPIView.as_view(), name="career-skills-gap"),
    path("demo-data/reset/", ResetDemoDataView.as_view(), name="career-demo-reset"),
]
