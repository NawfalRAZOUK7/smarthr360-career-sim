"""Tests for internal mobility — roles the user is most ready for (loop-closer).

Reuses the RS256 identity + client-mock harness from ``tests_api``.
"""

from unittest import mock

from django.test import TestCase, override_settings

from smarthr360_jwt_auth import conf

from .models import Competence, CompetencePoste, PosteCible
from .tests_api import CORE_HR_SKILLS, DEMAND, PUBLIC_PEM, bearer


class MobilityAPITests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._s = override_settings(
            SMARTHR_JWT_AUTH={"PUBLIC_KEY": PUBLIC_PEM, "ISSUER": "smarthr360"}
        )
        cls._s.enable()
        conf.clear_cache()

    @classmethod
    def tearDownClass(cls):
        cls._s.disable()
        conf.clear_cache()
        super().tearDownClass()

    def _make_target(self, titre, reqs):
        t = PosteCible.objects.create(titre=titre, niveau="senior")
        for name, lvl in reqs.items():
            c, _ = Competence.objects.get_or_create(nom=name, defaults={"categorie": "tech"})
            CompetencePoste.objects.create(poste=t, competence=c, niveau_requis=lvl)
        return t

    def setUp(self):
        self.easy = self._make_target("Senior Python Dev", {"Python": 4})
        self.hard = self._make_target("Platform Lead", {"Python": 4, "Django": 4, "Kubernetes": 3})

    @mock.patch("simulateur_parcours.services.skills_gap.FutureSkillsClient")
    @mock.patch("simulateur_parcours.services.skills_gap.CoreHRClient")
    def test_mobility_ranks_reachable_roles(self, MockHR, MockFS):
        MockHR.return_value.get_my_employee_skills.return_value = CORE_HR_SKILLS
        MockFS.return_value.get_demand_signals.return_value = DEMAND

        resp = self.client.get("/api/career/mobility/?ready_threshold=70", **bearer())
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertEqual(body["compared"], 2)
        # The easier role ranks first and counts as "ready".
        self.assertEqual(body["positions"][0]["target_position"], "Senior Python Dev")
        self.assertGreaterEqual(body["ready_count"], 1)
        # Readiness must be non-increasing down the ranking.
        readiness = [p["readiness_percent"] for p in body["positions"]]
        self.assertEqual(readiness, sorted(readiness, reverse=True))

    def test_mobility_requires_auth(self):
        self.assertEqual(self.client.get("/api/career/mobility/").status_code, 401)

    def test_mobility_no_positions(self):
        PosteCible.objects.all().delete()
        resp = self.client.get("/api/career/mobility/", **bearer())
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["positions"], [])
        self.assertEqual(resp.json()["ready_count"], 0)
