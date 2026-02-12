#!/usr/bin/env python3
"""
Point d'entrée de l'application Flask.
Les routes sont définies dans api/routes.py
"""

import argparse
from flask import Flask

from config import FLASK_HOST, FLASK_PORT, FLASK_DEBUG, DEFAULT_LLM
from database import get_collection
from api.routes import api_bp, web_bp
from api.health import health_bp


# ============================================================================
# APPLICATION FLASK
# ============================================================================

def create_app(active_llm: str = None) -> Flask:
    """Factory pour créer l'application Flask."""
    app = Flask(__name__)
    app.config['JSON_AS_ASCII'] = False
    app.config['ACTIVE_LLM'] = active_llm or DEFAULT_LLM
    
    # Enregistrer les blueprints
    app.register_blueprint(web_bp)  # Routes web (/, /view-pdf)
    app.register_blueprint(api_bp, url_prefix='/api')  # Routes API (/api/*)
    app.register_blueprint(health_bp)  # Routes health (/health, /health/ready, /health/live)
    
    return app


# ============================================================================
# POINT D'ENTRÉE
# ============================================================================

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Agent Nutritionnel Hashimoto')
    parser.add_argument('--llm', choices=['llama', 'gemini'], default=DEFAULT_LLM,
                        help=f'LLM à utiliser (défaut: {DEFAULT_LLM})')
    args = parser.parse_args()
    
    # Créer l'application
    app = create_app(active_llm=args.llm)
    
    # Afficher les infos de démarrage
    collection = get_collection()
    llm_emoji = "🦙" if args.llm == 'llama' else "💎"
    llm_name = "LLaMa (Ollama)" if args.llm == 'llama' else "Gemini (Google)"
    
    print("\n" + "="*50)
    print("🚀 Agent Nutritionnel Intelligent")
    print("="*50)
    print(f"📊 {collection.count_documents({})} recettes dans la base")
    print(f"{llm_emoji} LLM actif: {llm_name}")
    print(f"🌐 Interface: http://localhost:{FLASK_PORT}")
    print("="*50 + "\n")
    
    app.run(debug=FLASK_DEBUG, host=FLASK_HOST, port=FLASK_PORT)
