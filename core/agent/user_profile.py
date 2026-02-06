#!/usr/bin/env python3
"""
Gestion des profils utilisateurs pour ANI.
Permet de personnaliser les recommandations selon les besoins individuels.
"""

from typing import Dict, List, Optional, Tuple
from datetime import datetime
from database import get_collection


# ============================================================================
# PROFILS PAR DÉFAUT
# ============================================================================

PROFIL_HASHIMOTO_STRICT = {
    'nom': 'Hashimoto Strict',
    'description': 'Profil strict pour thyroïdite de Hashimoto',
    'contraintes': {
        'ig_acceptes': ['bas'],  # Seulement IG bas
        'score_hashimoto_min': 8,
        'ingredients_interdits': [
            'lait de vache', 'crème fraîche', 'fromage', 'yaourt au lait de vache',
            'soja', 'tofu', 'tempeh', 'edamame',
            'brocoli cru', 'chou cru', 'chou-fleur cru'
        ],
        'ingredients_favorises': [
            'saumon', 'sardines', 'maquereau',  # Oméga-3
            'légumes verts cuits', 'patate douce', 'quinoa',
            'noix du Brésil', 'amandes'  # Sélénium
        ]
    }
}

PROFIL_HASHIMOTO_MODERE = {
    'nom': 'Hashimoto Modéré',
    'description': 'Profil flexible pour Hashimoto',
    'contraintes': {
        'ig_acceptes': ['bas', 'moyen'],  # IG bas et moyen acceptés
        'score_hashimoto_min': 7,
        'ingredients_interdits': [
            'lait de vache', 'fromage',
            'soja', 'tofu',
            'brocoli cru', 'chou cru'
        ],
        'ingredients_favorises': [
            'poissons gras', 'légumes verts', 'patate douce'
        ]
    }
}

PROFIL_HASHIMOTO_SOUPLE = {
    'nom': 'Hashimoto Souple',
    'description': 'Profil souple, focus anti-inflammatoire',
    'contraintes': {
        'ig_acceptes': ['bas', 'moyen', 'élevé'],  # Tous IG acceptés
        'score_hashimoto_min': 6,
        'ingredients_interdits': [
            'lait de vache',  # Minimum vital
            'soja'
        ],
        'ingredients_favorises': [
            'poissons', 'légumes', 'fruits'
        ]
    }
}

PROFIL_OPEN_BAR = {
    'nom': 'Open Bar',
    'description': 'Aucune restriction - Toutes les recettes disponibles',
    'contraintes': {
        'ig_acceptes': ['bas', 'moyen', 'élevé'],  # Tous IG acceptés
        'score_hashimoto_min': 0,  # Pas de minimum
        'ingredients_interdits': [],  # Aucun ingrédient interdit
        'ingredients_favorises': []
    }
}

PROFILS_PREDEFINIS = {
    'hashimoto_strict': PROFIL_HASHIMOTO_STRICT,
    'hashimoto_modere': PROFIL_HASHIMOTO_MODERE,
    'hashimoto_souple': PROFIL_HASHIMOTO_SOUPLE,
    'open_bar': PROFIL_OPEN_BAR
}


# ============================================================================
# GESTION DES PROFILS
# ============================================================================

class UserProfileManager:
    """Gestionnaire de profils utilisateurs."""
    
    def __init__(self):
        self.collection = get_collection()
        # Collection séparée pour les profils utilisateurs
        self.profiles_collection = self.collection.database['user_profiles']
    
    def creer_profil(self, user_id: str, profil_type: str = 'hashimoto_modere', **kwargs) -> Dict:
        """
        Crée un profil utilisateur.
        
        Args:
            user_id: Identifiant unique de l'utilisateur
            profil_type: Type de profil prédéfini
            **kwargs: Personnalisations additionnelles
        
        Returns:
            Profil créé
        """
        # Partir d'un profil prédéfini
        if profil_type in PROFILS_PREDEFINIS:
            profil_base = PROFILS_PREDEFINIS[profil_type].copy()
        else:
            profil_base = PROFIL_HASHIMOTO_MODERE.copy()
        
        # Créer le profil utilisateur
        profil = {
            'user_id': user_id,
            'profil_type': profil_type,
            'nom': profil_base['nom'],
            'description': profil_base['description'],
            'contraintes': profil_base['contraintes'].copy(),
            'preferences': {
                'mode_cuisine_favori': kwargs.get('mode_cuisine', 'batch_leger'),
                'nb_personnes_defaut': kwargs.get('nb_personnes', 2),
                'exclusions_regulieres': kwargs.get('exclusions', []),
                'allergies': kwargs.get('allergies', [])
            },
            'historique': {
                'date_creation': datetime.now().isoformat(),
                'derniere_modification': datetime.now().isoformat(),
                'evolutions': []  # Historique des changements de contraintes
            },
            'statistiques': {
                'menus_generes': 0,
                'recettes_favorites': [],
                'recettes_rejetes': []
            }
        }
        
        # Sauvegarder en base
        self.profiles_collection.replace_one(
            {'user_id': user_id},
            profil,
            upsert=True
        )
        
        return profil
    
    def get_profil(self, user_id: str) -> Optional[Dict]:
        """
        Récupère le profil d'un utilisateur.
        
        Args:
            user_id: Identifiant utilisateur
        
        Returns:
            Profil ou None si inexistant
        """
        return self.profiles_collection.find_one({'user_id': user_id})
    
    def get_or_create_profil(self, user_id: str, profil_type: str = 'hashimoto_modere') -> Dict:
        """Récupère ou crée un profil utilisateur."""
        profil = self.get_profil(user_id)
        if not profil:
            profil = self.creer_profil(user_id, profil_type)
        return profil
    
    def modifier_contraintes(self, user_id: str, nouvelles_contraintes: Dict) -> bool:
        """
        Modifie les contraintes d'un profil.
        
        Args:
            user_id: Identifiant utilisateur
            nouvelles_contraintes: Nouvelles contraintes à appliquer
        
        Returns:
            True si modification réussie
        """
        profil = self.get_profil(user_id)
        if not profil:
            return False
        
        # Enregistrer l'évolution dans l'historique
        evolution = {
            'date': datetime.now().isoformat(),
            'anciennes_contraintes': profil['contraintes'].copy(),
            'nouvelles_contraintes': nouvelles_contraintes.copy()
        }
        
        # Mettre à jour
        self.profiles_collection.update_one(
            {'user_id': user_id},
            {
                '$set': {
                    'contraintes': nouvelles_contraintes,
                    'historique.derniere_modification': datetime.now().isoformat()
                },
                '$push': {
                    'historique.evolutions': evolution
                }
            }
        )
        
        return True
    
    def assouplir_ig(self, user_id: str) -> bool:
        """
        Assouplit les contraintes IG (bas → bas+moyen → tous).
        
        Args:
            user_id: Identifiant utilisateur
        
        Returns:
            True si assouplissement effectué
        """
        profil = self.get_profil(user_id)
        if not profil:
            return False
        
        ig_actuels = profil['contraintes'].get('ig_acceptes', ['bas'])
        
        # Déterminer le prochain niveau
        if set(ig_actuels) == {'bas'}:
            nouveaux_ig = ['bas', 'moyen']
            message = "IG bas → IG bas + moyen"
        elif set(ig_actuels) == {'bas', 'moyen'}:
            nouveaux_ig = ['bas', 'moyen', 'élevé']
            message = "IG bas + moyen → Tous IG"
        else:
            return False  # Déjà au maximum
        
        # Mettre à jour
        nouvelles_contraintes = profil['contraintes'].copy()
        nouvelles_contraintes['ig_acceptes'] = nouveaux_ig
        
        evolution = {
            'date': datetime.now().isoformat(),
            'type': 'assouplissement_ig',
            'message': message,
            'avant': ig_actuels,
            'apres': nouveaux_ig
        }
        
        self.profiles_collection.update_one(
            {'user_id': user_id},
            {
                '$set': {
                    'contraintes.ig_acceptes': nouveaux_ig,
                    'historique.derniere_modification': datetime.now().isoformat()
                },
                '$push': {
                    'historique.evolutions': evolution
                }
            }
        )
        
        print(f"✅ Profil {user_id}: {message}")
        return True
    
    def ajouter_preference(self, user_id: str, cle: str, valeur) -> bool:
        """Ajoute ou modifie une préférence utilisateur."""
        return self.profiles_collection.update_one(
            {'user_id': user_id},
            {'$set': {f'preferences.{cle}': valeur}}
        ).modified_count > 0
    
    def enregistrer_menu_genere(self, user_id: str, menu_id: str, recettes_utilisees: List[str]) -> bool:
        """Enregistre un menu généré dans les statistiques."""
        return self.profiles_collection.update_one(
            {'user_id': user_id},
            {
                '$inc': {'statistiques.menus_generes': 1},
                '$set': {'historique.derniere_utilisation': datetime.now().isoformat()}
            }
        ).modified_count > 0


# ============================================================================
# FONCTIONS UTILITAIRES
# ============================================================================

def get_contraintes_utilisateur(user_id: str) -> Dict:
    """
    Récupère les contraintes d'un utilisateur.
    
    Args:
        user_id: Identifiant utilisateur (peut être "profile_<type>" pour profils prédéfinis)
    
    Returns:
        Contraintes de l'utilisateur ou contraintes par défaut
    """
    # Gestion des profils prédéfinis (format: profile_hashimoto_modere)
    if user_id.startswith('profile_'):
        profile_type = user_id.replace('profile_', '')
        if profile_type in PROFILS_PREDEFINIS:
            return PROFILS_PREDEFINIS[profile_type]['contraintes']
    
    manager = UserProfileManager()
    profil = manager.get_profil(user_id)
    
    if profil:
        return profil['contraintes']
    else:
        # Retourner contraintes par défaut (modéré)
        return PROFIL_HASHIMOTO_MODERE['contraintes']


def profil_accepte_ig(user_id: str, ig: str) -> bool:
    """
    Vérifie si un IG est acceptable pour un utilisateur.
    
    Args:
        user_id: Identifiant utilisateur
        ig: Index glycémique ('bas', 'moyen', 'élevé')
    
    Returns:
        True si IG acceptable
    """
    contraintes = get_contraintes_utilisateur(user_id)
    ig_acceptes = contraintes.get('ig_acceptes', ['bas', 'moyen'])
    return ig.lower() in [i.lower() for i in ig_acceptes]


def profil_accepte_recette(user_id: str, recette: Dict) -> Tuple[bool, List[str]]:
    """
    Vérifie si une recette est acceptable selon le profil utilisateur.
    
    Args:
        user_id: Identifiant utilisateur
        recette: Dictionnaire de la recette
    
    Returns:
        (acceptable, raisons_rejet)
    """
    contraintes = get_contraintes_utilisateur(user_id)
    raisons_rejet = []
    
    # Vérifier score Hashimoto
    score_min = contraintes.get('score_hashimoto_min', 7)
    score_h = recette.get('score_hashimoto', 0)
    if score_h < score_min:
        raisons_rejet.append(f"Score Hashimoto {score_h}/10 < {score_min}/10 requis pour ce profil")
    
    # Vérifier IG selon profil utilisateur
    ig = recette.get('ig', '').lower()
    if not profil_accepte_ig(user_id, ig):
        ig_acceptes = contraintes.get('ig_acceptes', ['bas'])
        raisons_rejet.append(f"IG {ig} non accepté (profil autorise: {', '.join(ig_acceptes)})")
    
    # Vérifier ingrédients interdits
    ingredients_str = str(recette.get('ingredients', [])).lower()
    ingredients_interdits = contraintes.get('ingredients_interdits', [])
    ingredients_problematiques = []
    
    for ingredient in ingredients_interdits:
        if ingredient in ingredients_str:
            ingredients_problematiques.append(ingredient)
    
    if ingredients_problematiques:
        raisons_rejet.append(
            f"Ingrédients interdits pour ce profil: {', '.join(ingredients_problematiques)}"
        )
    
    acceptable = len(raisons_rejet) == 0
    return acceptable, raisons_rejet


# ============================================================================
# TESTS
# ============================================================================

if __name__ == '__main__':
    print("🧪 Tests du système de profils utilisateurs\n")
    
    manager = UserProfileManager()
    
    # Test 1: Créer profil strict
    print("Test 1: Créer profil strict")
    profil1 = manager.creer_profil('user_001', 'hashimoto_strict')
    print(f"  ✅ Profil créé: {profil1['nom']}")
    print(f"  IG acceptés: {profil1['contraintes']['ig_acceptes']}")
    print()
    
    # Test 2: Créer profil modéré
    print("Test 2: Créer profil modéré")
    profil2 = manager.creer_profil('user_002', 'hashimoto_modere')
    print(f"  ✅ Profil créé: {profil2['nom']}")
    print(f"  IG acceptés: {profil2['contraintes']['ig_acceptes']}")
    print()
    
    # Test 3: Assouplir IG
    print("Test 3: Assouplir IG du profil strict")
    manager.assouplir_ig('user_001')
    profil1_maj = manager.get_profil('user_001')
    print(f"  ✅ Nouveaux IG acceptés: {profil1_maj['contraintes']['ig_acceptes']}")
    print()
    
    # Test 4: Tester acceptation recette
    print("Test 4: Tester acceptation recette")
    recette_test = {
        'titre': 'Saumon grillé',
        'score_hashimoto': 9,
        'ig': 'bas',
        'ingredients': ['saumon', 'citron', 'huile d\'olive']
    }
    acceptable, raisons = profil_accepte_recette('user_001', recette_test)
    print(f"  Recette acceptable: {'✅ Oui' if acceptable else '❌ Non'}")
    if raisons:
        print(f"  Raisons: {raisons}")
    print()
    
    # Test 5: Recette IG élevé
    print("Test 5: Recette IG élevé pour profil strict")
    recette_ig_eleve = {
        'titre': 'Gâteau au miel',
        'score_hashimoto': 7,
        'ig': 'élevé',
        'ingredients': ['miel', 'farine', 'oeufs']
    }
    acceptable, raisons = profil_accepte_recette('user_001', recette_ig_eleve)
    print(f"  Recette acceptable: {'✅ Oui' if acceptable else '❌ Non'}")
    if raisons:
        print(f"  Raisons: {raisons}")
    print()
    
    print("✅ Tests terminés")
    print("\n💡 Les profils utilisateurs permettent une personnalisation complète des contraintes!")
