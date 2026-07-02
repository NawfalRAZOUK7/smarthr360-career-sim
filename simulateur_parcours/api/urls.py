from django.urls import path

from .views import SkillsGapAPIView

urlpatterns = [
    path("skills-gap/", SkillsGapAPIView.as_view(), name="career-skills-gap"),
]
