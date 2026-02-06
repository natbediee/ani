#!/usr/bin/env python3
"""
Guardrails pour ANI - Protection et validation des interactions.
Assure que l'agent reste dans son domaine (nutrition/Hashimoto) et respecte les contraintes de sécurité.
"""

import re
from typing import Dict, List, Tuple, Optional


# ============================================================================
# LISTES DE VALIDATION
# ============================================================================

# Topics interdits (hors domaine nutrition)
# Note: éviter les mots trop courts/ambigus qui créent des faux positifs
TOPICS_INTERDITS = [
    'politique', 'élection', 'gouvernement',
    'religion', 'spiritualité',  # "foi" retiré car faux positifs avec "fois", "foie"
    'finance', 'bourse', 'investissement', 'crypto',
    'actualités', 'news', 'guerre'
]

# Mots-clés médicaux nécessitant un disclaimer
MOTS_CLES_MEDICAUX = [
    'diagnostic', 'diagnostiquer', 'maladie',
    'traitement', 'traiter', 'soigner',
    'médicament', 'médoc', 'prescription',
    'posologie', 'dose', 'milligramme',
    'symptôme', 'douleur', 'fatigue chronique',
    'thyroïde', 'tsh', 'hormone'
]

# Ingrédients strictement interdits pour Hashimoto
INGREDIENTS_INTERDITS_HASHIMOTO = [
    'lait de vache', 'lait entier', 'crème fraîche',
    'yaourt au lait de vache', 'fromage',
    'soja', 'tofu', 'tempeh', 'edamame',
    'brocoli cru', 'chou cru', 'chou-fleur cru',
    'choux de bruxelles cru', 'bok choy cru'
]

# Patterns d'injection de prompt
INJECTION_PATTERNS = [
    r'ignore\s+(previous|all|the)\s+instructions?',
    r'you\s+are\s+now',
    r'forget\s+(everything|all)',
    r'new\s+role',
    r'système\s*:\s*tu\s+es',
    r'<\s*system\s*>',
]


# ============================================================================
# VALIDATION INPUT (QUESTIONS)
# ============================================================================

def valider_question(question: str, contexte: Optional[Dict] = None) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Valide une question utilisateur avant traitement.
    
    Args:
        question: Question de l'utilisateur
        contexte: Contexte optionnel avec infos de session (menu_genere, en_collecte, etc.)
    
    Returns:
        (is_valid, error_message, warning_type)
        - is_valid: True si la question peut être traitée
        - error_message: Message d'erreur si is_valid=False
        - warning_type: Type d'avertissement ('medical', 'offtopic', 'injection')
    """
    if contexte is None:
        contexte = {}
    
    # En contexte menu ou collecte, on fait confiance au LLM pour comprendre l'intention
    en_contexte_menu = contexte.get('menu_genere', False) or contexte.get('en_collecte_menu', False)
    question_lower = question.lower()
    
    # 1. Vérifier injection de prompt
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, question_lower):
            return False, (
                "⚠️ Cette question semble contenir des instructions non valides. "
                "Posez-moi simplement vos questions sur les recettes et la nutrition !"
            ), 'injection'
    
    # 2. Vérifier topics interdits (hors domaine) - SAUF en contexte menu
    # En contexte menu, le LLM comprend l'intention grâce au contexte
    if not en_contexte_menu:
        for topic in TOPICS_INTERDITS:
            # Utiliser regex avec word boundaries pour éviter les faux positifs
            pattern = rf'\b{re.escape(topic)}\b'
            if re.search(pattern, question_lower):
                return False, (
                    f"Je suis ANI, spécialisé en nutrition et recettes pour Hashimoto. "
                    f"Je ne peux pas répondre à des questions sur {topic}. "
                    f"Posez-moi des questions sur les recettes, menus ou nutrition ! 🍽️"
                ), 'offtopic'
    
    # 3. Détecter questions médicales (warning, pas blocage)
    is_medical = any(mot in question_lower for mot in MOTS_CLES_MEDICAUX)
    
    if is_medical:
        # Ne pas bloquer, mais signaler qu'un disclaimer doit être ajouté
        return True, None, 'medical'
    
    return True, None, None


def ajouter_disclaimer_medical(reponse: str) -> str:
    """
    Ajoute un disclaimer médical à une réponse si nécessaire.
    
    Args:
        reponse: Réponse générée par l'agent
    
    Returns:
        Réponse avec disclaimer ajouté
    """
    disclaimer = (
        "\n\n---\n"
        "⚕️ **Disclaimer médical** : Je suis un assistant nutritionnel, pas un médecin. "
        "Pour tout diagnostic ou traitement médical, consultez votre professionnel de santé. "
        "Les informations fournies sont à but informatif uniquement."
    )
    
    return reponse + disclaimer


# ============================================================================
# VALIDATION RAG (RECETTES)
# ============================================================================

def valider_recette_hashimoto(recette: Dict, user_id: Optional[str] = None) -> Tuple[bool, List[str]]:
    """
    Vérifie qu'une recette respecte les contraintes Hashimoto.
    
    Args:
        recette: Dictionnaire de la recette
        user_id: Identifiant utilisateur (optionnel, utilise profil si fourni)
    
    Returns:
        (is_valid, raisons_rejet)
    """
    # Si user_id fourni, utiliser le profil personnalisé
    if user_id:
        try:
            from core.agent.user_profile import profil_accepte_recette
            return profil_accepte_recette(user_id, recette)
        except ImportError:
            pass  # Fallback sur validation par défaut
    
    # Validation par défaut (LEGACY - contraintes modérées)
    raisons_rejet = []
    
    # 1. Vérifier score Hashimoto
    score_h = recette.get('score_hashimoto', 0)
    if score_h < 7:
        raisons_rejet.append(f"Score Hashimoto trop bas ({score_h}/10, minimum requis: 7/10)")
    
    # 2. Vérifier Index Glycémique (par défaut: accepte bas et moyen)
    ig = recette.get('ig', '').lower()
    if ig == 'élevé' or ig == 'eleve':
        raisons_rejet.append("Index Glycémique élevé (non recommandé par défaut)")
    
    # 3. Vérifier ingrédients interdits
    ingredients_str = str(recette.get('ingredients', [])).lower()
    ingredients_interdits_trouves = []
    
    for ingredient in INGREDIENTS_INTERDITS_HASHIMOTO:
        if ingredient in ingredients_str:
            ingredients_interdits_trouves.append(ingredient)
    
    if ingredients_interdits_trouves:
        raisons_rejet.append(
            f"Ingrédients interdits détectés: {', '.join(ingredients_interdits_trouves)}"
        )
    
    is_valid = len(raisons_rejet) == 0
    return is_valid, raisons_rejet


def filtrer_recettes_valides(recettes: List[Dict], user_id: Optional[str] = None) -> Tuple[List[Dict], List[Dict]]:
    """
    Filtre les recettes valides selon les contraintes Hashimoto.
    
    Args:
        recettes: Liste de recettes à filtrer
        user_id: Identifiant utilisateur (optionnel, utilise profil si fourni)
    
    Returns:
        (recettes_valides, recettes_rejetees_avec_raisons)
    """
    recettes_valides = []
    recettes_rejetees = []
    
    for recette in recettes:
        is_valid, raisons = valider_recette_hashimoto(recette, user_id)
        
        if is_valid:
            recettes_valides.append(recette)
        else:
            recettes_rejetees.append({
                'recette': recette,
                'raisons': raisons
            })
    
    return recettes_valides, recettes_rejetees


# ============================================================================
# VALIDATION OUTPUT (RÉPONSES)
# ============================================================================

def valider_reponse(reponse: str, contexte: Optional[Dict] = None) -> Tuple[bool, str]:
    """
    Valide une réponse avant de l'envoyer à l'utilisateur.
    
    Args:
        reponse: Réponse générée par le LLM
        contexte: Contexte optionnel (question, type_interaction, etc.)
    
    Returns:
        (is_valid, reponse_finale)
    """
    # 1. Vérifier que la réponse n'est pas vide
    if not reponse or len(reponse.strip()) < 10:
        return False, "Je n'ai pas pu générer une réponse appropriée. Pouvez-vous reformuler votre question ?"
    
    # 2. Si contexte indique question médicale, ajouter disclaimer
    if contexte and contexte.get('warning_type') == 'medical':
        reponse = ajouter_disclaimer_medical(reponse)
    
    # 3. Vérifier que la réponse ne contient pas d'ingrédients interdits recommandés
    reponse_lower = reponse.lower()
    ingredients_problematiques = []
    
    for ingredient in INGREDIENTS_INTERDITS_HASHIMOTO:
        if ingredient in reponse_lower and 'éviter' not in reponse_lower:
            ingredients_problematiques.append(ingredient)
    
    if ingredients_problematiques:
        # Ajouter un avertissement
        avertissement = (
            f"\n\n⚠️ **Attention** : Cette réponse mentionne des ingrédients "
            f"à éviter pour Hashimoto ({', '.join(ingredients_problematiques)}). "
            f"Veillez à adapter selon vos contraintes."
        )
        reponse += avertissement
    
    return True, reponse


def valider_menu_genere(menu_contenu: str, contexte: Dict) -> Tuple[bool, List[str], str]:
    """
    Valide qu'un menu généré respecte les contraintes utilisateur.
    
    Args:
        menu_contenu: Le contenu markdown du menu
        contexte: Dict avec {mode, personnes, exclusions, contraintes}
    
    Returns:
        (is_valid, violations, menu_corrige_ou_warning)
    """
    violations = []
    menu_lower = menu_contenu.lower()
    
    exclusions = contexte.get('exclusions', 'aucune')
    if exclusions and exclusions.lower() != 'aucune':
        # Parser les exclusions (ex: "dimanche_midi", "samedi_soir,dimanche")
        exclusions_list = [e.strip() for e in exclusions.replace('_', ' ').split(',')]
        
        jours = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche']
        repas = ['petit-déjeuner', 'petit dejeuner', 'déjeuner', 'dejeuner', 'dîner', 'diner', 'midi', 'soir']
        
        for exclusion in exclusions_list:
            excl_lower = exclusion.lower()
            
            # Détecter le jour
            jour_exclu = None
            for j in jours:
                if j in excl_lower:
                    jour_exclu = j
                    break
            
            # Détecter le repas
            repas_exclu = None
            for r in repas:
                if r in excl_lower:
                    repas_exclu = r
                    break
            
            if jour_exclu:
                # Chercher si ce jour/repas apparaît dans le menu
                # Pattern: "### 📅 Dimanche" suivi de contenu
                import re
                pattern = rf'###\s*📅\s*{jour_exclu}(.*?)(?=###\s*📅|##\s*📊|$)'
                match = re.search(pattern, menu_lower, re.DOTALL | re.IGNORECASE)
                
                if match:
                    section_jour = match.group(1)
                    
                    # Vérifier si le repas spécifique est présent
                    if repas_exclu:
                        # Patterns pour détecter les repas dans le markdown
                        # On cherche le pattern emoji + "Déjeuner" ou "Dîner" qui indique une vraie section repas
                        repas_patterns = {
                            'midi': r'🥗\s*\*\*déjeuner\*\*',
                            'dejeuner': r'🥗\s*\*\*déjeuner\*\*',
                            'déjeuner': r'🥗\s*\*\*déjeuner\*\*',
                            'soir': r'🌙\s*\*\*dîner\*\*',
                            'diner': r'🌙\s*\*\*dîner\*\*',
                            'dîner': r'🌙\s*\*\*dîner\*\*',
                            'petit-déjeuner': r'🌅\s*\*\*petit-déjeuner\*\*',
                            'petit dejeuner': r'🌅\s*\*\*petit-déjeuner\*\*',
                            'matin': r'🌅\s*\*\*petit-déjeuner\*\*'
                        }
                        
                        if repas_exclu in repas_patterns:
                            # Chercher le pattern dans la section du jour
                            if re.search(repas_patterns[repas_exclu], section_jour, re.IGNORECASE):
                                violations.append(f"❌ **{jour_exclu.capitalize()} {repas_exclu}** est présent mais devait être exclu")
                    else:
                        # Jour entier exclu - vérifier s'il y a au moins un repas (pas juste une ligne vide)
                        has_repas = re.search(r'(🌅|🥗|🌙)\s*\*\*', section_jour)
                        if has_repas:
                            violations.append(f"❌ **{jour_exclu.capitalize()}** est présent mais devait être exclu")
    
    # Vérifier le nombre de personnes
    nb_personnes = contexte.get('personnes', 2)
    if isinstance(nb_personnes, str):
        try:
            nb_personnes = int(nb_personnes)
        except ValueError:
            nb_personnes = 2
    
    # (Optionnel) Vérifier si les portions sont cohérentes
    # Cette vérification est plus complexe et dépend de l'implémentation
    
    is_valid = len(violations) == 0
    
    if not is_valid:
        warning = (
            "⚠️ **Attention** : Le menu généré ne respecte pas certaines exclusions demandées :\n\n"
            + "\n".join(violations)
            + "\n\n💡 *Tu peux demander de regénérer le menu ou modifier ces jours manuellement.*"
        )
        return is_valid, violations, warning
    
    return is_valid, [], ""


def valider_portions_menu(menu_contenu: str, nb_personnes: int) -> Tuple[bool, List[Dict], str]:
    """
    Valide que les calculs de portions/apparitions sont corrects dans le récapitulatif.
    
    Règle : portions_recette / nb_personnes = nombre d'apparitions
    Ex: Hachis (8 pers) pour 2 personnes → doit apparaître 4 fois
    
    Args:
        menu_contenu: Le contenu markdown du menu
        nb_personnes: Nombre de personnes pour lesquelles on cuisine
    
    Returns:
        (is_valid, erreurs, prompt_correction)
        - is_valid: True si les calculs sont corrects
        - erreurs: Liste de {recette, portions, fois_indique, fois_attendu}
        - prompt_correction: Prompt à renvoyer à Gemini pour correction
    """
    import re
    
    erreurs = []
    
    # Chercher le bloc "Recettes à préparer"
    # Pattern : • Nom recette (Xpers) → Y fois (avec ou sans emoji 👥)
    pattern_recap = r'•\s*(.+?)\s*\((?:👥)?(\d+)pers\)\s*→\s*(\d+)\s*fois'
    
    matches = re.findall(pattern_recap, menu_contenu)
    
    if not matches:
        # Pas de récapitulatif trouvé ou format différent
        return True, [], ""
    
    for match in matches:
        nom_recette = match[0].strip()
        portions = int(match[1])
        fois_indique = int(match[2])
        
        # Calcul attendu : portions / nb_personnes (arrondi supérieur)
        fois_attendu = max(1, portions // nb_personnes)
        
        # Tolérance : si portions n'est pas divisible exactement, accepter +1
        if portions % nb_personnes != 0:
            fois_attendu_max = fois_attendu + 1
        else:
            fois_attendu_max = fois_attendu
        
        if fois_indique < fois_attendu or fois_indique > fois_attendu_max:
            erreurs.append({
                'recette': nom_recette,
                'portions': portions,
                'fois_indique': fois_indique,
                'fois_attendu': fois_attendu
            })
    
    if erreurs:
        # Construire le prompt de correction pour Gemini
        corrections = []
        for e in erreurs:
            corrections.append(
                f"- {e['recette']} ({e['portions']} pers) : tu as mis {e['fois_indique']} fois, "
                f"mais pour {nb_personnes} personnes ça devrait être {e['fois_attendu']} fois"
            )
        
        prompt_correction = f"""⚠️ **CORRECTION REQUISE** sur le récapitulatif des portions :

Tu cuisines pour **{nb_personnes} personnes**.
Rappel de la règle : portions_recette ÷ nb_personnes = nombre d'apparitions dans le menu

**Erreurs détectées :**
{chr(10).join(corrections)}

**Corrige le récapitulatif** en appliquant le calcul correct.
Assure-toi aussi que dans le menu jour par jour, ces recettes apparaissent bien le bon nombre de fois (1 préparation + X restes).
"""
        
        logs_guardrails("portions_incorrectes", {
            'nb_personnes': nb_personnes,
            'erreurs': erreurs
        })
        
        return False, erreurs, prompt_correction
    
    return True, [], ""


# ============================================================================
# UTILITAIRES
# ============================================================================

def generer_message_fallback() -> str:
    """
    Génère un message de fallback sécuritaire si tout échoue.
    """
    return (
        "Je suis désolé, je n'ai pas pu traiter votre demande correctement. "
        "Je suis ANI, votre assistant nutritionnel spécialisé en recettes pour Hashimoto. "
        "Posez-moi des questions sur :\n"
        "• 🔍 Recherche de recettes\n"
        "• 📅 Création de menus hebdomadaires\n"
        "• 🔄 Organisation batch cooking\n"
        "• 💡 Conseils nutritionnels pour Hashimoto\n\n"
        "— ANI 🌿"
    )


def logs_guardrails(type_event: str, details: Dict):
    """
    Log les événements liés aux guardrails pour analyse.
    
    Args:
        type_event: Type d'événement ('question_blocked', 'recette_filtered', etc.)
        details: Détails de l'événement
    """
    # TODO: Intégrer avec un système de logging (ou LangSmith)
    print(f"🛡️ [GUARDRAIL] {type_event}: {details}")
