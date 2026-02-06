#!/usr/bin/env python3
"""
Wrapper LangChain pour l'agent ANI avec traçage LangSmith.
Tous les appels Gemini passent par LangChain pour un traçage unifié.
"""

import os
from typing import Dict, List, Optional
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate

load_dotenv()

# Configuration
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-2.0-flash')

# Initialiser le modèle LangChain avec Gemini
llm = ChatGoogleGenerativeAI(
    model=GEMINI_MODEL,
    google_api_key=GEMINI_API_KEY,
    temperature=0.7,
    convert_system_message_to_human=True  # Gemini ne supporte pas system messages nativement
)


def appel_gemini_avec_trace(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.7,
    metadata: Optional[Dict] = None
) -> str:
    """
    Appel à Gemini via LangChain avec traçage automatique dans LangSmith.
    
    Args:
        system_prompt: Instructions système
        user_prompt: Requête utilisateur
        temperature: Température du modèle
        metadata: Métadonnées additionnelles pour le traçage
    
    Returns:
        Réponse du modèle
    """
    # Créer le modèle avec température personnalisée
    model = ChatGoogleGenerativeAI(
        model=GEMINI_MODEL,
        google_api_key=GEMINI_API_KEY,
        temperature=temperature,
        convert_system_message_to_human=True
    )
    
    # Construire les messages
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt)
    ]
    
    # Appel avec métadonnées pour LangSmith
    config = {"metadata": metadata} if metadata else {}
    
    response = model.invoke(messages, config=config)
    return response.content


def appel_gemini_avec_prompt_template(
    template: str,
    variables: Dict[str, str],
    temperature: float = 0.7,
    metadata: Optional[Dict] = None
) -> str:
    """
    Appel à Gemini avec un template de prompt LangChain.
    
    Args:
        template: Template du prompt avec {variables}
        variables: Dictionnaire des variables à injecter
        temperature: Température du modèle
        metadata: Métadonnées pour le traçage
    
    Returns:
        Réponse du modèle
    """
    # Créer le prompt template
    prompt = ChatPromptTemplate.from_template(template)
    
    # Créer la chaîne LangChain
    chain = prompt | llm
    
    # Invoker avec métadonnées
    config = {"metadata": metadata} if metadata else {}
    
    response = chain.invoke(variables, config=config)
    return response.content


def generer_reponse_agent(
    question: str,
    contexte: str,
    historique: Optional[List[Dict]] = None,
    metadata: Optional[Dict] = None
) -> str:
    """
    Génère une réponse de l'agent avec traçage complet.
    
    Args:
        question: Question de l'utilisateur
        contexte: Contexte récupéré (recettes, infos)
        historique: Historique de conversation (optionnel)
        metadata: Métadonnées pour le traçage
    
    Returns:
        Réponse générée
    """
    system_prompt = """Tu es ANI (Assistant Nutritionnel Intelligent), un agent conversationnel spécialisé.
Tu aides les utilisateurs à trouver des recettes adaptées à leurs besoins nutritionnels,
notamment pour une alimentation compatible avec la thyroïdite d'Hashimoto.

Présente-toi toujours comme "ANI" et signe tes réponses importantes avec "— ANI 🌿".
Réponds de manière claire, structurée et bienveillante."""

    user_prompt = f"""Question: {question}

Contexte disponible:
{contexte}
"""

    if historique:
        historique_str = "\n".join([
            f"User: {h.get('question', '')}\nAssistant: {h.get('response', '')}"
            for h in historique[-3:]  # Garder seulement les 3 derniers échanges
        ])
        user_prompt += f"\n\nHistorique récent:\n{historique_str}"

    # Ajouter des métadonnées pour le traçage
    trace_metadata = {
        "agent": "ani",
        "type": "conversation",
        "has_history": bool(historique),
        **(metadata or {})
    }

    return appel_gemini_avec_trace(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        temperature=0.7,
        metadata=trace_metadata
    )


# Test de base
if __name__ == '__main__':
    print("🧪 Test du wrapper LangChain avec traçage LangSmith\n")
    
    # Test simple
    response = appel_gemini_avec_trace(
        system_prompt="Tu es un assistant culinaire.",
        user_prompt="Quelle est la différence entre un gratin et un clafoutis ?",
        metadata={"test": "simple_call", "category": "cooking"}
    )
    
    print("Réponse:", response[:200], "...\n")
    
    # Test avec template
    template = """Tu es un expert en nutrition.
    
Question: {question}
Type de cuisine: {cuisine_type}

Réponds de manière concise."""
    
    response2 = appel_gemini_avec_prompt_template(
        template=template,
        variables={
            "question": "Quels sont les bienfaits des légumes verts ?",
            "cuisine_type": "méditerranéenne"
        },
        metadata={"test": "template_call", "category": "nutrition"}
    )
    
    print("Réponse avec template:", response2[:200], "...")
    
    print("\n✅ Tests terminés - Vérifiez LangSmith pour voir les traces!")
    print("   https://smith.langchain.com/")
