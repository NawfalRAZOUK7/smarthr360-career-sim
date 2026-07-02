from django.db import models
from .trajectoire import Trajectoire
from .CustomUser import CustomUser

class Objectif(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True, blank=True)
    trajectoire = models.ForeignKey(Trajectoire, on_delete=models.CASCADE, related_name="objectifs")
    description = models.TextField()
    dateEcheance = models.DateField()
    statut = models.CharField(max_length=50, default='en_cours')

    def __str__(self):
        return f"Objectif: {self.description[:30]}..."
