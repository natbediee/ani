#!/usr/bin/env python3
"""Service d'analyse d'intention."""

import re
from typing import Dict


def analyser_intention_locale(question: str) -> Dict:
    """Analyse la question localement avec des règles simples."""
    question_lower = question.lower()
    
    intention = "recherche"
    filtres = {}
    mots_cles = []
    
    # Détecter les questions informatives (pas de recherche de recettes)
    patterns_info = [
        "c'est quoi", "c est quoi", "qu'est-ce que", "qu est-ce que", "qu'est ce que",
        "qu est ce", "définition", "definition", "expliquer", "explique",
        "comment ça marche", "pourquoi", "quel est", "quelle est", "quels sont",
        "quelles sont", "dis moi", "dis-moi", "parle moi", "parle-moi",
        "je veux savoir", "je voudrais savoir", "peux-tu expliquer", "peux tu expliquer"
    ]
    
    # Sujets informatifs (pas des ingrédients/recettes)
    sujets_info = [
        "hashimoto", "thyroïde", "thyroide", "maladie", "régime", "regime",
        "anti-inflammatoire", "antiinflammatoire", "ig", "index glycémique",
        "index glycemique", "oméga", "omega", "gluten", "lactose", "soja",
        "nutrition", "goitrogène", "goitrogene", "sélénium", "selenium",
        "iode", "autoimmune", "auto-immune"
    ]
    
    est_question_info = any(p in question_lower for p in patterns_info)
    est_sujet_info = any(s in question_lower for s in sujets_info)
    
    # Si c'est une question informative sur un sujet santé/nutrition
    if est_question_info and est_sujet_info:
        intention = "question_informative"
        return {
            "intention": intention,
            "filtres": {},
            "nombre_resultats": 0,
            "mots_cles": [question],
            "sujet": next((s for s in sujets_info if s in question_lower), "général")
        }
    
    # Détecter l'intention
    # Note: batch_cooking est aussi traité comme une demande de menu dans app.py
    if any(mot in question_lower for mot in ["menu", "semaine", "planning"]):
        intention = "menu_semaine"
    elif any(mot in question_lower for mot in ["batch", "préparer", "avance", "dimanche", "batch léger", "batch cooking"]):
        intention = "batch_cooking"  # Sera traité comme menu_semaine dans app.py
    elif any(mot in question_lower for mot in ["détail", "recette de", "comment faire", "montre", "affiche", "donne"]):
        intention = "detail_recette"
        # Essayer d'extraire le titre de la recette demandée
        # Patterns: "montre moi la recette X", "recette X", "la recette de X"
        for pattern in [r'(?:montre|affiche|donne).*?(?:recette)\s+(.+)$',
                       r'(?:recette|la recette)\s+(?:de\s+)?(?:la\s+)?(.+)$',
                       r'(?:la|le)\s+(.+)$']:
            match = re.search(pattern, question, re.IGNORECASE)
            if match:
                titre_recherche = match.group(1).strip()
                # Nettoyer le titre (enlever "la recette", "la", "le", etc.)
                titre_recherche = re.sub(r'^(?:la|le|les|une?|du|de|recette)\s+', '', titre_recherche, flags=re.IGNORECASE)
                # Nettoyage répété pour enlever plusieurs mots consécutifs
                titre_recherche = re.sub(r'^(?:la|le|les|une?|du|de|recette)\s+', '', titre_recherche, flags=re.IGNORECASE)
                if len(titre_recherche) > 3:  # Titre minimum de 3 caractères
                    filtres["titre_recherche"] = titre_recherche
                    break
    
    # Détecter les filtres
    if "ig bas" in question_lower or "index glycémique bas" in question_lower:
        filtres["ig"] = "bas"
    elif "ig moyen" in question_lower:
        filtres["ig"] = "moyen"
    elif "ig" in question_lower and ("élevé" in question_lower or "haut" in question_lower):
        filtres["ig"] = "eleve"
    
    # Score Hashimoto
    match = re.search(r'hashimoto.*?(\d+)', question_lower)
    if match:
        filtres["hashimoto_min"] = int(match.group(1))
    elif "hashimoto" in question_lower:
        filtres["hashimoto_min"] = 7
    
    # Temps
    match = re.search(r'(\d+)\s*min', question_lower)
    if match:
        filtres["temps_max"] = int(match.group(1))
    elif "rapide" in question_lower or "vite" in question_lower:
        filtres["temps_max"] = 30
    
    # Batch cooking
    if "batch" in question_lower or "préparer" in question_lower:
        filtres["batch_friendly"] = True
    
    # Difficulté
    if "facile" in question_lower or "simple" in question_lower:
        filtres["difficulte"] = "facile"
    elif "difficile" in question_lower or "complexe" in question_lower:
        filtres["difficulte"] = "difficile"
    
    # Type de repas
    if "petit" in question_lower and "déjeuner" in question_lower:
        filtres["type_repas"] = "petit_dejeuner"
    elif any(mot in question_lower for mot in ["dessert", "gâteau", "gateau", "tarte", "cake", "brownie", "cookie", "biscuit", "flan", "crème", "mousse"]):
        filtres["type_repas"] = "dessert"
        # Si mot spécifique (gâteau, tarte, etc.), ajouter filtre sur le titre
        mots_specifiques = {
            "gâteau": "g[âa]teau",
            "gateau": "g[âa]teau", 
            "tarte": "tarte",
            "cake": "cake",
            "brownie": "brownie",
            "cookie": "cookie",
            "biscuit": "biscuit"
        }
        for mot, pattern in mots_specifiques.items():
            if mot in question_lower:
                filtres["titre_pattern"] = pattern
                break
    elif "entrée" in question_lower or "entree" in question_lower:
        filtres["type_repas"] = "entree"
    elif "goûter" in question_lower or "gouter" in question_lower:
        filtres["type_repas"] = "gouter"
    elif "plat" in question_lower or "principal" in question_lower:
        filtres["type_repas"] = "plat_principal"
    
    # Ingrédients courants et spécifiques
    ingredients = ["chocolat", "cacao", "poulet", "boeuf", "poisson", "saumon", "thon", "légumes", "riz", 
                   "pâtes", "quinoa", "lentilles", "tofu", "oeuf", "avocat", "patate", "carotte",
                   "citron", "fraise", "pomme", "banane", "noix", "amande"]
    for ing in ingredients:
        if ing in question_lower:
            filtres["ingredient"] = ing
            break
    
    # Extraire les mots-clés significatifs (pour recherche sémantique)
    stop_words = {"le", "la", "les", "un", "une", "des", "de", "du", "et", "ou", "avec", 
                  "pour", "dans", "sur", "est", "sont", "qui", "que", "quoi", "comment",
                  "je", "tu", "il", "elle", "nous", "vous", "ils", "elles", "mon", "ma",
                  "mes", "ton", "ta", "tes", "son", "sa", "ses", "ce", "cette", "ces",
                  "quelles", "quel", "quelle", "quels", "faire", "peux", "peut", "veut",
                  "donne", "moi", "trouve", "cherche"}
    mots = re.findall(r'\b[a-zàâäéèêëïîôùûüç]+\b', question_lower)
    mots_cles = [m for m in mots if len(m) > 2 and m not in stop_words][:10]
    
    return {
        "intention": intention,
        "filtres": filtres,
        "nombre_resultats": 5,
        "mots_cles": mots_cles if mots_cles else [question]
    }
