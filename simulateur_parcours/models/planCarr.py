from django.db import models
from .CustomUser import CustomUser

class PlanDeCarriere(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True, blank=True)
    dateCreation = models.DateField(auto_now_add=True)
    statut = models.CharField(max_length=50, default='en_cours')

    def __str__(self):
        return f"Plan de {self.user.get_full_name()}"
