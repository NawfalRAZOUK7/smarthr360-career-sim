from django.db import models
from .CustomUser import CustomUser

class Mentor(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True, blank=True)
    nom = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    posteActuel = models.CharField(max_length=255)
    dateEmbauche = models.DateField()
    performance = models.FloatField(default=0.0)
    anciennete = models.IntegerField(default=0)
    disponible = models.BooleanField(default=True)

    def __str__(self):
        return self.nom
