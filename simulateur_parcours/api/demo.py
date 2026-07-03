"""Demo data seeding for the career simulator (HR-gated).

Creates target positions whose competency requirements use the SAME
skill names as the platform demo seed loads into core-hr, so the
skills-gap endpoint demos end-to-end out of the box.
"""

from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..authentication import (
    ProjectedUserJWTAuthentication,
    has_platform_hr_access,
)
from ..models import Competence, CompetencePoste, PosteCible

# (position, level, department, [(skill, required_level 0-5, priority)])
DEMO_POSITIONS = [
    (
        "Lead Developer", "senior", "Engineering",
        [
            ("Python", 4, "obligatoire"),
            ("Django", 4, "obligatoire"),
            ("Kubernetes", 3, "obligatoire"),
            ("SQL", 3, "recommande"),
            ("Communication", 3, "recommande"),
        ],
    ),
    (
        "Data Scientist", "confirme", "Data",
        [
            ("Python", 4, "obligatoire"),
            ("Machine Learning", 4, "obligatoire"),
            ("SQL", 4, "obligatoire"),
            ("Communication", 2, "optionnel"),
        ],
    ),
    (
        "Engineering Manager", "senior", "Engineering",
        [
            ("Communication", 5, "obligatoire"),
            ("Python", 3, "recommande"),
            ("Project Management", 4, "obligatoire"),
        ],
    ),
]


class ResetDemoDataView(APIView):
    authentication_classes = [ProjectedUserJWTAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not has_platform_hr_access(request.user):
            raise PermissionDenied("HR or Admin role required.")

        CompetencePoste.objects.all().delete()
        PosteCible.objects.filter(
            titre__in=[p[0] for p in DEMO_POSITIONS]
        ).delete()

        created = []
        for title, level, department, requirements in DEMO_POSITIONS:
            position = PosteCible.objects.create(
                titre=title, niveau=level, departement=department
            )
            for skill_name, required, priority in requirements:
                competence, _ = Competence.objects.get_or_create(
                    nom=skill_name, defaults={"categorie": "demo"}
                )
                CompetencePoste.objects.create(
                    poste=position,
                    competence=competence,
                    niveau_requis=required,
                    priorite=priority,
                )
            created.append(
                {"id": position.id, "title": title, "requirements": len(requirements)}
            )

        return Response(
            {"detail": "Demo positions created.", "positions": created},
            status=status.HTTP_201_CREATED,
        )
