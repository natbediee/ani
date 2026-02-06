#!/usr/bin/env python3
"""
Service de génération de menus.
Simplifié et nettoyé - le LLM génère le menu en texte libre.
"""

import re
import uuid
import datetime
from typing import Dict, List

from core.llm.llm_service import appeler_llm
from core.llm.prompts import get_system_prompt, get_menu_prompt
from config import MENU_RECIPES_PER_TYPE


def parser_contexte_collecte(contexte_str: str) -> Dict:
    """
    Parse le contexte collecté.
    Format attendu: mode=x, personnes=x, exclusions=x, contraintes=x
    """
    result = {
        'mode': 'batch_leger',
        'personnes': 2,
        'exclusions': 'aucune',
        'contraintes': 'aucune'
    }
    
    if not contexte_str:
        return result
    
    contexte_lower = contexte_str.lower()
    
    # Parser le mode
    for mode in ['batch_cooking', 'batch_leger', 'au_fil_eau']:
        if mode in contexte_lower:
            result['mode'] = mode
            break
    
    # Parser le nombre de personnes
    match = re.search(r'personnes?\s*=\s*(\d+)', contexte_lower)
    if match:
        result['personnes'] = int(match.group(1))
    
    # Parser les exclusions
    match = re.search(r'exclusions?\s*=\s*([^,\n]+)', contexte_lower)
    if match:
        result['exclusions'] = match.group(1).strip()
    
    # Parser les contraintes
    match = re.search(r'contraintes?\s*=\s*(.+?)(?:$|\n)', contexte_lower)
    if match:
        contrainte = match.group(1).strip()
        # Normaliser : si c'est juste un ingrédient, ajouter "éviter"
        contrainte = _normaliser_contrainte(contrainte)
        result['contraintes'] = contrainte
    
    return result


def _normaliser_contrainte(contrainte: str) -> str:
    """
    Normalise une contrainte pour s'assurer qu'elle est compréhensible.
    Ex: "pistache" -> "éviter pistache"
    """
    if not contrainte or contrainte.lower() in ['aucune', 'non', 'rien', 'pas de contrainte']:
        return 'aucune'
    
    # Si ça ne commence pas par un verbe d'action, c'est probablement un ingrédient à éviter
    verbes_action = ['éviter', 'eviter', 'sans', 'pas de', 'allergie', 'allergique', 'intolerant', 'intolérant']
    
    contrainte_lower = contrainte.lower().strip()
    
    # Si ça commence déjà par un verbe d'action, on garde tel quel
    if any(contrainte_lower.startswith(v) for v in verbes_action):
        return contrainte
    
    # Sinon, on ajoute "éviter" devant
    return f"éviter {contrainte}"


def _dedupliquer_recettes(recettes: List[Dict]) -> List[Dict]:
    """
    Retire les recettes trop similaires pour éviter les doublons.
    Ex: "Curry de poulet express" et "Curry express au poulet" = doublon
    
    Garde la première recette de chaque "famille".
    """
    if not recettes:
        return recettes
    
    # Mots-clés qui définissent une "famille" de recettes
    familles_detectees = set()
    recettes_uniques = []
    
    # Mots à ignorer pour la comparaison (variantes, préparation)
    mots_ignores = {'express', 'rapide', 'facile', 'thermomix', 'au', 'à', 'la', 'le', 'les', 
                   'du', 'de', 'des', 'et', 'avec', 'sans', 'maison', 'recette'}
    
    # Mots-clés de famille (plat principal)
    familles_plats = ['curry', 'hachis', 'tartiflette', 'gratin', 'lasagne', 'risotto', 
                      'tajine', 'couscous', 'blanquette', 'bourguignon', 'carbonara',
                      'bolognaise', 'parmentier', 'moussaka', 'chili', 'paella']
    
    for recette in recettes:
        titre = recette.get('titre', '').lower()
        
        # Extraire les mots significatifs du titre
        mots = set(titre.replace('-', ' ').replace("'", ' ').split())
        mots_significatifs = mots - mots_ignores
        
        # Chercher si c'est une famille connue
        famille = None
        for f in familles_plats:
            if f in titre:
                famille = f
                break
        
        # Si pas de famille connue, utiliser la protéine + type de plat
        if not famille:
            proteines = ['poulet', 'boeuf', 'bœuf', 'porc', 'agneau', 'veau', 
                        'saumon', 'cabillaud', 'thon', 'crevette', 'merlan', 'sardine']
            for p in proteines:
                if p in titre:
                    # Combiner protéine + premier mot significatif
                    autres_mots = mots_significatifs - {p}
                    if autres_mots:
                        famille = f"{p}_{list(autres_mots)[0]}"
                    else:
                        famille = p
                    break
        
        # Si toujours pas de famille, utiliser les 2 premiers mots significatifs
        if not famille and mots_significatifs:
            famille = "_".join(sorted(list(mots_significatifs)[:2]))
        
        # Vérifier si cette famille est déjà présente
        if famille and famille in familles_detectees:
            print(f"   🔄 Doublon détecté: '{recette.get('titre')}' (famille: {famille})")
            continue
        
        if famille:
            familles_detectees.add(famille)
        
        recettes_uniques.append(recette)
    
    if len(recettes) != len(recettes_uniques):
        print(f"   ✂️ Déduplication: {len(recettes)} → {len(recettes_uniques)} recettes")
    
    return recettes_uniques


def generer_menu_intelligent_llm(
    recettes: List[Dict], 
    contexte_str: str = "",
    nb_jours: int = 7, 
    llm: str = None,
    profile: str = 'hashimoto_modere'
) -> str:
    """
    Génère un menu équilibré avec le LLM.
    
    Args:
        recettes: Liste des recettes disponibles
        contexte_str: Contexte collecté (format INFOS_COMPLETES)
        nb_jours: Nombre de jours
        llm: LLM à utiliser
        profile: Profil utilisateur (open_bar, hashimoto_modere, etc.)
    
    Returns:
        Réponse du LLM (menu en markdown)
    """
    
    # Parser le contexte
    contexte = parser_contexte_collecte(contexte_str)
    print(f"📋 Contexte: mode={contexte['mode']}, personnes={contexte['personnes']}, exclusions={contexte['exclusions']}, contraintes={contexte['contraintes']}")
    
    # Extraire les ingrédients à éviter des contraintes
    contraintes = contexte.get('contraintes', 'aucune').lower()
    ingredients_a_eviter = []
    if contraintes and contraintes != 'aucune':
        # Parser les contraintes pour extraire les ingrédients
        # Ex: "éviter pistache" → ["pistache"]
        # Ex: "pas de noix, sans champignons" → ["noix", "champignons"]
        import re
        # Nettoyer les mots clés communs
        contraintes_clean = re.sub(r'\b(éviter|eviter|pas de|sans|allergie|allergique)\b', '', contraintes)
        # Séparer par virgules ou "et"
        parts = re.split(r'[,;]|\bet\b', contraintes_clean)
        for part in parts:
            ing = part.strip()
            if ing and len(ing) > 2:  # Éviter les mots trop courts
                ingredients_a_eviter.append(ing)
        if ingredients_a_eviter:
            print(f"🚫 Ingrédients à éviter: {ingredients_a_eviter}")
    
    def contient_ingredient_interdit(recette, ingredients_interdits):
        """Vérifie si une recette contient un ingrédient interdit."""
        if not ingredients_interdits:
            return False
        titre = recette.get('titre', '').lower()
        ingredients = recette.get('ingredients', [])
        
        for interdit in ingredients_interdits:
            # Vérifier dans le titre
            if interdit in titre:
                return True
            # Vérifier dans les ingrédients
            for ing in ingredients:
                nom_ing = ing.get('nom', '').lower() if isinstance(ing, dict) else str(ing).lower()
                if interdit in nom_ing:
                    return True
        return False
    
    # Mots-clés pour identifier les recettes petit-déjeuner (peu importe leur type actuel)
    mots_cles_petit_dej = ['smoothie', 'porridge', 'granola', 'muesli', 'müesli',
                          'pancake', 'pancakes', 'matin', 'breakfast', 'chia pudding',
                          'overnight', 'flocons d\'avoine']
    
    # Mots-clés pour exclure des plats principaux et desserts (boissons, pains, etc.)
    mots_cles_a_exclure_plats = ['thé', 'thé glacé', 'citronnade', 'limonade', 'jus', 
                                  'smoothie', 'boisson', 'cocktail', 'pain', 'brioche',
                                  'baguette', 'focaccia', 'naan']
    
    # Mots-clés pour détecter les plats salés qui ne sont PAS des desserts
    mots_cles_sale = ['épinard', 'fromage', 'parmesan', 'chèvre', 'tomate',
                      'quiche', 'tarte', 'gratin', 'curry', 'poulet', 'poisson',
                      'viande', 'saumon', 'thon']
    
    def est_petit_dejeuner(recette):
        """Détecte si une recette convient au petit-déjeuner (basé sur le titre uniquement)."""
        titre = recette.get('titre', '').lower()
        # Se fier uniquement aux mots-clés du titre (plus précis)
        return any(kw in titre for kw in mots_cles_petit_dej)
    
    def est_boisson_ou_pain(recette):
        """Détecte si c'est une boisson ou un pain (ne doit pas être en plat principal)."""
        titre = recette.get('titre', '').lower()
        return any(kw in titre for kw in mots_cles_a_exclure_plats)
    
    def est_plat_sale(recette):
        """Détecte si c'est un plat salé (ne doit pas être en dessert)."""
        titre = recette.get('titre', '').lower()
        ingredients = str(recette.get('ingredients', '')).lower()
        texte_complet = f"{titre} {ingredients}"
        return any(kw in texte_complet for kw in mots_cles_sale)
    
    # Organiser les recettes par type et filtrer les meilleures
    par_type = {
        'petit_dejeuner': [],
        'entree': [],
        'plat_principal': [],
        'accompagnement': [],
        'sauce': [],
        'dessert': [],
        'boisson': []  # Nouvellement ajouté
    }
    
    for r in recettes:
        type_repas = r.get('type_repas', 'plat_principal')
        score_h = r.get('score_hashimoto', 0) or 0
        tags = r.get('tags', [])
        
        # Filtrer par score Hashimoto SEULEMENT si pas en mode Open Bar
        if profile != 'open_bar' and score_h < 4:
            continue
        
        # 🚫 Filtrer les ingrédients interdits
        if contient_ingredient_interdit(r, ingredients_a_eviter):
            continue
        
        # Priorité 1: Détecter les petits-déjeuners par mots-clés
        if est_petit_dejeuner(r):
            par_type['petit_dejeuner'].append(r)
        # Priorité 2: Exclure boissons/pains des plats principaux
        elif type_repas == 'plat_principal' and est_boisson_ou_pain(r):
            # Ignorer cette recette (mauvaise catégorisation en base)
            continue
        # Priorité 3: Exclure plats salés des desserts
        elif type_repas == 'dessert' and est_plat_sale(r):
            # Réassigner en entrée ou plat selon le contexte
            if 'tarte' in r.get('titre', '').lower() or 'quiche' in r.get('titre', '').lower():
                par_type['plat_principal'].append(r)
            else:
                par_type['entree'].append(r)
        # Priorité 4: Détecter les accompagnements par tags (même si type_repas = plat_principal)
        elif 'accompagnement' in tags and type_repas != 'sauce':
            par_type['accompagnement'].append(r)
        # Priorité 5: Type de repas standard
        elif type_repas in par_type:
            par_type[type_repas].append(r)
        # Priorité 6: Boissons (nouvelle catégorie)
        elif type_repas == 'boisson':
            par_type['boisson'].append(r)
    
    # DÉDUPLIQUER les recettes similaires AVANT de limiter
    for type_repas in par_type:
        par_type[type_repas] = _dedupliquer_recettes(par_type[type_repas])
    
    # Limiter par type
    for type_repas in par_type:
        par_type[type_repas] = par_type[type_repas][:MENU_RECIPES_PER_TYPE]
    
    # Rassembler les recettes principales (sans accompagnements/sauces/boissons pour les stats)
    recettes_principales = []
    for type_repas in ['petit_dejeuner', 'entree', 'plat_principal', 'dessert']:
        recettes_principales.extend(par_type[type_repas])
    
    # Ajouter accompagnements, sauces et boissons séparément (optionnels)
    recettes_filtrees = recettes_principales[:]
    recettes_filtrees.extend(par_type['accompagnement'])
    recettes_filtrees.extend(par_type['sauce'])
    recettes_filtrees.extend(par_type['boisson'])
    
    print(f"📊 Recettes principales: {len(recettes_principales)} (P.Dej: {len(par_type['petit_dejeuner'])}, Entrées: {len(par_type['entree'])}, Plats: {len(par_type['plat_principal'])}, Desserts: {len(par_type['dessert'])})")
    print(f"   + Optionnels: {len(par_type['accompagnement'])} accompagnements, {len(par_type['sauce'])} sauces")
    
    # Générer un identifiant unique
    menu_id = str(uuid.uuid4())[:8]
    
    # Utiliser le prompt système adapté au profil (passé séparément au LLM)
    system_prompt = get_system_prompt(profile)
    
    # Construire le prompt human (sans répéter l'identité d'ANI)
    human_prompt = f"""<!-- MENU_ID: {menu_id} | {datetime.datetime.now().isoformat()} -->

{get_menu_prompt(recettes_filtrees, contexte, nb_jours, profile)}
"""

    print(f"📨 Génération menu [id={menu_id}] | Mode: {contexte['mode']} | Personnes: {contexte['personnes']} | Profil: {profile}")
    
    reponse_llm = appeler_llm(
        human_prompt,  # Prompt human uniquement
        temperature=0.7, 
        llm=llm,
        metadata={
            'feature': 'menu_generation',
            'menu_id': menu_id,
            'mode': contexte['mode'],
            'personnes': contexte['personnes'],
            'nb_jours': nb_jours,
            'nb_recettes': len(recettes_filtrees)
        },
        system_prompt=system_prompt  # System prompt passé séparément
    )
    
    if reponse_llm:
        print(f"✅ Menu généré: {len(reponse_llm)} caractères")
    else:
        print("❌ Pas de réponse du LLM")
    
    return reponse_llm
