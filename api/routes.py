#!/usr/bin/env python3
"""
Routes API de l'agent nutritionnel.
Toutes les routes Flask sont définies ici et enregistrées via Blueprint.
"""

import json
import re
from flask import Blueprint, render_template, request, jsonify, Response, stream_with_context
import markdown

from database import get_collection
from core.agent.agent_service import (
    traiter_question,
    generer_menu_stream,
    clear_session
)
from core.menu.menu_storage_service import (
    recuperer_menu,
    lister_menus,
    remplacer_recette_dans_menu,
    lister_recettes_menu
)


# Blueprint pour les routes API
api_bp = Blueprint('api', __name__)

# Blueprint pour les routes web (pages HTML)
web_bp = Blueprint('web', __name__)


# ============================================================================
# ROUTES WEB (Pages HTML)
# ============================================================================

@web_bp.route('/')
def index():
    """Page d'accueil."""
    return render_template('index.html')


@web_bp.route('/view-pdf')
def view_pdf():
    """Visionneuse de PDF pour les recettes extraites."""
    return render_template('pdf_viewer.html')


# ============================================================================
# ROUTES API - AGENT
# ============================================================================

@api_bp.route('/ask', methods=['POST'])
def ask():
    """Endpoint principal pour poser une question à l'agent."""
    from flask import current_app
    active_llm = current_app.config.get('ACTIVE_LLM', 'gemini')
    
    try:
        data = request.get_json()
        question = data.get('question', '').strip()
        llm = data.get('llm', active_llm)
        session_id = data.get('session_id')
        profile = data.get('profile', 'hashimoto_modere')
        
        if not question:
            return jsonify({'error': 'Question vide'}), 400
        
        # Déléguer à l'agent
        result = traiter_question(question, session_id, llm, profile)
        
        # Gérer les erreurs
        if 'error' in result:
            return jsonify(result), 500
        
        # Formater la réponse
        reponse_md = result.get('reponse', '')
        reponse_html = markdown.markdown(reponse_md, extensions=['tables', 'fenced_code'])
        
        # Ajouter target="_blank" à tous les liens pour ouvrir dans un nouvel onglet
        reponse_html = re.sub(r'<a href="([^"]+)">', r'<a href="\1" target="_blank" rel="noopener noreferrer">', reponse_html)
        
        response_data = {
            'question': question,
            'reponse': reponse_html,
            'reponse_markdown': reponse_md,
            'session_id': result.get('session_id'),
        }
        
        # Ajouter les flags optionnels
        if result.get('en_conversation'):
            response_data['en_conversation'] = True
        if result.get('etape'):
            response_data['etape'] = result['etape']
        if result.get('streaming'):
            response_data['streaming'] = True
            response_data['contexte_collecte'] = result.get('contexte_collecte', '')
        
        return jsonify(response_data)
    
    except Exception as e:
        print(f"❌ Erreur dans /api/ask: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@api_bp.route('/ask/stream', methods=['POST'])
def ask_stream():
    """Endpoint streaming pour la génération de menus."""
    from flask import current_app
    active_llm = current_app.config.get('ACTIVE_LLM', 'gemini')
    
    data = request.get_json()
    question = data.get('question', '').strip()
    llm = data.get('llm', active_llm)
    contexte_collecte = data.get('contexte_collecte', '')
    session_id = data.get('session_id', '')
    profile = data.get('profile', 'hashimoto_modere')
    
    def generate():
        for event in generer_menu_stream(question, contexte_collecte, session_id, llm, profile):
            yield f"data: {json.dumps(event)}\n\n"
    
    return Response(stream_with_context(generate()), mimetype='text/event-stream')


@api_bp.route('/stats')
def stats():
    """Endpoint pour les statistiques de la base."""
    try:
        collection = get_collection()
        
        return jsonify({
            'total': collection.count_documents({}),
            'enrichies': collection.count_documents({'needs_enrichment': False}),
            'ig': {
                'bas': collection.count_documents({'ig': 'bas'}),
                'moyen': collection.count_documents({'ig': 'moyen'}),
                'eleve': collection.count_documents({'ig': 'eleve'})
            },
            'hashimoto': {
                'excellent': collection.count_documents({'score_hashimoto': {'$gte': 8}}),
                'correct': collection.count_documents({'score_hashimoto': {'$gte': 5, '$lt': 8}}),
                'mediocre': collection.count_documents({'score_hashimoto': {'$lt': 5}})
            },
            'batch_friendly': collection.count_documents({'batch_friendly': True})
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_bp.route('/session/clear', methods=['POST'])
def clear_session_route():
    """Nettoie une session de conversation."""
    data = request.get_json()
    session_id = data.get('session_id')
    
    if clear_session(session_id):
        return jsonify({'success': True, 'message': 'Session nettoyée'})
    return jsonify({'success': False, 'message': 'Session non trouvée'})


@api_bp.route('/llm')
def get_active_llm():
    """Retourne le LLM actif."""
    from flask import current_app
    active_llm = current_app.config.get('ACTIVE_LLM', 'gemini')
    return jsonify({'llm': active_llm})


# ============================================================================
# ROUTES API - GESTION DES MENUS
# ============================================================================

@api_bp.route('/menus', methods=['GET'])
def get_menus():
    """Liste les menus sauvegardés d'un utilisateur."""
    user_id = request.args.get('user_id', 'default')
    limit = int(request.args.get('limit', 10))
    
    menus = lister_menus(user_id, limit)
    
    # Convertir ObjectId en string pour JSON
    for menu in menus:
        menu['_id'] = str(menu['_id'])
    
    return jsonify({'menus': menus})


@api_bp.route('/menus/<menu_id>', methods=['GET'])
def get_menu(menu_id):
    """Récupère un menu par son ID."""
    user_id = request.args.get('user_id', 'default')
    
    menu = recuperer_menu(menu_id, user_id)
    if not menu:
        return jsonify({'error': 'Menu non trouvé'}), 404
    
    menu['_id'] = str(menu['_id'])
    return jsonify(menu)


@api_bp.route('/menus/<menu_id>/recettes', methods=['GET'])
def get_menu_recettes(menu_id):
    """Liste les recettes d'un menu."""
    user_id = request.args.get('user_id', 'default')
    
    recettes = lister_recettes_menu(menu_id, user_id)
    return jsonify({'recettes': recettes})


@api_bp.route('/menus/<menu_id>/remplacer', methods=['POST'])
def remplacer_recette(menu_id):
    """Remplace une recette dans un menu."""
    try:
        data = request.get_json()
        titre_recette = data.get('titre_recette') or data.get('recette_id')  # Compatibilité
        jour = data.get('jour')
        user_id = data.get('user_id', 'default')
        raison = data.get('raison')
        
        if not titre_recette:
            return jsonify({'error': 'titre_recette requis'}), 400
        
        resultat = remplacer_recette_dans_menu(
            menu_id=menu_id,
            titre_recette=titre_recette,
            jour=jour,
            user_id=user_id,
            raison=raison
        )
        
        if resultat['success']:
            return jsonify({
                'success': True,
                'position': resultat['position'],
                'ancienne_recette': resultat['ancienne_recette'],
                'nouvelle_recette': resultat['nouvelle_recette'],
                'message': resultat['message']
            })
        else:
            response = {'success': False, 'error': resultat['message']}
            if resultat.get('recettes_disponibles'):
                response['recettes_disponibles'] = resultat['recettes_disponibles']
            return jsonify(response), 400
    
    except Exception as e:
        print(f"❌ Erreur remplacement: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500
