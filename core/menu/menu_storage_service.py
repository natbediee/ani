#!/usr/bin/env python3
"""
Service de gestion des menus sauvegardés.
Permet de sauvegarder, récupérer et modifier les menus générés.
"""

import re
from datetime import datetime
from typing import Dict, List, Optional
from bson import ObjectId
import uuid

from database import get_db, get_collection
from core.search.search_service import recherche_vectorielle


def get_menus_collection():
    """Retourne la collection des menus."""
    return get_db()['menus']


# ============================================================================
# PARSING DU MENU MARKDOWN
# ============================================================================

def parser_menu_markdown(contenu: str, recettes_disponibles: List[Dict] = None) -> Dict:
    """
    Parse le menu markdown pour extraire la structure jour par jour.
    
    Args:
        contenu: Le markdown du menu
        recettes_disponibles: Liste des recettes pour matcher les IDs
    
    Returns:
        Dict avec structure: {
            'jours': [
                {
                    'jour': 'lundi',
                    'repas': [
                        {
                            'type_repas': 'petit_dejeuner',
                            'recette_id': '...' ou None,
                            'titre': '...',
                            'url': '...' ou None,
                            'est_reste': True/False
                        },
                        ...
                    ]
                },
                ...
            ]
        }
    """
    # Créer un index des recettes par titre pour lookup rapide
    recettes_par_titre = {}
    if recettes_disponibles:
        for r in recettes_disponibles:
            titre_lower = r.get('titre', '').lower()
            recettes_par_titre[titre_lower] = str(r.get('_id', ''))
    
    structure = {'jours': []}
    
    jours_semaine = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche']
    
    # Diviser par jour
    for jour in jours_semaine:
        pattern = rf'📅\s*{jour.capitalize()}(.*?)(?=📅|📊|🎯|$)'
        match = re.search(pattern, contenu, re.IGNORECASE | re.DOTALL)
        
        if match:
            section = match.group(1)
            jour_data = {
                'jour': jour,
                'repas': _parser_repas_jour(section, recettes_par_titre)
            }
            structure['jours'].append(jour_data)
    
    return structure


def _parser_repas_jour(section: str, recettes_par_titre: Dict) -> List[Dict]:
    """Parse une section de jour pour extraire tous les repas."""
    repas = []
    
    # Pattern pour extraire les liens markdown [titre](url)
    link_pattern = r'\[([^\]]+)\]\(([^)]+)\)'
    
    # Petit-déjeuner
    pdej_match = re.search(r'Petit-déjeuner[^:]*:\s*(.+?)(?=\n|Pourquoi)', section, re.IGNORECASE)
    if pdej_match:
        texte = pdej_match.group(1)
        repas.append(_extraire_recette_info(texte, 'petit_dejeuner', recettes_par_titre))
    
    # Déjeuner et Dîner
    for repas_nom, repas_prefix in [('dejeuner', 'Déjeuner'), ('diner', 'Dîner')]:
        repas_match = re.search(rf'{repas_prefix}(.*?)(?=🌙|---|$)', section, re.IGNORECASE | re.DOTALL)
        if repas_match:
            repas_section = repas_match.group(1)
            
            # Entrée
            entree_match = re.search(r'Entrée[^:]*:\s*(.+?)(?=\n|Plat|$)', repas_section, re.IGNORECASE)
            if entree_match:
                repas.append(_extraire_recette_info(entree_match.group(1), f'{repas_nom}_entree', recettes_par_titre))
            
            # Plat (peut avoir plusieurs éléments: plat + accompagnement + sauce)
            plat_match = re.search(r'Plat[^:]*:\s*(.+?)(?=\n|Dessert|$)', repas_section, re.IGNORECASE)
            if plat_match:
                plat_texte = plat_match.group(1)
                # Extraire tous les liens du plat
                liens = re.findall(link_pattern, plat_texte)
                if liens:
                    for i, (titre, url) in enumerate(liens):
                        type_r = f'{repas_nom}_plat' if i == 0 else f'{repas_nom}_accompagnement'
                        repas.append(_extraire_recette_info(f'[{titre}]({url})', type_r, recettes_par_titre))
                else:
                    repas.append(_extraire_recette_info(plat_texte, f'{repas_nom}_plat', recettes_par_titre))
            
            # Dessert
            dessert_match = re.search(r'Dessert[^:]*:\s*(.+?)(?=\n|Explication|$)', repas_section, re.IGNORECASE)
            if dessert_match:
                repas.append(_extraire_recette_info(dessert_match.group(1), f'{repas_nom}_dessert', recettes_par_titre))
    
    return repas


def _extraire_recette_info(texte: str, type_repas: str, recettes_par_titre: Dict) -> Dict:
    """
    Extrait les infos d'une recette depuis le texte.
    Gère les liens markdown, les restes, et les alternatives (fruit de saison, etc.)
    """
    texte = texte.strip()
    
    # Détecter si c'est des restes
    est_reste = any(mot in texte.lower() for mot in ['reste', 'restes'])
    
    # Pattern pour lien markdown
    link_match = re.search(r'\[([^\]]+)\]\(([^)]+)\)', texte)
    
    if link_match:
        titre = link_match.group(1).strip()
        url = link_match.group(2).strip()
    else:
        # Pas de lien - extraire le titre brut (nettoyer les parenthèses de temps/IG)
        titre = re.sub(r'\([^)]*\)', '', texte).strip()
        url = None
    
    # Chercher l'ID de la recette dans la base
    recette_id = None
    titre_lower = titre.lower()
    
    # Liste des "faux positifs" - termes génériques qui ne sont pas des recettes
    termes_generiques = [
        'fruit de saison', 'fruit', 'fruits',
        'orange', 'pomme', 'poire', 'banane', 'kiwi', 'clémentine', 'mandarine',
        'compote', 'optionnel', 'quelques noix', 'noix',
        'salade verte', 'crudités'
    ]
    
    # Si c'est un terme générique court, ne pas chercher de recette_id
    is_generique = any(terme in titre_lower for terme in termes_generiques)
    titre_court = len(titre) < 20 and url is None  # Titre court sans lien = probablement générique
    
    if is_generique or (titre_court and not link_match):
        # Pas de recette_id pour les termes génériques
        recette_id = None
    else:
        # Recherche exacte d'abord
        if titre_lower in recettes_par_titre:
            recette_id = recettes_par_titre[titre_lower]
        else:
            # Recherche partielle SEULEMENT pour les "restes"
            # Ex: "Restes du Curry de poulet" doit matcher "Curry de poulet"
            if est_reste:
                # Extraire le nom de la recette originale
                titre_sans_reste = re.sub(r'^restes?\s+(du|de la|des|de l\'|de)\s*', '', titre_lower, flags=re.IGNORECASE)
                
                for titre_base, id_base in recettes_par_titre.items():
                    # Le titre de base doit être contenu dans le titre sans "restes"
                    # OU le titre sans restes doit être contenu dans le titre de base
                    if titre_base in titre_sans_reste or titre_sans_reste in titre_base:
                        # Vérifier que c'est un match significatif (pas juste 1 mot)
                        mots_communs = set(titre_base.split()) & set(titre_sans_reste.split())
                        if len(mots_communs) >= 2 or len(titre_base.split()) <= 2:
                            recette_id = id_base
                            break
    
    return {
        'type_repas': type_repas,
        'recette_id': recette_id,  # None si pas dans la base (ex: "Orange", "Fruit de saison")
        'titre': titre,
        'url': url,
        'est_reste': est_reste
    }


def extraire_recettes_ids_du_menu(structure: Dict) -> List[str]:
    """
    Extrait les IDs uniques des recettes utilisées dans le menu.
    
    Args:
        structure: Structure parsée du menu
    
    Returns:
        Liste des IDs de recettes (sans doublons)
    """
    ids = set()
    
    for jour_data in structure.get('jours', []):
        for repas in jour_data.get('repas', []):
            recette_id = repas.get('recette_id')
            if recette_id:
                ids.add(recette_id)
    
    return list(ids)


# ============================================================================
# SAUVEGARDE ET RÉCUPÉRATION
# ============================================================================

def sauvegarder_menu(
    menu_contenu: str,
    recettes: List[Dict],
    contexte: Dict,
    user_id: str = "default",
    profile: str = "hashimoto_modere"
) -> str:
    """
    Sauvegarde un menu généré dans MongoDB.
    
    Structure optimisée :
    - contenu: le markdown complet (pour affichage et génération PDF)
    - structure: le menu parsé jour par jour (pour modifications ciblées)
    - recettes_ids: liste des IDs uniquement (pas de duplication de données)
    
    Args:
        menu_contenu: Le texte markdown du menu généré par le LLM
        recettes: Liste des recettes qui étaient disponibles pour le LLM
        contexte: Contexte de génération (mode, personnes, exclusions, etc.)
        user_id: Identifiant utilisateur
        profile: Profil nutritionnel utilisé
    
    Returns:
        L'ID du menu sauvegardé
    """
    collection = get_menus_collection()
    
    # Parser le menu pour extraire la structure jour par jour
    # Passer les recettes pour matcher les IDs
    structure = parser_menu_markdown(menu_contenu, recettes)
    
    # Extraire uniquement les IDs des recettes utilisées
    recettes_ids = extraire_recettes_ids_du_menu(structure)
    
    # Générer un titre pour le menu
    mode = contexte.get('mode', 'batch_leger')
    nb_personnes = contexte.get('personnes', 2)
    mode_titre = {
        'batch_cooking': 'Batch Cooking',
        'batch_leger': 'Batch Léger', 
        'au_fil_eau': 'Au Fil de l\'Eau'
    }.get(mode, mode)
    titre_menu = f"Menu {mode_titre} - {nb_personnes} pers. - {datetime.now().strftime('%d/%m/%Y')}"
    
    menu_doc = {
        'menu_id': str(uuid.uuid4())[:8],
        'titre': titre_menu,  # Titre pour faciliter les analyses
        'user_id': user_id,
        'profile': profile,
        'contenu': menu_contenu,  # Markdown complet pour affichage/PDF
        'structure': structure,    # Structure parsée pour modifications
        'recettes_ids': recettes_ids,  # Juste les IDs, pas de duplication
        'contexte': contexte,
        'created_at': datetime.now(),
        'updated_at': datetime.now(),
        'historique_modifications': []
    }
    
    collection.insert_one(menu_doc)
    print(f"✅ Menu sauvegardé [id={menu_doc['menu_id']}] - {len(recettes_ids)} recettes identifiées")
    
    return menu_doc['menu_id']


def recuperer_menu(menu_id: str, user_id: str = "default") -> Optional[Dict]:
    """
    Récupère un menu sauvegardé par son ID.
    
    Args:
        menu_id: ID court du menu (8 caractères)
        user_id: Identifiant utilisateur
    
    Returns:
        Le document menu ou None
    """
    collection = get_menus_collection()
    return collection.find_one({'menu_id': menu_id, 'user_id': user_id})


def lister_menus(user_id: str = "default", limit: int = 10) -> List[Dict]:
    """
    Liste les menus d'un utilisateur (les plus récents d'abord).
    
    Args:
        user_id: Identifiant utilisateur
        limit: Nombre maximum de menus à retourner
    
    Returns:
        Liste des menus (sans le contenu complet pour performance)
    """
    collection = get_menus_collection()
    
    menus = collection.find(
        {'user_id': user_id},
        {'contenu': 0}  # Exclure le gros champ markdown
    ).sort('created_at', -1).limit(limit)
    
    return list(menus)


def supprimer_menu(menu_id: str, user_id: str = "default") -> bool:
    """Supprime un menu."""
    collection = get_menus_collection()
    result = collection.delete_one({'menu_id': menu_id, 'user_id': user_id})
    return result.deleted_count > 0


# ============================================================================
# RÉCUPÉRATION DES DÉTAILS RECETTES DEPUIS MONGODB
# ============================================================================

def get_recettes_details(recettes_ids: List[str]) -> List[Dict]:
    """
    Récupère les détails complets des recettes depuis MongoDB.
    
    Args:
        recettes_ids: Liste des IDs de recettes
    
    Returns:
        Liste des recettes avec tous leurs détails
    """
    collection = get_collection()
    
    # Convertir les IDs string en ObjectId
    object_ids = [ObjectId(id_) for id_ in recettes_ids if ObjectId.is_valid(id_)]
    
    if not object_ids:
        return []
    
    # Récupérer les recettes (sans embedding pour alléger)
    recettes = list(collection.find(
        {'_id': {'$in': object_ids}},
        {'embedding': 0}  # Exclure l'embedding volumineux
    ))
    
    return recettes


def get_recette_par_titre(titre: str) -> Optional[Dict]:
    """
    Récupère une recette par son titre (recherche flexible).
    
    Args:
        titre: Titre de la recette (peut être partiel)
    
    Returns:
        La recette trouvée ou None
    """
    collection = get_collection()
    
    # Recherche insensible à la casse
    recette = collection.find_one(
        {'titre': {'$regex': titre, '$options': 'i'}},
        {'embedding': 0}
    )
    
    return recette


def get_menu_avec_details(menu_id: str, user_id: str = "default") -> Optional[Dict]:
    """
    Récupère un menu avec les détails complets des recettes.
    
    Cette fonction est utile pour générer un PDF ou afficher les détails complets.
    
    Args:
        menu_id: ID du menu
        user_id: Identifiant utilisateur
    
    Returns:
        Le menu avec les recettes détaillées
    """
    menu = recuperer_menu(menu_id, user_id)
    if not menu:
        return None
    
    # Récupérer les détails des recettes
    recettes_details = get_recettes_details(menu.get('recettes_ids', []))
    
    # Créer un dict pour lookup rapide par titre
    recettes_par_titre = {r['titre'].lower(): r for r in recettes_details}
    
    # Enrichir la structure avec les détails
    menu['recettes_details'] = recettes_details
    menu['recettes_par_titre'] = recettes_par_titre
    
    return menu


# ============================================================================
# REMPLACEMENT DE RECETTE
# ============================================================================

def trouver_recette_dans_structure(structure: Dict, titre_partiel: str, jour_cible: str = None) -> Optional[Dict]:
    """
    Trouve une recette dans la structure du menu et retourne sa position.
    
    Args:
        structure: Structure parsée du menu (nouveau format avec 'jours')
        titre_partiel: Partie du titre à rechercher
        jour_cible: Jour spécifique pour lever l'ambiguïté (optionnel)
    
    Returns:
        Dict avec {jour, type_repas, index, titre, recette_id, est_reste} ou None
    """
    titre_lower = titre_partiel.lower()
    
    for jour_data in structure.get('jours', []):
        jour = jour_data.get('jour', '')
        
        # Si jour_cible spécifié, filtrer
        if jour_cible and jour.lower() != jour_cible.lower():
            continue
        
        for idx, repas in enumerate(jour_data.get('repas', [])):
            titre_repas = repas.get('titre', '').lower()
            if titre_lower in titre_repas:
                return {
                    'jour': jour,
                    'type_repas': repas.get('type_repas'),
                    'index': idx,
                    'titre': repas.get('titre'),
                    'recette_id': repas.get('recette_id'),
                    'url': repas.get('url'),
                    'est_reste': repas.get('est_reste', False)
                }
    
    return None


def trouver_remplacement(
    recette_a_remplacer: Dict,
    recettes_exclues: List[str],
    contexte: Dict,
    profile: str = "hashimoto_modere",
    raison: str = None
) -> Optional[Dict]:
    """
    Trouve une recette de remplacement adaptée.
    
    Args:
        recette_a_remplacer: Info sur la recette (doit avoir 'titre' au minimum)
        recettes_exclues: Liste des IDs ou titres de recettes à exclure
        contexte: Contexte du menu (mode, personnes, exclusions)
        profile: Profil nutritionnel
        raison: Raison du remplacement (optionnel)
    
    Returns:
        Une recette de remplacement complète depuis MongoDB ou None
    """
    collection = get_collection()
    
    # Trouver la recette originale dans MongoDB pour avoir son type_repas
    titre_original = recette_a_remplacer.get('titre', '')
    recette_originale = collection.find_one(
        {'titre': {'$regex': titre_original, '$options': 'i'}},
        {'embedding': 0}
    )
    
    type_repas = recette_originale.get('type_repas', 'plat_principal') if recette_originale else 'plat_principal'
    
    # Construire les filtres de base
    filtres = {'type_repas': type_repas}
    
    # Exclure les recettes du menu (par ID ou par titre)
    exclusions_ids = [ObjectId(id_) for id_ in recettes_exclues if ObjectId.is_valid(id_)]
    if exclusions_ids:
        filtres['_id'] = {'$nin': exclusions_ids}
    
    # Filtrer par score Hashimoto selon le profil
    if profile != 'open_bar':
        filtres['score_hashimoto'] = {'$gte': 4}
    
    # Appliquer les exclusions alimentaires du contexte
    exclusions = contexte.get('exclusions', '')
    if exclusions and exclusions.lower() != 'aucune':
        exclusions_list = [e.strip() for e in exclusions.split(',')]
        filtres['ingredients.nom'] = {'$nin': exclusions_list}
    
    # Chercher les recettes candidates
    candidates = list(collection.find(filtres, {'embedding': 0}).limit(20))
    
    if not candidates:
        # Fallback: recherche sémantique
        query = f"recette {type_repas} alternative"
        if raison:
            query += f" sans {raison}"
        candidates = recherche_vectorielle(query, limit=10)
        candidates = [c for c in candidates if str(c['_id']) not in recettes_exclues]
    
    if not candidates:
        return None
    
    # Trier par score Hashimoto (meilleur d'abord)
    candidates.sort(key=lambda x: x.get('score_hashimoto', 0), reverse=True)
    
    return candidates[0]


def remplacer_recette_dans_menu(
    menu_id: str,
    titre_recette: str,
    jour: str = None,
    repas: str = None,
    user_id: str = "default",
    raison: str = None
) -> Dict:
    """
    Remplace une recette dans un menu sauvegardé.
    
    Args:
        menu_id: ID du menu
        titre_recette: Titre (partiel) de la recette à remplacer
        jour: Jour spécifique (optionnel, pour lever l'ambiguïté)
        repas: Repas spécifique (optionnel)
        user_id: Identifiant utilisateur
        raison: Raison du remplacement
    
    Returns:
        Dict avec 'success', 'nouvelle_recette', 'message', 'position'
    """
    collection = get_menus_collection()
    
    # Récupérer le menu
    menu = collection.find_one({'menu_id': menu_id, 'user_id': user_id})
    if not menu:
        return {'success': False, 'message': f"Menu {menu_id} non trouvé"}
    
    structure = menu.get('structure', {})
    
    # Trouver la recette dans la structure
    position = trouver_recette_dans_structure(structure, titre_recette, jour)
    
    if not position:
        # Lister les recettes du menu pour aider l'utilisateur
        return {
            'success': False,
            'message': f"Recette '{titre_recette}' non trouvée dans ce menu",
            'recettes_disponibles': _lister_titres_menu(structure)
        }
    
    # Trouver un remplacement
    nouvelle_recette = trouver_remplacement(
        recette_a_remplacer={'titre': position['titre']},
        recettes_exclues=menu.get('recettes_ids', []),
        contexte=menu.get('contexte', {}),
        profile=menu.get('profile', 'hashimoto_modere'),
        raison=raison
    )
    
    if not nouvelle_recette:
        return {
            'success': False,
            'message': f"Aucun remplacement trouvé pour {position['titre']}"
        }
    
    # Mettre à jour la structure
    jour_key = position['jour']
    type_repas = position['type_repas']
    idx = position['index']
    
    nouvelle_id = str(nouvelle_recette['_id'])
    nouvelle_url = nouvelle_recette.get('url') or nouvelle_recette.get('source_url') or ''
    nouveau_titre = nouvelle_recette.get('titre', '')
    
    # Trouver et mettre à jour l'élément dans la structure
    for jour_data in structure.get('jours', []):
        if jour_data.get('jour') == jour_key:
            if idx < len(jour_data.get('repas', [])):
                jour_data['repas'][idx] = {
                    'type_repas': type_repas,
                    'recette_id': nouvelle_id,
                    'titre': nouveau_titre,
                    'url': nouvelle_url,
                    'est_reste': False
                }
            break
    
    # Mettre à jour les IDs
    recettes_ids = menu.get('recettes_ids', [])
    if nouvelle_id not in recettes_ids:
        recettes_ids.append(nouvelle_id)
    
    # Mettre à jour le contenu markdown (remplacer le titre)
    nouveau_contenu = menu.get('contenu', '')
    ancien_titre = position['titre']
    
    # Remplacer dans le markdown
    if nouvelle_url:
        nouveau_contenu = re.sub(
            rf'\[{re.escape(ancien_titre)}\]\([^)]*\)',
            f'[{nouveau_titre}]({nouvelle_url})',
            nouveau_contenu,
            count=1
        )
    else:
        nouveau_contenu = nouveau_contenu.replace(ancien_titre, nouveau_titre, 1)
    
    # Ajouter à l'historique
    modification = {
        'timestamp': datetime.now(),
        'action': 'remplacement',
        'jour': jour_key,
        'type_repas': type_repas,
        'ancienne_recette': ancien_titre,
        'nouvelle_recette': nouveau_titre,
        'raison': raison
    }
    
    # Update MongoDB
    collection.update_one(
        {'menu_id': menu_id, 'user_id': user_id},
        {
            '$set': {
                'structure': structure,
                'contenu': nouveau_contenu,
                'recettes_ids': recettes_ids,
                'updated_at': datetime.now()
            },
            '$push': {
                'historique_modifications': modification
            }
        }
    )
    
    print(f"✅ Remplacement: {ancien_titre} → {nouveau_titre} ({jour_key}, {type_repas})")
    
    return {
        'success': True,
        'position': {
            'jour': jour_key,
            'type_repas': type_repas
        },
        'ancienne_recette': ancien_titre,
        'nouvelle_recette': {
            'titre': nouveau_titre,
            'score_hashimoto': nouvelle_recette.get('score_hashimoto', 0),
            'temps_total': nouvelle_recette.get('temps_total', 0),
            'type_repas': nouvelle_recette.get('type_repas', ''),
            'url': nouvelle_url
        },
        'message': f"✅ **{jour_key.capitalize()}** : Remplacé **{ancien_titre}** par **{nouveau_titre}**"
    }


def remplacer_recette_par_titre(
    menu_id: str,
    titre_a_remplacer: str,
    titre_nouvelle_recette: str,
    user_id: str = "default",
    jour: str = None
) -> Dict:
    """
    Remplace une recette par une autre recette spécifique (nommée par l'utilisateur).
    
    Cas d'usage: "remplace la bisque de crevettes par le velouté de potimarron"
    
    Args:
        menu_id: ID du menu
        titre_a_remplacer: Titre (partiel) de la recette à remplacer
        titre_nouvelle_recette: Titre (partiel) de la recette de remplacement
        user_id: Identifiant utilisateur
        jour: Jour spécifique (optionnel)
    
    Returns:
        Dict avec 'success', 'message', et détails du remplacement
    """
    collection = get_menus_collection()
    recettes_collection = get_collection()  # Collection principale des recettes
    
    # Récupérer le menu
    menu = collection.find_one({'menu_id': menu_id, 'user_id': user_id})
    if not menu:
        return {'success': False, 'message': f"Menu {menu_id} non trouvé"}
    
    structure = menu.get('structure', {})
    
    # Trouver la position de la recette à remplacer
    position = trouver_recette_dans_structure(structure, titre_a_remplacer, jour)
    
    if not position:
        return {
            'success': False,
            'message': f"Recette '{titre_a_remplacer}' non trouvée dans le menu",
            'recettes_disponibles': _lister_titres_menu(structure)
        }
    
    # Chercher la nouvelle recette dans la base
    titre_lower = titre_nouvelle_recette.lower()
    nouvelle_recette = recettes_collection.find_one({
        '$or': [
            {'titre': {'$regex': titre_lower, '$options': 'i'}},
            {'titre_lower': {'$regex': titre_lower, '$options': 'i'}}
        ]
    }, {'embedding': 0})
    
    # Si pas trouvé, chercher dans les recettes du menu (peut-être déjà utilisée)
    if not nouvelle_recette:
        for jour_data in structure.get('jours', []):
            for repas in jour_data.get('repas', []):
                if titre_lower in repas.get('titre', '').lower():
                    # La recette existe déjà dans le menu, utiliser ses infos
                    nouvelle_recette = {
                        '_id': repas.get('recette_id'),
                        'titre': repas.get('titre'),
                        'url': repas.get('url')
                    }
                    break
            if nouvelle_recette:
                break
    
    if not nouvelle_recette:
        # Recherche sémantique en fallback
        from core.search.search_service import recherche_vectorielle
        resultats = recherche_vectorielle(titre_nouvelle_recette, limit=5)
        if resultats:
            # Prendre le premier résultat pertinent
            for r in resultats:
                if titre_lower in r.get('titre', '').lower():
                    nouvelle_recette = r
                    break
            if not nouvelle_recette:
                nouvelle_recette = resultats[0]  # Premier résultat par défaut
    
    if not nouvelle_recette:
        return {
            'success': False,
            'message': f"Recette '{titre_nouvelle_recette}' non trouvée dans la base de données"
        }
    
    # Mettre à jour la structure
    jour_key = position['jour']
    type_repas = position['type_repas']
    idx = position['index']
    
    nouvelle_id = str(nouvelle_recette.get('_id')) if nouvelle_recette.get('_id') else None
    nouvelle_url = nouvelle_recette.get('url') or nouvelle_recette.get('source_url') or ''
    nouveau_titre = nouvelle_recette.get('titre', titre_nouvelle_recette)
    ancien_titre = position['titre']
    
    # Mettre à jour dans la structure
    for jour_data in structure.get('jours', []):
        if jour_data.get('jour') == jour_key:
            if idx < len(jour_data.get('repas', [])):
                jour_data['repas'][idx] = {
                    'type_repas': type_repas,
                    'recette_id': nouvelle_id,
                    'titre': nouveau_titre,
                    'url': nouvelle_url,
                    'est_reste': False
                }
            break
    
    # Mettre à jour les IDs
    recettes_ids = menu.get('recettes_ids', [])
    if nouvelle_id and nouvelle_id not in recettes_ids:
        recettes_ids.append(nouvelle_id)
    
    # Mettre à jour le contenu markdown
    nouveau_contenu = menu.get('contenu', '')
    
    # Pattern pour remplacer le lien ou le texte
    if nouvelle_url:
        # Remplacer le lien existant ou le texte par un nouveau lien
        pattern_lien = rf'\[{re.escape(ancien_titre)}\]\([^)]*\)'
        if re.search(pattern_lien, nouveau_contenu):
            nouveau_contenu = re.sub(
                pattern_lien,
                f'[{nouveau_titre}]({nouvelle_url})',
                nouveau_contenu,
                count=1
            )
        else:
            nouveau_contenu = nouveau_contenu.replace(ancien_titre, f'[{nouveau_titre}]({nouvelle_url})', 1)
    else:
        nouveau_contenu = nouveau_contenu.replace(ancien_titre, nouveau_titre, 1)
    
    # Ajouter à l'historique
    modification = {
        'timestamp': datetime.now(),
        'action': 'remplacement_specifique',
        'jour': jour_key,
        'type_repas': type_repas,
        'ancienne_recette': ancien_titre,
        'nouvelle_recette': nouveau_titre,
        'demande_utilisateur': f"Remplacer {titre_a_remplacer} par {titre_nouvelle_recette}"
    }
    
    # Update MongoDB
    collection.update_one(
        {'menu_id': menu_id, 'user_id': user_id},
        {
            '$set': {
                'structure': structure,
                'contenu': nouveau_contenu,
                'recettes_ids': recettes_ids,
                'updated_at': datetime.now()
            },
            '$push': {
                'historique_modifications': modification
            }
        }
    )
    
    print(f"✅ Remplacement spécifique: {ancien_titre} → {nouveau_titre} ({jour_key}, {type_repas})")
    
    return {
        'success': True,
        'position': {
            'jour': jour_key,
            'type_repas': type_repas
        },
        'ancienne_recette': ancien_titre,
        'nouvelle_recette': nouveau_titre,
        'url': nouvelle_url,
        'message': f"✅ **{jour_key.capitalize()}** : J'ai remplacé **{ancien_titre}** par **[{nouveau_titre}]({nouvelle_url})**"
    }


def _lister_titres_menu(structure: Dict) -> List[Dict]:
    """
    Liste tous les éléments d'un menu avec leur position.
    
    Returns:
        Liste de dicts avec jour, type_repas, titre, recette_id, est_reste
    """
    items = []
    
    for jour_data in structure.get('jours', []):
        jour = jour_data.get('jour', '')
        for repas in jour_data.get('repas', []):
            items.append({
                'jour': jour.capitalize(),
                'type_repas': repas.get('type_repas', ''),
                'titre': repas.get('titre', ''),
                'recette_id': repas.get('recette_id'),  # None si pas dans la base
                'est_reste': repas.get('est_reste', False)
            })
    
    return items


# ============================================================================
# RECHERCHE DE RECETTES DANS UN MENU
# ============================================================================

def trouver_recette_par_titre(menu_id: str, titre_partiel: str, user_id: str = "default") -> Optional[Dict]:
    """
    Trouve une recette dans un menu par son titre et retourne sa position + détails.
    
    Args:
        menu_id: ID du menu
        titre_partiel: Partie du titre à rechercher
        user_id: Identifiant utilisateur
    
    Returns:
        Dict avec position (jour, repas, element) et détails de la recette
    """
    menu = recuperer_menu(menu_id, user_id)
    if not menu:
        return None
    
    structure = menu.get('structure', {})
    position = trouver_recette_dans_structure(structure, titre_partiel)
    
    if not position:
        return None
    
    # Récupérer les détails complets depuis MongoDB
    recette_details = get_recette_par_titre(position['titre'])
    
    return {
        'position': position,
        'details': recette_details
    }


def lister_recettes_menu(menu_id: str, user_id: str = "default") -> List[Dict]:
    """
    Liste toutes les recettes d'un menu avec leur position.
    
    Args:
        menu_id: ID du menu
        user_id: Identifiant utilisateur
    
    Returns:
        Liste des recettes avec position et titre
    """
    menu = recuperer_menu(menu_id, user_id)
    if not menu:
        return []
    
    structure = menu.get('structure', {})
    return _lister_titres_menu(structure)


def lister_recettes_menu_details(menu_id: str, user_id: str = "default") -> List[Dict]:
    """
    Liste toutes les recettes d'un menu avec leurs détails complets.
    
    Utile pour générer un PDF récapitulatif.
    
    Args:
        menu_id: ID du menu
        user_id: Identifiant utilisateur
    
    Returns:
        Liste des recettes avec détails complets depuis MongoDB
    """
    menu = get_menu_avec_details(menu_id, user_id)
    if not menu:
        return []
    
    return menu.get('recettes_details', [])


# ============================================================================
# MISE À JOUR DU CONTENU
# ============================================================================

def mettre_a_jour_contenu_menu(menu_id: str, nouveau_contenu: str, user_id: str = "default") -> bool:
    """
    Met à jour le contenu textuel d'un menu (après régénération).
    
    Args:
        menu_id: ID du menu
        nouveau_contenu: Nouveau contenu markdown
        user_id: Identifiant utilisateur
    
    Returns:
        True si succès, False sinon
    """
    collection = get_menus_collection()
    
    result = collection.update_one(
        {'menu_id': menu_id, 'user_id': user_id},
        {
            '$set': {
                'contenu': nouveau_contenu,
                'updated_at': datetime.now()
            }
        }
    )
    
    return result.modified_count > 0
