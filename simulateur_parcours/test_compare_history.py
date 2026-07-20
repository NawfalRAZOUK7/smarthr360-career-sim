"""Tests for the multi-target *compare* endpoint and the *simulation history*
endpoint — the two user-facing career-sim surfaces the original ``tests_api``
suite did not cover (both are wired into the SmartHR360 frontend).

Reuses the RS256 identity + client-mock harness from ``tests_api`` so these
tests authenticate exactly like the rest of the service (projected JWT).
"""

from unittest import mock

from django.test import TestCase, override_settings

from smarthr360_jwt_auth import conf

from .models import Competence, CompetencePoste, PosteCible
from .tests_api import CORE_HR_SKILLS, DEMAND, PUBLIC_PEM, bearer


class _CareerAPITestBase(TestCase):
    """Enables the projected-JWT public key, mirroring tests_api."""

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

    def _make_target(self, titre, requirements):
        """Create a PosteCible with {competence_name: niveau_requis}."""
        target = PosteCible.objects.create(titre=titre, niveau="senior")
        for name, required in requirements.items():
            comp, _ = Competence.objects.get_or_create(nom=name, defaults={"categorie": "tech"})
            CompetencePoste.objects.create(poste=target, competence=comp, niveau_requis=required)
        return target


class CompareAPITests(_CareerAPITestBase):
    def setUp(self):
        # "easy" needs only Python (met by the mocked profile) -> high readiness.
        self.easy = self._make_target("Senior Python Dev", {"Python": 4})
        # "hard" needs Python + Django + Kubernetes -> only 1/3 met.
        self.hard = self._make_target("Platform Lead", {"Python": 4, "Django": 4, "Kubernetes": 3})

    @mock.patch("simulateur_parcours.services.skills_gap.FutureSkillsClient")
    @mock.patch("simulateur_parcours.services.skills_gap.CoreHRClient")
    def test_compare_ranks_reachable_target_first(self, MockHR, MockFS):
        MockHR.return_value.get_my_employee_skills.return_value = CORE_HR_SKILLS
        MockFS.return_value.get_demand_signals.return_value = DEMAND

        resp = self.client.post(
            "/api/career/compare/",
            data={"target_position_ids": [self.hard.id, self.easy.id]},
            content_type="application/json",
            **bearer(),
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()

        self.assertEqual(body["compared"], 2)
        # The easier target must rank first and be the recommendation.
        self.assertEqual(body["ranking"][0]["target_position"], "Senior Python Dev")
        self.assertEqual(body["recommended"], "Senior Python Dev")
        self.assertEqual(body["ranking"][0]["rank"], 1)
        self.assertEqual(body["ranking"][1]["rank"], 2)
        # Readiness must be monotonically non-increasing down the ranking.
        readiness = [r["readiness_percent"] for r in body["ranking"]]
        self.assertEqual(readiness, sorted(readiness, reverse=True))
        # The hard target must report missing skills.
        hard_row = next(r for r in body["ranking"] if r["target_position"] == "Platform Lead")
        self.assertGreater(hard_row["missing_skills"], 0)

    def test_compare_validation_rejects_empty_and_oversized(self):
        # Missing / empty list -> 400
        self.assertEqual(
            self.client.post(
                "/api/career/compare/", data={}, content_type="application/json", **bearer()
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                "/api/career/compare/",
                data={"target_position_ids": []},
                content_type="application/json",
                **bearer(),
            ).status_code,
            400,
        )
        # More than 10 -> 400
        self.assertEqual(
            self.client.post(
                "/api/career/compare/",
                data={"target_position_ids": list(range(1, 12))},
                content_type="application/json",
                **bearer(),
            ).status_code,
            400,
        )

    def test_compare_unknown_ids_yield_404(self):
        resp = self.client.post(
            "/api/career/compare/",
            data={"target_position_ids": [999999]},
            content_type="application/json",
            **bearer(),
        )
        self.assertEqual(resp.status_code, 404)

    def test_compare_requires_auth(self):
        resp = self.client.post(
            "/api/career/compare/",
            data={"target_position_ids": [self.easy.id]},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 401)


class SimulationHistoryAPITests(_CareerAPITestBase):
    def setUp(self):
        self.target = self._make_target("Staff Engineer", {"Python": 4, "Django": 4})

    @mock.patch("simulateur_parcours.services.skills_gap.FutureSkillsClient")
    @mock.patch("simulateur_parcours.services.skills_gap.CoreHRClient")
    def test_simulate_then_history_lists_the_run(self, MockHR, MockFS):
        MockHR.return_value.get_my_employee_skills.return_value = CORE_HR_SKILLS
        MockFS.return_value.get_demand_signals.return_value = DEMAND

        # Persist a simulation for the projected user.
        sim = self.client.post(
            "/api/career/simulate/",
            data={"target_position_id": self.target.id},
            content_type="application/json",
            **bearer(),
        )
        self.assertEqual(sim.status_code, 201, sim.content)

        # History must now list it for the same identity.
        hist = self.client.get("/api/career/simulations/", **bearer())
        self.assertEqual(hist.status_code, 200, hist.content)
        sims = hist.json()["simulations"]
        self.assertEqual(len(sims), 1)
        row = sims[0]
        self.assertEqual(row["target_position"], "Staff Engineer")
        self.assertIn("score_matching", row)
        self.assertIn("success_probability", row)

    def test_history_requires_auth(self):
        self.assertEqual(self.client.get("/api/career/simulations/").status_code, 401)

    @mock.patch("simulateur_parcours.services.skills_gap.FutureSkillsClient")
    @mock.patch("simulateur_parcours.services.skills_gap.CoreHRClient")
    def test_history_is_scoped_to_the_requesting_user(self, MockHR, MockFS):
        MockHR.return_value.get_my_employee_skills.return_value = CORE_HR_SKILLS
        MockFS.return_value.get_demand_signals.return_value = DEMAND

        # User A creates a simulation.
        self.client.post(
            "/api/career/simulate/",
            data={"target_position_id": self.target.id},
            content_type="application/json",
            **bearer(user_id=101, email="a@corp.com"),
        )
        # User B sees an empty history (isolation).
        hist_b = self.client.get("/api/career/simulations/", **bearer(user_id=202, email="b@corp.com"))
        self.assertEqual(hist_b.status_code, 200, hist_b.content)
        self.assertEqual(hist_b.json()["simulations"], [])
