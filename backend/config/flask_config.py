"""Configuração do Flask e CORS."""

from flask import Flask, jsonify, request
from flask_cors import CORS


def configure_app(app):
    """Configura o Flask com CORS e middlewares."""
    
    # Configuração CORS mais abrangente
    CORS(app,
         resources={r"/api/*": {
             "origins": ["http://localhost:5000", "http://127.0.0.1:5000", 
                        "http://localhost:5001", "http://127.0.0.1:5001", 
                        "http://localhost:5173", "http://127.0.0.1:5173"],
             "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
             "allow_headers": ["Content-Type", "X-User-Id", "Authorization"],
             "supports_credentials": True,
             "expose_headers": ["Content-Type", "X-User-Id"],
             "max_age": 3600
         }})

    # Middleware para garantir Content-Type JSON em todas as respostas de API
    @app.after_request
    def set_json_content_type(response):
        if request.path.startswith('/api/'):
            if 'Content-Type' not in response.headers:
                response.headers['Content-Type'] = 'application/json'
        return response

    # Handler para 404 - SEMPRE retorna JSON
    @app.errorhandler(404)
    def not_found(error):
        if request.path.startswith('/api/'):
            return jsonify({
                'error': 'Endpoint não encontrado',
                'path': request.path,
                'method': request.method
            }), 404
        return error

    # Handler para 500 - SEMPRE retorna JSON
    @app.errorhandler(500)
    def internal_error(error):
        if request.path.startswith('/api/'):
            return jsonify({
                'error': 'Erro interno do servidor',
                'message': str(error)
            }), 500
        return error

    return app
