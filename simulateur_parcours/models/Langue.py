from django.db import models
from .CustomUser import CustomUser

class Langue(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True, blank=True)
    NIVEAUX = [
        ('debutant', 'Débutant'),
        ('intermediaire', 'Intermédiaire'),
        ('avance', 'Avancé'),
        ('courant', 'Courant'),
        ('natif', 'Natif'),
    ]
    langue = models.CharField(max_length=100)
    niveau = models.CharField(max_length=20, choices=NIVEAUX)
    dateAjout = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.langue} ({self.get_niveau_display()})"
