from django.db import models
from .CustomUser import CustomUser

class Certification(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True, blank=True)
    nom = models.CharField(max_length=200)
    organisme = models.CharField(max_length=200)
    dateObtention = models.DateField()
    dateExpiration = models.DateField(null=True, blank=True)
    dateAjout = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.nom} - {self.organisme}"
