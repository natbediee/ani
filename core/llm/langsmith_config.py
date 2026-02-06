#!/usr/bin/env python3
"""
Configuration LangSmith pour l'observabilité des appels LLM.
Permet de tracer et monitorer toutes les interactions avec Gemini.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# Configuration LangSmith
LANGSMITH_ENABLED = os.getenv('LANGCHAIN_TRACING_V2', 'false').lower() == 'true'
LANGSMITH_API_KEY = os.getenv('LANGCHAIN_API_KEY')
LANGSMITH_PROJECT = os.getenv('LANGCHAIN_PROJECT', 'ani-agent')

def is_langsmith_enabled():
    """Vérifie si LangSmith est activé."""
    return LANGSMITH_ENABLED and LANGSMITH_API_KEY

def get_langsmith_config():
    """Retourne la configuration LangSmith."""
    return {
        'enabled': is_langsmith_enabled(),
        'project': LANGSMITH_PROJECT,
        'api_key': LANGSMITH_API_KEY
    }

if __name__ == '__main__':
    config = get_langsmith_config()
    print("📊 Configuration LangSmith:")
    print(f"  • Activé: {config['enabled']}")
    print(f"  • Projet: {config['project']}")
    print(f"  • API Key: {'✅ Configurée' if config['api_key'] else '❌ Manquante'}")
