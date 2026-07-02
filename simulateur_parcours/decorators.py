from django.contrib.auth.decorators import user_passes_test
from django.core.exceptions import PermissionDenied
from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages


def role_required(*roles):
    """
    Décorateur pour vérifier que l'utilisateur a l'un des rôles requis
    Usage: @role_required('rh', 'manager')
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('simulateur_parcours:login')

            if request.user.role not in roles:
                messages.error(
                    request,
                    f"Accès refusé. Rôle requis: {', '.join(roles)}"
                )
                return redirect('simulateur_parcours:home')

            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


def collaborateur_required(view_func):
    """Accès réservé aux collaborateurs"""
    return role_required('collaborateur')(view_func)


def manager_required(view_func):
    """Accès réservé aux managers"""
    return role_required('manager')(view_func)


def rh_required(view_func):
    """Accès réservé aux RH"""
    return role_required('rh')(view_func)


def superadmin_required(view_func):
    """Accès réservé aux superadmins"""
    return role_required('superadmin')(view_func)


def manager_or_rh_required(view_func):
    """Accès réservé aux managers et RH"""
    return role_required('manager', 'rh')(view_func)


def rh_or_superadmin_required(view_func):
    """Accès réservé aux RH et superadmins"""
    return role_required('rh', 'superadmin')(view_func)


# ============================================
# CLASSE DE GESTION DES PERMISSIONS
# ============================================

class PermissionManager:
    """
    Gestionnaire centralisé des permissions selon les cas d'utilisation
    """

    # Cartographie des Compétences (Image 1)
    CARTOGRAPHIE_PERMISSIONS = {
        'collaborateur': [
            'consulter_ma_cartographie',
            'exporter_cartographie_pdf',
            'comparer_avec_poste_cible',
            'visualiser_gaps'
        ],
        'manager': [
            'analyser_competences_equipe',
            'consulter_cartographie_collaborateur'
        ],
        'rh': [
            'generer_rapport_competences'
        ]
    }

    # Gestion Carrières (Image 2)
    CARRIERE_PERMISSIONS = {
        'collaborateur': [
            'consulter_opportunites_evolution',
            'creer_plan_developpement'
        ],
        'manager': [
            'valider_plan',
            'generer_rapport_evolution'
        ],
        'rh': [
            'gerer_plans_collaborateurs'
        ]
    }

    # Recommandations (Image 3)
    RECOMMANDATIONS_PERMISSIONS = {
        'collaborateur': [
            'consulter_mes_recommandations',
            'evaluer_formation_suivie',
            'inscrire_formation',
            'suivre_formations_cours'
        ],
        'manager': [
            'valider_inscription_formation',
            'recommander_formation_equipe'
        ],
        'rh': [
            'gerer_catalogue_formations',
            'analyser_taux_completion'
        ]
    }

    # Simulation de Trajectoire (Image 4)
    SIMULATION_PERMISSIONS = {
        'collaborateur': [
            'consulter_mes_simulations',
            'comparer_trajectoires',
            'simuler_trajectoire_poste',
            'supprimer_simulation',
            'sauvegarder_simulation'
        ],
        'manager': [
            'consulter_simulations_collaborateurs',
            'generer_rapport_mobilite'
        ],
        'rh': [
            'analyser_tendances_mobilite'
        ]
    }

    # Gestion des Postes Cibles (Nouveau)
    POSTE_CIBLE_PERMISSIONS = {
        'manager': [
            'creer_poste_cible',
            'modifier_poste_cible',
            'definir_competences_requises'
        ],
        'rh': [
            'creer_poste_cible',
            'modifier_poste_cible',
            'supprimer_poste_cible',
            'definir_competences_requises',
            'gerer_salaires_postes'
        ]
    }

    # Gestion Administrative (Superadmin)
    ADMIN_PERMISSIONS = {
        'superadmin': [
            'creer_utilisateur',
            'modifier_utilisateur',
            'supprimer_utilisateur',
            'activer_desactiver_compte',
            'gerer_departements',
            'creer_departement',
            'modifier_departement',
            'supprimer_departement',
            'assigner_roles',
            'gerer_hierarchie',
            'acces_logs_systeme'
        ]
    }

    @classmethod
    def has_permission(cls, user, permission):
        """
        Vérifie si un utilisateur a une permission spécifique
        """
        if not user.is_authenticated:
            return False

        # Recherche dans toutes les catégories de permissions
        all_permissions = {
            **cls.CARTOGRAPHIE_PERMISSIONS,
            **cls.CARRIERE_PERMISSIONS,
            **cls.RECOMMANDATIONS_PERMISSIONS,
            **cls.SIMULATION_PERMISSIONS,
            **cls.POSTE_CIBLE_PERMISSIONS,
            **cls.ADMIN_PERMISSIONS
        }

        user_permissions = all_permissions.get(user.role, [])
        return permission in user_permissions

    @classmethod
    def get_user_permissions(cls, user):
        """
        Retourne toutes les permissions d'un utilisateur
        """
        if not user.is_authenticated:
            return []

        permissions = []

        # Cartographie
        permissions.extend(cls.CARTOGRAPHIE_PERMISSIONS.get(user.role, []))

        # Carrière
        permissions.extend(cls.CARRIERE_PERMISSIONS.get(user.role, []))

        # Recommandations
        permissions.extend(cls.RECOMMANDATIONS_PERMISSIONS.get(user.role, []))

        # Simulation
        permissions.extend(cls.SIMULATION_PERMISSIONS.get(user.role, []))

        # Postes Cibles
        permissions.extend(cls.POSTE_CIBLE_PERMISSIONS.get(user.role, []))

        # Admin
        permissions.extend(cls.ADMIN_PERMISSIONS.get(user.role, []))

        return list(set(permissions))  # Éliminer les doublons

    @classmethod
    def can_manage_poste_cible(cls, user):
        """Vérifie si l'utilisateur peut gérer les postes cibles"""
        return user.role in ['manager', 'rh']

    @classmethod
    def can_delete_poste_cible(cls, user):
        """Vérifie si l'utilisateur peut supprimer des postes cibles"""
        return user.role == 'rh'

    @classmethod
    def can_manage_users(cls, user):
        """Vérifie si l'utilisateur peut gérer les comptes"""
        return user.role == 'superadmin'

    @classmethod
    def can_manage_departments(cls, user):
        """Vérifie si l'utilisateur peut gérer les départements"""
        return user.role == 'superadmin'


def permission_required(permission):
    """
    Décorateur pour vérifier une permission spécifique
    Usage: @permission_required('creer_poste_cible')
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('simulateur_parcours:login')

            if not PermissionManager.has_permission(request.user, permission):
                messages.error(
                    request,
                    "Vous n'avez pas l'autorisation d'effectuer cette action."
                )
                return redirect('simulateur_parcours:home')

            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator
