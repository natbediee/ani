"""Endpoints de santé pour monitoring AWS/Docker."""
from flask import Blueprint, jsonify
from database import get_collection

health_bp = Blueprint('health', __name__)


@health_bp.route('/health', methods=['GET'])
def health_check():
    """Health check basique pour ECS/ALB."""
    return jsonify({
        'status': 'healthy',
        'service': 'ani'
    }), 200


@health_bp.route('/health/ready', methods=['GET'])
def readiness_check():
    """Readiness check - vérifie que l'app peut traiter des requêtes."""
    try:
        # Vérifier la connexion MongoDB
        collection = get_collection()
        collection.count_documents({}, limit=1)
        
        return jsonify({
            'status': 'ready',
            'database': 'connected'
        }), 200
    except Exception as e:
        return jsonify({
            'status': 'not_ready',
            'error': str(e)
        }), 503


@health_bp.route('/health/live', methods=['GET'])
def liveness_check():
    """Liveness check - vérifie que l'app est vivante."""
    return jsonify({'status': 'alive'}), 200
