#!/usr/bin/env python3
"""Service de recherche de recettes."""

from typing import Dict, List, Optional
import numpy as np
import re

from database import get_collection
from config import SEARCH_LIMIT_DEFAULT, SEARCH_SEMANTIC_LIMIT


# Modèle d'embeddings (chargement lazy)
embedding_model = None


def get_embedding_model():
    """Charge le modèle d'embeddings de manière lazy."""
    global embedding_model
    if embedding_model is None:
        print("Chargement du modèle d'embeddings...")
        from sentence_transformers import SentenceTransformer
        embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        print("Modèle chargé")
    return embedding_model


def generer_embedding(texte: str) -> Optional[List[float]]:
    """Génère un embedding avec Sentence-Transformers."""
    try:
        model = get_embedding_model()
        embedding = model.encode(texte, convert_to_numpy=True)
        return embedding.tolist()
    except Exception as e:
        print(f"Erreur embedding: {e}")
        return None


def recherche_vectorielle(query: str, limit: int = SEARCH_SEMANTIC_LIMIT, min_similarity: float = 0.3) -> List[Dict]:
    """
    Recherche par similarité sémantique.
    
    Args:
        query: Texte de recherche
        limit: Nombre maximum de résultats
        min_similarity: Seuil de similarité minimum (0.0 à 1.0) - par défaut 0.3 pour filtrer les résultats peu pertinents
    """
    collection = get_collection()
    query_emb = generer_embedding(query)
    if not query_emb:
        return []
    
    # Récupérer toutes les recettes enrichies (plus de limite arbitraire)
    recettes = list(collection.find(
        {'embedding': {'$exists': True, '$ne': None}, 'needs_enrichment': False}
    ))
    
    if not recettes:
        return []
    
    query_vec = np.array(query_emb)
    similarities = []
    
    for r in recettes:
        if r.get('embedding'):
            r_vec = np.array(r['embedding'])
            sim = np.dot(query_vec, r_vec) / (np.linalg.norm(query_vec) * np.linalg.norm(r_vec))
            # Ne garder que les résultats au-dessus du seuil de similarité
            if sim >= min_similarity:
                similarities.append((r, sim))
    
    similarities.sort(key=lambda x: x[1], reverse=True)
    return [s[0] for s in similarities[:limit]]


def recherche_filtres(filtres: Dict, limit: int = SEARCH_LIMIT_DEFAULT) -> List[Dict]:
    """Recherche avec filtres MongoDB."""
    collection = get_collection()
    query = {}
    
    if filtres.get('ig'):
        query['ig'] = filtres['ig']
    if filtres.get('hashimoto_min'):
        query['score_hashimoto'] = {'$gte': filtres['hashimoto_min']}
    if filtres.get('temps_max'):
        query['temps_total'] = {'$lte': filtres['temps_max']}
    if filtres.get('batch_friendly'):
        query['batch_friendly'] = True
    if filtres.get('difficulte'):
        query['difficulte'] = filtres['difficulte']
    if filtres.get('type_repas'):
        query['type_repas'] = filtres['type_repas']
    
    # Filtre sur le titre (pour recherches spécifiques comme "gâteau")
    if filtres.get('titre_pattern'):
        query['titre'] = {'$regex': filtres['titre_pattern'], '$options': 'i'}
    
    # Filtre sur le titre pour recherche de recette spécifique
    if filtres.get('titre_recherche'):
        query['titre'] = {'$regex': re.escape(filtres['titre_recherche']), '$options': 'i'}
    
    # Filtre sur l'ingrédient
    if filtres.get('ingredient'):
        # Si on a déjà un filtre sur le titre, chercher l'ingrédient uniquement dans les ingrédients
        if filtres.get('titre_pattern'):
            query['ingredients.nom'] = {'$regex': filtres['ingredient'], '$options': 'i'}
        else:
            # Sinon, chercher dans les ingrédients ET dans le titre
            query['$or'] = [
                {'ingredients.nom': {'$regex': filtres['ingredient'], '$options': 'i'}},
                {'titre': {'$regex': filtres['ingredient'], '$options': 'i'}}
            ]
    
    return list(collection.find(query).limit(limit))


def _escape_mongodb_regex(text: str) -> str:
    """Échappe les caractères spéciaux pour une regex MongoDB."""
    # Caractères spéciaux dans les regex MongoDB
    special_chars = r'.^$*+?{}[]()|\\'
    escaped = ""
    for char in text:
        if char in special_chars:
            escaped += "\\" + char
        else:
            escaped += char
    return escaped


def rechercher_recettes(intention: Dict, question: str) -> List[Dict]:
    """Recherche des recettes selon l'intention."""
    recettes = []
    
    # Pour une recherche de recette spécifique par titre
    if intention.get('filtres', {}).get('titre_recherche'):
        collection = get_collection()
        titre = intention['filtres']['titre_recherche']
        
        # Normaliser les apostrophes et caractères spéciaux
        # Remplacer apostrophes typographiques par apostrophe standard
        titre_normalise = titre.replace('\u2019', "'").replace('"', '"').replace('"', '"')
        
        # 1. Essayer d'abord une recherche exacte (insensible à la casse et aux apostrophes)
        # Échapper les caractères spéciaux de regex
        titre_escaped = _escape_mongodb_regex(titre_normalise)
        # Accepter les deux types d'apostrophes
        titre_pattern = titre_escaped.replace("'", "[''\u2019]")
        
        recette_exacte = collection.find_one({'titre': {'$regex': f'^{titre_pattern}$', '$options': 'i'}})
        if recette_exacte:
            return [recette_exacte]
        
        # 2. Recherche partielle avec le titre (insensible aux apostrophes)
        recettes_partielles = list(collection.find(
            {'titre': {'$regex': titre_pattern, '$options': 'i'}}
        ).limit(10))
        if recettes_partielles:
            return recettes_partielles
        
        # 3. Si aucun résultat, continuer avec recherche sémantique
    
    # Pour un menu, récupérer des recettes variées
    if intention['intention'] == 'menu_semaine' or "journée" in question.lower() or "jour" in question.lower():
        types_repas = ['petit_dejeuner', 'entree', 'plat_principal', 'dessert']
        for type_repas in types_repas:
            filtres_type = {**intention.get('filtres', {}), 'type_repas': type_repas}
            filtres_type = {k: v for k, v in filtres_type.items() if v is not None}
            recettes_type = recherche_filtres(filtres_type, limit=5)
            recettes.extend(recettes_type)
    
    # Filtres MongoDB si présents
    filtres_actifs = {k: v for k, v in intention.get('filtres', {}).items() if v is not None}
    if filtres_actifs and not recettes:
        recettes = recherche_filtres(filtres_actifs, limit=intention.get('nombre_resultats', 10))
    
    # Recherche sémantique si pas assez de résultats
    if len(recettes) < intention.get('nombre_resultats', 5):
        mots_cles = intention.get('mots_cles', [question])
        query_semantique = " ".join(mots_cles) if mots_cles else question
        recettes_sem = recherche_vectorielle(query_semantique, limit=SEARCH_SEMANTIC_LIMIT)
        
        ids_existants = {str(r['_id']) for r in recettes}
        for r in recettes_sem:
            if str(r['_id']) not in ids_existants:
                recettes.append(r)
    
    return recettes
