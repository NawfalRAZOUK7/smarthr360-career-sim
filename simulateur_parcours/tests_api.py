"""Tests for the cross-service skills-gap API.

Sibling services (core-hr, future-skills) are mocked at the client
layer; identity uses real RS256 tokens verified by the projected
JWT authentication.
"""

import time
from unittest import mock

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.test import TestCase, override_settings

from smarthr360_jwt_auth import conf

from .models import Competence, CompetencePoste, CustomUser, PosteCible

_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PRIVATE_PEM = _key.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
).decode()
PUBLIC_PEM = (
    _key.public_key()
    .public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    .decode()
)


def bearer(user_id=7, role="EMPLOYEE", email="dev@corp.com"):
    token = jwt.encode(
        {
            "token_type": "access",
            "user_id": user_id,
            "email": email,
            "role": role,
            "groups": [],
            "iss": "smarthr360",
            "exp": int(time.time()) + 300,
        },
        PRIVATE_PEM,
        algorithm="RS256",
    )
    return {"HTTP_AUTHORIZATION": f"Bearer {token}"}


CORE_HR_SKILLS = [
    {"skill": {"name": "Python"}, "level": 4},      # -> local 5 (name fallback)
    {"skill": {"name": "Django"}, "level": 2},      # -> local 2
]

DEMAND = {"kubernetes": {"demand_level": "HIGH"}}

# Same skills but matched by canonical CODE with mismatched display names
CORE_HR_SKILLS_CODED = [
    {"skill": {"name": "Python 3 (backend)", "code": "PY"}, "level": 4},
    {"skill": {"name": "Django Framework", "code": "DJ"}, "level": 2},
]


class SkillsGapAPITests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._settings = override_settings(
            SMARTHR_JWT_AUTH={"PUBLIC_KEY": PUBLIC_PEM, "ISSUER": "smarthr360"}
        )
        cls._settings.enable()
        conf.clear_cache()

    @classmethod
    def tearDownClass(cls):
        cls._settings.disable()
        conf.clear_cache()
        super().tearDownClass()

    def setUp(self):
        self.target = PosteCible.objects.create(titre="Lead Developer", niveau="senior")
        for name, required in (("Python", 4), ("Django", 4), ("Kubernetes", 3)):
            comp = Competence.objects.create(nom=name, categorie="tech")
            CompetencePoste.objects.create(
                poste=self.target, competence=comp, niveau_requis=required
            )

    @mock.patch("simulateur_parcours.api.views.FutureSkillsClient")
    @mock.patch("simulateur_parcours.api.views.CoreHRClient")
    def test_skills_gap_cross_service_flow(self, MockHR, MockFS):
        MockHR.return_value.get_my_employee_skills.return_value = CORE_HR_SKILLS
        MockFS.return_value.get_demand_signals.return_value = DEMAND

        resp = self.client.get(
            f"/api/career/skills-gap/?target_position_id={self.target.id}",
            **bearer(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()

        self.assertEqual(body["target_position"]["title"], "Lead Developer")
        met = {s["skill"] for s in body["skills_met"]}
        gap = {g["skill"]: g for g in body["skills_gap"]}
        self.assertIn("Python", met)                       # 5 >= 4
        self.assertEqual(gap["Django"]["gap"], 2)          # 2 vs 4
        self.assertEqual(gap["Kubernetes"]["current_level"], 0)
        self.assertEqual(gap["Kubernetes"]["market_demand"], "HIGH")
        self.assertEqual(body["readiness_percent"], 33)
        self.assertTrue(body["recommendations"])           # fallback plan
        # identity projection created the local shadow user
        self.assertTrue(CustomUser.objects.filter(id=7).exists())

    @mock.patch("simulateur_parcours.api.views.FutureSkillsClient")
    @mock.patch("simulateur_parcours.api.views.CoreHRClient")
    def test_code_based_matching_survives_name_differences(self, MockHR, MockFS):
        """Shared taxonomy: matching by canonical skill code must work
        even when core-hr and career-sim display names differ."""
        MockHR.return_value.get_my_employee_skills.return_value = CORE_HR_SKILLS_CODED
        MockFS.return_value.get_demand_signals.return_value = {}

        # requirements carry codes; names deliberately differ from core-hr
        for comp in Competence.objects.all():
            comp.code = {"Python": "PY", "Django": "DJ", "Kubernetes": "K8S"}[comp.nom]
            comp.save(update_fields=["code"])

        resp = self.client.get(
            f"/api/career/skills-gap/?target_position_id={self.target.id}",
            **bearer(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        met = {s["skill_code"] for s in body["skills_met"]}
        gap = {g["skill_code"]: g for g in body["skills_gap"]}
        self.assertIn("PY", met)                    # matched by code, names differ
        self.assertEqual(gap["DJ"]["gap"], 2)
        self.assertEqual(gap["K8S"]["current_level"], 0)

    @mock.patch("simulateur_parcours.api.views.CoreHRClient")
    def test_core_hr_down_yields_502(self, MockHR):
        from simulateur_parcours.clients import ServiceError

        MockHR.return_value.get_my_employee_skills.side_effect = ServiceError("boom")
        resp = self.client.get(
            f"/api/career/skills-gap/?target_position_id={self.target.id}",
            **bearer(),
        )
        self.assertEqual(resp.status_code, 502)

    def test_missing_param_and_anonymous(self):
        self.assertEqual(
            self.client.get("/api/career/skills-gap/", **bearer()).status_code, 400
        )
        self.assertEqual(
            self.client.get(
                f"/api/career/skills-gap/?target_position_id={self.target.id}"
            ).status_code,
            401,
        )


class DemoSeedAPITests(SkillsGapAPITests.__bases__[0]):
    """Seed endpoint: HR-gated, idempotent, aligned with skills-gap."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._s2 = override_settings(
            SMARTHR_JWT_AUTH={"PUBLIC_KEY": PUBLIC_PEM, "ISSUER": "smarthr360"}
        )
        cls._s2.enable()
        conf.clear_cache()

    @classmethod
    def tearDownClass(cls):
        cls._s2.disable()
        conf.clear_cache()
        super().tearDownClass()

    def test_seed_is_hr_gated_and_idempotent(self):
        denied = self.client.post(
            "/api/career/demo-data/reset/", **bearer(role="EMPLOYEE")
        )
        self.assertEqual(denied.status_code, 403)

        first = self.client.post(
            "/api/career/demo-data/reset/", **bearer(role="HR")
        )
        self.assertEqual(first.status_code, 201, first.content)
        self.assertEqual(len(first.json()["positions"]), 3)

        second = self.client.post(
            "/api/career/demo-data/reset/", **bearer(role="HR")
        )
        self.assertEqual(second.status_code, 201)
        self.assertEqual(len(second.json()["positions"]), 3)

        # positions usable by the skills-gap endpoint (reset recreates
        # them, so check ids from the LATEST response)
        pos_id = second.json()["positions"][0]["id"]
        from .models import CompetencePoste

        self.assertTrue(CompetencePoste.objects.filter(poste_id=pos_id).exists())
