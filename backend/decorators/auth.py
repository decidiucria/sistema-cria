"""Decoradores de autenticação e permissões."""

from functools import wraps
from flask import request, jsonify
from database import get_usuario_by_id


def verificar_permissao_gestao(f):
    """Decorador que verifica se o usuário tem permissão para acessar Gestão."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Tentar obter usuario_id de várias fontes
        usuario_id = request.headers.get('X-User-Id')

        if not usuario_id:
            usuario_id = request.args.get('usuario_id')

        if not usuario_id:
            try:
                json_data = request.get_json(silent=True) or {}
                usuario_id = json_data.get('usuario_id')
            except Exception:
                usuario_id = None

        if not usuario_id:
            return jsonify({'error': 'Não autenticado'}), 401

        usuario = get_usuario_by_id(usuario_id)

        if not usuario:
            return jsonify({'error': 'Usuário não encontrado'}), 401

        cargo = usuario.get('cargo', '')
        cargos_permitidos = ['Administrador', 'Coordenador', 'Enfermeiro(a) Instrutor(a)']

        if cargo not in cargos_permitidos:
            return jsonify({'error': 'Acesso negado. Você não tem permissão para acessar este módulo.'}), 403

        request.usuario_autenticado = usuario
        return f(*args, **kwargs)

    return decorated_function


def verificar_permissao_admin(f):
    """Decorador que verifica se o usuário é administrador."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Tentar obter usuario_id de várias fontes
        usuario_id = request.headers.get('X-User-Id')

        if not usuario_id:
            usuario_id = request.args.get('usuario_id')

        if not usuario_id:
            try:
                json_data = request.get_json(silent=True) or {}
                usuario_id = json_data.get('usuario_id')
            except Exception:
                usuario_id = None

        if not usuario_id:
            return jsonify({'error': 'Não autenticado'}), 401

        usuario = get_usuario_by_id(usuario_id)

        if not usuario:
            return jsonify({'error': 'Usuário não encontrado'}), 401

        if usuario.get('cargo') != 'Administrador':
            return jsonify({'error': 'Acesso negado. Apenas administradores podem realizar esta ação.'}), 403

        request.usuario_autenticado = usuario
        return f(*args, **kwargs)

    return decorated_function


def verificar_permissao_admin_ou_coordenador(f):
    """Decorador que verifica se o usuário é administrador ou coordenador."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Tentar obter usuario_id de várias fontes
        usuario_id = request.headers.get('X-User-Id')

        if not usuario_id:
            usuario_id = request.args.get('usuario_id')

        if not usuario_id:
            try:
                json_data = request.get_json(silent=True) or {}
                usuario_id = json_data.get('usuario_id')
            except Exception:
                usuario_id = None

        if not usuario_id:
            return jsonify({'error': 'Não autenticado'}), 401

        usuario = get_usuario_by_id(usuario_id)

        if not usuario:
            return jsonify({'error': 'Usuário não encontrado'}), 401

        cargo = usuario.get('cargo', '')
        cargos_permitidos = ['Administrador', 'Coordenador']

        if cargo not in cargos_permitidos:
            return jsonify({'error': 'Acesso negado. Apenas administradores e coordenadores podem realizar esta ação.'}), 403

        request.usuario_autenticado = usuario
        return f(*args, **kwargs)

    return decorated_function
