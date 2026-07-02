# simulateur_parcours/services/ml_gap_predictor.py
"""
Service de prédiction ML pour l'analyse de gaps de compétences
Compatible tous domaines d'entreprise
"""

import joblib
import numpy as np
from pathlib import Path
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


class GapCompetencePredictor:
    """Prédicteur ML pour l'analyse des gaps de compétences"""

    def __init__(self):
        self.model_path = Path(settings.BASE_DIR) / 'ml_models' / 'gap_analysis_model_multidomaines.pkl'
        self.model_data = None
        self.is_loaded = False
        self._load_model()

    def _load_model(self):
        """Charge le modèle ML depuis le fichier .pkl"""
        try:
            if not self.model_path.exists():
                logger.error(f"❌ Modèle ML introuvable: {self.model_path}")
                return False

            self.model_data = joblib.load(self.model_path)
            self.is_loaded = True
            logger.info(f"✅ Modèle ML chargé: {self.model_path}")
            logger.info(f"📊 Version: {self.model_data['metadata'].get('version', 'N/A')}")
            return True

        except Exception as e:
            logger.error(f"❌ Erreur chargement modèle ML: {e}")
            self.is_loaded = False
            return False

    def predict_niveau_requis(self, poste_nom, domaine, categorie, niveau_actuel, anciennete='2-5 ans'):
        """
        Prédit le niveau requis pour une compétence donnée

        Args:
            poste_nom (str): Nom du poste
            domaine (str): Domaine métier
            categorie (str): Catégorie de compétence
            niveau_actuel (int): Niveau actuel (1-5)
            anciennete (str): Ancienneté du collaborateur

        Returns:
            dict: {
                'niveau_requis': int,
                'gap': int,
                'priorite': str,
                'confidence': float
            }
        """
        if not self.is_loaded:
            logger.warning("⚠️ Modèle non chargé, utilisation de la logique par défaut")
            return self._fallback_prediction(poste_nom, categorie, niveau_actuel)

        try:
            # Récupération des encodeurs
            encoders = self.model_data['label_encoders']
            le_poste = encoders['poste']
            le_domaine = encoders['domaine']
            le_categorie = encoders['categorie']
            le_priorite = encoders['priorite']
            le_anciennete = encoders['anciennete']

            # Vérifier si les valeurs existent dans les encodeurs
            if poste_nom not in le_poste.classes_:
                logger.warning(f"⚠️ Poste '{poste_nom}' inconnu, utilisation fallback")
                return self._fallback_prediction(poste_nom, categorie, niveau_actuel)

            if categorie not in le_categorie.classes_:
                logger.warning(f"⚠️ Catégorie '{categorie}' inconnue, utilisation fallback")
                return self._fallback_prediction(poste_nom, categorie, niveau_actuel)

            # Encoder les features
            poste_encoded = le_poste.transform([poste_nom])[0]
            domaine_encoded = le_domaine.transform([domaine])[0]
            categorie_encoded = le_categorie.transform([categorie])[0]
            anciennete_encoded = le_anciennete.transform([anciennete])[0]

            # Prédiction du niveau requis
            X_niveau = np.array([[
                poste_encoded,
                domaine_encoded,
                categorie_encoded,
                niveau_actuel,
                anciennete_encoded
            ]])

            model_niveau = self.model_data['model_niveau_requis']
            niveau_requis_pred = model_niveau.predict(X_niveau)[0]
            niveau_requis = int(np.clip(round(niveau_requis_pred), 1, 5))

            # Calcul du gap
            gap = max(0, niveau_requis - niveau_actuel)

            # Prédiction de la priorité
            X_priorite = np.array([[
                poste_encoded,
                domaine_encoded,
                categorie_encoded,
                niveau_actuel,
                gap,
                anciennete_encoded
            ]])

            model_priorite = self.model_data['model_priorite']
            priorite_encoded = model_priorite.predict(X_priorite)[0]
            priorite = le_priorite.inverse_transform([priorite_encoded])[0]

            # Calcul de la confiance (basé sur la variance des arbres)
            if hasattr(model_niveau, 'estimators_'):
                predictions = [tree.predict(X_niveau)[0] for tree in model_niveau.estimators_[:10]]
                variance = np.var(predictions)
                confidence = max(0.5, 1 - (variance / 2))  # Normalisation
            else:
                confidence = 0.85

            result = {
                'niveau_requis': niveau_requis,
                'gap': gap,
                'priorite': priorite,
                'confidence': round(confidence, 2),
                'source': 'ML'
            }

            logger.debug(f"✅ Prédiction ML: {poste_nom} | {categorie} → {result}")
            return result

        except Exception as e:
            logger.error(f"❌ Erreur prédiction ML: {e}")
            return self._fallback_prediction(poste_nom, categorie, niveau_actuel)

    def _fallback_prediction(self, poste_nom, categorie, niveau_actuel):
        """
        Logique de secours si le modèle ML n'est pas disponible
        Utilise des règles métier simples
        """
        # Niveau de base selon le poste
        poste_lower = poste_nom.lower()

        if any(x in poste_lower for x in ['directeur', 'dir', 'responsable', 'manager', 'chef']):
            base_niveau = 4
        elif 'senior' in poste_lower or 'expert' in poste_lower:
            base_niveau = 4
        elif 'junior' in poste_lower or 'assistant' in poste_lower:
            base_niveau = 3
        else:
            base_niveau = 3

        # Ajustements selon la catégorie
        if 'Management' in categorie or 'Leadership' in categorie:
            if 'directeur' in poste_lower or 'manager' in poste_lower:
                niveau_requis = 5
            elif 'responsable' in poste_lower or 'chef' in poste_lower:
                niveau_requis = 4
            else:
                niveau_requis = 3
        elif 'Technique' in categorie:
            niveau_requis = min(5, base_niveau + 1)
        else:
            niveau_requis = base_niveau

        # Calcul du gap et priorité
        gap = max(0, niveau_requis - niveau_actuel)

        if gap >= 3:
            priorite = 'Critique'
        elif gap >= 2:
            priorite = 'Moyenne'
        else:
            priorite = 'Faible'

        return {
            'niveau_requis': niveau_requis,
            'gap': gap,
            'priorite': priorite,
            'confidence': 0.70,
            'source': 'Fallback'
        }

    def predict_batch(self, competences_list):
        """
        Prédit pour plusieurs compétences en batch

        Args:
            competences_list (list): Liste de dicts avec clés:
                - poste_nom, domaine, categorie, niveau_actuel, anciennete

        Returns:
            list: Liste de résultats de prédiction
        """
        results = []
        for comp in competences_list:
            prediction = self.predict_niveau_requis(
                poste_nom=comp['poste_nom'],
                domaine=comp['domaine'],
                categorie=comp['categorie'],
                niveau_actuel=comp['niveau_actuel'],
                anciennete=comp.get('anciennete', '2-5 ans')
            )
            results.append({
                **comp,
                **prediction
            })
        return results

    def get_model_info(self):
        """Retourne les informations sur le modèle chargé"""
        if not self.is_loaded:
            return {'status': 'not_loaded'}

        metadata = self.model_data['metadata']
        return {
            'status': 'loaded',
            'version': metadata.get('version', 'N/A'),
            'training_date': metadata.get('training_date', 'N/A'),
            'n_samples': metadata.get('n_samples', 0),
            'mae_niveau': metadata.get('mae_niveau', 0),
            'accuracy_priorite': metadata.get('accuracy_priorite', 0),
            'n_domaines': metadata.get('n_domaines', 0),
            'n_postes': metadata.get('n_postes', 0),
            'n_categories': metadata.get('n_categories', 0),
        }

    def get_available_domaines(self):
        """Retourne la liste des domaines disponibles"""
        if not self.is_loaded:
            return []
        return list(self.model_data.get('domaines_postes', {}).keys())

    def get_postes_by_domaine(self, domaine):
        """Retourne les postes disponibles pour un domaine"""
        if not self.is_loaded:
            return []
        domaines = self.model_data.get('domaines_postes', {})
        return domaines.get(domaine, [])

    def get_available_categories(self):
        """Retourne les catégories de compétences disponibles"""
        if not self.is_loaded:
            return []
        return list(self.model_data.get('categories_competences', {}).keys())


# Instance globale (singleton)
_predictor_instance = None

def get_predictor():
    """Retourne l'instance singleton du prédicteur"""
    global _predictor_instance
    if _predictor_instance is None:
        _predictor_instance = GapCompetencePredictor()
    return _predictor_instance