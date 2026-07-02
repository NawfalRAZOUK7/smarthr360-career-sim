# simulateur_parcours/views.py
import os

import joblib
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_http_methods
from django.db.models import Avg, Count, Q, F
from django.core.paginator import Paginator
from django.conf import settings
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from django.http import JsonResponse
import json
from datetime import datetime
from .services.ml_gap_predictor import get_predictor, logger
import logging
# Imports de vos modèles
from .models import CustomUser, Competence, Langue, Experience, Formation, Poste
import json
import requests
import PyPDF2
from datetime import datetime
from .models import (
    CustomUser, Competence, Langue, Experience,
    Formation, PlanDeCarriere, PosteCible, CompetencePoste,
    RecommandationFormation,HistoriqueFormation
)
from .forms import UserCreationFormCustom, UserUpdateFormCustom
import pandas as pd  # Nécessaire pour get_ml_prediction
from django.db import models
from django.utils import timezone
from .models import SimulationCarriere  # ← Ajoute ce modèle si pas encore créé
from .decorators import (
    role_required,
    permission_required,
    manager_or_rh_required,
    superadmin_required,
    PermissionManager
)
from .models import Departement

# ============================================
# UTILITAIRES DE CONTRÔLE D'ACCÈS
# ============================================

def is_superadmin(user):
    return user.is_authenticated and user.role == 'superadmin'

def is_superadmin_or_rh(user):
    return user.is_authenticated and user.role in ['superadmin', 'rh']

def is_manager(user):
    return user.is_authenticated and user.role == 'manager'


# ============================================
# AUTHENTIFICATION
# ============================================

def redirect_by_role(user):
    """
    Redirige l'utilisateur vers son dashboard selon son rôle
    """
    role_redirects = {
        'superadmin': 'simulateur_parcours:superadmin_dashboard',
        'rh': 'simulateur_parcours:cartographie_rh',
        'manager': 'simulateur_parcours:cartographie_manager',
        'collaborateur': 'simulateur_parcours:home',
    }

    redirect_name = role_redirects.get(user.role, 'simulateur_parcours:home')
    return redirect(redirect_name)


# ============================================
# VUE LOGIN CORRIGÉE
# ============================================

def login_view(request):
    """
    Authentification avec redirection intelligente selon le rôle
    """
    # Si déjà connecté, rediriger selon le rôle
    if request.user.is_authenticated:
        return redirect_by_role(request.user)

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)

        if user and user.is_active_account:
            login(request, user)
            messages.success(request, f"Bienvenue {user.get_full_name()} !")

            # ✅ Redirection selon le rôle
            return redirect_by_role(user)
        else:
            messages.error(request, "Identifiants incorrects ou compte désactivé.")

    return render(request, 'simulateur_parcours/login.html')


# ============================================
# VERSION ALTERNATIVE (SANS FONCTION SÉPARÉE)
# ============================================

def login_view(request):
    """
    Version directe sans fonction séparée
    """
    # Si déjà connecté, rediriger selon le rôle
    if request.user.is_authenticated:
        if request.user.role == 'superadmin':
            return redirect('simulateur_parcours:superadmin_dashboard')
        elif request.user.role == 'rh':
            return redirect('simulateur_parcours:cartographie_rh')
        elif request.user.role == 'manager':
            return redirect('simulateur_parcours:cartographie_manager')
        else:
            return redirect('simulateur_parcours:home')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)

        if user and user.is_active_account:
            login(request, user)
            messages.success(request, f"Bienvenue {user.get_full_name()} !")

            # ✅ Redirection selon le rôle après connexion
            if user.role == 'superadmin':
                return redirect('simulateur_parcours:superadmin_dashboard')
            elif user.role == 'rh':
                return redirect('simulateur_parcours:cartographie_rh')
            elif user.role == 'manager':
                return redirect('simulateur_parcours:cartographie_manager')
            else:
                return redirect('simulateur_parcours:home')
        else:
            messages.error(request, "Identifiants incorrects ou compte désactivé.")

    return render(request, 'simulateur_parcours/login.html')


# ============================================
# BONUS : DÉCORATEUR POUR PROTÉGER HOME
# ============================================

from functools import wraps

def collaborateur_only(view_func):
    """
    Décorateur : Redirige les non-collaborateurs vers leur dashboard
    À ajouter sur home_view : @collaborateur_only
    """
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('simulateur_parcours:login')

        # Rediriger les autres rôles
        if request.user.role == 'superadmin':
            return redirect('simulateur_parcours:superadmin_dashboard')
        elif request.user.role == 'rh':
            return redirect('simulateur_parcours:cartographie_rh')
        elif request.user.role == 'manager':
            return redirect('simulateur_parcours:cartographie_manager')

        # Laisser passer les collaborateurs
        return view_func(request, *args, **kwargs)

    return wrapper


# ============================================
# APPLICATION SUR HOME_VIEW
# ============================================

@login_required
@collaborateur_only  # ✅ Ajouter ce décorateur
def home_view(request):
    """
    Page d'accueil réservée aux collaborateurs
    """
    user = request.user

    # Votre code existant...
    competences_recentes = Competence.objects.filter(user=user).order_by('-dateAjout')
    langues = Langue.objects.filter(user=user).order_by('-dateAjout')
    experiences_recentes = Experience.objects.filter(user=user).order_by('-dateDebut')
    formations = Formation.objects.filter(user=user)

    niveau_moyen_brut = competences_recentes.aggregate(
        Avg('niveauActuel')
    )['niveauActuel__avg'] or 0

    niveau_moyen_pct = round((niveau_moyen_brut / 5) * 100, 1) if niveau_moyen_brut else 0

    stats = {
        'role': user.get_role_display() if hasattr(user, 'get_role_display') else user.role,
        'departement': user.departement if hasattr(user, 'departement') else 'Non défini',
        'matricule': user.matricule if hasattr(user, 'matricule') else 'Non défini',
        'date_embauche': user.date_embauche.strftime('%d/%m/%Y') if hasattr(user, 'date_embauche') and user.date_embauche else 'Non définie',
        'total_competences': competences_recentes.count(),
        'total_langues': langues.count(),
        'total_experiences': experiences_recentes.count(),
        'total_formations': formations.count(),
        'niveau_moyen': niveau_moyen_pct,
    }

    # Gestion des requêtes AJAX
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        filter_type = request.GET.get('filter', 'competences')

        if filter_type == 'experiences':
            template = 'simulateur_parcours/partials/experiences_list.html'
            context = {'experiences': experiences_recentes}
        elif filter_type == 'langues':
            template = 'simulateur_parcours/partials/langues_list.html'
            context = {'langues': langues}
        elif filter_type == 'formations':
            template = 'simulateur_parcours/partials/formations_list.html'
            context = {'formations': formations}
        else:
            template = 'simulateur_parcours/partials/competences_list.html'
            competences_with_pct = []
            for comp in competences_recentes:
                comp.niveau = round((comp.niveauActuel / 5) * 100, 0)
                competences_with_pct.append(comp)
            context = {'competences': competences_with_pct}

        return render(request, template, context)

    # Rendu complet
    competences_with_pct = []
    for comp in competences_recentes:
        comp.niveau = round((comp.niveauActuel / 5) * 100, 0)
        competences_with_pct.append(comp)

    context = {
        'user': user,
        'stats': stats,
        'competences_recentes': competences_with_pct,
        'langues': langues,
        'experiences_recentes': experiences_recentes,
        'formations': formations,
    }

    return render(request, 'simulateur_parcours/home.html', context)


@login_required
def logout_view(request):
    logout(request)
    messages.success(request, "Déconnexion réussie.")
    return redirect('login')

@login_required
@permission_required('creer_poste_cible')
def creer_poste_cible(request):
    if request.method == 'POST':
        data = request.POST

        poste = PosteCible.objects.create(
            titre=data.get('titre'),
            description=data.get('description', ''),
            departement=data.get('departement', ''),
            niveau=data.get('niveau', 'confirme'),
            salaire_min=data.get('salaire_min') or None,
            salaire_max=data.get('salaire_max') or None,
            actif=True
        )

        messages.success(request, f"Poste '{poste.titre}' créé avec succès!")
        return redirect('simulateur_parcours:liste_postes_cibles')

    departements = CustomUser.objects.values_list('departement', flat=True).distinct()

    return render(request, 'simulateur_parcours/creer_poste_cible.html', {
        'departements': departements,
        'niveaux': PosteCible._meta.get_field('niveau').choices
    })


@login_required
@permission_required('modifier_poste_cible')
def modifier_poste_cible(request, poste_id):
    poste = get_object_or_404(PosteCible, id=poste_id)

    if request.method == 'POST':
        data = request.POST

        poste.titre = data.get('titre')
        poste.description = data.get('description', '')
        poste.departement = data.get('departement', '')
        poste.niveau = data.get('niveau', 'confirme')
        poste.salaire_min = data.get('salaire_min') or None
        poste.salaire_max = data.get('salaire_max') or None
        poste.actif = data.get('actif') == 'on'
        poste.save()

        messages.success(request, "Poste modifié avec succès!")
        return redirect('simulateur_parcours:liste_postes_cibles')

    return render(request, 'simulateur_parcours/modifier_poste_cible.html', {
        'poste': poste
    })


@login_required
@permission_required('supprimer_poste_cible')
def supprimer_poste_cible(request, poste_id):
    poste = get_object_or_404(PosteCible, id=poste_id)

    if request.method == 'POST':
        titre = poste.titre
        poste.delete()
        messages.success(request, f"Poste '{titre}' supprimé avec succès!")
        return redirect('simulateur_parcours:liste_postes_cibles')

    return render(request, 'simulateur_parcours/confirmer_suppression_poste.html', {
        'poste': poste
    })

@login_required
@superadmin_required
def ajax_get_departement(request, dept_id):
    """
    AJAX: Récupérer les infos d'un département pour l'édition
    """
    try:
        dept = get_object_or_404(Departement, id=dept_id)
        data = {
            'id': dept.id,
            'nom': dept.nom,
            'manager': dept.manager or '',
            'responsable_id': dept.user.id,
            'responsable_nom': dept.user.get_full_name() or dept.user.username,
        }
        return JsonResponse(data)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
@superadmin_required
def ajax_search_users(request):
    """
    AJAX: Recherche d'utilisateurs pour assignation responsable département
    """
    query = request.GET.get('q', '')

    if len(query) < 2:
        return JsonResponse({'results': []})

    users = CustomUser.objects.filter(
        Q(first_name__icontains=query) |
        Q(last_name__icontains=query) |
        Q(username__icontains=query) |
        Q(email__icontains=query),
        role__in=['superadmin', 'rh', 'manager']
    )[:10]

    results = [
        {
            'id': u.id,
            'text': f"{u.get_full_name() or u.username} ({u.get_role_display()})",
            'username': u.username,
            'role': u.get_role_display()
        }
        for u in users
    ]

    return JsonResponse({'results': results})


@login_required
@superadmin_required
def statistiques_departements(request):
    """
    Vue: Statistiques détaillées des départements
    """
    dept_stats = []

    for dept in Departement.objects.all().select_related('user'):
        nb_employes = CustomUser.objects.filter(departement=dept.nom).count()
        nb_postes = PosteCible.objects.filter(departement=dept.nom).count()

        dept_stats.append({
            'departement': dept,
            'nb_employes': nb_employes,
            'nb_postes': nb_postes,
            'responsable': dept.user,
            'manager': dept.manager,
        })

    # Trier par nombre d'employés
    dept_stats.sort(key=lambda x: x['nb_employes'], reverse=True)

    stats_globales = {
        'total_departements': Departement.objects.count(),
        'total_employes': CustomUser.objects.exclude(role='superadmin').count(),
        'total_postes': PosteCible.objects.count(),
        'dept_sans_employes': len([d for d in dept_stats if d['nb_employes'] == 0]),
    }

    return render(request, 'simulateur_parcours/statistiques_departements.html', {
        'dept_stats': dept_stats,
        'stats_globales': stats_globales,
    })
@login_required
@manager_or_rh_required
def liste_postes_cibles(request):
    postes = PosteCible.objects.all().order_by('-date_creation')

    # Filtres
    if dept := request.GET.get('departement'):
        postes = postes.filter(departement=dept)
    if niveau := request.GET.get('niveau'):
        postes = postes.filter(niveau=niveau)
    if request.GET.get('actif_seulement') == 'true':
        postes = postes.filter(actif=True)

    stats = {
        'total': postes.count(),
        'actifs': postes.filter(actif=True).count(),
        'par_niveau': dict(postes.values_list('niveau').annotate(Count('id')))
    }

    return render(request, 'simulateur_parcours/liste_postes_cibles.html', {
        'postes': postes,
        'stats': stats,
        'can_create': PermissionManager.has_permission(request.user, 'creer_poste_cible'),
        'can_delete': PermissionManager.has_permission(request.user, 'supprimer_poste_cible')
    })


# ============================================
# GESTION DÉPARTEMENTS (SUPERADMIN)
# ============================================
@login_required
@superadmin_required
def gerer_departements(request):
    """
    UC: Gérer départements (Superadmin uniquement)
    Adapté à votre modèle: Departement(user, nom, manager)
    """

    # Récupérer tous les départements avec le nombre d'employés
    departements = Departement.objects.annotate(
        nb_employes=Count('user__departement', filter=Q(user__departement=models.F('nom')))
    ).select_related('user').order_by('nom')

    if request.method == 'POST':
        action = request.POST.get('action')

        # ============================================
        # CRÉER UN DÉPARTEMENT
        # ============================================
        if action == 'creer':
            nom = request.POST.get('nom')
            responsable_id = request.POST.get('responsable_id')
            manager_nom = request.POST.get('manager', '')

            # Vérification: nom unique
            if Departement.objects.filter(nom=nom).exists():
                messages.error(request, f"Le département '{nom}' existe déjà.")
                return redirect('simulateur_parcours:gerer_departements')

            # Vérification: responsable valide
            try:
                responsable = CustomUser.objects.get(id=responsable_id)
            except CustomUser.DoesNotExist:
                messages.error(request, "Responsable invalide.")
                return redirect('simulateur_parcours:gerer_departements')

            # Création
            Departement.objects.create(
                nom=nom,
                user=responsable,
                manager=manager_nom
            )

            messages.success(request, f"Département '{nom}' créé avec succès!")

        # ============================================
        # MODIFIER UN DÉPARTEMENT
        # ============================================
        elif action == 'modifier':
            dept_id = request.POST.get('departement_id')
            dept = get_object_or_404(Departement, id=dept_id)

            ancien_nom = dept.nom
            nouveau_nom = request.POST.get('nom')
            responsable_id = request.POST.get('responsable_id')
            manager_nom = request.POST.get('manager', '')

            # Vérification: nom unique (sauf si c'est le même)
            if nouveau_nom != ancien_nom and Departement.objects.filter(nom=nouveau_nom).exists():
                messages.error(request, f"Le département '{nouveau_nom}' existe déjà.")
                return redirect('simulateur_parcours:gerer_departements')

            # Mise à jour
            dept.nom = nouveau_nom
            dept.manager = manager_nom

            if responsable_id:
                try:
                    dept.user = CustomUser.objects.get(id=responsable_id)
                except CustomUser.DoesNotExist:
                    messages.error(request, "Responsable invalide.")
                    return redirect('simulateur_parcours:gerer_departements')

            dept.save()

            # ⚠️ IMPORTANT: Mettre à jour le champ departement des utilisateurs
            # Si les utilisateurs ont un champ 'departement' (CharField) qui stocke le nom
            if ancien_nom != nouveau_nom:
                CustomUser.objects.filter(departement=ancien_nom).update(departement=nouveau_nom)

            messages.success(request, f"Département '{nouveau_nom}' modifié avec succès!")

        # ============================================
        # SUPPRIMER UN DÉPARTEMENT
        # ============================================
        elif action == 'supprimer':
            dept_id = request.POST.get('departement_id')
            dept = get_object_or_404(Departement, id=dept_id)

            # Vérifier s'il y a des employés assignés à ce département
            nb_employes = CustomUser.objects.filter(departement=dept.nom).count()

            if nb_employes > 0:
                messages.error(
                    request,
                    f"Impossible de supprimer '{dept.nom}': {nb_employes} employé(s) assigné(s). "
                    f"Réaffectez-les d'abord."
                )
            else:
                nom = dept.nom
                dept.delete()
                messages.success(request, f"Département '{nom}' supprimé avec succès!")

        return redirect('simulateur_parcours:gerer_departements')

    # GET: Affichage de la page
    # Liste des utilisateurs potentiels responsables (RH, Manager, Superadmin)
    responsables_possibles = CustomUser.objects.filter(
        role__in=['superadmin', 'rh', 'manager']
    ).order_by('first_name', 'last_name')

    # Enrichir les départements avec le nombre réel d'employés
    for dept in departements:
        dept.nb_employes_reel = CustomUser.objects.filter(departement=dept.nom).count()

    context = {
        'departements': departements,
        'responsables_possibles': responsables_possibles,
        'stats': {
            'total_departements': departements.count(),
            'total_employes': CustomUser.objects.exclude(role='superadmin').count(),
        }
    }

    return render(request, 'simulateur_parcours/gerer_departements.html', context)

def user_permissions(request):
    if not request.user.is_authenticated:
        return {'user_permissions': []}

    return {
        'user_permissions': PermissionManager.get_user_permissions(request.user),
        'can_manage_postes': PermissionManager.can_manage_poste_cible(request.user),
        'can_delete_postes': PermissionManager.can_delete_poste_cible(request.user),
        'can_manage_users': PermissionManager.can_manage_users(request.user),
        'can_manage_departments': PermissionManager.can_manage_departments(request.user),
    }
# ============================================
# PAGE D'ACCUEIL
# ============================================
# Adapter la vue home_view dans views.py



@login_required
def cartographie_collaborateur(request):
    """UC: Consulter ma cartographie"""
    user = request.user
    competences = Competence.objects.filter(user=user).order_by('-dateAjout')
    langues = Langue.objects.filter(user=user)
    experiences = Experience.objects.filter(user=user).order_by('-dateDebut')
    formations = Formation.objects.filter(user=user)

    niveau_moyen = competences.aggregate(Avg('niveauActuel'))['niveauActuel__avg'] or 0
    gaps = competences.filter(niveauActuel__lt=F('niveauRequis'))

    stats = {
        'total_competences': competences.count(),
        'total_langues': langues.count(),
        'total_experiences': experiences.count(),
        'total_formations': formations.count(),
        'niveau_moyen': round(niveau_moyen, 1),
        'gaps_critiques': gaps.count(),
    }

    postes_cibles = PosteCible.objects.filter(actif=True)
    gaps_data = [
        {
            'nom': c.nom,
            'actuel': c.niveauActuel,
            'requis': c.niveauRequis,
            'gap': c.niveauRequis - c.niveauActuel
        }
        for c in gaps
    ]

    return render(request, 'simulateur_parcours/cartographie_collaborateur.html', {
        'user': user,
        'competences': competences,
        'langues': langues,
        'experiences': experiences,
        'formations': formations,
        'stats': stats,
        'postes_cibles': postes_cibles,
        'gaps_data': json.dumps(gaps_data, ensure_ascii=False),
    })
# ============================================
# AJOUTS EN HAUT DU FICHIER (imports manquants)
# ============================================

# --- Assure-toi d'avoir ce modèle dans models.py ---
# class SimulationCarriere(models.Model):
#     user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
#     poste_cible = models.ForeignKey(PosteCible, on_delete=models.CASCADE)
#     date_simulation = models.DateTimeField(auto_now_add=True)
#     resultats_json = models.JSONField()
#
#     class Meta:
#         ordering = ['-date_simulation']

# ============================================
# FONCTION ML CORRIGÉE
# ============================================
def get_ml_prediction(user_skills, required_skills):
    """
    Prépare les données et utilise le modèle ML pour prédire la durée.
    Retourne la durée estimée en mois (int)
    """
    user_skills_dict = {skill.nom.lower(): skill.niveauActuel for skill in user_skills}

    total_competences_user = user_skills.count()
    niveau_moyen_user = user_skills.aggregate(avg_niveau=models.Avg('niveauActuel'))['avg_niveau'] or 0

    total_gap_points = 0
    score_matching_initial = 100

    if required_skills.exists():
        req_skills_list = list(required_skills)
        for req_skill in req_skills_list:
            current_level = user_skills_dict.get(req_skill.competence.nom.lower(), 0)
            gap = req_skill.niveau_requis - current_level
            if gap > 0:
                total_gap_points += gap
        score_matching_initial = max(0, 100 - (total_gap_points * 3))  # Ajusté pour plus de réalisme

    input_data = pd.DataFrame([{
        'total_competences': total_competences_user,
        'niveau_moyen': niveau_moyen_user,
        'total_gap_points': total_gap_points,
        'score_matching_initial': score_matching_initial,
    }])

    model_path = os.path.join(settings.BASE_DIR, 'ml_models', 'best_career_predictor.pkl')
    default_duration = 12

    if not os.path.exists(model_path):
        print(f"Modèle ML non trouvé : {model_path} → utilisation durée par défaut {default_duration} mois")
        return default_duration

    try:
        model = joblib.load(model_path)
        predicted = model.predict(input_data)[0]
        duration = max(3, min(60, int(round(predicted))))  # Entre 3 et 60 mois
        return duration
    except Exception as e:
        print(f"Erreur chargement modèle ML : {e}")
        return default_duration

# simulateur_parcours/views.py

@login_required
def opportunites_evolution(request):
    """
    Page : Opportunités d'évolution (postes ouverts, mobilité interne, etc.)
    À développer plus tard → pour l’instant on affiche une page temporaire
    """
    postes_disponibles = PosteCible.objects.filter(actif=True)[:10]  # Exemple

    context = {
        'postes_disponibles': postes_disponibles,
    }
    return render(request, 'simulateur_parcours/opportunites_evolution.html', context)
# ============================================
# VUE PRINCIPALE DE SIMULATION (MANQUANTE)
# ============================================
# ============================================
# SIMULATION DE CARRIÈRE AVEC IA GÉNÉRATIVE
# ============================================

def simuler_trajectoire_avec_ia(user, poste_cible):

    api_key = getattr(settings, 'GROQ_API_KEY', None)
    if not api_key:
        raise Exception("GROQ_API_KEY non configurée")

    # ============================================
    # 1. COLLECTER LES DONNÉES DU PROFIL
    # ============================================
    competences = Competence.objects.filter(user=user)
    langues = Langue.objects.filter(user=user)
    experiences = Experience.objects.filter(user=user).order_by('-dateDebut')
    formations_suivies = Formation.objects.filter(user=user)

    # Préparer le profil actuel
    profil_competences = "\n".join([
        f"- {c.nom}: {c.niveauActuel}/5 ({c.categorie})"
        for c in competences[:15]
    ]) or "Aucune compétence enregistrée"

    profil_langues = "\n".join([
        f"- {l.langue}: {l.get_niveau_display()}"
        for l in langues
    ]) or "Aucune langue enregistrée"

    profil_experiences = "\n".join([
        f"- {e.poste} chez {e.entreprise} ({e.dureeAnnees} ans)"
        for e in experiences[:5]
    ]) or "Aucune expérience enregistrée"

    profil_formations = "\n".join([
        f"- {f.titre}"
        for f in formations_suivies[:5]
    ]) or "Aucune formation enregistrée"

    # Informations utilisateur
    try:
        poste_actuel = Poste.objects.get(user=user)
        poste_actuel_nom = poste_actuel.nom
        departement_actuel = poste_actuel.departement.nom if poste_actuel.departement else "Non défini"
    except Poste.DoesNotExist:
        poste_actuel_nom = "Non défini"
        departement_actuel = "Non défini"

    # ============================================
    # 2. ANALYSER LE POSTE CIBLE
    # ============================================
    competences_requises = CompetencePoste.objects.filter(poste=poste_cible)

    if competences_requises.exists():
        poste_competences = "\n".join([
            f"- {cr.competence.nom}: {cr.niveau_requis}/5"
            for cr in competences_requises
        ])
    else:
        poste_competences = f"Description du poste:\n{poste_cible.description or 'Non fournie'}"

    # ============================================
    # 3. PROMPT IA POUR SIMULATION COMPLÈTE
    # ============================================
    prompt = f"""Tu es un expert en développement de carrière, RH et coaching professionnel.

**CONTEXTE:**

**Profil actuel du candidat:**
- Nom: {user.get_full_name() or user.username}
- Poste actuel: {poste_actuel_nom}
- Département: {departement_actuel}
- Années d'expérience: {experiences.count()}

**Compétences:**
{profil_competences}

**Langues:**
{profil_langues}

**Expériences professionnelles:**
{profil_experiences}

**Formations suivies:**
{profil_formations}

**POSTE CIBLE:**
- Titre: {poste_cible.titre}
- Département: {poste_cible.departement or 'Non spécifié'}
- Niveau: {poste_cible.get_niveau_display()}
- Salaire: {poste_cible.salaire_min or 'N/A'}€ - {poste_cible.salaire_max or 'N/A'}€

**Compétences requises pour le poste cible:**
{poste_competences}

**MISSION:**
Crée une simulation de trajectoire de carrière COMPLÈTE et PERSONNALISÉE pour aider ce candidat à atteindre le poste cible.

**FORMAT JSON (SANS TEXTE AVANT/APRÈS):**

{{
  "score_matching": 65,
  "duree_estimee_mois": 18,
  "faisabilite": "Réaliste",
  "analyse_profil": {{
    "points_forts": ["Leadership démontré", "Expérience solide en gestion"],
    "points_faibles": ["Manque de compétences techniques", "Pas de certification"],
    "atouts_differenciants": ["10 ans d'expérience", "Multilingue"]
  }},
  "gaps_detailles": [
    {{
      "competence": "Python",
      "niveau_actuel": 2,
      "niveau_requis": 4,
      "gap": 2,
      "priorite": "Critique",
      "impact": "Essentiel pour le poste",
      "facilite_acquisition": "Moyenne",
      "temps_estime_mois": 6
    }}
  ],
  "trajectoire": [
    {{
      "phase": 1,
      "titre": "Phase de Montée en Compétences Intensive",
      "objectif": "Combler les gaps critiques",
      "duree_mois": 6,
      "actions": [
        "Suivre la certification Python Developer",
        "Participer à 2 projets internes",
        "Mentorat avec un Senior Developer"
      ],
      "jalons": [
        {{
          "titre": "Certification Python obtenue",
          "mois": 3
        }},
        {{
          "titre": "Premier projet livré",
          "mois": 6
        }}
      ],
      "competences_acquises": ["Python", "Git", "Tests unitaires"]
    }},
    {{
      "phase": 2,
      "titre": "Phase de Consolidation et Leadership",
      "objectif": "Renforcer le leadership et la vision stratégique",
      "duree_mois": 6,
      "actions": [
        "Piloter un projet transverse",
        "Formation en management",
        "Présentation en comité de direction"
      ],
      "jalons": [
        {{
          "titre": "Projet pilote réussi",
          "mois": 9
        }},
        {{
          "titre": "Certification management obtenue",
          "mois": 12
        }}
      ],
      "competences_acquises": ["Management", "Stratégie", "Communication"]
    }},
    {{
      "phase": 3,
      "titre": "Phase de Transition",
      "objectif": "Préparer la prise de poste",
      "duree_mois": 6,
      "actions": [
        "Job shadowing avec le titulaire actuel",
        "Prise en charge progressive des responsabilités",
        "Développement du réseau interne"
      ],
      "jalons": [
        {{
          "titre": "Mission de remplacement réussie",
          "mois": 15
        }},
        {{
          "titre": "Validation finale RH",
          "mois": 18
        }}
      ],
      "competences_acquises": ["Vision stratégique", "Autonomie complète"]
    }}
  ],
  "formations_recommandees": [
    {{
      "titre": "Python pour Data Science et ML",
      "plateforme": "Coursera",
      "provider": "IBM",
      "url": "https://www.coursera.org/professional-certificates/ibm-data-science",
      "duree": "5 mois",
      "prix": "39€/mois",
      "priorite": "Critique",
      "phase_trajectoire": 1,
      "certification": true,
      "competences_cibles": ["Python", "Data Analysis", "Machine Learning"],
      "objectif": "Acquérir les bases techniques indispensables",
      "justification": "Formation complète reconnue dans l'industrie"
    }}
  ],
  "risques_obstacles": [
    {{
      "risque": "Charge de travail actuelle incompatible avec formation",
      "probabilite": "Moyenne",
      "impact": "Fort",
      "mitigation": "Négocier 20% de temps dédié à la formation avec le manager"
    }}
  ],
  "indicateurs_succes": [
    {{
      "indicateur": "Score d'évaluation technique",
      "valeur_actuelle": "6/10",
      "valeur_cible": "8/10",
      "frequence_mesure": "Trimestrielle"
    }}
  ],
  "plan_financier": {{
    "cout_formations_total": 2500,
    "possibilites_financement": ["CPF (1500€)", "Budget formation entreprise (1000€)"],
    "roi_estime": "Augmentation salariale de 15-20% (5000-7000€/an)"
  }},
  "recommandations_strategiques": [
    "Communiquer votre ambition au manager dès maintenant",
    "Créer un portfolio de projets personnels en Python",
    "Participer activement aux communautés tech internes",
    "Développer votre personal branding sur LinkedIn"
  ],
  "next_steps_immediats": [
    {{
      "action": "Inscription à la formation Python",
      "deadline": "Semaine 1",
      "responsable": "Candidat"
    }},
    {{
      "action": "Entretien de développement avec le manager",
      "deadline": "Semaine 2",
      "responsable": "Candidat + Manager"
    }},
    {{
      "action": "Demande de financement CPF",
      "deadline": "Semaine 3",
      "responsable": "Candidat + RH"
    }}
  ]
}}

**RÈGLES IMPORTANTES:**
- Sois réaliste sur les délais (entre 6 et 36 mois selon les gaps)
- Propose 3-4 phases maximum dans la trajectoire
- Minimum 3 formations concrètes et accessibles
- Identifie 3-5 risques potentiels avec mitigations
- Fournis des jalons mesurables pour chaque phase
- Score matching basé sur l'analyse réelle des compétences
- Faisabilité: "Facile" / "Réaliste" / "Ambitieux" / "Très difficile"
"""

    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": "llama-3.3-70b-versatile",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.3,
                "max_tokens": 6000
            },
            timeout=60
        )

        if response.status_code != 200:
            raise Exception(f"API Error {response.status_code}")

        result = response.json()
        content = result["choices"][0]["message"]["content"].strip()

        # Nettoyer le JSON
        content = content.replace("```json", "").replace("```", "").strip()

        data = json.loads(content)

        # Validation et valeurs par défaut
        data.setdefault('score_matching', 50)
        data.setdefault('duree_estimee_mois', 12)
        data.setdefault('faisabilite', 'Réaliste')
        data.setdefault('gaps_detailles', [])
        data.setdefault('trajectoire', [])
        data.setdefault('formations_recommandees', [])
        data.setdefault('risques_obstacles', [])
        data.setdefault('recommandations_strategiques', [])

        # Formater la durée en texte lisible
        duree_mois = data['duree_estimee_mois']
        annees = duree_mois // 12
        mois = duree_mois % 12

        if annees > 0:
            duree_str = f"{annees} an{'s' if annees > 1 else ''}"
            if mois > 0:
                duree_str += f" et {mois} mois"
        else:
            duree_str = f"{mois} mois"

        data['duree_estimee_totale'] = duree_str

        return data

    except json.JSONDecodeError as e:
        raise Exception(f"L'IA n'a pas retourné un JSON valide: {str(e)}")
    except Exception as e:
        raise Exception(f"Erreur simulation IA: {str(e)}")


# ============================================
# VUE MISE À JOUR
# ============================================

@login_required
def simulation_carriere(request):
    """UC: Simuler une trajectoire vers un poste cible avec IA"""
    postes_cibles = PosteCible.objects.filter(actif=True)
    simulations_passees = SimulationCarriere.objects.filter(user=request.user).order_by('-date_simulation')[:10]
    derniere_simulation = None

    if request.method == "POST":
        poste_id = request.POST.get("poste_cible_id")

        if not poste_id:
            messages.error(request, "Veuillez sélectionner un poste cible")
            return redirect('simulateur_parcours:simulation_carriere')

        poste = get_object_or_404(PosteCible, id=poste_id, actif=True)

        try:
            # ✅ SIMULATION COMPLÈTE PAR IA
            resultats = simuler_trajectoire_avec_ia(request.user, poste)

            # Sauvegarder en base
            simulation = SimulationCarriere.objects.create(
                user=request.user,
                poste_cible=poste,
                resultats_json=resultats
            )

            derniere_simulation = json.dumps(resultats, ensure_ascii=False)

            messages.success(
                request,
                f"✅ Simulation réussie ! Score de matching: {resultats['score_matching']}% "
                f"| Durée estimée: {resultats['duree_estimee_totale']}"
            )

        except Exception as e:
            messages.error(request, f"❌ Erreur lors de la simulation: {str(e)}")
            logger.error(f"Erreur simulation IA: {e}")

    context = {
        "postes_cibles": postes_cibles,
        "simulations_passees": simulations_passees,
        "derniere_simulation": derniere_simulation or 'null',
    }

    return render(request, "simulateur_parcours/simulation_carriere.html", context)


# ============================================
# FONCTION AJAX POUR RECHARGER UNE SIMULATION
# ============================================

@login_required
@require_http_methods(["GET"])
def ajax_get_simulation(request, simulation_id):
    """
    Récupère les détails d'une simulation passée
    """
    try:
        simulation = get_object_or_404(
            SimulationCarriere,
            id=simulation_id,
            user=request.user
        )

        return JsonResponse({
            'success': True,
            'simulation': {
                'id': simulation.id,
                'poste_cible': simulation.poste_cible.titre,
                'date': simulation.date_simulation.strftime('%d/%m/%Y'),
                'resultats': simulation.resultats_json
            }
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


# ============================================
# FONCTION AJAX POUR COMPARER SIMULATIONS
# ============================================

@login_required
@require_http_methods(["POST"])
def ajax_comparer_simulations(request):
    """
    Compare 2 simulations côte à côte
    """
    try:
        data = json.loads(request.body)
        sim1_id = data.get('simulation1_id')
        sim2_id = data.get('simulation2_id')

        sim1 = get_object_or_404(SimulationCarriere, id=sim1_id, user=request.user)
        sim2 = get_object_or_404(SimulationCarriere, id=sim2_id, user=request.user)

        comparaison = {
            'simulation1': {
                'poste': sim1.poste_cible.titre,
                'score': sim1.resultats_json['score_matching'],
                'duree': sim1.resultats_json['duree_estimee_totale'],
                'faisabilite': sim1.resultats_json.get('faisabilite', 'N/A')
            },
            'simulation2': {
                'poste': sim2.poste_cible.titre,
                'score': sim2.resultats_json['score_matching'],
                'duree': sim2.resultats_json['duree_estimee_totale'],
                'faisabilite': sim2.resultats_json.get('faisabilite', 'N/A')
            },
            'analyse': {
                'meilleur_score': 'simulation1' if sim1.resultats_json['score_matching'] >= sim2.resultats_json['score_matching'] else 'simulation2',
                'plus_rapide': 'simulation1' if sim1.resultats_json['duree_estimee_mois'] <= sim2.resultats_json['duree_estimee_mois'] else 'simulation2'
            }
        }

        return JsonResponse({
            'success': True,
            'comparaison': comparaison
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
def generer_recommandations_ia(user_competences, poste_cible, gaps_competences):
    """
    Utilise l'API Claude (Anthropic) ou GPT pour générer des recommandations
    de formations personnalisées basées sur les gaps de compétences
    """
    api_key = getattr(settings, 'GROQ_API_KEY', None)
    if not api_key:
        return generer_recommandations_fallback(gaps_competences)

    # Préparer les données pour le prompt
    competences_actuelles = ", ".join([c.nom for c in user_competences[:10]])
    gaps_list = "\n".join([
        f"- {g['competence']}: niveau actuel {g['niveau_actuel']}/5, requis {g['niveau_requis']}/5"
        for g in gaps_competences[:8]
    ])

    prompt = f"""Tu es un expert en développement de carrière et formation professionnelle.

Contexte:
- Poste cible: {poste_cible.titre}
- Compétences actuelles: {competences_actuelles}
- Gaps de compétences identifiés:
{gaps_list}

Mission:
Recommande 5 formations en ligne réelles et pertinentes (Coursera, Udemy, LinkedIn Learning, OpenClassrooms, etc.) pour combler ces gaps et atteindre le poste cible.

Pour chaque formation, fournis UNIQUEMENT un JSON valide avec cette structure:

{{
  "formations": [
    {{
      "titre": "Nom exact de la formation",
      "plateforme": "Coursera/Udemy/LinkedIn Learning/etc",
      "provider": "Université/Entreprise qui propose",
      "url": "URL réelle de la formation",
      "description": "Description concise (2 lignes max)",
      "duree": "X semaines/mois",
      "niveau": "Débutant/Intermédiaire/Avancé",
      "prix": "Gratuit/X€",
      "certification": true/false,
      "competences_cibles": ["comp1", "comp2", "comp3"],
      "score_pertinence": 85,
      "priorite": "Critique/Moyenne/Faible",
      "justification": "Pourquoi cette formation (1 phrase)"
    }}
  ]
}}

IMPORTANT:
- Recommande UNIQUEMENT des formations réelles et actuellement disponibles
- Priorise les formations avec certification reconnue
- Adapte le niveau selon les compétences actuelles
- Classe par ordre de priorité (du plus critique au moins urgent)
- Retourne UNIQUEMENT le JSON, sans texte avant/après"""

    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": "llama-3.3-70b-versatile",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.3,
                "max_tokens": 4000
            },
            timeout=45
        )

        if response.status_code != 200:
            print(f"⚠️ API Error {response.status_code}")
            return generer_recommandations_fallback(gaps_competences)

        result = response.json()
        content = result["choices"][0]["message"]["content"].strip()

        # Nettoyer le JSON
        content = content.replace("```json", "").replace("```", "").strip()

        data = json.loads(content)
        return data.get('formations', [])

    except Exception as e:
        print(f"❌ Erreur génération IA: {e}")
        return generer_recommandations_fallback(gaps_competences)


def generer_recommandations_fallback(gaps_competences):
    """Recommandations par défaut si l'IA échoue"""
    recommandations_base = {
        'Python': {
            'titre': 'Python pour la Data Science',
            'plateforme': 'Coursera',
            'provider': 'IBM',
            'url': 'https://www.coursera.org/professional-certificates/ibm-data-science',
            'duree': '5 mois',
            'niveau': 'Intermédiaire',
            'prix': '39€/mois'
        },
        'Leadership': {
            'titre': 'Leadership et Management',
            'plateforme': 'LinkedIn Learning',
            'provider': 'LinkedIn',
            'url': 'https://www.linkedin.com/learning/paths/become-a-manager',
            'duree': '3 mois',
            'niveau': 'Intermédiaire',
            'prix': 'Gratuit avec LinkedIn Premium'
        },
        'Gestion de Projet': {
            'titre': 'Google Project Management Certificate',
            'plateforme': 'Coursera',
            'provider': 'Google',
            'url': 'https://www.coursera.org/professional-certificates/google-project-management',
            'duree': '6 mois',
            'niveau': 'Débutant',
            'prix': '39€/mois'
        }
    }

    formations = []
    for gap in gaps_competences[:5]:
        comp_nom = gap['competence']
        base = recommandations_base.get(comp_nom, {
            'titre': f'Formation {comp_nom}',
            'plateforme': 'OpenClassrooms',
            'provider': 'OpenClassrooms',
            'url': 'https://openclassrooms.com',
            'duree': '3 mois',
            'niveau': 'Intermédiaire',
            'prix': '300€/mois'
        })

        formations.append({
            **base,
            'description': f"Développez vos compétences en {comp_nom}",
            'certification': True,
            'competences_cibles': [comp_nom],
            'score_pertinence': max(60, 100 - gap['gap'] * 10),
            'priorite': 'Critique' if gap['gap'] >= 3 else 'Moyenne',
            'justification': f"Comble le gap de {gap['gap']} niveaux en {comp_nom}"
        })

    return formations


# ============================================
# VUE PRINCIPALE - RECOMMANDATIONS COLLABORATEUR
# ============================================

@login_required
def recommandations_formations_ia(request):
    """
    UC: Consulter recommandations de formations (Collaborateur)
    Génère des recommandations personnalisées avec l'IA
    """
    user = request.user

    # Récupérer les données utilisateur
    competences_user = Competence.objects.filter(user=user)

    # Identifier les gaps
    gaps = []
    for comp in competences_user:
        if comp.niveauActuel < comp.niveauRequis:
            gaps.append({
                'competence': comp.nom,
                'categorie': comp.categorie,
                'niveau_actuel': comp.niveauActuel,
                'niveau_requis': comp.niveauRequis,
                'gap': comp.niveauRequis - comp.niveauActuel
            })

    # Trier par priorité (gap le plus important en premier)
    gaps.sort(key=lambda x: x['gap'], reverse=True)

    # Récupérer les recommandations existantes
    recommendations_saved = RecommandationFormation.objects.filter(
        user=user,
        date_creation__gte=datetime.now().replace(hour=0, minute=0, second=0)
    ).order_by('-score_pertinence')

    # Historique des formations
    historique = HistoriqueFormation.objects.filter(user=user).order_by('-date_inscription')

    # Statistiques
    stats = {
        'total_gaps': len(gaps),
        'gaps_critiques': sum(1 for g in gaps if g['gap'] >= 3),
        'formations_completees': historique.filter(statut='completee').count(),
        'formations_en_cours': historique.filter(statut='en_cours').count(),
        'score_progression': calculer_score_progression(user)
    }

    context = {
        'gaps': gaps[:10],
        'recommendations': recommendations_saved,
        'historique': historique[:5],
        'stats': stats,
        'postes_cibles': PosteCible.objects.filter(actif=True)[:5],
    }

    return render(request, 'simulateur_parcours/recommandations_ia.html', context)


# ============================================
# AJAX - GÉNÉRER RECOMMANDATIONS
# ============================================

@login_required
@require_http_methods(["POST"])
def ajax_generer_recommandations(request):
    """
    Génère des recommandations via l'IA pour un poste cible
    ✅ CORRECTION: Ne génère des recommandations QUE s'il y a des gaps
    """
    try:
        data = json.loads(request.body)
        poste_id = data.get('poste_cible_id')

        if not poste_id:
            return JsonResponse({
                'success': False,
                'error': 'Poste cible requis'
            }, status=400)

        poste = get_object_or_404(PosteCible, id=poste_id, actif=True)

        # Récupérer compétences utilisateur
        user_competences = Competence.objects.filter(user=request.user)

        # Compétences requises pour le poste
        competences_requises = CompetencePoste.objects.filter(poste=poste)

        # ============================================
        # ✅ VÉRIFICATION: Y a-t-il des compétences requises ?
        # ============================================
        if not competences_requises.exists():
            return JsonResponse({
                'success': True,
                'message': 'Ce poste n\'a pas de compétences définies.',
                'formations': [],
                'warning': 'Aucune compétence requise n\'est définie pour ce poste.'
            })

        # Calculer les gaps
        competences_dict = {c.nom.lower(): c for c in user_competences}
        gaps = []

        for req in competences_requises:
            ma_comp = competences_dict.get(req.competence.nom.lower())
            niveau_actuel = ma_comp.niveauActuel if ma_comp else 0
            gap = req.niveau_requis - niveau_actuel

            if gap > 0:
                gaps.append({
                    'competence': req.competence.nom,
                    'categorie': req.competence.categorie if hasattr(req.competence, 'categorie') else 'N/A',
                    'niveau_actuel': niveau_actuel,
                    'niveau_requis': req.niveau_requis,
                    'gap': gap
                })

        # ============================================
        # ✅ VÉRIFICATION PRINCIPALE: Y a-t-il des gaps ?
        # ============================================
        if not gaps:
            return JsonResponse({
                'success': True,
                'message': '🎉 Félicitations ! Vous avez déjà toutes les compétences requises pour ce poste.',
                'formations': [],
                'score_matching': 100,
                'competences_ok': competences_requises.count(),
                'total_competences': competences_requises.count()
            })

        # ============================================
        # Il y a des gaps → Générer recommandations
        # ============================================
        formations = generer_recommandations_ia(user_competences, poste, gaps)

        # Sauvegarder les recommandations en base
        RecommandationFormation.objects.filter(
            user=request.user,
            poste_cible=poste
        ).delete()  # Supprimer anciennes recommandations

        for form in formations:
            RecommandationFormation.objects.create(
                user=request.user,
                poste_cible=poste,
                titre=form['titre'],
                plateforme=form['plateforme'],
                provider=form.get('provider', ''),
                url=form.get('url', ''),
                description=form['description'],
                duree=form.get('duree', ''),
                niveau=form.get('niveau', 'Intermédiaire'),
                prix=form.get('prix', ''),
                certification=form.get('certification', False),
                competences_cibles=form.get('competences_cibles', []),
                score_pertinence=form.get('score_pertinence', 75),
                priorite=form.get('priorite', 'Moyenne'),
                justification=form.get('justification', '')
            )

        # Calculer le score de matching
        competences_ok = competences_requises.count() - len(gaps)
        score_matching = round((competences_ok / competences_requises.count()) * 100, 1)

        return JsonResponse({
            'success': True,
            'formations': formations,
            'message': f'✅ {len(formations)} formation(s) recommandée(s) pour combler {len(gaps)} gap(s)',
            'score_matching': score_matching,
            'gaps_count': len(gaps),
            'competences_ok': competences_ok,
            'total_competences': competences_requises.count()
        })

    except Exception as e:
        import traceback
        print("="*50)
        print("❌ ERREUR GÉNÉRATION:")
        print(traceback.format_exc())
        print("="*50)
        return JsonResponse({
            'success': False,
            'error': f'Erreur: {str(e)}'
        }, status=500)


# ============================================
# AJAX - S'INSCRIRE À UNE FORMATION
# ============================================




@login_required
@require_http_methods(["POST"])
def ajax_inscrire_formation(request):
    """
    Enregistre l'inscription d'un utilisateur à une formation
    """
    try:
        data = json.loads(request.body)
        recommandation_id = data.get('recommandation_id')

        recommandation = get_object_or_404(
            RecommandationFormation,
            id=recommandation_id,
            user=request.user
        )

        # Créer l'entrée dans l'historique
        historique = HistoriqueFormation.objects.create(
            user=request.user,
            titre=recommandation.titre,
            plateforme=recommandation.plateforme,
            url=recommandation.url,
            statut='en_cours',
            date_inscription=datetime.now()
        )

        return JsonResponse({
            'success': True,
            'message': 'Inscription enregistrée avec succès',
            'historique_id': historique.id
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


# ============================================
# AJAX - MARQUER FORMATION COMME COMPLÉTÉE
# ============================================

@login_required
@require_http_methods(["POST"])
def ajax_completer_formation(request):
    """
    Marque une formation comme complétée et met à jour les compétences
    """
    try:
        data = json.loads(request.body)
        historique_id = data.get('historique_id')
        note = data.get('note', None)
        commentaire = data.get('commentaire', '')
        competences_acquises = data.get('competences_acquises', [])

        historique = get_object_or_404(
            HistoriqueFormation,
            id=historique_id,
            user=request.user
        )

        historique.statut = 'completee'
        historique.date_completion = datetime.now()
        historique.note = note
        historique.commentaire = commentaire
        historique.save()

        # Mettre à jour les compétences de l'utilisateur
        for comp_nom in competences_acquises:
            comp, created = Competence.objects.get_or_create(
                user=request.user,
                nom=comp_nom,
                defaults={
                    'niveauActuel': 3,
                    'niveauRequis': 3,
                    'categorie': 'Acquise via formation'
                }
            )
            if not created and comp.niveauActuel < 5:
                comp.niveauActuel = min(5, comp.niveauActuel + 1)
                comp.save()

        return JsonResponse({
            'success': True,
            'message': 'Formation marquée comme complétée',
            'competences_mises_a_jour': len(competences_acquises)
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


# ============================================
# FONCTIONS UTILITAIRES
# ============================================

def calculer_score_progression(user):
    """
    Calcule un score de progression basé sur:
    - Formations complétées
    - Évolution des compétences
    - Gaps comblés
    """
    formations_completees = HistoriqueFormation.objects.filter(
        user=user,
        statut='completee'
    ).count()

    competences = Competence.objects.filter(user=user)
    total_competences = competences.count()

    if total_competences == 0:
        return 0

    competences_ok = competences.filter(
        niveauActuel__gte=models.F('niveauRequis')
    ).count()

    score_base = (competences_ok / total_competences) * 70
    bonus_formations = min(30, formations_completees * 5)

    return min(100, int(score_base + bonus_formations))


# ============================================
# VUE MANAGER - RECOMMANDATIONS ÉQUIPE
# ============================================

@login_required
def recommandations_equipe_manager(request):
    """
    UC: Recommander formations à l'équipe (Manager)
    """
    equipe = CustomUser.objects.filter(
        manager=request.user,
        role='collaborateur'
    )

    # Analyser les besoins de l'équipe
    besoins_equipe = []

    for membre in equipe:
        gaps = Competence.objects.filter(
            user=membre,
            niveauActuel__lt=models.F('niveauRequis')
        ).count()

        formations_en_cours = HistoriqueFormation.objects.filter(
            user=membre,
            statut='en_cours'
        ).count()

        besoins_equipe.append({
            'membre': membre,
            'gaps': gaps,
            'formations_en_cours': formations_en_cours,
            'priorite': 'Haute' if gaps >= 5 else 'Moyenne' if gaps >= 3 else 'Faible'
        })

    # Trier par priorité
    besoins_equipe.sort(key=lambda x: x['gaps'], reverse=True)

    context = {
        'equipe': equipe,
        'besoins_equipe': besoins_equipe,
        'stats': {
            'total_membres': equipe.count(),
            'membres_prioritaires': sum(1 for b in besoins_equipe if b['priorite'] == 'Haute'),
            'total_gaps': sum(b['gaps'] for b in besoins_equipe)
        }
    }

    return render(request, 'simulateur_parcours/recommandations_manager.html', context)


# ============================================
# VUE RH - STATISTIQUES FORMATIONS
# ============================================




@login_required
def statistiques_formations_rh(request):
    """
    UC: Analyser statistiques formations (RH)
    """
    # Statistiques globales
    stats = {
        'formations_actives': HistoriqueFormation.objects.filter(
            statut='en_cours'
        ).count(),
        'formations_completees': HistoriqueFormation.objects.filter(
            statut='completee'
        ).count(),
        'taux_completion': 0,
        'budget_utilise': 0,
        'note_moyenne': HistoriqueFormation.objects.filter(
            note__isnull=False
        ).aggregate(Avg('note'))['note__avg'] or 0
    }

    total_formations = stats['formations_actives'] + stats['formations_completees']
    if total_formations > 0:
        stats['taux_completion'] = round(
            (stats['formations_completees'] / total_formations) * 100,
            1
        )

    # Formations par plateforme
    par_plateforme = HistoriqueFormation.objects.values(
        'plateforme'
    ).annotate(
        count=Count('id')
    ).order_by('-count')

    # Top formations
    top_formations = HistoriqueFormation.objects.values(
        'titre', 'plateforme'
    ).annotate(
        inscriptions=Count('id'),
        completions=Count('id', filter=Q(statut='completee')),
        note_moy=Avg('note')
    ).order_by('-inscriptions')[:10]

    context = {
        'stats': stats,
        'par_plateforme': par_plateforme,
        'top_formations': top_formations
    }

    return render(request, 'simulateur_parcours/statistiques_formations_rh.html', context)

# simulateur_parcours/views.py
@login_required
def visualiser_gaps_competences(request):
    """
    UC: Visualiser gaps de compétences (Collaborateur)
    Utilise le modèle ML pour prédire les niveaux requis et priorités
    """
    user = request.user
    predictor = get_predictor()

    # Récupérer le poste de l'utilisateur
    try:
        poste_user = Poste.objects.get(user=user)
        poste_nom = poste_user.nom
        departement = poste_user.departement.nom if poste_user.departement else "Non défini"

        # Mapper le département au domaine ML (logique à adapter selon vos besoins)
        domaine = mapper_departement_vers_domaine(departement)

    except Poste.DoesNotExist:
        logger.warning(f"⚠️ Aucun poste trouvé pour {user.username}")
        poste_nom = "Non défini"
        domaine = "Direction & Management"  # Domaine par défaut

    # 1. Nettoyer les niveauRequis manquants ou invalides
    Competence.objects.filter(user=user, niveauRequis__isnull=True).update(niveauRequis=3)
    Competence.objects.filter(user=user, niveauRequis__lte=0).update(niveauRequis=3)

    # 2. Récupérer toutes les compétences de l'utilisateur
    competences = Competence.objects.filter(user=user).order_by('categorie', 'nom')

    # 3. Appliquer le modèle ML pour enrichir les prédictions
    gaps_data = []
    competences_for_ml = []

    for comp in competences:
        # Préparer les données pour le ML
        competences_for_ml.append({
            'id': comp.id,
            'nom': comp.nom,
            'poste_nom': poste_nom,
            'domaine': domaine,
            'categorie': comp.categorie or 'Organisation & Rigueur',
            'niveau_actuel': comp.niveauActuel,
            'niveau_requis_db': comp.niveauRequis  # Niveau existant dans la DB
        })

    # Prédictions ML en batch
    if predictor.is_loaded and competences_for_ml:
        logger.info(f"🤖 Application du modèle ML pour {len(competences_for_ml)} compétences")

        predictions = predictor.predict_batch([
            {
                'poste_nom': c['poste_nom'],
                'domaine': c['domaine'],
                'categorie': c['categorie'],
                'niveau_actuel': c['niveau_actuel']
            } for c in competences_for_ml
        ])

        # Enrichir avec les prédictions ML
        for i, comp_data in enumerate(competences_for_ml):
            pred = predictions[i]

            # Utiliser la prédiction ML ou la valeur DB selon la confiance
            if pred['confidence'] >= 0.75:
                niveau_requis_final = pred['niveau_requis']
                priorite_final = pred['priorite']
                source = 'ML'
            else:
                # Fallback sur la DB
                niveau_requis_final = comp_data['niveau_requis_db']
                gap_db = max(0, niveau_requis_final - comp_data['niveau_actuel'])
                priorite_final = determiner_priorite_simple(gap_db)
                source = 'DB'

            gap = max(0, niveau_requis_final - comp_data['niveau_actuel'])

            # Ajouter seulement si gap > 0
            if gap > 0:
                gaps_data.append({
                    'id': comp_data['id'],
                    'nom': comp_data['nom'],
                    'categorie': comp_data['categorie'],
                    'niveau_actuel': comp_data['niveau_actuel'],
                    'niveau_requis': niveau_requis_final,
                    'gap': gap,
                    'priorite': priorite_final,
                    'confidence': pred.get('confidence', 0.7),
                    'source': source,
                    'domaine': domaine
                })

    else:
        # Fallback: utiliser les valeurs de la DB
        logger.warning("⚠️ Modèle ML non disponible, utilisation des valeurs DB")
        for comp in competences:
            gap = max(0, comp.niveauRequis - comp.niveauActuel)
            if gap > 0:
                gaps_data.append({
                    'id': comp.id,
                    'nom': comp.nom,
                    'categorie': comp.categorie or 'Non classée',
                    'niveau_actuel': comp.niveauActuel,
                    'niveau_requis': comp.niveauRequis,
                    'gap': gap,
                    'priorite': determiner_priorite_simple(gap),
                    'confidence': 0.7,
                    'source': 'DB',
                    'domaine': domaine
                })

    # 4. Trier par priorité (Critique > Moyenne > Faible) puis par gap
    priorite_order = {'Critique': 0, 'Moyenne': 1, 'Faible': 2}
    gaps_data.sort(key=lambda x: (priorite_order[x['priorite']], -x['gap']))

    # 5. Statistiques
    total_gaps = len(gaps_data)
    stats = {
        'total_gaps': total_gaps,
        'gaps_critiques': sum(1 for g in gaps_data if g['priorite'] == 'Critique'),
        'gaps_moyens': sum(1 for g in gaps_data if g['priorite'] == 'Moyenne'),
        'gaps_faibles': sum(1 for g in gaps_data if g['priorite'] == 'Faible'),
        'moyenne_ecart': round(sum(g['gap'] for g in gaps_data) / total_gaps, 1) if total_gaps else 0,
        'score_confiance': round(sum(g['confidence'] for g in gaps_data) / total_gaps * 100, 0) if total_gaps else 0,
        'predictions_ml': sum(1 for g in gaps_data if g['source'] == 'ML'),
    }

    # 6. Catégories uniques pour le filtre
    categories = sorted(set(g['categorie'] for g in gaps_data))

    # 7. Informations ML
    model_info = predictor.get_model_info()

    # 8. Recommandations basées sur les gaps critiques
    recommandations = generer_recommandations(gaps_data, poste_nom)

    context = {
        'gaps': gaps_data,
        'stats': stats,
        'categories': categories,
        'poste': poste_nom,
        'domaine': domaine,
        'model_info': model_info,
        'recommandations': recommandations,
        'ml_active': predictor.is_loaded,
    }

    return render(request, 'simulateur_parcours/visualiser_gaps.html', context)


def mapper_departement_vers_domaine(departement_nom):
    """
    Mappe le nom du département vers un domaine ML
    À adapter selon votre structure organisationnelle
    """
    mapping = {
        # IT & Digital
        'IT': 'Informatique & Digital',
        'Informatique': 'Informatique & Digital',
        'DSI': 'Informatique & Digital',
        'Digital': 'Informatique & Digital',

        # RH
        'RH': 'Ressources Humaines',
        'Ressources Humaines': 'Ressources Humaines',
        'DRH': 'Ressources Humaines',

        # Finance
        'Finance': 'Finance & Comptabilité',
        'Comptabilité': 'Finance & Comptabilité',
        'Contrôle de Gestion': 'Finance & Comptabilité',
        'DAF': 'Finance & Comptabilité',

        # Marketing
        'Marketing': 'Marketing & Communication',
        'Communication': 'Marketing & Communication',
        'Digital Marketing': 'Marketing & Communication',

        # Commerce
        'Commercial': 'Commerce & Ventes',
        'Ventes': 'Commerce & Ventes',
        'Business Development': 'Commerce & Ventes',

        # Production
        'Production': 'Production & Opérations',
        'Opérations': 'Production & Opérations',
        'Manufacturing': 'Production & Opérations',

        # Logistique
        'Logistique': 'Logistique & Supply Chain',
        'Supply Chain': 'Logistique & Supply Chain',
        'Achats': 'Logistique & Supply Chain',

        # Qualité
        'Qualité': 'Qualité & HSE',
        'HSE': 'Qualité & HSE',
        'QHSE': 'Qualité & HSE',

        # Juridique
        'Juridique': 'Juridique & Conformité',
        'Legal': 'Juridique & Conformité',
        'Conformité': 'Juridique & Conformité',

        # R&D
        'R&D': 'Recherche & Développement',
        'Innovation': 'Recherche & Développement',
        'Études': 'Recherche & Développement',

        # Direction
        'Direction': 'Direction & Management',
        'Management': 'Direction & Management',
    }

    # Recherche exacte
    if departement_nom in mapping:
        return mapping[departement_nom]

    # Recherche partielle
    for key, value in mapping.items():
        if key.lower() in departement_nom.lower():
            return value

    # Par défaut
    return 'Direction & Management'


def determiner_priorite_simple(gap):
    """Détermine la priorité selon le gap (logique simple)"""
    if gap >= 3:
        return 'Critique'
    elif gap >= 2:
        return 'Moyenne'
    else:
        return 'Faible'


def generer_recommandations(gaps_data, poste_nom):
    """Génère des recommandations basées sur les gaps critiques"""
    gaps_critiques = [g for g in gaps_data if g['priorite'] == 'Critique']

    if not gaps_critiques:
        return {
            'type': 'success',
            'message': 'Excellent ! Aucun gap critique détecté.',
            'actions': []
        }

    # Grouper par catégorie
    categories_critiques = {}
    for gap in gaps_critiques[:5]:  # Top 5
        cat = gap['categorie']
        if cat not in categories_critiques:
            categories_critiques[cat] = []
        categories_critiques[cat].append(gap['nom'])

    actions = []
    for categorie, competences in categories_critiques.items():
        actions.append({
            'categorie': categorie,
            'competences': competences,
            'suggestion': generer_suggestion_formation(categorie, poste_nom)
        })

    return {
        'type': 'warning' if len(gaps_critiques) <= 3 else 'danger',
        'message': f"{len(gaps_critiques)} gap(s) critique(s) détecté(s) nécessitant une action prioritaire.",
        'actions': actions
    }


def generer_suggestion_formation(categorie, poste_nom):
    """Génère une suggestion de formation selon la catégorie"""
    suggestions = {
        'Management & Leadership': 'Formation en management d\'équipe et leadership',
        'Techniques Métier': f'Formation technique spécialisée pour {poste_nom}',
        'Gestion de Projet': 'Certification en gestion de projet (PMP, Agile)',
        'Digital & Outils': 'Formation aux outils digitaux et transformation numérique',
        'Commercial & Relation Client': 'Formation techniques de vente et relation client',
        'Communication': 'Formation en communication professionnelle',
        'Analyse & Résolution Problèmes': 'Formation en analyse de données et résolution de problèmes',
    }

    return suggestions.get(categorie, f'Formation continue en {categorie}')


@login_required
def dashboard_ml_info(request):
    """Page d'information sur le modèle ML"""
    predictor = get_predictor()
    model_info = predictor.get_model_info()

    context = {
        'model_info': model_info,
        'domaines': predictor.get_available_domaines(),
        'categories': predictor.get_available_categories(),
    }

    return render(request, 'simulateur_parcours/ml_info.html', context)

@login_required
def comparer_avec_poste(request, poste_id):
    """UC: Comparer avec un poste cible (Collaborateur)"""
    poste = get_object_or_404(PosteCible, id=poste_id, actif=True)
    competences_requises = CompetencePoste.objects.filter(poste=poste)
    mes_competences = {c.nom.lower(): c for c in Competence.objects.filter(user=request.user)}

    comparaison = []
    for req in competences_requises:
        ma_comp = mes_competences.get(req.competence.nom.lower())
        niveau_actuel = ma_comp.niveauActuel if ma_comp else 0
        gap = req.niveau_requis - niveau_actuel

        comparaison.append({
            'competence': req.competence.nom,
            'categorie': req.competence.categorie if hasattr(req.competence, 'categorie') else 'N/A',
            'niveau_requis': req.niveau_requis,
            'niveau_actuel': niveau_actuel,
            'gap': gap,
            'status': 'ok' if gap <= 0 else ('gap' if niveau_actuel > 0 else 'manquant')
        })

    competences_ok = [c for c in comparaison if c['status'] == 'ok']
    competences_gap = [c for c in comparaison if c['status'] == 'gap']
    competences_manquantes = [c for c in comparaison if c['status'] == 'manquant']

    taux_matching = round(len(competences_ok) / len(comparaison) * 100, 1) if comparaison else 0

    return render(request, 'simulateur_parcours/comparaison_poste.html', {
        'poste': poste,
        'comparaison': comparaison,
        'competences_ok': competences_ok,
        'competences_gap': competences_gap,
        'competences_manquantes': competences_manquantes,
        'taux_matching': taux_matching,
        'stats': {
            'total': len(comparaison),
            'ok': len(competences_ok),
            'gap': len(competences_gap),
            'manquant': len(competences_manquantes)
        }
    })

@login_required
def export_gaps_pdf(request):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from io import BytesIO

    user = request.user
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="gaps_competences_{user.matricule}_{datetime.now().strftime("%Y%m%d")}.pdf"'

    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    p.setFont("Helvetica-Bold", 16)
    p.drawString(50, height - 50, "Rapport des Gaps de Compétences")
    p.setFont("Helvetica", 12)
    p.drawString(50, height - 80, f"Collaborateur : {user.get_full_name()} ({user.matricule})")
    p.drawString(50, height - 100, f"Date : {datetime.now().strftime('%d/%m/%Y')}")

    y = height - 150
    p.setFont("Helvetica-Bold", 12)
    p.drawString(50, y, "Gaps identifiés :")
    y -= 30

    gaps = Competence.objects.filter(user=user, niveauActuel__lt=F('niveauRequis'))
    for gap in gaps:
        if y < 100:
            p.showPage()
            y = height - 50
        ecart = gap.niveauRequis - gap.niveauActuel
        priorite = "Critique" if ecart >= 3 else "Moyenne" if ecart >= 2 else "Faible"
        p.setFont("Helvetica", 11)
        p.drawString(70, y, f"• {gap.nom} ({gap.categorie})")
        y -= 20
        p.drawString(90, y, f"   Actuel: {gap.niveauActuel}/5 → Requis: {gap.niveauRequis}/5 → Écart: {ecart} → {priorite}")
        y -= 25

    p.showPage()
    p.save()
    pdf = buffer.getvalue()
    buffer.close()
    response.write(pdf)
    return response
@login_required
def export_cartographie_pdf(request):
    """UC: Exporter cartographie PDF (Collaborateur)"""
    user = request.user
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="cartographie_{user.username}_{datetime.now().strftime("%Y%m%d")}.pdf"'

    p = canvas.Canvas(response, pagesize=A4)
    width, height = A4
    y = height - inch

    def check_page():
        nonlocal y
        if y < 1.5 * inch:
            p.showPage()
            y = height - inch
        return y

    # En-tête
    p.setFont("Helvetica-Bold", 20)
    p.drawString(inch, y, "Cartographie des Compétences")
    y -= 30

    p.setFont("Helvetica", 12)
    p.drawString(inch, y, f"Collaborateur: {user.get_full_name()}")
    y -= 20
    p.drawString(inch, y, f"Matricule: {user.matricule or 'N/A'}")
    y -= 20
    p.drawString(inch, y, f"Date: {datetime.now().strftime('%d/%m/%Y')}")
    y -= 40

    # Compétences
    competences = Competence.objects.filter(user=user).order_by('-niveauActuel')
    if competences.exists():
        y = check_page()
        p.setFont("Helvetica-Bold", 14)
        p.drawString(inch, y, "Compétences")
        y -= 25

        p.setFont("Helvetica", 10)
        for comp in competences:
            y = check_page()
            p.drawString(inch, y, f"• {comp.nom} ({comp.categorie})")
            y -= 15
            p.drawString(inch + 20, y, f"Niveau actuel: {comp.niveauActuel}/5 | Niveau requis: {comp.niveauRequis}/5")
            y -= 20

    # Langues
    langues = Langue.objects.filter(user=user)
    if langues.exists():
        y -= 20
        y = check_page()
        p.setFont("Helvetica-Bold", 14)
        p.drawString(inch, y, "Langues")
        y -= 25

        p.setFont("Helvetica", 10)
        for langue in langues:
            y = check_page()
            cert = f" - {langue.certification}" if langue.certification else ""
            p.drawString(inch, y, f"• {langue.langue}: {langue.niveau}{cert}")
            y -= 20

    # Expériences
    experiences = Experience.objects.filter(user=user).order_by('-dateDebut')
    if experiences.exists():
        y -= 20
        y = check_page()
        p.setFont("Helvetica-Bold", 14)
        p.drawString(inch, y, "Expériences Professionnelles")
        y -= 25

        p.setFont("Helvetica", 10)
        for exp in experiences:
            y = check_page()
            p.drawString(inch, y, f"• {exp.poste} - {exp.entreprise}")
            y -= 15
            date_fin = exp.dateFin.strftime('%m/%Y') if exp.dateFin else "Aujourd'hui"
            p.drawString(inch + 20, y, f"{exp.dateDebut.strftime('%m/%Y')} - {date_fin}")
            y -= 20

    p.save()
    return response


# ============================================
# MANAGER - CAS D'UTILISATION
# ============================================

@login_required
@user_passes_test(is_manager)
def cartographie_manager(request):
    """UC: Consulter cartographie collaborateur (Manager)"""

    # Récupérer le(s) département(s) dont le manager est responsable
    mes_departements = Departement.objects.filter(user=request.user)

    # Récupérer les noms des départements
    noms_departements = mes_departements.values_list('nom', flat=True)

    # Filtrer les collaborateurs de ces départements
    equipe = CustomUser.objects.filter(
        departement__in=noms_departements,
        role='collaborateur'
    )

    collaborateur = None
    competences_collaborateur = []
    langues_collaborateur = []
    experiences_collaborateur = []
    stats_collaborateur = {}

    if collaborateur_id := request.GET.get('collaborateur_id'):
        collaborateur = get_object_or_404(
            CustomUser,
            id=collaborateur_id,
            departement__in=noms_departements  # Vérifier qu'il est dans un des départements gérés
        )
        competences_collaborateur = Competence.objects.filter(user=collaborateur).order_by('-niveauActuel')
        langues_collaborateur = Langue.objects.filter(user=collaborateur)
        experiences_collaborateur = Experience.objects.filter(user=collaborateur).order_by('-dateDebut')

        gaps = competences_collaborateur.filter(niveauActuel__lt=F('niveauRequis'))
        stats_collaborateur = {
            'total_competences': competences_collaborateur.count(),
            'total_langues': langues_collaborateur.count(),
            'total_experiences': experiences_collaborateur.count(),
            'gaps_critiques': gaps.filter(niveauActuel__lte=F('niveauRequis') - 2).count(),
            'niveau_moyen': round(competences_collaborateur.aggregate(Avg('niveauActuel'))['niveauActuel__avg'] or 0, 1)
        }

    stats_equipe = {
        'total_membres': equipe.count(),
        'total_competences': Competence.objects.filter(user__in=equipe).count(),
        'niveau_moyen': round(Competence.objects.filter(user__in=equipe).aggregate(Avg('niveauActuel'))['niveauActuel__avg'] or 0, 1),
        'gaps_critiques': Competence.objects.filter(
            user__in=equipe,
            niveauActuel__lte=F('niveauRequis') - 2
        ).count()
    }

    return render(request, 'simulateur_parcours/cartographie_manager.html', {
        'equipe': equipe,
        'collaborateur_selectionne': collaborateur,
        'competences_collaborateur': competences_collaborateur,
        'langues_collaborateur': langues_collaborateur,
        'experiences_collaborateur': experiences_collaborateur,
        'stats_collaborateur': stats_collaborateur,
        'stats_equipe': stats_equipe,
    })

@login_required
@user_passes_test(is_manager)
def analyser_competences_equipe(request):
    """UC: Analyser compétences de l'équipe (Manager)"""
    equipe = CustomUser.objects.filter(manager=request.user, role='collaborateur')

    # Analyse par catégorie
    competences_par_categorie = {}
    for membre in equipe:
        comps = Competence.objects.filter(user=membre)
        for comp in comps:
            if comp.categorie not in competences_par_categorie:
                competences_par_categorie[comp.categorie] = {
                    'count': 0,
                    'niveau_moyen': 0,
                    'competences': []
                }
            competences_par_categorie[comp.categorie]['count'] += 1
            competences_par_categorie[comp.categorie]['competences'].append({
                'nom': comp.nom,
                'collaborateur': membre.get_full_name(),
                'niveau': comp.niveauActuel
            })

    # Calcul des moyennes
    for categorie in competences_par_categorie:
        comps = competences_par_categorie[categorie]['competences']
        if comps:
            competences_par_categorie[categorie]['niveau_moyen'] = round(
                sum(c['niveau'] for c in comps) / len(comps), 1
            )

    # Gaps critiques par membre
    gaps_par_membre = []
    for membre in equipe:
        gaps = Competence.objects.filter(
            user=membre,
            niveauActuel__lt=F('niveauRequis')
        )
        if gaps.exists():
            gaps_par_membre.append({
                'membre': membre,
                'gaps': gaps,
                'count': gaps.count(),
                'critiques': gaps.filter(niveauActuel__lte=F('niveauRequis') - 2).count()
            })

    stats = {
        'total_membres': equipe.count(),
        'total_competences': Competence.objects.filter(user__in=equipe).count(),
        'categories': len(competences_par_categorie),
        'gaps_total': sum(g['count'] for g in gaps_par_membre)
    }

    return render(request, 'simulateur_parcours/analyser_equipe.html', {
        'competences_par_categorie': competences_par_categorie,
        'gaps_par_membre': gaps_par_membre,
        'stats': stats,
        'equipe': equipe
    })


# ============================================
# RH - CAS D'UTILISATION
# ============================================

@login_required
@user_passes_test(is_superadmin_or_rh)
def cartographie_rh(request):
    """UC: Générer rapport compétences (RH) - Version ForeignKey"""
    users = CustomUser.objects.filter(role__in=['collaborateur', 'manager'])

    # Filtres
    if d := request.GET.get('departement'):
        users = users.filter(departement=d)

    if p := request.GET.get('poste'):
        users = users.filter(poste__id=p)  # Filtre par ID du poste

    if search := request.GET.get('search'):
        users = users.filter(
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(matricule__icontains=search)
        )

    # Statistiques globales
    total_competences = Competence.objects.filter(user__in=users)
    gaps_critiques = total_competences.filter(niveauActuel__lte=F('niveauRequis') - 2)

    stats_globales = {
        'total_employes': users.count(),
        'total_competences': total_competences.count(),
        'niveau_moyen_global': round(total_competences.aggregate(Avg('niveauActuel'))['niveauActuel__avg'] or 0, 1),
        'gaps_critiques': gaps_critiques.count(),
        'departements': users.values('departement').distinct().count(),
    }

    # Analyse par département
    departements = users.values('departement').annotate(
        nb_employes=Count('id'),
        nb_competences=Count('competence'),
        niveau_moyen=Avg('competence__niveauActuel')
    ).order_by('departement')

    # Top compétences
    top_competences = Competence.objects.filter(user__in=users).values('nom').annotate(
        count=Count('id'),
        niveau_moyen=Avg('niveauActuel')
    ).order_by('-count')[:10]

    # Liste des postes (ForeignKey)
    postes_list = Poste.objects.filter(user__in=users).distinct()

    return render(request, 'simulateur_parcours/cartographie_rh.html', {
        'utilisateurs': users,
        'stats_globales': stats_globales,
        'departements_stats': departements,
        'top_competences': top_competences,
        'departements': CustomUser.objects.values_list('departement', flat=True).distinct(),
        'postes': postes_list,
        **request.GET.dict(),
    })

# ============================================
# IMPORT CV VIA GROQ AI
# ============================================
# ============================================
# EXTRACTION CV - CORRECTIONS COMPLÈTES
# ============================================

def extract_text_from_pdf(pdf_file):
    """Extraction du texte d'un PDF avec gestion d'erreurs"""
    try:
        # Réinitialiser le pointeur du fichier
        pdf_file.seek(0)
        reader = PyPDF2.PdfReader(pdf_file)

        if len(reader.pages) == 0:
            raise Exception("Le PDF est vide")

        text_parts = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)

        full_text = "\n".join(text_parts)

        if not full_text.strip():
            raise Exception("Impossible d'extraire du texte du PDF")

        return full_text

    except Exception as e:
        raise Exception(f"Erreur extraction PDF: {str(e)}")


def analyze_cv_with_ai(text):
    """Analyse du CV avec Groq AI - Version corrigée"""

    # ✅ Vérifier que la clé API existe
    api_key = getattr(settings, 'GROQ_API_KEY', None)
    if not api_key:
        raise Exception("GROQ_API_KEY non configurée dans settings.py")

    prompt = f"""Analyse ce CV et retourne UNIQUEMENT un JSON valide avec cette structure exacte.
Ne rajoute AUCUN texte avant ou après le JSON.

{{
  "competences": ["Python", "Django", "SQL", "Git", "Docker"],
  "langues": [
    {{"langue": "Anglais", "niveau": "C1", "certification": "TOEIC 850"}},
    {{"langue": "Français", "niveau": "Natif", "certification": ""}}
  ],
  "experiences": [
    {{
      "poste": "Développeur Full Stack",
      "entreprise": "Entreprise XYZ",
      "dateDebut": "2020-01-15",
      "dateFin": "2023-12-31",
      "description": "Développement d'applications web"
    }}
  ],
  "formations": [
    {{
      "titre": "Master Informatique",
      "etablissement": "Université XYZ",
      "dateDebut": "2018-09-01",
      "dateFin": "2020-06-30",
      "diplome": "Master"
    }}
  ]
}}

IMPORTANT:
- Les dates doivent être au format YYYY-MM-DD
- Si une date est incomplète, utilise le premier jour du mois (ex: 2020-01-01)
- Si dateFin est vide pour une expérience en cours, mets null

CV à analyser:
{text[:12000]}"""

    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": "llama-3.3-70b-versatile",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.1,
                "max_tokens": 3000
            },
            timeout=30
        )

        # ✅ Vérifier le code de statut HTTP
        if response.status_code != 200:
            error_detail = response.text[:200]
            raise Exception(f"API Groq error {response.status_code}: {error_detail}")

        response.raise_for_status()

        result = response.json()

        # ✅ Vérifier la structure de la réponse
        if "choices" not in result or len(result["choices"]) == 0:
            raise Exception(f"Réponse API invalide: {result}")

        content = result["choices"][0]["message"]["content"].strip()

        # ✅ Nettoyer les balises markdown
        content = content.replace("```json", "").replace("```", "").strip()

        # ✅ Parser le JSON
        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            # Si échec, sauvegarder le contenu pour debug
            print(f"JSON invalide reçu: {content[:500]}")
            raise Exception(f"L'IA n'a pas retourné un JSON valide: {str(e)}")

        # ✅ Valider la structure minimale
        if not isinstance(data, dict):
            raise Exception("Format de réponse invalide")

        # Ajouter des valeurs par défaut si manquantes
        data.setdefault('competences', [])
        data.setdefault('langues', [])
        data.setdefault('experiences', [])
        data.setdefault('formations', [])

        return data

    except requests.exceptions.Timeout:
        raise Exception("L'API Groq a mis trop de temps à répondre (timeout)")
    except requests.exceptions.ConnectionError:
        raise Exception("Impossible de se connecter à l'API Groq")
    except Exception as e:
        # ✅ Relancer l'exception avec plus de contexte
        raise Exception(f"Erreur analyse IA: {str(e)}")


@login_required
@require_http_methods(["POST"])
def ajax_upload_cv(request):
    """Upload et analyse du CV - Version corrigée"""
    try:
        # ✅ Vérifier que le fichier est présent
        if 'cv_file' not in request.FILES:
            return JsonResponse({
                'success': False,
                'error': 'Aucun fichier fourni. Veuillez sélectionner un fichier PDF.'
            }, status=400)

        file = request.FILES['cv_file']

        # ✅ Vérifier que le fichier n'est pas vide
        if file.size == 0:
            return JsonResponse({
                'success': False,
                'error': 'Le fichier est vide'
            }, status=400)

        # ✅ Vérifier la taille (max 10MB)
        if file.size > 10 * 1024 * 1024:
            return JsonResponse({
                'success': False,
                'error': 'Fichier trop volumineux (max 10MB)'
            }, status=400)

        # ✅ Vérifier l'extension
        if not file.name.lower().endswith('.pdf'):
            return JsonResponse({
                'success': False,
                'error': 'Format PDF requis. Votre fichier doit avoir l\'extension .pdf'
            }, status=400)

        # ✅ Extraction du texte
        try:
            text = extract_text_from_pdf(file)
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': f'Erreur lors de la lecture du PDF: {str(e)}'
            }, status=400)

        if not text.strip():
            return JsonResponse({
                'success': False,
                'error': 'Le CV ne contient pas de texte lisible. Assurez-vous qu\'il ne s\'agit pas d\'une image scannée.'
            }, status=400)

        # ✅ Analyse avec l'IA
        try:
            data = analyze_cv_with_ai(text)
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': f'Erreur analyse IA: {str(e)}'
            }, status=500)

        # ✅ Sauvegarder en session
        request.session['cv_data'] = data
        request.session['cv_filename'] = file.name
        request.session.modified = True

        return JsonResponse({
            'success': True,
            'data': data,
            'message': f'CV analysé avec succès ! {len(data.get("competences", []))} compétences détectées.'
        })

    except Exception as e:
        # ✅ Log l'erreur complète côté serveur
        import traceback
        print("="*50)
        print("ERREUR UPLOAD CV:")
        print(traceback.format_exc())
        print("="*50)

        return JsonResponse({
            'success': False,
            'error': f'Erreur serveur: {str(e)}'
        }, status=500)
@login_required
@require_http_methods(["POST"])
def ajax_save_cv_data(request):
    """Sauvegarde des données extraites du CV - Version corrigée"""
    try:
        data = json.loads(request.body)
        saved = {'competences': 0, 'langues': 0, 'experiences': 0, 'formations': 0}

        # ============================================
        # COMPÉTENCES
        # ============================================
        for c in data.get('competences', []):
            comp_name = c if isinstance(c, str) else c.get('nom', '')
            if comp_name and comp_name.strip():
                _, created = Competence.objects.get_or_create(
                    nom=comp_name.strip(),
                    user=request.user,
                    defaults={
                        'categorie': 'Technique',
                        'niveauActuel': 3,
                        'niveauRequis': 3
                    }
                )
                if created:
                    saved['competences'] += 1

        # ============================================
        # LANGUES
        # ============================================
        for l in data.get('langues', []):
            if l.get('langue'):
                # Conversion CECRL vers format DB
                niveau_map = {
                    'A1': 'debutant', 'A2': 'debutant',
                    'B1': 'intermediaire', 'B2': 'intermediaire',
                    'C1': 'avance', 'C2': 'courant',
                    'Natif': 'natif', 'Maternelle': 'natif'
                }
                niveau_cecrl = l.get('niveau', 'B1')
                niveau_db = niveau_map.get(niveau_cecrl, 'intermediaire')

                _, created = Langue.objects.get_or_create(
                    langue=l['langue'],
                    user=request.user,
                    defaults={'niveau': niveau_db}
                )
                if created:
                    saved['langues'] += 1

        # ============================================
        # EXPÉRIENCES
        # ============================================
        for e in data.get('experiences', []):
            if not (e.get('poste') and e.get('entreprise') and e.get('dateDebut')):
                continue  # Skip si données manquantes

            # ✅ Conversion des dates
            try:
                date_debut_str = e['dateDebut']

                # Gérer différents formats de date
                if len(date_debut_str) == 7:  # Format YYYY-MM
                    date_debut_str = f"{date_debut_str}-01"
                elif len(date_debut_str) == 4:  # Format YYYY
                    date_debut_str = f"{date_debut_str}-01-01"

                date_debut = datetime.strptime(date_debut_str, '%Y-%m-%d').date()

                # Date de fin (optionnelle)
                date_fin = None
                if e.get('dateFin') and e['dateFin'] not in ['null', 'None', '']:
                    date_fin_str = e['dateFin']
                    if len(date_fin_str) == 7:
                        date_fin_str = f"{date_fin_str}-01"
                    elif len(date_fin_str) == 4:
                        date_fin_str = f"{date_fin_str}-01-01"
                    date_fin = datetime.strptime(date_fin_str, '%Y-%m-%d').date()

                # ✅ Calcul de la durée
                fin_pour_calcul = date_fin if date_fin else timezone.now().date()
                duree_annees = round((fin_pour_calcul - date_debut).days / 365.25, 2)

                # ✅ IMPORTANT: N'utiliser QUE les champs existants dans le modèle
                _, created = Experience.objects.get_or_create(
                    poste=e['poste'],
                    entreprise=e['entreprise'],
                    dateDebut=date_debut,
                    user=request.user,
                    defaults={
                        'dateFin': date_fin,
                        'dureeAnnees': duree_annees
                        # ❌ PAS de 'description' ici car le champ n'existe pas
                    }
                )
                if created:
                    saved['experiences'] += 1

            except ValueError as ve:
                print(f"⚠️ Erreur format date expérience: {e} - {ve}")
                continue  # Skip cette expérience

        # ============================================
        # FORMATIONS
        # ============================================
        for f in data.get('formations', []):
            if not f.get('titre'):
                continue

            try:
                # ✅ Vérifiez les champs disponibles dans VOTRE modèle Formation
                # Adaptez selon votre structure réelle
                formation_data = {
                    'titre': f['titre'],
                    'user': request.user,
                }

                # Ajouter les champs optionnels SEULEMENT s'ils existent dans le modèle
                if hasattr(Formation, 'etablissement') and f.get('etablissement'):
                    formation_data['etablissement'] = f['etablissement']

                if hasattr(Formation, 'diplome') and f.get('diplome'):
                    formation_data['diplome'] = f['diplome']

                # Gérer les dates si le modèle les supporte
                if hasattr(Formation, 'date_debut') and f.get('dateDebut'):
                    date_str = f['dateDebut']
                    if len(date_str) == 7:
                        date_str = f"{date_str}-01"
                    formation_data['date_debut'] = datetime.strptime(date_str, '%Y-%m-%d').date()

                if hasattr(Formation, 'date_fin') and f.get('dateFin'):
                    date_str = f['dateFin']
                    if len(date_str) == 7:
                        date_str = f"{date_str}-01"
                    formation_data['date_fin'] = datetime.strptime(date_str, '%Y-%m-%d').date()

                Formation.objects.get_or_create(
                    titre=f['titre'],
                    user=request.user,
                    defaults=formation_data
                )
                saved['formations'] += 1

            except Exception as fe:
                print(f"⚠️ Erreur sauvegarde formation: {f} - {fe}")
                continue

        return JsonResponse({
            'success': True,
            'saved_items': saved,
            'message': f"✅ Sauvegardé: {saved['competences']} compétences, {saved['langues']} langues, {saved['experiences']} expériences, {saved['formations']} formations"
        })

    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Données JSON invalides'
        }, status=400)
    except Exception as e:
        import traceback
        print("="*50)
        print("ERREUR SAUVEGARDE CV:")
        print(traceback.format_exc())
        print("="*50)
        return JsonResponse({
            'success': False,
            'error': f'Erreur serveur: {str(e)}'
        }, status=500)
# ============================================
# AJAX - COMPÉTENCES
# ============================================

@login_required
@require_http_methods(["POST"])
def ajax_add_competence(request):
    """Ajouter une compétence"""
    try:
        data = json.loads(request.body) if request.body else request.POST.dict()
        c = Competence.objects.create(
            user=request.user,
            nom=data.get('nom'),
            categorie=data.get('categorie', 'Technique'),
            niveauActuel=int(data.get('niveau_actuel', 3)),
            niveauRequis=int(data.get('niveau_requis', 3))
        )
        return JsonResponse({'success': True, 'id': c.id, 'nom': c.nom})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def ajax_update_competence(request):
    """Mettre à jour une compétence"""
    try:
        data = json.loads(request.body)
        c = get_object_or_404(Competence, id=data['id'], user=request.user)

        if 'nom' in data:
            c.nom = data['nom']
        if 'categorie' in data:
            c.categorie = data['categorie']
        if 'niveauActuel' in data:
            c.niveauActuel = int(data['niveauActuel'])
        if 'niveauRequis' in data:
            c.niveauRequis = int(data['niveauRequis'])

        c.save()
        return JsonResponse({'success': True, 'message': 'Compétence modifiée'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def ajax_delete_competence(request):
    """Supprimer une compétence"""
    try:
        data = json.loads(request.body)
        Competence.objects.filter(id=data['id'], user=request.user).delete()
        return JsonResponse({'success': True, 'message': 'Compétence supprimée'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def api_get_competence(request, competence_id):
    """Récupérer une compétence pour l'édition"""
    try:
        comp = get_object_or_404(Competence, id=competence_id, user=request.user)
        data = {
            'id': comp.id,
            'nom': comp.nom,
            'categorie': comp.categorie,
            'niveauActuel': comp.niveauActuel,
            'niveauRequis': comp.niveauRequis,
        }
        return JsonResponse(data)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# ============================================
# AJAX - LANGUES
# ============================================

@login_required
@require_http_methods(["POST"])
def ajax_add_langue(request):
    """Ajouter une langue"""
    try:
        data = json.loads(request.body) if request.body else request.POST.dict()

        # Conversion CECRL
        niveau_map = {
            'A1': 'debutant', 'A2': 'debutant',
            'B1': 'intermediaire', 'B2': 'intermediaire',
            'C1': 'avance', 'C2': 'courant'
        }
        niveau_cecrl = data.get('niveau', 'B1')
        niveau_db = niveau_map.get(niveau_cecrl, 'intermediaire')

        l = Langue.objects.create(
            user=request.user,
            langue=data.get('langue'),
            niveau=niveau_db
        )
        return JsonResponse({'success': True, 'id': l.id})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def ajax_update_langue(request):
    """Mettre à jour une langue"""
    try:
        data = json.loads(request.body)
        l = get_object_or_404(Langue, id=data['id'], user=request.user)

        if 'langue' in data:
            l.langue = data['langue']
        if 'niveau' in data:
            niveau_map = {
                'A1': 'debutant', 'A2': 'debutant',
                'B1': 'intermediaire', 'B2': 'intermediaire',
                'C1': 'avance', 'C2': 'courant'
            }
            l.niveau = niveau_map.get(data['niveau'], 'intermediaire')

        l.save()
        return JsonResponse({'success': True, 'message': 'Langue modifiée'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def ajax_delete_langue(request):
    """Supprimer une langue"""
    try:
        data = json.loads(request.body)
        Langue.objects.filter(id=data['id'], user=request.user).delete()
        return JsonResponse({'success': True, 'message': 'Langue supprimée'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def api_get_langue(request, langue_id):
    """Récupérer une langue pour l'édition"""
    try:
        langue = get_object_or_404(Langue, id=langue_id, user=request.user)

        niveau_reverse_map = {
            'debutant': 'A2',
            'intermediaire': 'B1',
            'avance': 'C1',
            'courant': 'C2',
            'natif': 'C2'
        }

        data = {
            'id': langue.id,
            'langue': langue.langue,
            'niveau': niveau_reverse_map.get(langue.niveau, 'B1'),
            'certification': ''
        }
        return JsonResponse(data)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# ============================================
# AJAX - EXPÉRIENCES
# ============================================

@login_required
@require_http_methods(["POST"])
def ajax_add_experience(request):
    """Ajouter une expérience"""
    try:
        data = json.loads(request.body)

        date_debut = data.get('date_debut')
        date_fin = data.get('date_fin')

        # Calculer durée
        duree_annees = 0.0
        if date_debut:
            debut = datetime.strptime(date_debut, '%Y-%m-%d').date()
            fin = datetime.strptime(date_fin, '%Y-%m-%d').date() if date_fin else datetime.now().date()
            duree_annees = round((fin - debut).days / 365.25, 2)

        e = Experience.objects.create(
            user=request.user,
            poste=data.get('poste'),
            entreprise=data.get('entreprise'),
            dateDebut=date_debut,
            dateFin=date_fin if date_fin else None,
            dureeAnnees=duree_annees
        )
        return JsonResponse({'success': True, 'id': e.id})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def ajax_update_experience(request):
    """Mettre à jour une expérience"""
    try:
        data = json.loads(request.body)
        e = get_object_or_404(Experience, id=data['id'], user=request.user)

        if 'poste' in data:
            e.poste = data['poste']
        if 'entreprise' in data:
            e.entreprise = data['entreprise']
        if 'dateDebut' in data:
            e.dateDebut = data['dateDebut']
        if 'dateFin' in data:
            e.dateFin = data['dateFin'] if data['dateFin'] else None

        # Recalculer durée
        if e.dateDebut:
            debut = e.dateDebut
            fin = e.dateFin if e.dateFin else datetime.now().date()
            e.dureeAnnees = round((fin - debut).days / 365.25, 2)

        e.save()
        return JsonResponse({'success': True, 'message': 'Expérience modifiée'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def ajax_delete_experience(request):
    """Supprimer une expérience"""
    try:
        data = json.loads(request.body)
        Experience.objects.filter(id=data['id'], user=request.user).delete()
        return JsonResponse({'success': True, 'message': 'Expérience supprimée'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def api_get_experience(request, experience_id):
    """Récupérer une expérience pour l'édition"""
    try:
        exp = get_object_or_404(Experience, id=experience_id, user=request.user)
        data = {
            'id': exp.id,
            'poste': exp.poste,
            'entreprise': exp.entreprise,
            'dateDebut': exp.dateDebut.strftime('%Y-%m-%d') if exp.dateDebut else '',
            'dateFin': exp.dateFin.strftime('%Y-%m-%d') if exp.dateFin else '',
            'description': ''
        }
        return JsonResponse(data)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# ============================================
# AJAX - FORMATIONS
# ============================================

@login_required
@require_http_methods(["POST"])
def ajax_add_formation(request):
    """Ajouter une formation"""
    try:
        data = json.loads(request.body)
        # Adapter selon votre modèle Formation
        # Cette implémentation dépend de votre structure
        return JsonResponse({'success': True, 'message': 'À implémenter'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def ajax_update_formation(request):
    """Mettre à jour une formation"""
    try:
        data = json.loads(request.body)
        return JsonResponse({'success': True, 'message': 'À implémenter'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def ajax_delete_formation(request):
    """Supprimer une formation"""
    try:
        data = json.loads(request.body)
        Formation.objects.filter(id=data['id'], user=request.user).delete()
        return JsonResponse({'success': True, 'message': 'Formation supprimée'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def api_get_formation(request, formation_id):
    """Récupérer une formation pour l'édition"""
    try:
        formation = get_object_or_404(Formation, id=formation_id, user=request.user)
        data = {
            'id': formation.id,
            'titre': formation.titre if hasattr(formation, 'titre') else '',
            'organisme': '',
            'date_debut': '',
            'date_fin': '',
            'description': ''
        }
        return JsonResponse(data)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# ============================================
# GESTION PLANS DE CARRIÈRE & FORMATIONS
# ============================================

@login_required
def gestion_carrieres_collaborateur(request):
    """Plans de carrière du collaborateur"""
    plans = PlanDeCarriere.objects.filter(user=request.user).order_by('-dateCreation')
    return render(request, 'simulateur_parcours/gestion_carrieres_collaborateur.html', {'mes_plans': plans})


@login_required
def gestion_carrieres_manager(request):
    """Plans de carrière de l'équipe"""
    equipe = CustomUser.objects.filter(manager=request.user, role='collaborateur')
    plans = PlanDeCarriere.objects.filter(user__in=equipe, statut='en_attente')
    return render(request, 'simulateur_parcours/gestion_carrieres_manager.html', {'equipe': equipe, 'plans_a_valider': plans})


@login_required
@user_passes_test(is_superadmin_or_rh)
def gestion_carrieres_rh(request):
    """Vue RH de tous les plans de carrière"""
    plans = PlanDeCarriere.objects.all().order_by('-dateCreation')
    return render(request, 'simulateur_parcours/gestion_carrieres_rh.html', {'tous_plans': plans})


@login_required
def recommandations_collaborateur(request):
    """Formations recommandées"""
    formations = Formation.objects.filter(user=request.user).order_by('-id')
    return render(request, 'simulateur_parcours/recommandations_collaborateur.html', {'mes_formations': formations})


@login_required
def recommandations_manager(request):
    """Formations de l'équipe"""
    equipe = CustomUser.objects.filter(manager=request.user, role='collaborateur')
    formations = Formation.objects.filter(user__in=equipe).order_by('-id')
    return render(request, 'simulateur_parcours/recommandations_manager.html', {'formations_equipe': formations, 'equipe': equipe})


@login_required
@user_passes_test(is_superadmin_or_rh)
def recommandations_rh(request):
    """Vue RH de toutes les formations"""
    formations = Formation.objects.all().order_by('-id')
    return render(request, 'simulateur_parcours/recommandations_rh.html', {'toutes_formations': formations})


@login_required
@require_http_methods(["POST"])
def ajax_creer_plan_carriere(request):
    """Créer un plan de carrière"""
    try:
        data = json.loads(request.body)
        plan = PlanDeCarriere.objects.create(
            user=request.user,
            statut='en_attente',
            **data
        )
        return JsonResponse({'success': True, 'plan_id': plan.id})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def ajax_valider_plan(request):
    """Valider un plan de carrière (Manager)"""
    try:
        data = json.loads(request.body)
        plan = get_object_or_404(PlanDeCarriere, id=data['plan_id'], user__manager=request.user)
        plan.statut = 'valide'
        plan.save()
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def ajax_inscrire_formation(request):
    """S'inscrire à une formation"""
    try:
        data = json.loads(request.body)
        f = Formation.objects.create(
            user=request.user,
            statut='en_cours',
            **data
        )
        return JsonResponse({'success': True, 'formation_id': f.id})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_http_methods(["POST"])
def ajax_evaluer_formation(request):
    """Évaluer une formation terminée"""
    try:
        data = json.loads(request.body)
        f = get_object_or_404(Formation, id=data['formation_id'], user=request.user)
        f.statut = 'termine'
        f.note = data.get('note')
        f.commentaire = data.get('commentaire')
        f.save()
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


# ============================================
# GESTION UTILISATEURS (Superadmin/RH)
# ============================================

@login_required
@user_passes_test(is_superadmin_or_rh)
def superadmin_dashboard(request):
    """Dashboard de gestion des utilisateurs"""
    users = CustomUser.objects.all().order_by('-date_joined')

    # Filtres
    if request.GET.get('role'):
        users = users.filter(role=request.GET['role'])
    if request.GET.get('status') == 'active':
        users = users.filter(is_active_account=True)
    elif request.GET.get('status') == 'inactive':
        users = users.filter(is_active_account=False)
    if request.GET.get('search'):
        q = request.GET['search']
        users = users.filter(
            Q(username__icontains=q) | Q(first_name__icontains=q) |
            Q(last_name__icontains=q) | Q(email__icontains=q) | Q(matricule__icontains=q)
        )

    stats = {
        'total': CustomUser.objects.count(),
        'superadmin': CustomUser.objects.filter(role='superadmin').count(),
        'rh': CustomUser.objects.filter(role='rh').count(),
        'manager': CustomUser.objects.filter(role='manager').count(),
        'collaborateur': CustomUser.objects.filter(role='collaborateur').count(),
        'actifs': CustomUser.objects.filter(is_active_account=True).count(),
    }

    paginator = Paginator(users, 15)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'simulateur_parcours/superadmin_dashboard.html', {
        'users': page_obj,
        'stats': stats,
        **request.GET.dict(),
    })


@login_required
@user_passes_test(is_superadmin_or_rh)
def create_user(request):
    """Créer un utilisateur"""
    if request.method == 'POST':
        form = UserCreationFormCustom(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Utilisateur créé avec succès.")
            return redirect('superadmin_dashboard')
    else:
        form = UserCreationFormCustom()
    return render(request, 'simulateur_parcours/create_user.html', {'form': form})


@login_required
@user_passes_test(is_superadmin_or_rh)
def edit_user(request, user_id):
    """Modifier un utilisateur"""
    u = get_object_or_404(CustomUser, id=user_id)
    if request.method == 'POST':
        form = UserUpdateFormCustom(request.POST, instance=u)
        if form.is_valid():
            form.save()
            messages.success(request, "Utilisateur modifié avec succès.")
            return redirect('superadmin_dashboard')
    else:
        form = UserUpdateFormCustom(instance=u)
    return render(request, 'simulateur_parcours/edit_user.html', {'form': form, 'user_to_edit': u})


@login_required
@user_passes_test(is_superadmin_or_rh)
def toggle_user_status(request, user_id):
    """Activer/désactiver un compte"""
    u = get_object_or_404(CustomUser, id=user_id)
    if u == request.user:
        messages.error(request, "Impossible de désactiver votre propre compte.")
    else:
        u.is_active_account = not u.is_active_account
        u.save()
        messages.success(request, f"Compte {u.username} {'activé' if u.is_active_account else 'désactivé'}.")
    return redirect('superadmin_dashboard')


@login_required
@user_passes_test(is_superadmin)
def delete_user(request, user_id):
    """Supprimer définitivement un utilisateur"""
    u = get_object_or_404(CustomUser, id=user_id)
    if u == request.user:
        messages.error(request, "Impossible de supprimer votre propre compte.")
    else:
        u.delete()
        messages.success(request, "Utilisateur supprimé définitivement.")
    return redirect('superadmin_dashboard')