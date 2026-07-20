from django.core.management import call_command
from django.test import TestCase

from .models import CompetencePoste, CustomUser, PosteCible


class SeedDemoTests(TestCase):
    def test_seed_demo_is_idempotent(self):
        call_command("seed_demo")
        first = (CustomUser.objects.count(), PosteCible.objects.count(), CompetencePoste.objects.count())
        call_command("seed_demo")
        self.assertEqual((CustomUser.objects.count(), PosteCible.objects.count(), CompetencePoste.objects.count()), first)
