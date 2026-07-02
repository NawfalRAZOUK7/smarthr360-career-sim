from django.db import models
from .CustomUser import CustomUser

class Experience(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="experiences")
    poste = models.CharField(max_length=255)
    entreprise = models.CharField(max_length=255)
    dureeAnnees = models.FloatField(default=0.0)
    dateDebut = models.DateField()
    dateFin = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.poste} @ {self.entreprise}"
