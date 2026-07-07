"""Rotas de municípios - Listagem de municípios."""

from flask import Blueprint, jsonify
from database import get_db

municipios_bp = Blueprint('municipios', __name__, url_prefix='/api')


@municipios_bp.route('/municipios', methods=['GET'])
def get_municipios_geral():
    """Retorna lista de todos os municípios de Alagoas."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM municipios WHERE estado = ? ORDER BY nome', ('AL',))
    rows = cursor.fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows]), 200


@municipios_bp.route('/distribuicao/municipios', methods=['GET'])
def get_municipios():
    """Retorna lista de municípios para distribuição."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM municipios WHERE estado = ? ORDER BY nome', ('AL',))
    rows = cursor.fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows]), 200
