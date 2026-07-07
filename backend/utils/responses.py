"""Utilidades para construção de respostas HTTP padronizadas."""

from flask import jsonify


def success_response(data=None, message=None, status_code=200):
    """Cria uma resposta de sucesso padronizada."""
    response = {'ok': True}
    if data is not None:
        response['data'] = data
    if message:
        response['message'] = message
    return jsonify(response), status_code


def error_response(message, status_code=400, details=None):
    """Cria uma resposta de erro padronizada."""
    response = {
        'ok': False,
        'error': message
    }
    if details:
        response['details'] = details
    return jsonify(response), status_code
