from flask import Blueprint, request, jsonify
import sqlite3
from datetime import datetime

from database.connection import get_db, DB_TYPE
from utils.responses import success_response, error_response
from utils.datetime import agora_brasilia
from decorators.auth import verificar_permissao_gestao, verificar_permissao_admin, verificar_permissao_admin_ou_coordenador
from services.audit_service import inserir_log

distribuicao_bp = Blueprint('distribuicao', __name__, url_prefix='/api/distribuicao')

@distribuicao_bp.route('/municipios', methods=['GET'])
def municipios():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM municipios WHERE estado = ? ORDER BY nome', ('AL',))
    rows = cursor.fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])

@distribuicao_bp.route('/solicitacoes', methods=['GET', 'POST'])
def solicitacoes():
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        data_inicio = request.args.get('dataInicio')
        data_fim = request.args.get('dataFim')
        municipio_id = request.args.get('municipio')
        tipo_insumo = request.args.get('tipoInsumo')
        status = request.args.get('status')

        query = '''
            SELECT s.*, m.nome as municipio_nome
            FROM solicitacoes_insumos s
            JOIN municipios m ON s.municipio_id = m.id
            WHERE 1=1
        '''
        params = []

        if data_inicio:
            query += ' AND DATE(s.data_solicitacao) >= DATE(?)'
            params.append(data_inicio)

        if data_fim:
            query += ' AND DATE(s.data_solicitacao) <= DATE(?)'
            params.append(data_fim)

        if municipio_id:
            query += ' AND s.municipio_id = ?'
            params.append(municipio_id)

        if tipo_insumo:
            query += ' AND s.tipo_insumo = ?'
            params.append(tipo_insumo)

        if status:
            query += ' AND s.status = ?'
            params.append(status)

        query += ' ORDER BY s.data_solicitacao DESC'

        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()
        return jsonify([dict(row) for row in rows])

    elif request.method == 'POST':
        data = request.json
        try:
            query = '''
                INSERT INTO solicitacoes_insumos (
                    municipio_id, tipo_insumo, quantidade_solicitada, nome_solicitante, observacao
                ) VALUES (?, ?, ?, ?, ?)
            '''
            if DB_TYPE == 'postgresql':
                query = query.strip() + ' RETURNING id'

            cursor.execute(query, (
                data.get('municipio_id'),
                data.get('tipo_insumo'),
                data.get('quantidade_solicitada'),
                data.get('nome_solicitante', ''),
                data.get('observacao', '')
            ))
            if DB_TYPE == 'postgresql':
                solicitacao_id = cursor.fetchone()['id']
            else:
                solicitacao_id = cursor.lastrowid
            usuario_req = request.headers.get('X-User-Id')
            if usuario_req:
                try:
                    cursor.execute('SELECT cargo FROM usuarios WHERE id = ?', (int(usuario_req),))
                    u = cursor.fetchone()
                    inserir_log(cursor, int(usuario_req), 'criacao_solicitacao',
                               f"Solicitação de insumo criada: {data.get('tipo_insumo')} - Qtd: {data.get('quantidade_solicitada')}",
                               cargo_usuario=u['cargo'] if u else None,
                               modulo='Distribuição', tabela_afetada='solicitacoes_insumos', registro_id=str(solicitacao_id))
                except Exception:
                    pass
            conn.commit()
            conn.close()
            return jsonify({'message': 'Solicitação criada com sucesso', 'id': solicitacao_id}), 201
        except Exception as e:
            conn.close()
            return jsonify({'error': str(e)}), 400

@distribuicao_bp.route('/solicitacoes/<int:id>', methods=['GET', 'PATCH'])
def solicitacao_detail(id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('''
            SELECT s.*, m.nome as municipio_nome
            FROM solicitacoes_insumos s
            JOIN municipios m ON s.municipio_id = m.id
            WHERE s.id = ?
        ''', (id,))
        row = cursor.fetchone()
        conn.close()

        if row:
            return jsonify(dict(row))
        return jsonify({'error': 'Solicitação não encontrada'}), 404

    elif request.method == 'PATCH':
        data = request.json
        try:
            if 'municipio_id' in data or 'tipo_insumo' in data:
                cursor.execute('''
                    UPDATE solicitacoes_insumos
                    SET municipio_id = ?, tipo_insumo = ?, quantidade_solicitada = ?,
                        quantidade_autorizada = ?, observacao = ?
                    WHERE id = ?
                ''', (
                    data.get('municipio_id'),
                    data.get('tipo_insumo'),
                    data.get('quantidade_solicitada'),
                    data.get('quantidade_autorizada', 0),
                    data.get('observacao', ''),
                    id
                ))
            else:
                cursor.execute('''
                    UPDATE solicitacoes_insumos
                    SET status = ?, quantidade_autorizada = ?, motivo_negacao = ?, data_resposta = ?, respondido_por = ?
                    WHERE id = ?
                ''', (
                    data.get('status'),
                    data.get('quantidade_autorizada', 0),
                    data.get('motivo_negacao', ''),
                    datetime.now().isoformat(),
                    data.get('respondido_por', ''),
                    id
                ))
            usuario_req = request.headers.get('X-User-Id')
            if usuario_req:
                try:
                    cursor.execute('SELECT cargo FROM usuarios WHERE id = ?', (int(usuario_req),))
                    u = cursor.fetchone()
                    acao = 'resposta_solicitacao' if 'status' in data else 'edicao_solicitacao'
                    inserir_log(cursor, int(usuario_req), acao,
                               f"Solicitação ID {id} atualizada - Status: {data.get('status', 'N/A')}",
                               cargo_usuario=u['cargo'] if u else None,
                               modulo='Distribuição', tabela_afetada='solicitacoes_insumos', registro_id=str(id))
                except Exception:
                    pass
            conn.commit()
            conn.close()
            return jsonify({'message': 'Solicitação atualizada com sucesso'}), 200
        except Exception as e:
            conn.close()
            return jsonify({'error': str(e)}), 400

@distribuicao_bp.route('/responsaveis', methods=['GET', 'POST'])
def responsaveis():
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        try:
            cursor.execute('''
                SELECT id, nome, cpf, cargo, telefone, email, municipio, status
                FROM responsaveis_municipios
                ORDER BY nome
            ''')
            responsaveis_list = [dict(row) for row in cursor.fetchall()]
            conn.close()
            return jsonify(responsaveis_list)
        except Exception as e:
            conn.close()
            return jsonify({'error': f'Erro ao buscar responsáveis: {str(e)}'}), 500

    elif request.method == 'POST':
        data = request.json
        try:
            query = '''
                INSERT INTO responsaveis_municipios
                (nome, cpf, cargo, telefone, email, municipio, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            '''
            if DB_TYPE == 'postgresql':
                query = query.strip() + ' RETURNING id'

            cursor.execute(query, (
                data['nome'],
                data['cpf'],
                data.get('cargo', ''),
                data.get('telefone', ''),
                data.get('email', ''),
                data['municipio'],
                'ativo',
                datetime.now().isoformat()
            ))
            if DB_TYPE == 'postgresql':
                responsavel_id = cursor.fetchone()['id']
            else:
                responsavel_id = cursor.lastrowid
            usuario_req = request.headers.get('X-User-Id')
            if usuario_req:
                try:
                    cursor.execute('SELECT cargo FROM usuarios WHERE id = ?', (int(usuario_req),))
                    u = cursor.fetchone()
                    inserir_log(cursor, int(usuario_req), 'cadastro_responsavel',
                               f"Responsável cadastrado: {data['nome']}",
                               cargo_usuario=u['cargo'] if u else None,
                               modulo='Distribuição', tabela_afetada='responsaveis_municipios', registro_id=str(responsavel_id))
                except Exception:
                    pass
            conn.commit()
            conn.close()
            return jsonify({
                'id': responsavel_id,
                'message': 'Responsável cadastrado com sucesso'
            }), 201
        except Exception as e:
            conn.close()
            return jsonify({'error': f'Erro ao cadastrar responsável: {str(e)}'}), 400

@distribuicao_bp.route('/responsaveis/<int:id>', methods=['GET', 'PATCH'])
def responsavel_detail(id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM responsaveis_municipios WHERE id = ?', (id,))
        row = cursor.fetchone()
        conn.close()

        if row:
            return jsonify(dict(row))
        return jsonify({'error': 'Responsável não encontrado'}), 404

    elif request.method == 'PATCH':
        data = request.json
        try:
            cursor.execute('''
                UPDATE responsaveis_municipios
                SET nome = ?, cpf = ?, cargo = ?, telefone = ?, email = ?, municipio = ?, status = ?
                WHERE id = ?
            ''', (
                data.get('nome'),
                data.get('cpf'),
                data.get('cargo', ''),
                data.get('telefone', ''),
                data.get('email', ''),
                data.get('municipio'),
                data.get('status', 'ativo'),
                id
            ))
            usuario_req = request.headers.get('X-User-Id')
            if usuario_req:
                try:
                    cursor.execute('SELECT cargo FROM usuarios WHERE id = ?', (int(usuario_req),))
                    u = cursor.fetchone()
                    inserir_log(cursor, int(usuario_req), 'edicao_responsavel',
                               f"Responsável ID {id} atualizado: {data.get('nome')}",
                               cargo_usuario=u['cargo'] if u else None,
                               modulo='Distribuição', tabela_afetada='responsaveis_municipios', registro_id=str(id))
                except Exception:
                    pass
            conn.commit()
            conn.close()
            return jsonify({'message': 'Responsável atualizado com sucesso'}), 200
        except Exception as e:
            conn.close()
            return jsonify({'error': str(e)}), 400

@distribuicao_bp.route('/responsaveis/validar-cpf', methods=['GET'])
def validar_cpf_responsavel():
    cpf = (request.args.get('cpf') or '').replace('.', '').replace('-', '').strip()
    exclude_id = request.args.get('excludeId', None)

    if not cpf:
        return jsonify({'valid': False, 'message': 'CPF não fornecido'}), 400

    conn = get_db()
    cursor = conn.cursor()

    if exclude_id:
        cursor.execute(
            "SELECT id FROM responsaveis_municipios WHERE REPLACE(REPLACE(cpf, '.', ''), '-', '') = ? AND id != ?",
            (cpf, exclude_id)
        )
    else:
        cursor.execute(
            "SELECT id FROM responsaveis_municipios WHERE REPLACE(REPLACE(cpf, '.', ''), '-', '') = ?",
            (cpf,)
        )

    existing = cursor.fetchone()
    conn.close()

    if existing:
        return jsonify({'valid': False, 'message': 'CPF já cadastrado'}), 400

    return jsonify({'valid': True})

@distribuicao_bp.route('/stats', methods=['GET'])
def stats():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('SELECT COUNT(*) as count FROM solicitacoes_insumos')
    total_solicitacoes = cursor.fetchone()['count']

    cursor.execute("SELECT COUNT(*) as count FROM solicitacoes_insumos WHERE status = 'Autorizado'")
    total_autorizadas = cursor.fetchone()['count']

    cursor.execute("SELECT COUNT(*) as count FROM solicitacoes_insumos WHERE status = 'Não autorizado'")
    total_negadas = cursor.fetchone()['count']

    cursor.execute("SELECT COUNT(*) as count FROM solicitacoes_insumos WHERE status = 'Aguardando confirmação'")
    total_aguardando = cursor.fetchone()['count']

    cursor.execute("SELECT SUM(quantidade_solicitada) as total FROM solicitacoes_insumos WHERE tipo_insumo = 'DIU'")
    total_dius_solicitados = cursor.fetchone()['total'] or 0

    cursor.execute("SELECT SUM(quantidade_autorizada) as total FROM solicitacoes_insumos WHERE tipo_insumo = 'DIU' AND status = 'Autorizado'")
    total_dius_autorizados = cursor.fetchone()['total'] or 0

    cursor.execute("SELECT SUM(quantidade_solicitada) as total FROM solicitacoes_insumos WHERE tipo_insumo = 'Implanon'")
    total_implanons_solicitados = cursor.fetchone()['total'] or 0

    cursor.execute("SELECT SUM(quantidade_autorizada) as total FROM solicitacoes_insumos WHERE tipo_insumo = 'Implanon' AND status = 'Autorizado'")
    total_implanons_autorizados = cursor.fetchone()['total'] or 0

    conn.close()

    return jsonify({
        'totalSolicitacoes': total_solicitacoes,
        'totalAutorizadas': total_autorizadas,
        'totalNegadas': total_negadas,
        'totalAguardando': total_aguardando,
        'totalDiusSolicitados': total_dius_solicitados,
        'totalDiusAutorizados': total_dius_autorizados,
        'totalImplanonsSolicitados': total_implanons_solicitados,
        'totalImplanonsAutorizados': total_implanons_autorizados
    })
