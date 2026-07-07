"""Rotas de utilidade - Health check e rotas básicas."""

from flask import Blueprint, jsonify

util_bp = Blueprint('util', __name__, url_prefix='/api')


@util_bp.route('/health', methods=['GET'])
def health_check():
    """Verifica se o backend está funcionando."""
    return jsonify({'status': 'ok', 'message': 'Backend está funcionando'}), 200
