from django.contrib.auth.models import AbstractUser
from django.db import models

class CustomUser(AbstractUser):
    ROLE_CHOICES = [
        ('superadmin', 'Super Administrateur'),
        ('rh', 'Ressources Humaines'),
        ('manager', 'Manager'),
        ('collaborateur', 'Collaborateur'),
    ]

    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='collaborateur')
    matricule = models.CharField(max_length=50, unique=True, null=True, blank=True)
    telephone = models.CharField(max_length=20, blank=True, null=True)
    departement = models.CharField(max_length=100, blank=True, null=True)
    date_embauche = models.DateField(null=True, blank=True)
    is_active_account = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'simulateur_parcours_customuser'

    def __str__(self):
        return f"{self.get_full_name()} ({self.get_role_display()})"
