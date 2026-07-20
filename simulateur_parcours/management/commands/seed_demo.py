from django.core.management.base import BaseCommand
from django.db import transaction

from simulateur_parcours.models import Competence, CompetencePoste, CustomUser, PosteCible


class Command(BaseCommand):
    help = "Seed mobility and succession demo data using canonical auth IDs."

    @transaction.atomic
    def handle(self, *args, **options):
        users = {}
        for user_id, email, first, last, role, dept in (
            (1, "admin@demo.smarthr360.dev", "Amine", "Admin", "superadmin", "HR"),
            (2, "hr@demo.smarthr360.dev", "Hind", "Haddad", "rh", "HR"),
            (3, "manager@demo.smarthr360.dev", "Nora", "Manager", "manager", "ENG"),
            (4, "employee@demo.smarthr360.dev", "Youssef", "Employee", "collaborateur", "ENG"),
            (7, "yasmine.alaoui@demo.smarthr360.dev", "Yasmine", "Alaoui", "collaborateur", "DATA"),
            (8, "karim.bennis@demo.smarthr360.dev", "Karim", "Bennis", "collaborateur", "ENG"),
            (27, "auditor@demo.smarthr360.dev", "Aya", "Auditor", "collaborateur", "HR"),
            (28, "guest@demo.smarthr360.dev", "Guest", "Viewer", "collaborateur", "HR"),
        ):
            users[user_id], _ = CustomUser.objects.update_or_create(pk=user_id, defaults={"username": email, "email": email, "first_name": first, "last_name": last, "role": role, "departement": dept, "matricule": f"DEMO-{user_id:03d}"})

        catalog = {}
        for code, name, category in (("PY", "Python", "Technical"), ("DJ", "Django", "Technical"), ("K8S", "Kubernetes", "Technical"), ("SQL", "SQL", "Technical"), ("COMM", "Communication", "Leadership")):
            catalog[code], _ = Competence.objects.update_or_create(user=None, code=code, nom=name, defaults={"categorie": category, "niveauActuel": 0, "niveauRequis": 0})
        for user_id, levels in {4: {"PY": 3, "DJ": 3, "COMM": 3}, 7: {"PY": 4, "SQL": 4}, 8: {"K8S": 3, "PY": 2}}.items():
            for code, level in levels.items():
                Competence.objects.update_or_create(user=users[user_id], code=code, defaults={"nom": catalog[code].nom, "categorie": catalog[code].categorie, "niveauActuel": level, "niveauRequis": 4})

        targets = {}
        for title, dept, level, salary in (("Engineering Lead", "ENG", "senior", 85000), ("Staff Data Scientist", "DATA", "expert", 95000), ("Platform Engineer", "ENG", "senior", 82000)):
            targets[title], _ = PosteCible.objects.update_or_create(titre=title, defaults={"description": "Strategic demo target role.", "departement": dept, "niveau": level, "salaire_min": salary, "salaire_max": salary + 20000, "actif": True})
        requirements = {"Engineering Lead": {"PY": 4, "DJ": 4, "COMM": 4}, "Staff Data Scientist": {"PY": 5, "SQL": 4, "COMM": 3}, "Platform Engineer": {"K8S": 4, "PY": 3}}
        for title, skills in requirements.items():
            for code, level in skills.items():
                CompetencePoste.objects.update_or_create(poste=targets[title], competence=catalog[code], defaults={"niveau_requis": level, "priorite": "obligatoire"})
        self.stdout.write(self.style.SUCCESS("Career mobility and succession demo data ready."))
