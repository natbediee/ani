#!/usr/bin/env python3
"""
Service d'analyse d'intention par LLM.
Remplace les automates regex par une compréhension naturelle du langage.
"""

import json
from typing import Dict, List
from core.llm.llm_service import appeler_llm


PROMPT_ANALYSE_INTENTION = """Tu es un analyseur d'intention pour un assistant culinaire.

CONTEXTE:
- Menu actif: {menu_existe}
- Recettes du menu: {recettes_menu}

MESSAGE UTILISATEUR: "{message}"

ANALYSE le message et retourne UNIQUEMENT un JSON (sans markdown, sans ```):

{{
  "action": "<action>",
  "parametres": {{...}},
  "confiance": 0.0-1.0
}}

ACTIONS POSSIBLES:

1. "remplacer_recette" - L'utilisateur veut remplacer une recette par une autre
   Paramètres: {{"source": "nom recette à remplacer", "destination": "nom nouvelle recette", "jour": "optionnel"}}
   Exemples: "remplace la bisque par le velouté", "mets le curry à la place du poulet", "change le dessert de lundi"

2. "afficher_menu" - L'utilisateur veut voir/revoir le menu
   Paramètres: {{}}
   Exemples: "affiche le menu", "montre moi le menu", "c'est quoi le menu", "on mange quoi"

3. "supprimer_recette" - L'utilisateur veut enlever une recette
   Paramètres: {{"recette": "nom", "jour": "optionnel"}}
   Exemples: "enlève le tofu", "retire la bisque", "je veux pas de poisson"

4. "liste_courses" - L'utilisateur veut la liste des courses
   Paramètres: {{}}
   Exemples: "liste de courses", "qu'est-ce que je dois acheter", "les ingrédients"

5. "question_recette" - Question sur une recette spécifique
   Paramètres: {{"recette": "nom", "question": "ce qu'il veut savoir"}}
   Exemples: "combien de temps pour le curry", "c'est quoi les ingrédients du velouté"

6. "modifier_organisation" - Réorganiser les restes, portions, jours
   Paramètres: {{"demande": "description"}}
   Exemples: "répartis le hachis sur plusieurs jours", "utilise mieux les restes"

7. "nouveau_menu" - Créer un nouveau menu from scratch
   Paramètres: {{}}
   Exemples: "nouveau menu", "recommence", "génère un autre menu", "je veux un menu différent"

8. "conversation" - Discussion générale, question nutrition, ou pas compris
   Paramètres: {{"sujet": "description"}}
   Exemples: "merci", "c'est bon pour hashimoto?", "je comprends pas"

RÈGLES:
- Sois tolérant aux fautes d'orthographe
- "le velouté" peut référer à n'importe quel velouté du menu
- Si l'utilisateur mentionne 2 recettes avec "par", c'est un remplacement
- Confiance < 0.5 = demander clarification

JSON UNIQUEMENT:"""


def analyser_intention_llm(
    message: str,
    menu_existe: bool = False,
    recettes_menu: List[str] = None,
    llm: str = 'gemini'
) -> Dict:
    """
    Analyse l'intention utilisateur via LLM.
    
    Returns:
        {
            'action': str,
            'parametres': dict,
            'confiance': float,
            'raw_response': str
        }
    """
    recettes_str = ", ".join(recettes_menu[:20]) if recettes_menu else "aucune"
    
    prompt = PROMPT_ANALYSE_INTENTION.format(
        menu_existe="Oui" if menu_existe else "Non",
        recettes_menu=recettes_str,
        message=message
    )
    
    try:
        response = appeler_llm(prompt, llm=llm, temperature=0.1)
        
        # Nettoyer la réponse (enlever markdown si présent)
        response = response.strip()
        if response.startswith('```'):
            response = response.split('```')[1]
            if response.startswith('json'):
                response = response[4:]
        response = response.strip()
        
        # Parser le JSON
        result = json.loads(response)
        result['raw_response'] = response
        
        return result
        
    except json.JSONDecodeError as e:
        print(f"⚠️ Erreur parsing intention: {e}")
        print(f"   Réponse brute: {response[:200]}")
        return {
            'action': 'conversation',
            'parametres': {'sujet': 'erreur parsing'},
            'confiance': 0.0,
            'raw_response': response
        }
    except Exception as e:
        print(f"⚠️ Erreur analyse intention: {e}")
        return {
            'action': 'conversation',
            'parametres': {'sujet': str(e)},
            'confiance': 0.0,
            'raw_response': ''
        }


def executer_action(action: str, parametres: Dict, context: Dict) -> Dict:
    """
    Exécute l'action déterminée par le LLM.
    
    Args:
        action: L'action à exécuter
        parametres: Les paramètres extraits par le LLM
        context: Contexte (menu_id, session_id, etc.)
    
    Returns:
        Résultat de l'action
    """
    from core.menu.menu_storage_service import (
        remplacer_recette_par_titre,
        recuperer_menu,
    )
    
    menu_id = context.get('menu_id')
    session_id = context.get('session_id', 'default')
    
    if action == 'remplacer_recette':
        if not menu_id:
            return {'success': False, 'message': "Pas de menu actif à modifier."}
        
        source = parametres.get('source', '')
        destination = parametres.get('destination', '')
        
        if not source or not destination:
            return {'success': False, 'message': "Je n'ai pas compris quelle recette remplacer par quelle autre."}
        
        result = remplacer_recette_par_titre(
            menu_id=menu_id,
            titre_a_remplacer=source,
            titre_nouvelle_recette=destination,
            user_id=session_id
        )
        return result
    
    elif action == 'afficher_menu':
        if not menu_id:
            return {'success': False, 'message': "Pas de menu à afficher."}
        
        menu_data = recuperer_menu(menu_id, user_id=session_id)
        if menu_data:
            return {
                'success': True,
                'message': f"📋 **Voici ton menu :**\n\n{menu_data.get('contenu', '')}",
                'menu': menu_data
            }
        return {'success': False, 'message': "Menu non trouvé."}
    
    elif action == 'liste_courses':
        # Déléguer à la fonction existante
        return {'success': True, 'action': 'delegate', 'delegate_to': 'liste_courses'}
    
    elif action == 'nouveau_menu':
        return {'success': True, 'action': 'delegate', 'delegate_to': 'nouveau_menu'}
    
    elif action == 'question_recette':
        return {'success': True, 'action': 'delegate', 'delegate_to': 'question_recette', 'params': parametres}
    
    elif action == 'modifier_organisation':
        return {'success': True, 'action': 'delegate', 'delegate_to': 'modifier_organisation', 'params': parametres}
    
    elif action == 'supprimer_recette':
        # Pour l'instant, on suggère un remplacement
        recette = parametres.get('recette', '')
        return {
            'success': True,
            'message': f"Tu veux enlever **{recette}** ? Par quoi veux-tu la remplacer ?\n\n💡 Dis-moi par exemple : \"remplace {recette} par [autre recette]\"",
            'action': 'demande_clarification'
        }
    
    else:  # conversation
        return {'success': True, 'action': 'delegate', 'delegate_to': 'conversation', 'params': parametres}
