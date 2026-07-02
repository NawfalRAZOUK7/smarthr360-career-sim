from django.db import models
from .trajectoire import Trajectoire
from .CustomUser import CustomUser
class HistoriqueFormation(models.Model):
    STATUT_CHOICES = [
        ('en_cours', 'En cours'),
        ('completee', 'Complétée'),
        ('abandonnee', 'Abandonnée'),
    ]

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    titre = models.CharField(max_length=255)
    plateforme = models.CharField(max_length=100)
    url = models.URLField(max_length=500, blank=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES)
    date_inscription = models.DateTimeField(auto_now_add=True)
    date_completion = models.DateTimeField(null=True, blank=True)
    note = models.IntegerField(null=True, blank=True)
    commentaire = models.TextField(blank=True)

    class Meta:
        ordering = ['-date_inscription']