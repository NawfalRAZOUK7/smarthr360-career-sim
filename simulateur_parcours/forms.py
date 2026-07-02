from django import forms
from django.core.exceptions import ValidationError
from .models import CustomUser


# -------------------------------------------------------------------
# FORMULAIRE DE CRÉATION D’UTILISATEUR
# -------------------------------------------------------------------
class UserCreationFormCustom(forms.ModelForm):
    """Formulaire de création d'utilisateur par le superadmin"""

    password = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Mot de passe'
        })
    )

    password_confirm = forms.CharField(
        label="Confirmer le mot de passe",
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Confirmer le mot de passe'
        })
    )

    class Meta:
        model = CustomUser
        fields = [
            'username', 'email', 'first_name', 'last_name',
            'role', 'matricule', 'telephone', 'departement',
            'date_embauche', 'is_active_account'
        ]
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-select'}),
            'matricule': forms.TextInput(attrs={'class': 'form-control'}),
            'telephone': forms.TextInput(attrs={'class': 'form-control'}),
            'departement': forms.TextInput(attrs={'class': 'form-control'}),
            'date_embauche': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'is_active_account': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    # VALIDATIONS
    def clean_email(self):
        email = self.cleaned_data.get("email")
        if email and CustomUser.objects.filter(email=email).exists():
            raise ValidationError("Cet email est déjà utilisé.")
        return email

    def clean_matricule(self):
        matricule = self.cleaned_data.get("matricule")
        if matricule and CustomUser.objects.filter(matricule=matricule).exists():
            raise ValidationError("Ce matricule existe déjà.")
        return matricule

    def clean(self):
        cleaned_data = super().clean()
        p1 = cleaned_data.get("password")
        p2 = cleaned_data.get("password_confirm")

        if p1 and p2 and p1 != p2:
            raise ValidationError("Les mots de passe ne correspondent pas.")
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        # Hash du mot de passe
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user



# -------------------------------------------------------------------
# FORMULAIRE DE MISE À JOUR D’UTILISATEUR (utilisé dans views.py)
# -------------------------------------------------------------------
class UserUpdateFormCustom(forms.ModelForm):
    """Formulaire de modification d'utilisateur"""

    change_password = forms.BooleanField(
        required=False,
        label="Changer le mot de passe",
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )

    new_password = forms.CharField(
        required=False,
        label="Nouveau mot de passe",
        widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )

    class Meta:
        model = CustomUser
        fields = [
            'username', 'email', 'first_name', 'last_name',
            'role', 'matricule', 'telephone', 'departement',
            'date_embauche', 'is_active_account'
        ]
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-select'}),
            'matricule': forms.TextInput(attrs={'class': 'form-control'}),
            'telephone': forms.TextInput(attrs={'class': 'form-control'}),
            'departement': forms.TextInput(attrs={'class': 'form-control'}),
            'date_embauche': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'is_active_account': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    # VALIDATIONS EMAIL / MATRICULE UNIQUES
    def clean_email(self):
        email = self.cleaned_data.get("email")
        qs = CustomUser.objects.filter(email=email).exclude(pk=self.instance.pk)
        if email and qs.exists():
            raise ValidationError("Cet email est déjà utilisé.")
        return email

    def clean_matricule(self):
        matricule = self.cleaned_data.get("matricule")
        qs = CustomUser.objects.filter(matricule=matricule).exclude(pk=self.instance.pk)
        if matricule and qs.exists():
            raise ValidationError("Ce matricule existe déjà.")
        return matricule

    def save(self, commit=True):
        user = super().save(commit=False)

        # CHANGEMENT DE MOT DE PASSE
        if self.cleaned_data.get("change_password"):
            new_pwd = self.cleaned_data.get("new_password")
            if new_pwd:
                user.set_password(new_pwd)

        if commit:
            user.save()

        return user



# -------------------------------------------------------------------
# FORMULAIRE COMPÉTENCE
# -------------------------------------------------------------------
class CompetenceForm(forms.Form):
    nom = forms.CharField(max_length=100, label="Nom de la compétence")
    categorie = forms.CharField(max_length=100, label="Catégorie")
    niveau = forms.IntegerField(min_value=1, max_value=5, initial=1, label="Niveau")



# -------------------------------------------------------------------
# FORMULAIRE EXPÉRIENCE
# -------------------------------------------------------------------
class ExperienceForm(forms.Form):
    poste = forms.CharField(max_length=100, label="Poste")
    entreprise = forms.CharField(max_length=100, label="Entreprise")
    duree = forms.CharField(max_length=50, label="Durée")



# -------------------------------------------------------------------
# FORMULAIRE UPLOAD CV
# -------------------------------------------------------------------
class CVUploadForm(forms.Form):
    cv_file = forms.FileField(label="Télécharger votre CV")
