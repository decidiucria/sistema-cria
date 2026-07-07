"""Módulo routes - Todas as rotas da aplicação."""

from routes.auth import auth_bp
from routes.util import util_bp
from routes.municipios import municipios_bp
from routes.gestao import gestao_bp
from routes.ambulatorial import ambulatorial_bp
from routes.capacitacao import capacitacao_bp
from routes.distribuicao import distribuicao_bp

__all__ = [
    'auth_bp',
    'util_bp',
    'municipios_bp',
    'gestao_bp',
    'ambulatorial_bp',
    'capacitacao_bp',
    'distribuicao_bp',
]
