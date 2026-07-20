from unittest import mock

from django.test import TestCase, override_settings
from smarthr360_jwt_auth import conf

from .models import Competence, CompetencePoste, PosteCible
from .tests_api import CORE_HR_SKILLS, DEMAND, PUBLIC_PEM, bearer


class SuccessionAPITests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.settings = override_settings(SMARTHR_JWT_AUTH={"PUBLIC_KEY": PUBLIC_PEM, "ISSUER": "smarthr360"})
        cls.settings.enable()
        conf.clear_cache()

    @classmethod
    def tearDownClass(cls):
        cls.settings.disable()
        conf.clear_cache()
        super().tearDownClass()

    @mock.patch("simulateur_parcours.services.skills_gap.FutureSkillsClient")
    @mock.patch("simulateur_parcours.services.skills_gap.CoreHRClient")
    @mock.patch("simulateur_parcours.api.views_succession.CoreHRClient")
    def test_succession_lists_ready_candidates(self, SuccessionHR, SkillsHR, MockFS):
        target = PosteCible.objects.create(titre="Engineering Lead", niveau="senior", actif=True)
        skill = Competence.objects.create(nom="Python", categorie="tech")
        CompetencePoste.objects.create(poste=target, competence=skill, niveau_requis=4)
        SuccessionHR.return_value.get_employees.return_value = [{"id": 9, "user": {"id": 99}, "first_name": "Ada", "last_name": "Lovelace"}]
        SkillsHR.return_value.get_my_employee_skills.return_value = CORE_HR_SKILLS
        MockFS.return_value.get_demand_signals.return_value = DEMAND

        response = self.client.get("/api/career/succession/", **bearer(role="HR"))

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["roles"][0]["ready_count"], 1)
        self.assertEqual(response.json()["roles"][0]["candidates"][0]["name"], "Ada Lovelace")

    def test_succession_is_hr_manager_only(self):
        self.assertEqual(self.client.get("/api/career/succession/", **bearer(role="EMPLOYEE")).status_code, 403)
