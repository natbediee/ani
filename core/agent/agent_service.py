#!/usr/bin/env python3
"""
Service principal de l'agent nutritionnel.
Orchestre toutes les interactions : dialogue, recherche, génération de menus.
"""

from datetime import datetime
from typing import Dict, List, Optional, Tuple
import uuid

from core.agent.intent_llm_service import analyser_intention_llm
from core.search.search_service import recherche_filtres, recherche_vectorielle
from core.menu.menu_service import generer_menu_intelligent_llm
from core.llm.llm_service import appeler_llm
from core.llm.prompts import (
    get_dialogue_prompt,
    get_dialogue_suite_prompt,
    get_suivi_menu_prompt,
    get_presentation_recettes_prompt
)
from core.agent.guardrails import (
    valider_question,
    valider_reponse,
    filtrer_recettes_valides,
    generer_message_fallback,
    logs_guardrails
)
from core.menu.menu_storage_service import (
    sauvegarder_menu,
    recuperer_menu,
    remplacer_recette_par_titre
)
from utils.formatters import formater_recette_avec_lien


# ============================================================================
# GESTIONNAIRE DE SESSIONS
# ============================================================================

class SessionManager:
    """Gère les sessions de conversation en mémoire."""
    
    def __init__(self):
        self.sessions: Dict[str, Dict] = {}
    
    def get_or_create(self, session_id: str = None, llm: str = 'gemini') -> Tuple[str, Dict]:
        """Récupère ou crée une session."""
        if not session_id:
            session_id = str(uuid.uuid4())
        
        if session_id not in self.sessions:
            self.sessions[session_id] = {
                'historique': [],
                'contexte_menu': None,
                'llm': llm,
                'en_collecte_menu': False,
                'menu_genere': False,
                'dernier_menu': None,
                'recettes_menu': [],
                'dernieres_recettes_mentionnees': [],  # Nouvelles recettes mentionnées
                'menu_id': None  # ID du menu sauvegardé
            }
        
        return session_id, self.sessions[session_id]
    
    def get(self, session_id: str) -> Optional[Dict]:
        """Récupère une session existante."""
        return self.sessions.get(session_id)
    
    def delete(self, session_id: str) -> bool:
        """Supprime une session."""
        if session_id in self.sessions:
            del self.sessions[session_id]
            return True
        return False
    
    def add_message(self, session_id: str, role: str, content: str, **kwargs):
        """Ajoute un message à l'historique."""
        if session_id in self.sessions:
            self.sessions[session_id]['historique'].append({
                'role': role,
                'content': content,
                'timestamp': datetime.now().isoformat(),
                **kwargs
            })


# Instance globale du gestionnaire de sessions
sessions = SessionManager()


# ============================================================================
# AGENT PRINCIPAL
# ============================================================================

class Agent:
    """Agent nutritionnel intelligent."""
    
    def __init__(self, llm: str = 'gemini'):
        self.default_llm = llm
    
    def traiter_question(self, question: str, session_id: str = None, llm: str = None, profile: str = None) -> Dict:
        """
        Point d'entrée principal pour traiter une question.
        
        Returns:
            Dict avec: reponse, session_id, streaming (bool), contexte_collecte (si streaming)
        """
        llm = llm or self.default_llm
        session_id, session = sessions.get_or_create(session_id, llm)
        session['llm'] = llm
        
        # Stocker le profil dans la session
        if profile:
            session['profile'] = profile
        else:
            profile = session.get('profile', 'hashimoto_modere')
        
        # 🛡️ GUARDRAIL 1: Valider la question (avec contexte pour éviter les faux positifs)
        contexte_validation = {
            'menu_genere': session.get('menu_genere', False),
            'en_collecte_menu': session.get('en_collecte_menu', False)
        }
        is_valid, error_msg, warning_type = valider_question(question, contexte_validation)
        if not is_valid:
            logs_guardrails('question_blocked', {'question': question, 'reason': error_msg})
            return {
                'reponse': error_msg,
                'session_id': session_id,
                'streaming': False
            }
        
        # Stocker le warning pour ajout disclaimer si nécessaire
        contexte_guardrail = {'warning_type': warning_type}
        self._contexte_guardrail = contexte_guardrail  # Stocker pour usage ultérieur
        
        # Ajouter la question à l'historique
        sessions.add_message(session_id, 'user', question)
        
        # =====================================================================
        # NOUVEAU : Si un menu existe, utiliser le LLM pour comprendre l'intention
        # =====================================================================
        if session.get('menu_genere'):
            result = self._traiter_question_menu_existant(question, session_id, session, llm, profile)
            if result:
                return result
        
        # =====================================================================
        # Pas de menu existant : flux classique (collecte ou question générale)
        # =====================================================================
        
        # PRIORITÉ 1 : Continuer le dialogue de collecte menu (AVANT l'analyse d'intention)
        # Si on est en collecte, pas besoin d'analyser l'intention - on continue le dialogue
        if session['en_collecte_menu']:
            return self._continuer_dialogue_menu(question, session_id, session, llm)
        
        # Analyser l'intention avec le LLM uniquement si on n'est PAS en collecte
        result_intention = analyser_intention_llm(
            message=question,
            menu_existe=False,
            recettes_menu=None,
            llm=llm
        )
        
        # Convertir le résultat LLM en format compatible avec le code existant
        intention = self._convertir_intention_llm(result_intention)
        
        # PRIORITÉ 2 : Questions informatives (pas de recherche de recettes)
        if intention['intention'] == 'question_informative':
            return self._repondre_question_informative(question, session_id, session, intention, llm, profile)
        
        # Router vers le bon handler
        # PRIORITÉ 3 : Nouvelle demande de menu
        if self._est_demande_menu(intention, session):
            # Réinitialiser le contexte menu si un ancien existe
            if session.get('menu_genere'):
                session['menu_genere'] = False
                session['dernieres_recettes_mentionnees'] = []
                print("🔄 Nouvelle demande de menu - réinitialisation du contexte")
            return self._demarrer_dialogue_menu(question, session_id, session, intention, llm)
        
        # PRIORITÉ 4 : Suivi sur un menu généré (questions sur les recettes du menu)
        elif session.get('menu_genere'):
            return self._repondre_suivi_menu(question, session_id, session, llm)
        
        # PRIORITÉ 5 : Question générale
        else:
            return self._repondre_question_generale(question, session_id, session, intention, llm)
    
    def generer_menu_stream(self, question: str, contexte_collecte: str, session_id: str, llm: str = None, profile: str = None):
        """
        Générateur pour le streaming du menu.
        Yields des événements SSE.
        """
        llm = llm or self.default_llm
        profile = profile or 'hashimoto_modere'
        
        # Convertir le profil en user_id pour les guardrails
        # Format: profile_<type>
        user_id = f"profile_{profile}"
        
        try:
            print(f"🎯 Génération menu avec {llm}...")
            
            # Rechercher les recettes
            recettes = self._rechercher_recettes_menu(question)
            print(f"📊 {len(recettes)} recettes trouvées")
            
            # 🛡️ GUARDRAIL 2: Filtrer les recettes selon le profil utilisateur
            if profile == 'open_bar':
                # Mode Open Bar : pas de filtrage
                recettes_valides = recettes
                recettes_rejetees = []
                print(f"🎉 Mode Open Bar : {len(recettes_valides)} recettes disponibles")
            else:
                recettes_valides, recettes_rejetees = filtrer_recettes_valides(recettes, user_id)
                print(f"✅ {len(recettes_valides)} recettes valides (Hashimoto)")
                
                if recettes_rejetees:
                    logs_guardrails('recettes_filtered', {
                        'total': len(recettes),
                        'valides': len(recettes_valides),
                        'rejetees': len(recettes_rejetees)
                    })
            
            if len(recettes_valides) == 0:
                yield {'type': 'error', 'error': 'Aucune recette trouvée correspondant à vos critères'}
                return
            
            # Générer le menu avec les recettes valides uniquement
            print(f"🤖 Appel {llm} pour construction du menu...")
            print(f"📝 Contexte: {contexte_collecte}")
            
            reponse_llm = generer_menu_intelligent_llm(
                recettes=recettes_valides,
                contexte_str=contexte_collecte,
                nb_jours=7,
                llm=llm,
                profile=profile
            )
            
            if not reponse_llm:
                yield {'type': 'error', 'error': f"{llm} n'a pas répondu"}
                return
            
            print("✅ Menu généré")
            
            # 🛡️ GUARDRAIL 3: Valider que le menu respecte les exclusions
            from core.menu.menu_service import parser_contexte_collecte
            from core.agent.guardrails import valider_menu_genere, valider_portions_menu
            
            contexte_parsed = parser_contexte_collecte(contexte_collecte)
            is_valid, violations, warning = valider_menu_genere(reponse_llm, contexte_parsed)
            
            if not is_valid:
                # Juste logger, ne pas afficher à l'utilisateur (trop de faux positifs)
                print(f"⚠️ [GUARDRAIL] Menu potentiellement non-conforme: {violations}")
            
            # 🛡️ GUARDRAIL 4: Valider les calculs de portions
            nb_personnes = contexte_parsed.get('personnes', 2)
            if isinstance(nb_personnes, str):
                try:
                    nb_personnes = int(nb_personnes)
                except Exception:
                    nb_personnes = 2
            
            portions_valid, erreurs_portions, prompt_correction = valider_portions_menu(reponse_llm, nb_personnes)
            
            if not portions_valid and prompt_correction:
                print(f"⚠️ [GUARDRAIL] Portions incorrectes: {len(erreurs_portions)} erreurs détectées")
                # Log seulement - la correction Gemini cause trop de problèmes (doubles totaux, etc.)
                # On laisse le menu tel quel, l'utilisateur peut demander un nouveau menu
                print("ℹ️ Erreurs de portions ignorées (correction désactivée)")
            
            # Toujours corriger le Total s'il est incohérent
            import re
            # Compter les vraies recettes dans le récapitulatif (lignes commençant par •)
            pattern_recettes = r'• .+?\(.*?\d+\s*pers.*?\)'
            recettes_listees = re.findall(pattern_recettes, reponse_llm)
            nb_recettes_reelles = len(recettes_listees)
            
            if nb_recettes_reelles > 0:
                # Trouver et remplacer le Total incorrect
                pattern_total = r'(\*?\*?Total\s*:\s*)\d+(\s*recettes[^\n]*)'
                nouveau_total = f'\\g<1>{nb_recettes_reelles}\\2'
                reponse_llm_corrigee = re.sub(pattern_total, nouveau_total, reponse_llm, flags=re.IGNORECASE)
                if reponse_llm_corrigee != reponse_llm:
                    print(f"✅ Total corrigé: {nb_recettes_reelles} recettes")
                    reponse_llm = reponse_llm_corrigee
                
                # Avertir si trop de recettes (> 15)
                if nb_recettes_reelles > 15:
                    print(f"⚠️ [GUARDRAIL] Trop de recettes: {nb_recettes_reelles} (objectif: 10-12)")
                    # Ajouter un avertissement dans le menu
                    avertissement = f"\n\n⚠️ *Note: Ce menu contient {nb_recettes_reelles} recettes. Tu peux me demander de le simplifier pour avoir moins de recettes à préparer !*"
                    reponse_llm += avertissement
            
            # Sauvegarder dans la session
            session = sessions.get(session_id)
            if session:
                sessions.add_message(session_id, 'assistant', reponse_llm, type='menu')
                session['menu_genere'] = True
                session['dernier_menu'] = reponse_llm
                session['recettes_menu'] = self._extraire_infos_recettes(recettes_valides)
                session['contexte_menu'] = contexte_parsed  # Stocker le contexte parsé
                # IMPORTANT: Stocker TOUTES les recettes valides pour les questions de suivi
                session['dernieres_recettes_mentionnees'] = recettes_valides
                print(f"📝 {len(recettes_valides)} recettes stockées en mémoire pour suivi")
                
                # 💾 SAUVEGARDER LE MENU EN BASE
                menu_id = sauvegarder_menu(
                    menu_contenu=reponse_llm,
                    recettes=recettes_valides,
                    contexte=contexte_parsed,
                    user_id=session_id,  # Utiliser session_id comme user_id
                    profile=profile
                )
                session['menu_id'] = menu_id
                print(f"💾 Menu sauvegardé [id={menu_id}]")
            
            yield {'type': 'menu', 'content': reponse_llm, 'menu_id': session.get('menu_id')}
            yield {'type': 'end', 'session_id': session_id, 'menu_id': session.get('menu_id')}
            
        except Exception as e:
            print(f"❌ Erreur génération menu: {e}")
            import traceback
            traceback.print_exc()
            yield {'type': 'error', 'error': str(e)}
    
    # ========================================================================
    # TRAITEMENT INTELLIGENT AVEC LLM (quand menu existe)
    # ========================================================================
    
    def _traiter_question_menu_existant(self, question: str, session_id: str, 
                                         session: Dict, llm: str, profile: str) -> Optional[Dict]:
        """
        Traite les questions quand un menu existe.
        
        PHILOSOPHIE: Utiliser le LLM pour comprendre l'intention au lieu de patterns regex.
        Le LLM analyse le message avec le contexte (menu, recettes) et détermine l'action.
        
        Returns:
            Dict avec la réponse, ou None si on doit déléguer au flux classique
        """
        # Récupérer les titres des recettes du menu pour le contexte LLM
        recettes_menu = session.get('recettes_menu', [])
        titres_recettes = [r.get('titre', '') for r in recettes_menu if r.get('titre')]
        
        # Analyser l'intention avec le LLM
        result_intention = analyser_intention_llm(
            message=question,
            menu_existe=True,
            recettes_menu=titres_recettes,
            llm=llm
        )
        
        action = result_intention.get('action', 'conversation')
        parametres = result_intention.get('parametres', {})
        confiance = result_intention.get('confiance', 0.5)
        
        print(f"🧠 Intention LLM: {action} (confiance: {confiance:.0%})")
        
        # Router selon l'action détectée par le LLM
        match action:
            case 'nouveau_menu':
                session['menu_genere'] = False
                session['dernieres_recettes_mentionnees'] = []
                return None  # Flux classique pour nouveau menu
            
            case 'afficher_menu':
                return self._afficher_menu_existant(session_id, session)
            
            case 'liste_courses':
                return self._generer_liste_courses(question, session_id, session, llm)
            
            case 'remplacer_recette':
                return self._executer_remplacement_llm(parametres, session_id, session, llm)
            
            case 'supprimer_recette':
                recette = parametres.get('recette', '')
                return {
                    'reponse': f"Tu veux enlever **{recette}** ? Par quoi veux-tu la remplacer ?\n\n💡 Dis-moi par exemple : \"remplace {recette} par [autre recette]\"",
                    'session_id': session_id
                }
            
            case 'modifier_organisation':
                return self._suggerer_reorganisation_menu(question, session_id, session, llm, profile)
            
            case _:
                # conversation, question_recette, ou autre → suivi menu intelligent
                return self._repondre_suivi_menu(question, session_id, session, llm)
    
    def _executer_remplacement_llm(self, parametres: Dict, session_id: str, 
                                    session: Dict, llm: str) -> Dict:
        """
        Exécute un remplacement de recette avec les paramètres extraits par le LLM.
        """
        menu_id = session.get('menu_id')
        if not menu_id:
            return {
                'reponse': "Je n'ai pas de menu sauvegardé à modifier. Génère d'abord un menu !",
                'session_id': session_id
            }
        
        source = parametres.get('source', '')
        destination = parametres.get('destination', '')
        
        # Si le LLM n'a pas trouvé les deux recettes, demander clarification
        if not source or not destination:
            recettes_menu = session.get('recettes_menu', [])
            if recettes_menu:
                liste = "\n".join([f"• {r.get('titre', '')}" for r in recettes_menu[:15]])
                return {
                    'reponse': f"Je n'ai pas compris quelle recette remplacer par quelle autre.\n\n📋 **Recettes de ton menu :**\n{liste}\n\n💡 Dis-moi par exemple : \"remplace [recette A] par [recette B]\"",
                    'session_id': session_id
                }
            return {
                'reponse': "Je n'ai pas compris. Peux-tu préciser quelle recette tu veux remplacer et par quoi ?",
                'session_id': session_id
            }
        
        # Effectuer le remplacement
        resultat = remplacer_recette_par_titre(
            menu_id=menu_id,
            titre_a_remplacer=source,
            titre_nouvelle_recette=destination,
            user_id=session_id
        )
        
        if resultat['success']:
            reponse = f"""{resultat['message']}

💡 Le menu a été mis à jour. Tu peux dire **"affiche le menu"** pour voir la version modifiée !"""
        else:
            reponse = f"❌ {resultat['message']}"
        
        sessions.add_message(session_id, 'assistant', reponse)
        
        return {
            'reponse': reponse,
            'session_id': session_id,
            'menu_id': menu_id
        }
    
    # ========================================================================
    # HANDLERS PRIVÉS (legacy - utilisés quand pas de menu)
    # ========================================================================
    
    def _convertir_intention_llm(self, result_llm: Dict) -> Dict:
        """
        Convertit le résultat de analyser_intention_llm au format attendu par le code existant.
        
        Args:
            result_llm: {'action': str, 'parametres': dict, 'confiance': float}
        
        Returns:
            {'intention': str, 'filtres': dict, 'mots_cles': list, 'sujet': str}
        """
        action = result_llm.get('action', 'conversation')
        parametres = result_llm.get('parametres', {})
        
        # Mapper les actions LLM vers les intentions existantes
        mapping = {
            'nouveau_menu': 'menu_semaine',
            'conversation': 'question_informative',
            'question_recette': 'recherche_recette',
            'liste_courses': 'liste_courses',
            'afficher_menu': 'affichage_menu',
            'remplacer_recette': 'modification_menu',
            'supprimer_recette': 'modification_menu',
            'modifier_organisation': 'modification_menu'
        }
        
        intention_convertie = mapping.get(action, 'question_informative')
        
        # Construire le format attendu
        return {
            'intention': intention_convertie,
            'filtres': {},  # Le LLM ne retourne pas de filtres structurés
            'mots_cles': [parametres.get('sujet', '')],
            'sujet': parametres.get('sujet', 'général'),
            'action_llm': action,  # Garder l'action originale pour référence
            'parametres_llm': parametres,
            'confiance': result_llm.get('confiance', 0.5)
        }
    
    def _est_demande_menu(self, intention: Dict, session: Dict) -> bool:
        """Vérifie si c'est une demande de menu."""
        return (
            intention['intention'] in ('menu_semaine', 'batch_cooking') 
            and not session['en_collecte_menu']
        )
    
    # NOTE: Les méthodes _est_demande_* ont été supprimées - on utilise maintenant le LLM
    # pour détecter l'intention (voir _traiter_question_menu_existant)
    
    def _afficher_menu_existant(self, session_id: str, session: Dict) -> Dict:
        """
        Affiche le menu existant (depuis la base de données si disponible).
        """
        menu_id = session.get('menu_id')
        
        if menu_id:
            # Récupérer le menu depuis la base (avec les modifications)
            menu_data = recuperer_menu(menu_id, user_id=session_id)
            if menu_data and menu_data.get('contenu'):
                contenu = menu_data.get('contenu', '')
                # Ajouter un message de contexte
                reponse = f"📋 **Voici ton menu actuel :**\n\n{contenu}"
                
                # Mentionner les modifications s'il y en a
                historique = menu_data.get('historique_modifications', [])
                if historique:
                    nb_modifs = len(historique)
                    reponse += f"\n\n📝 *{nb_modifs} modification(s) effectuée(s) sur ce menu.*"
                
                return {
                    'reponse': reponse,
                    'session_id': session_id,
                    'menu_id': menu_id
                }
        
        # Fallback: utiliser le dernier menu en mémoire
        dernier_menu = session.get('dernier_menu')
        if dernier_menu:
            return {
                'reponse': f"📋 **Voici ton menu :**\n\n{dernier_menu}",
                'session_id': session_id
            }
        
        return {
            'reponse': "Je n'ai pas de menu à afficher. Tu veux que j'en génère un nouveau ?",
            'session_id': session_id
        }
    
    # NOTE: _traiter_remplacement_recette a été remplacé par _executer_remplacement_llm
    # qui utilise les paramètres extraits par le LLM (source, destination)
    
    # NOTE: _identifier_recette_a_remplacer, _extraire_remplacement_specifique,
    # _extraire_jour_question, _extraire_raison_remplacement ont été supprimées
    # Le LLM extrait maintenant directement source/destination dans analyser_intention_llm
    
    def _suggerer_reorganisation_menu(self, question: str, session_id: str, session: Dict,
                                       llm: str, profile: str) -> Dict:
        """
        Suggère une réorganisation du menu basée sur les portions.
        Ex: "Le hachis parmentier est pour 8, répartis-le sur plusieurs jours"
        """
        # Identifier la recette mentionnée
        recettes = session.get('dernieres_recettes_mentionnees', [])
        question_lower = question.lower()
        
        recette_trouvee = None
        for recette in recettes:
            titre = recette.get('titre', '').lower()
            # Match partiel
            mots = [m for m in titre.split() if len(m) > 3]
            if any(mot in question_lower for mot in mots):
                recette_trouvee = recette
                break
        
        nb_personnes = session.get('contexte_menu', {}).get('personnes', 2)
        if not isinstance(nb_personnes, int):
            nb_personnes = 2
        
        if recette_trouvee:
            titre = recette_trouvee.get('titre', '')
            portions = recette_trouvee.get('portions_base', 4)
            
            # Calculer combien de fois cette recette devrait apparaître
            nb_utilisations = max(1, portions // nb_personnes)
            
            reponse = f"""📊 **Analyse de "{titre}"**

Cette recette est pour **{portions} personnes** et tu cuisines pour **{nb_personnes} personnes**.

🔄 **Organisation recommandée :**
- **Jour 1** : {titre} *(à préparer)*
"""
            for i in range(2, nb_utilisations + 1):
                reponse += f"- **Jour {i}** : Restes du {titre}\n"
            
            reponse += f"""
📝 **Cette recette devrait apparaître {nb_utilisations} fois dans ton menu** (1 préparation + {nb_utilisations - 1} restes).

---

⚠️ **Malheureusement, je ne peux pas encore modifier automatiquement le menu généré.**

**Options :**
1. 🔄 **Regénérer un nouveau menu** - Dis "génère un nouveau menu" et j'appliquerai mieux les règles de portions
2. ✏️ **Modifier manuellement** - Tu peux copier le menu et remplacer certains plats par "Restes du {titre}"

💡 *J'ai amélioré mes règles pour mieux gérer les portions à l'avenir !*

— ANI 🌿"""
        else:
            # Pas de recette identifiée, donner des conseils généraux
            reponse = f"""📊 **Optimisation des portions**

Tu cuisines pour **{nb_personnes} personnes**. Voici comment optimiser :

| Portions recette | Utilisation |
|-----------------|-------------|
| 2 pers. | 1 fois |
| 4 pers. | 2 fois (1 prep + 1 reste) |
| 6 pers. | 3 fois (1 prep + 2 restes) |
| 8 pers. | 4 fois (1 prep + 3 restes) |

🎯 **Objectif : ~10-12 recettes à préparer max par semaine**

Pour regénérer un menu optimisé, dis-moi "**génère un nouveau menu**" !

— ANI 🌿"""
        
        sessions.add_message(session_id, 'assistant', reponse)
        
        return {
            'reponse': reponse,
            'session_id': session_id
        }
    
    def _generer_liste_courses(self, question: str, session_id: str, session: Dict, llm: str) -> Dict:
        """Génère une liste de courses à partir du menu."""
        from core.llm.llm_service import appeler_llm
        
        # Chercher les recettes du menu (plusieurs sources possibles)
        recettes = session.get('dernieres_recettes_mentionnees', [])
        if not recettes:
            recettes = session.get('recettes_menu', [])
        
        if not recettes:
            return {
                'reponse': "Je n'ai pas de menu en mémoire pour générer une liste de courses. Peux-tu d'abord me demander un menu ?",
                'session_id': session_id
            }
        
        # Collecter tous les ingrédients
        tous_ingredients = []
        for recette in recettes:
            titre = recette.get('titre', 'Recette')
            ingredients = recette.get('ingredients', [])
            for ing in ingredients:
                if isinstance(ing, dict):
                    nom = ing.get('nom', '')
                    qte = ing.get('quantite', '')
                    unite = ing.get('unite', '')
                    tous_ingredients.append({
                        'nom': nom,
                        'quantite': qte,
                        'unite': unite,
                        'recette': titre
                    })
                else:
                    tous_ingredients.append({'nom': str(ing), 'recette': titre})
        
        # Formater les ingrédients pour le LLM
        ingredients_str = "\n".join([
            f"- {ing.get('quantite', '')} {ing.get('unite', '')} {ing.get('nom', '')} (pour {ing.get('recette', '')})"
            for ing in tous_ingredients
        ])
        
        prompt = f"""Tu es ANI, un assistant culinaire. L'utilisateur a un menu de la semaine et veut sa liste de courses.

INGRÉDIENTS DE TOUTES LES RECETTES DU MENU:
{ingredients_str}

CONSIGNES:
1. Regroupe les ingrédients par catégorie (Fruits & Légumes, Viandes & Poissons, Produits laitiers, Épicerie, etc.)
2. Fusionne les ingrédients identiques en additionnant les quantités
3. Arrondis les quantités pour faciliter les courses (ex: 350g → 400g)
4. Utilise des emojis pour chaque catégorie
5. Format liste à puces simple et claire
6. Ajoute une note sur les ingrédients de base supposés déjà présents (sel, poivre, huile d'olive...)

Génère une liste de courses pratique et bien organisée:"""

        reponse = appeler_llm(
            prompt,
            temperature=0.5,
            llm=llm,
            metadata={'feature': 'liste_courses', 'nb_recettes': len(recettes)}
        )
        
        if not reponse:
            reponse = "Désolé, je n'ai pas pu générer la liste de courses. Réessaie dans quelques instants."
        
        sessions.add_message(session_id, 'assistant', reponse)
        
        return {
            'reponse': reponse,
            'session_id': session_id
        }
    
    def _demarrer_dialogue_menu(self, question: str, session_id: str, session: Dict, 
                                 intention: Dict, llm: str) -> Dict:
        """Démarre le dialogue de collecte pour un menu."""
        session['en_collecte_menu'] = True
        
        # Détecter le mode dans la question
        mode_detecte, etape_depart = self._detecter_mode_cuisine(question)
        
        session['contexte_menu'] = {
            'filtres': intention.get('filtres', {}),
            'infos_collectees': {'mode': mode_detecte} if mode_detecte else {},
            'etape': etape_depart
        }
        
        # Générer la première question
        prompt = get_dialogue_prompt(question, mode_detecte)
        reponse = appeler_llm(
            prompt, 
            temperature=0.5, 
            llm=llm,
            metadata={'feature': 'dialogue_menu_start', 'mode_detecte': mode_detecte or 'none'}
        )
        
        if mode_detecte:
            print(f"📝 Mode détecté: {mode_detecte} → Question 2/4")
        else:
            print("📝 Question 1/4 : Mode de cuisine")
        
        if not reponse:
            return {'error': "Le LLM n'a pas répondu", 'session_id': session_id}
        
        sessions.add_message(session_id, 'assistant', reponse)
        
        return {
            'reponse': reponse,
            'session_id': session_id,
            'en_conversation': True,
            'etape': f'{etape_depart}/4'
        }
    
    def _continuer_dialogue_menu(self, question: str, session_id: str, session: Dict, llm: str) -> Dict:
        """Continue le dialogue de collecte du menu."""
        etape_actuelle = session['contexte_menu'].get('etape', 1)
        session['contexte_menu']['etape'] = etape_actuelle + 1
        
        # Construire l'historique
        historique_str = "\n\n".join([
            f"{'User' if msg['role'] == 'user' else 'Assistant'}: {msg['content']}"
            for msg in session['historique'][:-1]
        ])
        
        # Déterminer la prochaine question
        etapes = {
            2: "NOMBRE DE PERSONNES (juste le chiffre)",
            3: "EXCLUSIONS (repas à exclure ou 'aucune')",
            4: "CONTRAINTES (contraintes spécifiques ou 'aucune')"
        }
        prochaine = etapes.get(etape_actuelle + 1, "TERMINE")
        
        prompt = get_dialogue_suite_prompt(question, historique_str, etape_actuelle + 1, prochaine)
        reponse = appeler_llm(
            prompt, 
            temperature=0.5, 
            llm=llm,
            metadata={'feature': 'dialogue_menu_continue', 'etape': etape_actuelle + 1}
        )
        
        print(f"📝 Étape {etape_actuelle + 1}/4 : {prochaine}")
        
        if not reponse:
            return {'error': "Le LLM n'a pas répondu", 'session_id': session_id}
        
        sessions.add_message(session_id, 'assistant', reponse)
        
        # Vérifier si toutes les infos sont collectées
        if "INFOS_COMPLETES:" in reponse:
            return self._finaliser_collecte(reponse, session_id, session)
        
        return {
            'reponse': reponse,
            'session_id': session_id,
            'en_conversation': True
        }
    
    def _finaliser_collecte(self, reponse: str, session_id: str, session: Dict) -> Dict:
        """Finalise la collecte et prépare le streaming."""
        contexte = reponse.split("INFOS_COMPLETES:")[1].strip()
        
        # Vérifier que les 4 infos sont présentes
        infos_requises = ['mode', 'personnes', 'exclusions', 'contraintes']
        if not all(info in contexte.lower() for info in infos_requises):
            print(f"⚠️ Infos incomplètes : {contexte}")
            reponse_clean = reponse.split("INFOS_COMPLETES:")[0].strip()
            if not reponse_clean:
                reponse_clean = "J'ai besoin de quelques infos supplémentaires."
            return {
                'reponse': reponse_clean,
                'session_id': session_id,
                'en_conversation': True
            }
        
        # OK, on a tout
        session['contexte_menu']['infos_collectees'] = contexte
        session['en_collecte_menu'] = False
        
        reponse_affichage = reponse.split("INFOS_COMPLETES:")[0].strip()
        
        # Toujours générer un récap formaté pour être sûr qu'il soit complet
        # Parser le contexte pour générer un joli récap
        import re
        mode_match = re.search(r'mode=([^,]+)', contexte)
        pers_match = re.search(r'personnes=(\d+)', contexte)
        excl_match = re.search(r'exclusions=([^,]+)', contexte)
        contr_match = re.search(r'contraintes=(.+)$', contexte)
        
        mode = mode_match.group(1) if mode_match else "batch_leger"
        personnes = pers_match.group(1) if pers_match else "2"
        exclusions = excl_match.group(1) if excl_match else "aucune"
        contraintes = contr_match.group(1) if contr_match else "aucune"
        
        # Formater le mode pour l'affichage
        mode_display = {
            'batch_cooking': 'Batch cooking (3h dimanche)',
            'batch_leger': 'Batch léger (1h30 dimanche)',
            'au_fil_eau': 'Au fil de l\'eau'
        }.get(mode, mode)
        
        reponse_affichage = f"""C'est noté ! Voici ton récapitulatif :

📋 **Mode** : {mode_display}
👥 **Personnes** : {personnes}
🚫 **Exclusions** : {exclusions}
⚠️ **Contraintes** : {contraintes}

Je génère ton menu personnalisé... 🎨"""
        
        print(f"✅ Contexte collecté : {contexte}")
        
        return {
            'reponse': reponse_affichage,
            'session_id': session_id,
            'streaming': True,
            'contexte_collecte': contexte
        }
    
    def _repondre_suivi_menu(self, question: str, session_id: str, session: Dict, llm: str) -> Dict:
        """
        Répond aux questions de suivi sur un menu.
        
        Le LLM a accès au menu + recettes alternatives pour pouvoir répondre intelligemment.
        """
        # Construire l'historique récent
        historique_str = ""
        for msg in session['historique'][-10:]:
            role = "Utilisateur" if msg['role'] == 'user' else "Assistant"
            historique_str += f"\n{role}: {msg['content'][:500]}..."
        
        # Construire la liste des recettes du menu
        recettes_menu = self._formater_recettes_rag(session.get('recettes_menu', []))
        
        # Ajouter des recettes alternatives de la base pour les suggestions
        # Récupérer des recettes variées pour proposer des alternatives
        recettes_alternatives = self._get_recettes_alternatives(session)
        
        recettes_rag = recettes_menu
        if recettes_alternatives:
            recettes_rag += f"\n\n### 📦 AUTRES RECETTES DISPONIBLES (pour alternatives)\n{recettes_alternatives}"
        
        prompt = get_suivi_menu_prompt(
            question=question,
            menu_genere=session['dernier_menu'],
            historique_str=historique_str,
            recettes_rag=recettes_rag
        )
        
        reponse = appeler_llm(
            prompt, 
            temperature=0.7, 
            llm=llm,
            metadata={'feature': 'suivi_menu', 'has_menu': True}
        )
        if not reponse:
            reponse = "Désolé, je n'ai pas pu répondre. Peux-tu reformuler ?"
        
        sessions.add_message(session_id, 'assistant', reponse)
        
        return {
            'reponse': reponse,
            'session_id': session_id
        }
    
    def _get_recettes_alternatives(self, session: Dict) -> str:
        """
        Récupère des recettes alternatives variées pour proposer des remplacements.
        Exclut les recettes déjà dans le menu.
        """
        try:
            from database import get_collection
            
            # Récupérer les titres des recettes du menu actuel
            recettes_menu = session.get('recettes_menu', [])
            titres_menu = {r.get('titre', '').lower() for r in recettes_menu if r.get('titre')}
            
            # Rechercher des recettes variées (différents types)
            alternatives = []
            collection = get_collection()
            
            # Chercher des plats principaux variés
            for critere in ['poisson', 'végétarien', 'bœuf', 'agneau', 'rapide']:
                recettes = list(collection.find({
                    'type_repas': 'plat_principal',
                    '$or': [
                        {'titre': {'$regex': critere, '$options': 'i'}},
                        {'ingredients': {'$regex': critere, '$options': 'i'}}
                    ]
                }).limit(5))
                
                for r in recettes:
                    titre = r.get('titre', '').lower()
                    if titre not in titres_menu and r not in alternatives:
                        alternatives.append(r)
            
            # Limiter à 20 alternatives
            alternatives = alternatives[:20]
            
            if not alternatives:
                return ""
            
            # Formater
            lines = []
            for r in alternatives:
                info = formater_recette_avec_lien(r)
                lines.append(f"• {info}")
            
            return "\n".join(lines)
            
        except Exception as e:
            print(f"⚠️ Erreur récupération alternatives: {e}")
            return ""
    
    def _repondre_question_generale(self, question: str, session_id: str, session: Dict,
                                     intention: Dict, llm: str) -> Dict:
        """Répond à une question générale (recherche de recettes, etc.)."""
        # Récupérer le profil de la session
        profile = session.get('profile', 'hashimoto_modere')
        user_id = f"profile_{profile}"
        
        # Rechercher des recettes
        recettes = self._rechercher_recettes(intention, question)
        
        # 🛡️ GUARDRAIL 3: Filtrer les recettes selon le profil utilisateur
        if profile == 'open_bar':
            # Mode Open Bar : pas de filtrage, toutes les recettes sont présentées
            recettes_valides = recettes
            recettes_rejetees = []
        else:
            # Filtrer selon les contraintes Hashimoto
            recettes_valides, recettes_rejetees = filtrer_recettes_valides(recettes, user_id)
            
            if recettes_rejetees:
                logs_guardrails('recettes_filtered_search', {
                    'total': len(recettes),
                    'valides': len(recettes_valides),
                    'rejetees': len(recettes_rejetees)
                })
        
        if not recettes_valides:
            reponse = "Je n'ai pas trouvé de recettes correspondant à ta recherche. Essaie avec d'autres critères !"
        else:
            # Sauvegarder les recettes mentionnées dans la session
            session['dernieres_recettes_mentionnees'] = recettes_valides[:15]
            
            # Formater et présenter les recettes valides
            # Limiter à 15 recettes maximum pour ne pas surcharger la réponse
            recettes_info = []
            for r in recettes_valides[:15]:
                info = formater_recette_avec_lien(r)
                recettes_info.append(info)
            
            recettes_liste = "\n".join([f"{i+1}. {info}" for i, info in enumerate(recettes_info)])
            prompt = get_presentation_recettes_prompt(question, recettes_liste, len(recettes_valides), profile)
            reponse = appeler_llm(
                prompt, 
                temperature=0.7, 
                llm=llm,
                metadata={'feature': 'presentation_recettes', 'nb_recettes': len(recettes_valides), 'profile': profile}
            )
            
            if not reponse:
                # Fallback simple
                reponse = "🍽️ **Recettes trouvées:**\n\n" + "\n".join([f"• {info}" for info in recettes_info])
        
        # 🛡️ GUARDRAIL 4: Valider la réponse finale
        contexte_guardrail = getattr(self, '_contexte_guardrail', {})
        is_valid, reponse_finale = valider_reponse(reponse, contexte_guardrail)
        
        if not is_valid:
            reponse_finale = generer_message_fallback()
        
        sessions.add_message(session_id, 'assistant', reponse_finale)
        
        return {
            'reponse': reponse_finale,
            'session_id': session_id
        }
    
    def _repondre_question_informative(self, question: str, session_id: str, session: Dict,
                                        intention: Dict, llm: str, profile: str) -> Dict:
        """Répond aux questions informatives sur la nutrition, Hashimoto, etc."""
        from core.llm.prompts import get_system_prompt
        
        sujet = intention.get('sujet', 'général')
        print(f"ℹ️ Question informative détectée - Sujet: {sujet}")
        
        # Adapter le contexte selon le profil
        if profile == 'open_bar':
            contexte_profil = "L'utilisateur n'a pas de restriction alimentaire particulière. Réponds de manière générale et accessible."
        else:
            contexte_profil = "L'utilisateur suit un régime adapté à Hashimoto. Tu peux mentionner les liens avec cette condition."
        
        prompt = f"""{get_system_prompt(profile)}

## 🎯 TA MISSION

Tu es un expert en nutrition, spécialisé dans l'alimentation anti-inflammatoire et la thyroïdite de Hashimoto.
L'utilisateur te pose une question INFORMATIVE (pas une recherche de recettes).

{contexte_profil}

## 📚 CONSIGNES

1. Réponds de manière claire, pédagogique et bienveillante
2. Utilise des emojis pour rendre la réponse agréable à lire
3. Structure ta réponse avec des paragraphes courts
4. Si pertinent, fais le lien avec l'alimentation et les recettes que tu peux proposer
5. Ne propose PAS de recettes à moins que ce soit explicitement demandé
6. Reste dans ton domaine d'expertise (nutrition, alimentation, Hashimoto)
7. Pour les questions médicales précises, rappelle de consulter un professionnel de santé

## ❓ QUESTION DE L'UTILISATEUR

{question}

Réponds maintenant de manière informative et chaleureuse :"""

        reponse = appeler_llm(
            prompt,
            temperature=0.7,
            llm=llm,
            metadata={'feature': 'question_informative', 'sujet': sujet, 'profile': profile}
        )
        
        if not reponse:
            reponse = "Désolé, je n'ai pas pu répondre à ta question. Peux-tu la reformuler ?"
        
        sessions.add_message(session_id, 'assistant', reponse)
        
        return {
            'reponse': reponse,
            'session_id': session_id
        }
    
    # ========================================================================
    # MÉTHODES UTILITAIRES
    # ========================================================================
    
    def _detecter_mode_cuisine(self, question: str) -> Tuple[Optional[str], int]:
        """Détecte le mode de cuisine dans la question."""
        q = question.lower()
        
        if 'batch cooking' in q or ('batch' in q and 'léger' not in q and 'leger' not in q):
            return 'batch_cooking', 2
        elif 'batch léger' in q or 'batch leger' in q:
            return 'batch_leger', 2
        elif 'au fil' in q or 'jour le jour' in q or 'rapide' in q:
            return 'au_fil_eau', 2
        
        return None, 1
    
    def _rechercher_recettes(self, intention: Dict, question: str) -> List[Dict]:
        """Recherche des recettes selon l'intention."""
        from core.search.search_service import rechercher_recettes
        
        # Utiliser la fonction rechercher_recettes qui gère le cas spécial de recherche par titre
        recettes = rechercher_recettes(intention, question)
        
        return recettes
    
    def _rechercher_recettes_menu(self, question: str) -> List[Dict]:
        """Recherche des recettes pour un menu complet."""
        recettes = []
        
        # Rechercher par type de repas pour avoir une bonne variété
        for type_repas in ['petit_dejeuner', 'entree', 'plat_principal', 'dessert', 'accompagnement']:
            filtres_type = {'type_repas': type_repas}
            recettes.extend(recherche_filtres(filtres_type, limit=15))  # 15 au lieu de 5
        
        # Compléter avec recherche sémantique pour diversifier
        if len(recettes) < 50:
            recettes_sem = recherche_vectorielle(question, limit=40)  # 40 au lieu de 20
            
            ids_existants = {str(r['_id']) for r in recettes}
            for r in recettes_sem:
                if str(r['_id']) not in ids_existants:
                    recettes.append(r)
        
        print(f"📚 Recettes trouvées pour menu: {len(recettes)} (filtrées + sémantiques)")
        return recettes
    
    def _extraire_infos_recettes(self, recettes: List[Dict]) -> List[Dict]:
        """Extrait les infos essentielles des recettes pour la session."""
        return [
            {
                'titre': r.get('titre', 'Sans titre'),
                'url': r.get('url') or r.get('source_url', ''),
                'type_repas': r.get('type_repas', 'plat'),
                'temps_total': r.get('temps_total', '?'),
                'ig': r.get('ig', '?'),
                'score_hashimoto': r.get('score_hashimoto', '?')
            }
            for r in recettes
        ]
    
    def _formater_recettes_rag(self, recettes: List[Dict]) -> str:
        """Formate les recettes du RAG avec leurs liens."""
        lignes = []
        for r in recettes:
            url = r.get('url', '')
            titre = r.get('titre', 'Sans titre')
            if url:
                lignes.append(f"- [{titre}]({url}) ({r.get('type_repas', 'plat')}, {r.get('temps_total', '?')}min, IG {r.get('ig', '?')})")
            else:
                lignes.append(f"- {titre} ({r.get('type_repas', 'plat')}, {r.get('temps_total', '?')}min) - pas de lien")
        return "\n".join(lignes)
    
    # NOTE: _detecter_question_suivi_recette et _trouver_recette_referencee ont été supprimées
    # Le LLM dans _repondre_suivi_menu comprend maintenant le contexte et répond intelligemment
    
    def _formater_recette_complete(self, recette: Dict) -> str:
        """Formate toutes les données d'une recette pour le LLM."""
        lignes = []
        
        # Infos de base
        lignes.append(f"TITRE: {recette.get('titre', 'Sans titre')}")
        if recette.get('description'):
            lignes.append(f"DESCRIPTION: {recette.get('description')}")
        if recette.get('url'):
            lignes.append(f"URL: {recette.get('url')}")
        
        # Caractéristiques
        lignes.append("\n--- CARACTÉRISTIQUES ---")
        if recette.get('type_repas'):
            lignes.append(f"Type: {recette.get('type_repas')}")
        if recette.get('difficulte'):
            lignes.append(f"Difficulté: {recette.get('difficulte')}")
        if recette.get('portions_base'):
            unite = recette.get('portion_unitaire', 'part')
            lignes.append(f"Portions: {recette.get('portions_base')} {unite}s")
        if recette.get('kitchen_appliance'):
            lignes.append(f"Appareil: {recette.get('kitchen_appliance')}")
        
        # Temps
        lignes.append("\n--- TEMPS ---")
        if recette.get('temps_preparation'):
            lignes.append(f"Préparation: {recette.get('temps_preparation')} min")
        if recette.get('temps_cuisson'):
            lignes.append(f"Cuisson: {recette.get('temps_cuisson')} min")
        if recette.get('temps_repos'):
            lignes.append(f"Repos: {recette.get('temps_repos')} min")
        if recette.get('temps_total'):
            lignes.append(f"Total: {recette.get('temps_total')} min")
        
        # Ingrédients
        ingredients = recette.get('ingredients', [])
        if ingredients:
            lignes.append(f"\n--- INGRÉDIENTS ({len(ingredients)}) ---")
            for ing in ingredients:
                if isinstance(ing, dict):
                    nom = ing.get('nom', '')
                    qte = ing.get('quantite', '')
                    unite = ing.get('unite', '')
                    if qte and unite:
                        lignes.append(f"- {qte} {unite} {nom}")
                    elif qte:
                        lignes.append(f"- {qte} {nom}")
                    else:
                        lignes.append(f"- {nom}")
                else:
                    lignes.append(f"- {ing}")
        
        # Instructions
        instructions = recette.get('instructions', [])
        if instructions:
            lignes.append(f"\n--- ÉTAPES DE PRÉPARATION ({len(instructions)}) ---")
            groupe_actuel = None
            for instr in instructions:
                if isinstance(instr, dict):
                    groupe = instr.get('groupe', '')
                    if groupe and groupe != groupe_actuel:
                        lignes.append(f"\n{groupe}:")
                        groupe_actuel = groupe
                    texte = instr.get('texte', '')
                    num = instr.get('id', '')
                    lignes.append(f"{num}. {texte}")
                else:
                    lignes.append(f"- {instr}")
        
        # Valeurs nutritionnelles
        valeurs = recette.get('valeurs_nutritionnelles', {})
        par_part = valeurs.get('par_part', {})
        totales = valeurs.get('totales', {})
        if par_part:
            lignes.append("\n--- VALEURS NUTRITIONNELLES ---")
            lignes.append("Par part:")
            if par_part.get('calories'):
                lignes.append(f"  Calories: {par_part.get('calories')} kcal")
            if par_part.get('proteines_g'):
                lignes.append(f"  Protéines: {par_part.get('proteines_g')} g")
            if par_part.get('glucides_g'):
                lignes.append(f"  Glucides: {par_part.get('glucides_g')} g")
            if par_part.get('lipides_g'):
                lignes.append(f"  Lipides: {par_part.get('lipides_g')} g")
            if par_part.get('fibres_g'):
                lignes.append(f"  Fibres: {par_part.get('fibres_g')} g")
        if totales and totales.get('calories'):
            lignes.append(f"Total recette: {totales.get('calories')} kcal")
        
        # Infos Hashimoto
        lignes.append("\n--- INFOS SANTÉ ---")
        if recette.get('score_hashimoto') is not None:
            lignes.append(f"Score Hashimoto: {recette.get('score_hashimoto')}/10")
        if recette.get('ig'):
            lignes.append(f"Indice glycémique: {recette.get('ig')}")
        if recette.get('ingredients_benefiques'):
            lignes.append(f"Ingrédients bénéfiques: {', '.join(recette.get('ingredients_benefiques'))}")
        if recette.get('ingredients_problematiques'):
            lignes.append(f"Ingrédients à limiter: {', '.join(recette.get('ingredients_problematiques'))}")
        
        # Conservation / Batch
        if recette.get('batch_friendly') or recette.get('conservation_jours') or recette.get('conseils_batch'):
            lignes.append("\n--- CONSERVATION & BATCH ---")
            if recette.get('batch_friendly'):
                lignes.append("Adapté au batch cooking: Oui")
            if recette.get('conservation_jours'):
                lignes.append(f"Conservation: {recette.get('conservation_jours')} jours")
            if recette.get('conseils_batch'):
                lignes.append(f"Conseils: {recette.get('conseils_batch')}")
        
        return "\n".join(lignes)
    
    def _repondre_question_recette_llm(self, question: str, recette: Dict, session: Dict) -> str:
        """Utilise le LLM pour répondre à une question sur une recette."""
        from core.llm.llm_service import appeler_llm
        
        titre = recette.get('titre', 'cette recette')
        url = recette.get('url', '')
        recette_formatee = self._formater_recette_complete(recette)
        
        prompt = f"""Tu es ANI, un assistant culinaire expert. L'utilisateur te pose une question sur une recette qu'il a vue précédemment.

DONNÉES COMPLÈTES DE LA RECETTE:
{recette_formatee}

QUESTION DE L'UTILISATEUR: {question}

CONSIGNES:
- Réponds de manière précise et concise à la question posée
- Utilise UNIQUEMENT les données fournies ci-dessus
- Si l'info demandée n'est pas dans les données, dis-le clairement
- Formate ta réponse avec des emojis et du markdown pour la rendre agréable
- Si pertinent, mentionne le lien vers la recette: {url}
- Ne répète pas toute la recette, réponds juste à la question

RÉPONSE:"""

        reponse = appeler_llm(
            prompt,
            temperature=0.5,
            llm=session.get('llm', 'gemini'),
            metadata={'feature': 'question_suivi_recette', 'recette': titre}
        )
        
        if not reponse:
            # Fallback si le LLM ne répond pas
            return f"Je n'ai pas pu traiter ta question sur **{titre}**. Consulte [la recette complète]({url}) pour plus d'infos."
        
        return reponse


# ============================================================================
# INSTANCE GLOBALE ET FONCTIONS PUBLIQUES
# ============================================================================

_agent = None


def get_agent(llm: str = 'gemini') -> Agent:
    """Récupère ou crée l'instance de l'agent."""
    global _agent
    if _agent is None:
        _agent = Agent(llm)
    return _agent


def traiter_question(question: str, session_id: str = None, llm: str = None, profile: str = None) -> Dict:
    """Fonction publique pour traiter une question."""
    return get_agent(llm).traiter_question(question, session_id, llm, profile)


def generer_menu_stream(question: str, contexte: str, session_id: str, llm: str = None, profile: str = None):
    """Fonction publique pour le streaming du menu."""
    return get_agent(llm).generer_menu_stream(question, contexte, session_id, llm, profile)


def get_session(session_id: str) -> Optional[Dict]:
    """Récupère une session."""
    return sessions.get(session_id)


def clear_session(session_id: str) -> bool:
    """Supprime une session."""
    return sessions.delete(session_id)

