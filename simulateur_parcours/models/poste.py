from django.db import models
from .departement import Departement
from .CustomUser import CustomUser

class Poste(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True, blank=True)
    nom = models.CharField(max_length=255)
    niveau = models.CharField(max_length=100)
    departement = models.ForeignKey(Departement, on_delete=models.CASCADE, related_name="postes")

    def __str__(self):
        return f"{self.nom} ({self.niveau})"
