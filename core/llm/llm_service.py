#!/usr/bin/env python3
"""Service LLM pour interactions avec Ollama et Gemini."""

import requests
from typing import Dict

from config import (
    OLLAMA_URL, OLLAMA_MODEL, OLLAMA_TIMEOUT, OLLAMA_TEMPERATURE, OLLAMA_NUM_CTX, OLLAMA_NUM_PREDICT,
    GEMINI_API_KEY, GEMINI_MODEL, GEMINI_TEMPERATURE, DEFAULT_LLM
)
from core.llm.prompts import get_suggestion_llm_prompt, get_generer_recettes_prompt

# Utiliser le wrapper LangChain pour tracer les appels avec LangSmith
try:
    from core.llm.langchain_wrapper import appel_gemini_avec_trace
    GEMINI_AVAILABLE = bool(GEMINI_API_KEY)
except ImportError:
    GEMINI_AVAILABLE = False


def appeler_ollama(prompt: str, temperature: float = None, max_retries: int = 3) -> str:
    """Appelle Ollama et retourne la réponse."""
    if temperature is None:
        temperature = OLLAMA_TEMPERATURE
    
    for tentative in range(max_retries):
        try:
            response = requests.post(
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": temperature,
                        "num_ctx": OLLAMA_NUM_CTX,
                        "num_predict": OLLAMA_NUM_PREDICT
                    }
                },
                timeout=OLLAMA_TIMEOUT
            )
            response.raise_for_status()
            return response.json()['response']
        except requests.exceptions.Timeout:
            if tentative < max_retries - 1:
                print(f"⚠️ Timeout Ollama (tentative {tentative + 1}/{max_retries})")
                continue
            else:
                print("❌ Ollama timeout après toutes les tentatives")
                return ""
        except requests.exceptions.ConnectionError:
            print("❌ Ollama non accessible")
            return ""
        except Exception as e:
            print(f"❌ Erreur Ollama: {e}")
            return ""


# Prompt système par défaut (court, utilisé quand system_prompt n'est pas fourni)
DEFAULT_SYSTEM_PROMPT = """Tu es ANI (Assistant Nutritionnel Intelligent), un assistant chaleureux expert en planification de menus.
Tu tutoies l'utilisateur, utilises des émojis avec modération, et signes tes réponses importantes avec "— ANI 🌿"."""

def appeler_gemini(prompt: str, temperature: float = None, max_retries: int = 3, metadata: Dict = None, system_prompt: str = None) -> str:
    """
    Appelle Gemini via LangChain avec traçage LangSmith.
    
    Args:
        prompt: Prompt utilisateur à envoyer
        temperature: Température (0-1)
        max_retries: Nombre de tentatives
        metadata: Métadonnées pour le traçage LangSmith
        system_prompt: Prompt système (optionnel, sinon utilise DEFAULT_SYSTEM_PROMPT)
    
    Returns:
        Réponse du modèle
    """
    if not GEMINI_AVAILABLE:
        print("❌ Gemini non disponible (API key manquante ou module non installé)")
        return ""
    
    if temperature is None:
        temperature = GEMINI_TEMPERATURE
    
    # Utiliser le prompt système passé ou le défaut
    effective_system_prompt = system_prompt or DEFAULT_SYSTEM_PROMPT
    
    # Métadonnées par défaut pour LangSmith
    trace_metadata = {
        'service': 'llm_service',
        'model': GEMINI_MODEL,
        'temperature': temperature,
        **(metadata or {})
    }
    
    for tentative in range(max_retries):
        try:
            # Utiliser le wrapper LangChain pour traçage automatique
            response = appel_gemini_avec_trace(
                system_prompt=effective_system_prompt,
                user_prompt=prompt,
                temperature=temperature,
                metadata=trace_metadata
            )
            return response
        except Exception as e:
            if tentative < max_retries - 1:
                print(f"⚠️ Erreur Gemini (tentative {tentative + 1}/{max_retries}): {e}")
                continue
            else:
                print(f"❌ Gemini erreur après toutes les tentatives: {e}")
                return ""
    return ""


def appeler_llm(prompt: str, temperature: float = None, llm: str = None, max_retries: int = 3, metadata: Dict = None, system_prompt: str = None) -> str:
    """Appelle le LLM spécifié (llama ou gemini) et retourne la réponse.
    
    Args:
        prompt: Prompt utilisateur (human message)
        temperature: Température (0-1)
        llm: Modèle à utiliser ('gemini' ou 'ollama')
        max_retries: Nombre de tentatives
        metadata: Métadonnées pour le traçage
        system_prompt: Prompt système optionnel (sinon utilise le défaut)
    """
    if llm is None:
        llm = DEFAULT_LLM
    
    print(f"🤖 Appel LLM: {llm}")
    
    if llm == 'gemini':
        return appeler_gemini(prompt, temperature, max_retries, metadata, system_prompt)
    else:
        # Pour Ollama, on concatène system + human si system_prompt est fourni
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
        return appeler_ollama(full_prompt, temperature, max_retries)


def generer_suggestion_llm_rapide(type_repas: str, filtres: Dict = None, llm: str = None) -> str:
    """Génère une suggestion rapide de recette compatible Hashimoto."""
    
    criteres = ["Compatible Hashimoto"]
    if filtres:
        if filtres.get('ig'):
            criteres.append(f"IG {filtres['ig']}")
        if filtres.get('hashimoto_min'):
            criteres.append(f"Score ≥{filtres['hashimoto_min']}/10")
    
    criteres_str = ", ".join(criteres)
    
    # Utiliser le prompt centralisé
    prompt = get_suggestion_llm_prompt(type_repas, criteres_str)

    try:
        suggestion = appeler_llm(
            prompt, 
            temperature=0.8, 
            llm=llm,
            metadata={'feature': 'suggestion_rapide', 'type_repas': type_repas}
        )
        if suggestion:
            return f"💡 _{suggestion.strip()}_"
        else:
            return f"💡 _Suggestion {type_repas} compatible Hashimoto_"
    except Exception:
        return f"💡 _Suggestion {type_repas} compatible Hashimoto_"


def generer_recettes_llm(question: str, intention: Dict, nb_recettes: int = 5, llm: str = None) -> str:
    """Génère des recettes Hashimoto quand la base est insuffisante."""
    
    criteres = ["Compatible Hashimoto (score ≥7/10)", "Sans gluten", "Sans produits laitiers", "Sans soja"]
    filtres = intention.get('filtres', {})
    if filtres.get('ig'):
        criteres.append(f"IG {filtres['ig']}")
    if filtres.get('hashimoto_min'):
        criteres.append(f"Score Hashimoto ≥ {filtres['hashimoto_min']}/10")
    if filtres.get('temps_max'):
        criteres.append(f"Max {filtres['temps_max']} minutes")
    if filtres.get('batch_friendly'):
        criteres.append("Adaptées au batch cooking 🔄")
    if filtres.get('difficulte'):
        criteres.append(f"Difficulté {filtres['difficulte']}")
    if filtres.get('ingredient'):
        criteres.append(f"Avec {filtres['ingredient']}")
    
    criteres_str = "\n- ".join(criteres)
    
    # Utiliser le prompt centralisé
    prompt = get_generer_recettes_prompt(question, criteres_str, nb_recettes)

    try:
        return appeler_llm(
            prompt, 
            temperature=0.8, 
            llm=llm,
            metadata={'feature': 'generer_recettes', 'nb_recettes': nb_recettes}
        )
    except Exception as e:
        return f"❌ Impossible de générer des suggestions: {e}"
