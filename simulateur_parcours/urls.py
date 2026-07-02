# simulateur_parcours/urls.py
from django.urls import path
from . import views

app_name = 'simulateur_parcours'

urlpatterns = [
    # ============================================
    # AUTH & HOME
    # ============================================
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('', views.home_view, name='home'),

    # ============================================
    # CARTOGRAPHIE DES COMPÉTENCES
    # ============================================
    path('cartographie/collaborateur/', views.cartographie_collaborateur, name='cartographie_collaborateur'),
    path('cartographie/manager/', views.cartographie_manager, name='cartographie_manager'),
    path('cartographie/rh/', views.cartographie_rh, name='cartographie_rh'),

    # ============================================
    # GAPS DE COMPÉTENCES
    # ============================================
    path('gaps/visualiser/', views.visualiser_gaps_competences, name='visualiser_gaps_competences'),

    # ============================================
    # COMPARAISON AVEC UN POSTE CIBLE
    # ============================================
    path('comparer-poste/<int:poste_id>/', views.comparer_avec_poste, name='comparer_avec_poste'),

    # ============================================
    # GESTION CARRIÈRES
    # ============================================
    path('carrieres/collaborateur/', views.gestion_carrieres_collaborateur, name='gestion_carrieres_collaborateur'),
    path('carrieres/manager/', views.gestion_carrieres_manager, name='gestion_carrieres_manager'),
    path('carrieres/rh/', views.gestion_carrieres_rh, name='gestion_carrieres_rh'),

    # ============================================
    # RECOMMANDATIONS & FORMATIONS
    # ============================================
    path('recommandations/collaborateur/', views.recommandations_collaborateur, name='recommandations_collaborateur'),
    path('recommandations/manager/', views.recommandations_manager, name='recommandations_manager'),
    path('recommandations/rh/', views.recommandations_rh, name='recommandations_rh'),

    # ============================================
    # EXPORTS PDF
    # ============================================
    path('export/cartographie/pdf/', views.export_cartographie_pdf, name='export_cartographie_pdf'),
    path('export/gaps/pdf/', views.export_gaps_pdf, name='export_gaps_pdf'),

    # ============================================
    # SIMULATION CARRIÈRE
    # ============================================
    path('simulation-carriere/', views.simulation_carriere, name='simulation_carriere'),

    # ============================================
    # OPPORTUNITÉS D'ÉVOLUTION
    # ============================================
    path('opportunites-evolution/', views.opportunites_evolution, name='opportunites_evolution'),

    # ============================================
    # AJAX - CV
    # ============================================
    path('ajax/upload_cv/', views.ajax_upload_cv, name='ajax_upload_cv'),
    path('ajax/save_cv_data/', views.ajax_save_cv_data, name='ajax_save_cv_data'),

    # ============================================
    # AJAX - COMPÉTENCES
    # ============================================
    path('ajax/add_competence/', views.ajax_add_competence, name='ajax_add_competence'),
    path('ajax/update_competence/', views.ajax_update_competence, name='ajax_update_competence'),
    path('ajax/delete_competence/', views.ajax_delete_competence, name='ajax_delete_competence'),
    path('recommandations-ia/', views.recommandations_formations_ia, name='recommandations_ia'),
    path('ajax/generer_recommandations/', views.ajax_generer_recommandations, name='ajax_generer_recommandations'),
    path('ajax/inscrire_formation/', views.ajax_inscrire_formation, name='ajax_inscrire_formation'),
    path('ajax/completer_formation/', views.ajax_completer_formation, name='ajax_completer_formation'),
    # ============================================
    # AJAX - LANGUES
    # ============================================
    path('ajax/add_langue/', views.ajax_add_langue, name='ajax_add_langue'),
    path('ajax/update_langue/', views.ajax_update_langue, name='ajax_update_langue'),
    path('ajax/delete_langue/', views.ajax_delete_langue, name='ajax_delete_langue'),
    # Gestion Postes Cibles (Manager + RH)
    path('postes-cibles/', views.liste_postes_cibles, name='liste_postes_cibles'),
    path('postes-cibles/creer/', views.creer_poste_cible, name='creer_poste_cible'),
    path('postes-cibles/<int:poste_id>/modifier/', views.modifier_poste_cible, name='modifier_poste_cible'),
    path('postes-cibles/<int:poste_id>/supprimer/', views.supprimer_poste_cible, name='supprimer_poste_cible'),

    path('formations/statistiques/', views.statistiques_formations_rh, name='statistiques_formations_rh'),

    # Analyser Équipe (Manager)
    path('equipe/analyser/', views.analyser_competences_equipe, name='analyser_equipe'),

    # Visualiser Gaps (Collaborateur)
    path('gaps/visualiser/', views.visualiser_gaps_competences, name='visualiser_gaps'),

    # Recommandations Manager
    path('equipe/recommandations/', views.recommandations_equipe_manager, name='recommandations_equipe_manager'),
    path('simulation-carriere/',
         views.simulation_carriere,
         name='simulation_carriere'),

    path('ajax/get-simulation/<int:simulation_id>/',
         views.ajax_get_simulation,
         name='ajax_get_simulation'),

    path('ajax/comparer-simulations/',
         views.ajax_comparer_simulations,
         name='ajax_comparer_simulations'),
    # Gestion Départements (Superadmin uniquement)
    path('admin/departements/', views.gerer_departements, name='gerer_departements'),
    path('ajax/get-departement/<int:dept_id>/', views.ajax_get_departement, name='ajax_get_departement'),
    path('ajax/search-users/', views.ajax_search_users, name='ajax_search_users'),
    path('admin/departements/statistiques/', views.statistiques_departements, name='statistiques_departements'),
    # ============================================
    # AJAX - EXPÉRIENCES
    # ============================================
    path('ajax/add_experience/', views.ajax_add_experience, name='ajax_add_experience'),
    path('ajax/update_experience/', views.ajax_update_experience, name='ajax_update_experience'),
    path('ajax/delete_experience/', views.ajax_delete_experience, name='ajax_delete_experience'),

    # ============================================
    # AJAX - FORMATIONS
    # ============================================
    path('ajax/add_formation/', views.ajax_add_formation, name='ajax_add_formation'),
    path('ajax/update_formation/', views.ajax_update_formation, name='ajax_update_formation'),
    path('ajax/delete_formation/', views.ajax_delete_formation, name='ajax_delete_formation'),

    # ============================================
    # API - RÉCUPÉRATION POUR ÉDITION
    # ============================================
    path('api/get_competence/<int:competence_id>/', views.api_get_competence, name='api_get_competence'),
    path('api/get_langue/<int:langue_id>/', views.api_get_langue, name='api_get_langue'),
    path('api/get_experience/<int:experience_id>/', views.api_get_experience, name='api_get_experience'),
    path('api/get_formation/<int:formation_id>/', views.api_get_formation, name='api_get_formation'),

    # ============================================
    # AJAX - PLANS DE CARRIÈRE
    # ============================================
    path('ajax/creer-plan/', views.ajax_creer_plan_carriere, name='ajax_creer_plan_carriere'),
    path('ajax/valider-plan/', views.ajax_valider_plan, name='ajax_valider_plan'),

    # ============================================
    # AJAX - FORMATIONS (inscription/évaluation)
    # ============================================
    path('ajax/inscrire-formation/', views.ajax_inscrire_formation, name='ajax_inscrire_formation'),
    path('ajax/evaluer-formation/', views.ajax_evaluer_formation, name='ajax_evaluer_formation'),

    # ============================================
    # SUPERADMIN / RH - GESTION UTILISATEURS
    # ============================================
    path('admin/dashboard/', views.superadmin_dashboard, name='superadmin_dashboard'),
    path('admin/create-user/', views.create_user, name='create_user'),
    path('admin/edit-user/<int:user_id>/', views.edit_user, name='edit_user'),
    path('admin/toggle-status/<int:user_id>/', views.toggle_user_status, name='toggle_user_status'),
    path('admin/delete-user/<int:user_id>/', views.delete_user, name='delete_user'),
]