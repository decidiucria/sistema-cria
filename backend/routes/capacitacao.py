from flask import Blueprint, request, jsonify, send_file
import sqlite3
from datetime import datetime, timedelta
import hashlib
import io
import base64
from functools import wraps

from database.connection import get_db, DB_TYPE
from utils.responses import success_response, error_response
from utils.datetime import agora_brasilia
from utils.encoding import encode_base64_safe, decode_base64_safe
from decorators.auth import verificar_permissao_gestao, verificar_permissao_admin, verificar_permissao_admin_ou_coordenador
from services.audit_service import inserir_log

capacitacao_bp = Blueprint('capacitacao', __name__, url_prefix='/api/capacitacao')

def verificar_e_marcar_capacitacao(cursor, aluna_id):
    """Marca capacitada_em na enfermeira aluna quando ela atingir 10 fichas (apenas uma vez)."""
    cursor.execute(
        'SELECT COUNT(*) as count FROM fichas_atendimento_pdf WHERE enfermeira_aluna_id = ?',
        (aluna_id,)
    )
    total = cursor.fetchone()['count']
    if total >= 10:
        cursor.execute(
            'SELECT capacitada_em FROM enfermeiras_alunas WHERE id = ?',
            (aluna_id,)
        )
        row = cursor.fetchone()
        if row and row['capacitada_em'] is None:
            cursor.execute(
                'UPDATE enfermeiras_alunas SET capacitada_em = ? WHERE id = ?',
                (agora_brasilia(), aluna_id)
            )

@capacitacao_bp.route('/dashboard', methods=['GET'])
def dashboard():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) as count FROM enfermeiras_instrutoras")
    total_instrutoras = cursor.fetchone()['count']

    cursor.execute("SELECT COUNT(*) as count FROM enfermeiras_alunas")
    total_alunas = cursor.fetchone()['count']

    cursor.execute("""
        SELECT COUNT(*) as count
        FROM fichas_atendimento_pdf
        WHERE metodo_inserido = 'DIU'
        AND enfermeira_aluna_id IS NOT NULL
    """)
    total_dius = cursor.fetchone()['count']

    cursor.execute("""
        SELECT COUNT(*) as count
        FROM fichas_atendimento_pdf
        WHERE metodo_inserido = 'Implanon'
        AND enfermeira_aluna_id IS NOT NULL
    """)
    total_implanons = cursor.fetchone()['count']

    cursor.execute("""
        SELECT COUNT(DISTINCT cpf_paciente) as count
        FROM fichas_atendimento_pdf
        WHERE cpf_paciente IS NOT NULL
        AND cpf_paciente != ''
        AND enfermeira_aluna_id IS NOT NULL
    """)
    total_pacientes = cursor.fetchone()['count']

    cursor.execute('SELECT COUNT(*) as count FROM agendamentos_municipios')
    total_agendamentos = cursor.fetchone()['count']

    cursor.execute('''
        SELECT
            fap.municipio_paciente as municipio,
            COUNT(*) as total_atendimentos,
            SUM(CASE WHEN fap.metodo_inserido = 'DIU' THEN 1 ELSE 0 END) as diu_count,
            SUM(CASE WHEN fap.metodo_inserido = 'Implanon' THEN 1 ELSE 0 END) as implanon_count
        FROM fichas_atendimento_pdf fap
        WHERE fap.municipio_paciente IS NOT NULL AND fap.municipio_paciente != ''
        GROUP BY fap.municipio_paciente
    ''')
    atend_por_municipio = {}
    for row in cursor.fetchall():
        atend_por_municipio[row['municipio']] = {
            'insercoes': row['total_atendimentos'],
            'diu_inseridos': row['diu_count'],
            'implanon_inseridos': row['implanon_count'],
        }

    cursor.execute('''
        SELECT ea.municipio, COUNT(*) as capacitados
        FROM enfermeiras_alunas ea
        WHERE ea.municipio IS NOT NULL AND ea.municipio != ''
        AND ea.capacitada_em IS NOT NULL
        GROUP BY ea.municipio
    ''')
    cap_por_municipio = {}
    for row in cursor.fetchall():
        cap_por_municipio[row['municipio']] = row['capacitados']

    todos_municipios = set(atend_por_municipio.keys()) | set(cap_por_municipio.keys())
    municipios = []
    for mun in todos_municipios:
        atend = atend_por_municipio.get(mun, {'insercoes': 0, 'diu_inseridos': 0, 'implanon_inseridos': 0})
        municipios.append({
            'nome': mun,
            'profissionais_capacitados': cap_por_municipio.get(mun, 0),
            'insercoes': atend['insercoes'],
            'diu_inseridos': atend['diu_inseridos'],
            'implanon_inseridos': atend['implanon_inseridos'],
        })

    conn.close()

    return jsonify({
        'instrutores': total_instrutoras,
        'alunos': total_alunas,
        'diu_inseridos': total_dius,
        'implanon_inseridos': total_implanons,
        'pacientes_com_insercao': total_pacientes,
        'agendamentos': total_agendamentos,
        'municipios': municipios
    })

@capacitacao_bp.route('/mapa/dados', methods=['GET'])
def mapa_dados():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT municipio_paciente as municipio, COUNT(*) as insercoes_realizadas
        FROM fichas_atendimento_pdf
        WHERE municipio_paciente IS NOT NULL AND municipio_paciente != ''
        GROUP BY municipio_paciente
    ''')
    atend_rows = {row['municipio']: row['insercoes_realizadas'] for row in cursor.fetchall()}

    cursor.execute('''
        SELECT municipio, COUNT(*) as capacitados
        FROM enfermeiras_alunas
        WHERE municipio IS NOT NULL AND municipio != ''
        AND capacitada_em IS NOT NULL
        GROUP BY municipio
    ''')
    cap_rows = {row['municipio']: row['capacitados'] for row in cursor.fetchall()}

    todos_municipios = set(atend_rows.keys()) | set(cap_rows.keys())
    dados_municipios = {}
    for mun in todos_municipios:
        slug = mun.lower().replace(' ', '-')
        slug = slug.replace('á', 'a').replace('é', 'e').replace('í', 'i').replace('ó', 'o').replace('ú', 'u')
        slug = slug.replace('â', 'a').replace('ê', 'e').replace('ô', 'o')
        slug = slug.replace('ã', 'a').replace('õ', 'o')
        slug = slug.replace('ç', 'c')
        dados_municipios[slug] = {
            'nome': mun,
            'profissionais_capacitados': cap_rows.get(mun, 0),
            'insercoes_realizadas': atend_rows.get(mun, 0),
        }

    conn.close()
    return jsonify(dados_municipios)

@capacitacao_bp.route('/mapa-municipios', methods=['GET'])
def mapa_municipios():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT municipio_paciente as municipio, COUNT(*) as insercoes
        FROM fichas_atendimento_pdf
        WHERE municipio_paciente IS NOT NULL AND municipio_paciente != ''
        GROUP BY municipio_paciente
    ''')
    atend_rows = {row['municipio']: row['insercoes'] for row in cursor.fetchall()}

    cursor.execute('''
        SELECT municipio, COUNT(*) as capacitados
        FROM enfermeiras_alunas
        WHERE municipio IS NOT NULL AND municipio != ''
        AND capacitada_em IS NOT NULL
        GROUP BY municipio
    ''')
    cap_rows = {row['municipio']: row['capacitados'] for row in cursor.fetchall()}

    todos_municipios = set(atend_rows.keys()) | set(cap_rows.keys())
    municipios = [
        {
            'municipio': mun,
            'capacitados': cap_rows.get(mun, 0),
            'insercoes': atend_rows.get(mun, 0),
        }
        for mun in todos_municipios
    ]

    conn.close()
    return jsonify(municipios)

@capacitacao_bp.route('/stats', methods=['GET'])
def stats():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('SELECT COUNT(*) as count FROM agendamentos_municipios')
    agendamentos = cursor.fetchone()['count']

    cursor.execute('SELECT COUNT(*) as count FROM enfermeiras_instrutoras')
    instrutoras = cursor.fetchone()['count']

    cursor.execute('SELECT COUNT(*) as count FROM enfermeiras_alunas')
    alunas = cursor.fetchone()['count']

    cursor.execute("""
        SELECT COUNT(*) as count
        FROM fichas_atendimento_pdf
        WHERE metodo_inserido = 'DIU'
        AND enfermeira_aluna_id IS NOT NULL
    """)
    total_dius = cursor.fetchone()['count']

    cursor.execute("""
        SELECT COUNT(*) as count
        FROM fichas_atendimento_pdf
        WHERE metodo_inserido = 'Implanon'
        AND enfermeira_aluna_id IS NOT NULL
    """)
    total_implanons = cursor.fetchone()['count']

    cursor.execute("""
        SELECT COUNT(DISTINCT cpf_paciente) as count
        FROM fichas_atendimento_pdf
        WHERE cpf_paciente IS NOT NULL AND cpf_paciente != ''
        AND enfermeira_aluna_id IS NOT NULL
    """)
    total_pacientes = cursor.fetchone()['count']

    conn.close()

    return jsonify({
        'totalAgendamentos': agendamentos,
        'totalInstrutoras': instrutoras,
        'totalAlunas': alunas,
        'totalDius': total_dius,
        'totalImplanons': total_implanons,
        'totalPacientesComInsercao': total_pacientes
    })

@capacitacao_bp.route('/stats/municipio/<municipio>', methods=['GET'])
def stats_municipio(municipio):
    conn = get_db()
    cursor = conn.cursor()

    municipio_normalizado = municipio.replace('-', ' ').title()

    cursor.execute('SELECT COUNT(*) as count FROM agendamentos_municipios WHERE municipio = ?', (municipio_normalizado,))
    agendamentos = cursor.fetchone()['count']

    cursor.execute("SELECT COUNT(*) as count FROM enfermeiras_alunas WHERE municipio = ?", (municipio_normalizado,))
    alunas = cursor.fetchone()['count']

    cursor.execute('''
        SELECT COUNT(*) as count
        FROM enfermeiras_alunas
        WHERE municipio = ? AND capacitada_em IS NOT NULL
    ''', (municipio_normalizado,))
    result = cursor.fetchone()
    profissionais_capacitados = result['count'] if result else 0

    cursor.execute('''
        SELECT COUNT(*) as count
        FROM fichas_atendimento_pdf
        WHERE municipio_paciente = ? AND metodo_inserido = 'DIU'
    ''', (municipio_normalizado,))
    dius = cursor.fetchone()['count']

    cursor.execute('''
        SELECT COUNT(*) as count
        FROM fichas_atendimento_pdf
        WHERE municipio_paciente = ? AND metodo_inserido = 'Implanon'
    ''', (municipio_normalizado,))
    implanons = cursor.fetchone()['count']

    cursor.execute('''
        SELECT COUNT(DISTINCT cpf_paciente) as count
        FROM fichas_atendimento_pdf
        WHERE municipio_paciente = ? AND cpf_paciente IS NOT NULL AND cpf_paciente != ''
    ''', (municipio_normalizado,))
    pacientes_com_insercao = cursor.fetchone()['count']

    conn.close()

    return jsonify({
        'totalAgendamentos': agendamentos,
        'totalAlunas': alunas,
        'totalProfissionaisCapacitados': profissionais_capacitados,
        'totalDius': dius,
        'totalImplanons': implanons,
        'totalPacientesComInsercao': pacientes_com_insercao
    })

@capacitacao_bp.route('/agendamentos', methods=['GET', 'POST'])
def agendamentos():
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM agendamentos_municipios ORDER BY data_agendamento DESC')
        rows = cursor.fetchall()
        conn.close()
        return jsonify([dict(row) for row in rows])

    elif request.method == 'POST':
        data = request.json
        cursor.execute('''
            INSERT INTO agendamentos_municipios (
                municipio, data_agendamento, plano_governanca, status, observacoes
            ) VALUES (?, ?, ?, ?, ?)
        ''', (
            data.get('municipio'),
            data.get('data_agendamento'),
            1 if data.get('plano_governanca') else 0,
            data.get('status', 'agendado'),
            data.get('observacoes', '')
        ))
        conn.commit()
        conn.close()
        return jsonify({'message': 'Agendamento criado com sucesso'}), 201

@capacitacao_bp.route('/agendamentos/<int:agendamento_id>', methods=['GET', 'PUT', 'DELETE'])
def agendamento_detail(agendamento_id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM agendamentos_municipios WHERE id = ?', (agendamento_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return jsonify(dict(row))
        return jsonify({'error': 'Agendamento não encontrado'}), 404

    elif request.method == 'PUT':
        data = request.json
        cursor.execute('''
            UPDATE agendamentos_municipios
            SET municipio = ?, data_agendamento = ?, plano_governanca = ?, status = ?, observacoes = ?
            WHERE id = ?
        ''', (
            data.get('municipio'),
            data.get('data_agendamento'),
            1 if data.get('plano_governanca') else 0,
            data.get('status'),
            data.get('observacoes', ''),
            agendamento_id
        ))
        conn.commit()
        conn.close()
        return jsonify({'message': 'Agendamento atualizado com sucesso'})

    elif request.method == 'DELETE':
        cursor.execute('SELECT status FROM agendamentos_municipios WHERE id = ?', (agendamento_id,))
        row = cursor.fetchone()

        if not row:
            conn.close()
            return jsonify({'error': 'Agendamento não encontrado'}), 404

        if row['status'] == 'realizado':
            conn.close()
            return jsonify({'error': 'Agendamentos realizados não podem ser excluídos'}), 403

        cursor.execute('DELETE FROM agendamentos_municipios WHERE id = ?', (agendamento_id,))
        conn.commit()
        conn.close()
        return jsonify({'message': 'Agendamento excluído com sucesso'})

@capacitacao_bp.route('/notificacoes', methods=['GET'])
def notificacoes():
    conn = get_db()
    cursor = conn.cursor()

    hoje = datetime.now().date()

    MARCOS = [
        (7, 'Agendamento em 7 dias',  'info7'),
        (3, 'Agendamento em 3 dias',  'warning'),
        (1, 'Agendamento amanhã',     'urgent'),
    ]

    cursor.execute('''
        SELECT id, municipio, data_agendamento, status, created_at
        FROM agendamentos_municipios
        WHERE status IN ('agendado', 'confirmado')
    ''')
    agendamentos = cursor.fetchall()

    for agendamento in agendamentos:
        agendamento_id = agendamento['id']
        municipio = agendamento['municipio']
        data_agendamento_str = agendamento['data_agendamento']
        created_at_str = agendamento['created_at']

        try:
            data_agendamento = datetime.strptime(data_agendamento_str, '%Y-%m-%d').date()
        except Exception:
            continue

        dias_restantes = (data_agendamento - hoje).days

        if dias_restantes < 0:
            continue

        try:
            if created_at_str:
                data_criacao = datetime.strptime(created_at_str[:10], '%Y-%m-%d').date()
            else:
                data_criacao = hoje
        except Exception:
            data_criacao = hoje

        dias_na_criacao = (data_agendamento - data_criacao).days

        for limiar, titulo, tipo in MARCOS:
            if dias_restantes <= limiar and dias_na_criacao > limiar:
                cursor.execute('''
                    SELECT id FROM notificacoes
                    WHERE agendamento_id = ? AND tipo = ?
                ''', (agendamento_id, tipo))

                if not cursor.fetchone():
                    mensagem = f'O agendamento em {municipio} está marcado para {data_agendamento.strftime("%d/%m/%Y")} — faltam {dias_restantes} dia{"s" if dias_restantes != 1 else ""}.'

                    cursor.execute('''
                        INSERT INTO notificacoes
                        (tipo, titulo, mensagem, agendamento_id, dias_restantes, lida)
                        VALUES (?, ?, ?, ?, ?, 0)
                    ''', (tipo, titulo, mensagem, agendamento_id, dias_restantes))

    conn.commit()

    cursor.execute('''
        SELECT n.*, a.municipio, a.data_agendamento
        FROM notificacoes n
        LEFT JOIN agendamentos_municipios a ON n.agendamento_id = a.id
        WHERE a.data_agendamento IS NULL
           OR CAST(a.data_agendamento AS DATE) >= CURRENT_DATE
           OR n.lida = 0
        ORDER BY
            CASE WHEN n.lida = 0 THEN 0 ELSE 1 END,
            n.created_at DESC
    ''')
    notificacoes = cursor.fetchall()

    conn.close()

    result = []
    for notif in notificacoes:
        result.append({
            'id': notif['id'],
            'tipo': notif['tipo'],
            'titulo': notif['titulo'],
            'mensagem': notif['mensagem'],
            'agendamento_id': notif['agendamento_id'],
            'dias_restantes': notif['dias_restantes'],
            'lida': notif['lida'] == 1,
            'created_at': notif['created_at'],
            'municipio': notif['municipio'],
            'data_agendamento': notif['data_agendamento']
        })

    return jsonify(result)

@capacitacao_bp.route('/notificacoes/nao-lidas/count', methods=['GET'])
def notificacoes_count():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('SELECT COUNT(*) as count FROM notificacoes WHERE lida = 0')
    result = cursor.fetchone()
    conn.close()

    return jsonify({'count': result['count']})

@capacitacao_bp.route('/notificacoes/<int:notificacao_id>/marcar-lida', methods=['PATCH'])
def marcar_lida(notificacao_id):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('UPDATE notificacoes SET lida = 1 WHERE id = ?', (notificacao_id,))
    conn.commit()
    conn.close()

    return jsonify({'message': 'Notificação marcada como lida'})

@capacitacao_bp.route('/notificacoes/marcar-todas-lidas', methods=['PATCH'])
def marcar_todas_lidas():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('UPDATE notificacoes SET lida = 1')
    conn.commit()
    conn.close()

    return jsonify({'message': 'Todas as notificações foram marcadas como lidas'})

@capacitacao_bp.route('/enfermeiras-instrutoras', methods=['GET', 'POST'])
def enfermeiras_instrutoras():
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM enfermeiras_instrutoras ORDER BY nome')
        rows = cursor.fetchall()
        instrutoras = []

        for row in rows:
            instrutora = dict(row)

            if 'diploma_content' in instrutora:
                instrutora['tem_diploma'] = instrutora['diploma_content'] is not None
                del instrutora['diploma_content']

            if 'senha_hash' in instrutora:
                del instrutora['senha_hash']

            cursor.execute('SELECT COUNT(*) as count FROM insercoes_diu WHERE enfermeira_instrutora_id = ?', (instrutora['id'],))
            count_row = cursor.fetchone()
            instrutora['total_dius'] = count_row['count'] if count_row else 0
            instrutoras.append(instrutora)

        conn.close()
        return jsonify(instrutoras)

    elif request.method == 'POST':
        data = request.json
        try:
            senha = data.get('senha', '')
            senha_hash = hashlib.sha256(senha.encode()).hexdigest() if senha else None

            diploma_content = None
            diploma_filename = None
            if data.get('diploma_content'):
                diploma_content = decode_base64_safe(data.get('diploma_content'))
                diploma_filename = data.get('diploma_filename', 'diploma.pdf')

            query = '''
                INSERT INTO enfermeiras_instrutoras (
                    nome, cpf, coren, telefone, email, especialidade, unidade_saude,
                    cep, logradouro, municipio, bairro, numero, complemento,
                    senha_hash, diploma_filename, diploma_content
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            '''
            if DB_TYPE == 'postgresql':
                query = query.strip() + ' RETURNING id'

            cursor.execute(query, (
                data.get('nome'),
                data.get('cpf'),
                data.get('coren', ''),
                data.get('telefone', ''),
                data.get('email', ''),
                data.get('especialidade', ''),
                data.get('unidade_saude', ''),
                data.get('cep', ''),
                data.get('logradouro', ''),
                data.get('municipio', ''),
                data.get('bairro', ''),
                data.get('numero', ''),
                data.get('complemento', ''),
                senha_hash,
                diploma_filename,
                diploma_content
            ))
            if DB_TYPE == 'postgresql':
                instrutora_id = cursor.fetchone()['id']
            else:
                instrutora_id = cursor.lastrowid

            conn.commit()
            conn.close()
            return jsonify({'message': 'Instrutora cadastrada com sucesso'}), 201
        except sqlite3.IntegrityError:
            conn.close()
            return jsonify({'error': 'CPF já cadastrado'}), 400

@capacitacao_bp.route('/enfermeiras-instrutoras/<int:id>/diploma', methods=['GET'])
def download_diploma(id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT diploma_filename, diploma_content FROM enfermeiras_instrutoras WHERE id = ?', (id,))
    row = cursor.fetchone()
    conn.close()

    if not row or not row['diploma_content']:
        return jsonify({'error': 'Diploma não encontrado'}), 404

    return send_file(
        io.BytesIO(row['diploma_content']),
        mimetype='application/pdf',
        as_attachment=True,
        download_name=row['diploma_filename'] or 'diploma.pdf'
    )

@capacitacao_bp.route('/enfermeiras-instrutoras/<int:id>', methods=['GET', 'PATCH'])
def enfermeira_instrutora_detail(id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM enfermeiras_instrutoras WHERE id = ?', (id,))
        row = cursor.fetchone()
        conn.close()

        if not row:
            return jsonify({'error': 'Instrutora não encontrada'}), 404

        instrutora = dict(row)
        if instrutora.get('diploma_content'):
            instrutora['diploma_content'] = encode_base64_safe(instrutora['diploma_content'])
        return jsonify(instrutora)

    elif request.method == 'PATCH':
        data = request.json
        try:
            senha = data.get('senha', '')
            diploma_content = data.get('diploma_content')

            if senha:
                senha_hash = hashlib.sha256(senha.encode()).hexdigest()

                if diploma_content:
                    diploma_content_bytes = decode_base64_safe(diploma_content)
                    diploma_filename = data.get('diploma_filename', 'diploma.pdf')

                    cursor.execute('''
                        UPDATE enfermeiras_instrutoras
                        SET nome = ?, cpf = ?, coren = ?, telefone = ?, email = ?, especialidade = ?,
                            unidade_saude = ?, senha_hash = ?, diploma_filename = ?, diploma_content = ?
                        WHERE id = ?
                    ''', (
                        data.get('nome'),
                        data.get('cpf'),
                        data.get('coren', ''),
                        data.get('telefone', ''),
                        data.get('email', ''),
                        data.get('especialidade', ''),
                        data.get('unidade_saude', ''),
                        senha_hash,
                        diploma_filename,
                        diploma_content_bytes,
                        id
                    ))
                else:
                    cursor.execute('''
                        UPDATE enfermeiras_instrutoras
                        SET nome = ?, cpf = ?, coren = ?, telefone = ?, email = ?, especialidade = ?,
                            unidade_saude = ?, senha_hash = ?
                        WHERE id = ?
                    ''', (
                        data.get('nome'),
                        data.get('cpf'),
                        data.get('coren', ''),
                        data.get('telefone', ''),
                        data.get('email', ''),
                        data.get('especialidade', ''),
                        data.get('unidade_saude', ''),
                        senha_hash,
                        id
                    ))
            else:
                if diploma_content:
                    diploma_content_bytes = decode_base64_safe(diploma_content)
                    diploma_filename = data.get('diploma_filename', 'diploma.pdf')

                    cursor.execute('''
                        UPDATE enfermeiras_instrutoras
                        SET nome = ?, cpf = ?, coren = ?, telefone = ?, email = ?, especialidade = ?,
                            unidade_saude = ?, diploma_filename = ?, diploma_content = ?
                        WHERE id = ?
                    ''', (
                        data.get('nome'),
                        data.get('cpf'),
                        data.get('coren', ''),
                        data.get('telefone', ''),
                        data.get('email', ''),
                        data.get('especialidade', ''),
                        data.get('unidade_saude', ''),
                        diploma_filename,
                        diploma_content_bytes,
                        id
                    ))
                else:
                    cursor.execute('''
                        UPDATE enfermeiras_instrutoras
                        SET nome = ?, cpf = ?, coren = ?, telefone = ?, email = ?, especialidade = ?, unidade_saude = ?
                        WHERE id = ?
                    ''', (
                        data.get('nome'),
                        data.get('cpf'),
                        data.get('coren', ''),
                        data.get('telefone', ''),
                        data.get('email', ''),
                        data.get('especialidade', ''),
                        data.get('unidade_saude', ''),
                        id
                    ))

            conn.commit()
            conn.close()
            return jsonify({'message': 'Instrutora atualizada com sucesso'}), 200
        except sqlite3.IntegrityError:
            conn.close()
            return jsonify({'error': 'CPF já cadastrado para outra instrutora'}), 400
        except Exception as e:
            conn.close()
            return jsonify({'error': str(e)}), 500

@capacitacao_bp.route('/enfermeiras-instrutoras/validar', methods=['POST'])
def validar_instrutora():
    conn = get_db()
    cursor = conn.cursor()
    data = request.json

    cpf = data.get('cpf')
    email = data.get('email')
    coren = data.get('coren')
    instrutora_id = data.get('id')

    errors = []

    if cpf:
        query = 'SELECT id FROM enfermeiras_instrutoras WHERE cpf = ?'
        params = [cpf]
        if instrutora_id:
            query += ' AND id != ?'
            params.append(instrutora_id)
        cursor.execute(query, params)
        if cursor.fetchone():
            errors.append('CPF já cadastrado em Capacitação')

        cursor.execute('SELECT id FROM enfermeiras_instrutoras_ambulatorial WHERE cpf = ?', (cpf,))
        if cursor.fetchone():
            errors.append('CPF já cadastrado em Ambulatorial')

    if email:
        query = 'SELECT id FROM enfermeiras_instrutoras WHERE email = ?'
        params = [email]
        if instrutora_id:
            query += ' AND id != ?'
            params.append(instrutora_id)
        cursor.execute(query, params)
        if cursor.fetchone():
            errors.append('E-mail já cadastrado em Capacitação')

        cursor.execute('SELECT id FROM enfermeiras_instrutoras_ambulatorial WHERE email = ?', (email,))
        if cursor.fetchone():
            errors.append('E-mail já cadastrado em Ambulatorial')

    if coren:
        query = 'SELECT id FROM enfermeiras_instrutoras WHERE coren = ?'
        params = [coren]
        if instrutora_id:
            query += ' AND id != ?'
            params.append(instrutora_id)
        cursor.execute(query, params)
        if cursor.fetchone():
            errors.append('COREN já cadastrado em Capacitação')

        cursor.execute('SELECT id FROM enfermeiras_instrutoras_ambulatorial WHERE numero_registro = ?', (coren,))
        if cursor.fetchone():
            errors.append('COREN já cadastrado em Ambulatorial')

    conn.close()

    if errors:
        return jsonify({'valid': False, 'errors': errors}), 400
    return jsonify({'valid': True}), 200

@capacitacao_bp.route('/enfermeiras-alunas', methods=['GET', 'POST'])
def enfermeiras_alunas():
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('''
            SELECT
                ea.*,
                ei.nome as instrutora_nome
            FROM enfermeiras_alunas ea
            LEFT JOIN enfermeiras_instrutoras ei ON ea.enfermeira_instrutora_id = ei.id
            ORDER BY ea.nome
        ''')
        rows = cursor.fetchall()
        alunas = []

        for row in rows:
            aluna = dict(row)

            if 'certificado_content' in aluna:
                aluna['tem_certificado'] = aluna['certificado_content'] is not None
                del aluna['certificado_content']

            cursor.execute('SELECT COUNT(*) as count FROM fichas_atendimento_pdf WHERE enfermeira_aluna_id = ?', (aluna['id'],))
            count_row = cursor.fetchone()
            total_fichas = count_row['count'] if count_row else 0
            aluna['total_fichas'] = total_fichas
            aluna['progresso'] = min(int((total_fichas / 10) * 100), 100)
            aluna['status'] = 'Concluído' if total_fichas >= 10 else 'Incompleto'
            alunas.append(aluna)

        conn.close()
        return jsonify(alunas)

    elif request.method == 'POST':
        data = request.json
        try:
            certificado_content = None
            certificado_filename = None
            if data.get('certificado_content'):
                certificado_content = decode_base64_safe(data.get('certificado_content'))
                certificado_filename = data.get('certificado_filename', 'certificado.pdf')

            cursor.execute('''
                INSERT INTO enfermeiras_alunas (
                    nome, cpf, coren, telefone, email, municipio,
                    cep, logradouro, bairro, numero, complemento,
                    enfermeira_instrutora_id, certificado_filename, certificado_content
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                data.get('nome'),
                data.get('cpf'),
                data.get('coren', ''),
                data.get('telefone', ''),
                data.get('email', ''),
                data.get('municipio', ''),
                data.get('cep', ''),
                data.get('logradouro', ''),
                data.get('bairro', ''),
                data.get('numero', ''),
                data.get('complemento', ''),
                data.get('enfermeira_instrutora_id') or None,
                certificado_filename,
                certificado_content
            ))
            conn.commit()
            conn.close()
            return jsonify({'message': 'Aluno(a) cadastrado(a) com sucesso'}), 201
        except sqlite3.IntegrityError:
            conn.close()
            return jsonify({'error': 'CPF já cadastrado'}), 400

@capacitacao_bp.route('/enfermeiras-alunas/<int:id>/certificado', methods=['GET'])
def download_certificado(id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT certificado_filename, certificado_content FROM enfermeiras_alunas WHERE id = ?', (id,))
    row = cursor.fetchone()
    conn.close()

    if not row or not row['certificado_content']:
        return jsonify({'error': 'Certificado não encontrado'}), 404

    return send_file(
        io.BytesIO(row['certificado_content']),
        mimetype='application/pdf',
        as_attachment=True,
        download_name=row['certificado_filename'] or 'certificado.pdf'
    )

@capacitacao_bp.route('/enfermeiras-alunas/<int:id>', methods=['GET', 'PATCH'])
def enfermeira_aluna_detail(id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('''
            SELECT
                ea.*,
                ei.nome as instrutora_nome
            FROM enfermeiras_alunas ea
            LEFT JOIN enfermeiras_instrutoras ei ON ea.enfermeira_instrutora_id = ei.id
            WHERE ea.id = ?
        ''', (id,))
        row = cursor.fetchone()

        if not row:
            conn.close()
            return jsonify({'error': 'Aluna não encontrada'}), 404

        aluna = dict(row)

        cursor.execute('SELECT COUNT(*) as count FROM fichas_atendimento_pdf WHERE enfermeira_aluna_id = ?', (id,))
        count_row = cursor.fetchone()
        total_fichas = count_row['count'] if count_row else 0
        aluna['total_fichas'] = total_fichas
        aluna['progresso'] = min(int((total_fichas / 10) * 100), 100)
        aluna['status'] = 'Concluído' if total_fichas >= 10 else 'Incompleto'

        if aluna.get('certificado_content'):
            aluna['certificado_content'] = base64.b64encode(aluna['certificado_content']).decode('utf-8')

        conn.close()
        return jsonify(aluna)

    elif request.method == 'PATCH':
        data = request.json
        try:
            certificado_content = data.get('certificado_content')

            if certificado_content and not data.get('nome') and not data.get('cpf'):
                certificado_content_bytes = decode_base64_safe(certificado_content)
                certificado_filename = data.get('certificado_filename', 'certificado.pdf')

                cursor.execute('''
                    UPDATE enfermeiras_alunas
                    SET certificado_filename = ?, certificado_content = ?
                    WHERE id = ?
                ''', (
                    certificado_filename,
                    certificado_content_bytes,
                    id
                ))
            elif certificado_content:
                certificado_content_bytes = decode_base64_safe(certificado_content)
                certificado_filename = data.get('certificado_filename', 'certificado.pdf')

                cursor.execute('''
                    UPDATE enfermeiras_alunas
                    SET nome = ?, cpf = ?, coren = ?, telefone = ?, email = ?, municipio = ?,
                        enfermeira_instrutora_id = ?, certificado_filename = ?, certificado_content = ?
                    WHERE id = ?
                ''', (
                    data.get('nome'),
                    data.get('cpf'),
                    data.get('coren', ''),
                    data.get('telefone', ''),
                    data.get('email', ''),
                    data.get('municipio', ''),
                    data.get('enfermeira_instrutora_id') or None,
                    certificado_filename,
                    certificado_content_bytes,
                    id
                ))
            else:
                cursor.execute('''
                    UPDATE enfermeiras_alunas
                    SET nome = ?, cpf = ?, coren = ?, telefone = ?, email = ?, municipio = ?, enfermeira_instrutora_id = ?
                    WHERE id = ?
                ''', (
                    data.get('nome'),
                    data.get('cpf'),
                    data.get('coren', ''),
                    data.get('telefone', ''),
                    data.get('email', ''),
                    data.get('municipio', ''),
                    data.get('enfermeira_instrutora_id') or None,
                    id
                ))
            conn.commit()
            conn.close()
            return jsonify({'message': 'Aluno(a) atualizado(a) com sucesso'}), 200
        except sqlite3.IntegrityError:
            conn.close()
            return jsonify({'error': 'CPF já cadastrado para outro(a) aluno(a)'}), 400
        except Exception as e:
            conn.close()
            return jsonify({'error': str(e)}), 500

@capacitacao_bp.route('/enfermeiras-alunas/<int:aluna_id>/fichas', methods=['GET', 'POST'])
def fichas(aluna_id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('''
            SELECT id, enfermeira_aluna_id, nome_arquivo, nome_paciente, cpf_paciente,
                   data_nascimento_paciente, municipio_paciente, metodo_inserido,
                   COALESCE(origem, 'manual') as origem, data_anexacao
            FROM fichas_atendimento_pdf
            WHERE enfermeira_aluna_id = ?
            ORDER BY data_anexacao DESC
        ''', (aluna_id,))
        rows = cursor.fetchall()
        conn.close()
        return jsonify([dict(row) for row in rows])

    elif request.method == 'POST':
        data = request.json
        try:
            if not data.get('nome_paciente') or not data.get('cpf_paciente') or not data.get('data_nascimento_paciente') or not data.get('municipio_paciente') or not data.get('metodo_inserido'):
                return jsonify({'error': 'Todos os dados do paciente são obrigatórios'}), 400

            pdf_content_base64 = data.get('pdf_content')
            pdf_content = decode_base64_safe(pdf_content_base64)

            query = '''
                INSERT INTO fichas_atendimento_pdf
                (enfermeira_aluna_id, nome_arquivo, pdf_content, nome_paciente, cpf_paciente,
                 data_nascimento_paciente, municipio_paciente, metodo_inserido, origem)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'manual')
            '''
            if DB_TYPE == 'postgresql':
                query = query.strip() + ' RETURNING id'

            cursor.execute(query, (
                aluna_id,
                data.get('nome_arquivo'),
                pdf_content,
                data.get('nome_paciente'),
                data.get('cpf_paciente'),
                data.get('data_nascimento_paciente'),
                data.get('municipio_paciente'),
                data.get('metodo_inserido')
            ))

            if DB_TYPE == 'postgresql':
                ficha_id = cursor.fetchone()['id']
            else:
                ficha_id = cursor.lastrowid
            verificar_e_marcar_capacitacao(cursor, aluna_id)
            conn.commit()
            conn.close()
            return jsonify({'message': 'Ficha anexada com sucesso', 'ficha_id': ficha_id}), 201
        except Exception as e:
            conn.close()
            return jsonify({'error': str(e)}), 400

@capacitacao_bp.route('/enfermeiras-alunas/<int:aluna_id>/fichas/<int:ficha_id>', methods=['GET', 'DELETE'])
def ficha_detail(aluna_id, ficha_id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('''
            SELECT *
            FROM fichas_atendimento_pdf
            WHERE id = ? AND enfermeira_aluna_id = ?
        ''', (ficha_id, aluna_id))
        row = cursor.fetchone()
        conn.close()

        if not row:
            return jsonify({'error': 'Ficha não encontrada'}), 404

        ficha = dict(row)
        if ficha.get('pdf_content'):
            ficha['pdf_content'] = base64.b64encode(ficha['pdf_content']).decode('utf-8')
        else:
            ficha['pdf_content'] = None
        return jsonify(ficha)

    elif request.method == 'DELETE':
        try:
            cursor.execute('''
                DELETE FROM fichas_atendimento_pdf
                WHERE id = ? AND enfermeira_aluna_id = ?
            ''', (ficha_id, aluna_id))
            conn.commit()
            conn.close()
            return jsonify({'message': 'Ficha removida com sucesso'}), 200
        except Exception as e:
            conn.close()
            return jsonify({'error': str(e)}), 400

@capacitacao_bp.route('/pacientes', methods=['GET', 'POST'])
def pacientes():
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM pacientes_capacitacao ORDER BY created_at DESC')
        rows = cursor.fetchall()
        conn.close()
        return jsonify([dict(row) for row in rows])

    elif request.method == 'POST':
        # Inserção compatível com SQLite e PostgreSQL
        from database.connection import DB_TYPE
        if DB_TYPE == 'postgresql':
            cursor.execute("INSERT INTO pacientes_capacitacao (status) VALUES (?) RETURNING id", ('rascunho',))
            row = cursor.fetchone()
            paciente_id = row['id'] if row else None
        else:
            cursor.execute('INSERT INTO pacientes_capacitacao (status) VALUES (?)', ('rascunho',))
            paciente_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return jsonify({'id': paciente_id, 'status': 'rascunho'}), 201

@capacitacao_bp.route('/pacientes/<int:id>', methods=['GET', 'PATCH'])
def paciente_detail(id):
    # Validar ID recebido
    try:
        if int(id) <= 0:
            return jsonify({'error': 'ID de paciente inválido'}), 400
    except Exception:
        return jsonify({'error': 'ID de paciente inválido'}), 400

    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM pacientes_capacitacao WHERE id = ?', (id,))
        paciente = cursor.fetchone()

        if not paciente:
            conn.close()
            return jsonify({'error': 'Paciente não encontrado'}), 404

        cursor.execute('''
            SELECT
                dgc.*,
                ea.nome as enfermeira_aluna_nome
            FROM dados_ginecologicos_capacitacao dgc
            LEFT JOIN enfermeiras_alunas ea ON dgc.enfermeira_aluna_id = ea.id
            WHERE dgc.paciente_id = ?
        ''', (id,))
        dados_gine = cursor.fetchone()

        cursor.execute('SELECT * FROM consultas_capacitacao WHERE paciente_id = ? ORDER BY data_consulta DESC', (id,))
        consultas = cursor.fetchall()

        cursor.execute('''
            SELECT
                id.*,
                ei.nome as instrutora_nome,
                ea.nome as aluna_nome
            FROM insercoes_diu id
            LEFT JOIN enfermeiras_instrutoras ei ON id.enfermeira_instrutora_id = ei.id
            LEFT JOIN enfermeiras_alunas ea ON id.enfermeira_aluna_id = ea.id
            WHERE id.paciente_id = ?
            ORDER BY id.data_insercao DESC
        ''', (id,))
        insercoes = cursor.fetchall()

        conn.close()

        result = dict(paciente)
        result['dados_ginecologicos'] = dict(dados_gine) if dados_gine else None
        result['consultas'] = [dict(c) for c in consultas]
        result['insercoes'] = [dict(i) for i in insercoes]

        return jsonify(result)

    elif request.method == 'PATCH':
        try:
            data = request.json

            cpf_patch = (data.get('cpf') or '').replace('.', '').replace('-', '').strip()
            if cpf_patch:
                cursor.execute(
                    "SELECT id FROM pacientes_capacitacao WHERE REPLACE(REPLACE(cpf, '.', ''), '-', '') = ? AND id != ?",
                    (cpf_patch, id)
                )
                if cursor.fetchone():
                    conn.close()
                    return jsonify({'error': 'Já existe uma paciente cadastrada com este CPF.'}), 409

            valid_columns = [
                'nome_completo', 'cartao_sus', 'cpf', 'data_nascimento', 'estado_civil',
                'municipio', 'raca_cor', 'celular', 'escolaridade', 'etnia',
                'possui_comorbidade', 'qual_comorbidade', 'qual_comorbidade_especifique',
                'renda_mensal', 'componentes_familia', 'quantidade_componentes_familia',
                'tipo_familia', 'tipo_familia_outro',
                'renec_cartao_cria', 'cep', 'municipio_endereco', 'bairro', 'logradouro', 'numero',
                'complemento', 'menor_idade', 'parentesco', 'cpf_responsavel', 'nome_mae',
                'data_nascimento_responsavel', 'status'
            ]

            fields = []
            values = []

            for key, value in data.items():
                if key in valid_columns:
                    if value == '' or value is None:
                        fields.append(f"{key} = ?")
                        values.append(None)
                    elif key in ['renda_mensal', 'componentes_familia']:
                        try:
                            if value:
                                cleaned_value = str(value).replace('R$', '').replace('.', '').replace(',', '.').strip()
                                fields.append(f"{key} = ?")
                                values.append(float(cleaned_value) if key == 'renda_mensal' else int(cleaned_value))
                            else:
                                fields.append(f"{key} = ?")
                                values.append(None)
                        except (ValueError, AttributeError):
                            fields.append(f"{key} = ?")
                            values.append(None)
                    else:
                        fields.append(f"{key} = ?")
                        values.append(value)

            if fields:
                values.append(datetime.now().isoformat())
                fields.append("updated_at = ?")
                values.append(id)

                query = f"UPDATE pacientes_capacitacao SET {', '.join(fields)} WHERE id = ?"
                cursor.execute(query, values)

                usuario_req = request.headers.get('X-User-Id')
                if usuario_req:
                    try:
                        cursor.execute('SELECT cargo FROM usuarios WHERE id = ?', (int(usuario_req),))
                        u = cursor.fetchone()
                        nome_pac = data.get('nome_completo', f'ID {id}')
                        acao_pac = 'cadastro_paciente' if data.get('status') == 'finalizado' else 'edicao_paciente'
                        inserir_log(cursor, int(usuario_req), acao_pac,
                                   f"Paciente {nome_pac} - dados atualizados",
                                   cargo_usuario=u['cargo'] if u else None,
                                   modulo='Capacitação', tabela_afetada='pacientes_capacitacao', registro_id=str(id))
                    except Exception:
                        pass

                conn.commit()

            conn.close()
            return jsonify({'message': 'Paciente atualizado com sucesso'})
        except Exception as e:
            conn.close()
            return jsonify({'error': str(e)}), 500

@capacitacao_bp.route('/pacientes/<int:id>/dados-ginecologicos', methods=['GET', 'POST'])
def dados_ginecologicos(id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM dados_ginecologicos_capacitacao WHERE paciente_id = ?', (id,))
        dados = cursor.fetchone()
        conn.close()

        if dados:
            return jsonify(dict(dados))
        return jsonify(None)

    elif request.method == 'POST':
        data = request.json

        cursor.execute('SELECT id FROM dados_ginecologicos_capacitacao WHERE paciente_id = ?', (id,))
        existing = cursor.fetchone()

        if existing:
            cursor.execute('''
                UPDATE dados_ginecologicos_capacitacao
                SET paridade = ?, uso_contraceptivo = ?, qual_metodo_contraceptivo = ?,
                    citologia = ?, usb = ?, beta_hcg = ?, metodo_escolhido = ?,
                    elegivel_metodo = ?, elegivel_metodo_escolha = ?, data_consulta = ?,
                    enfermeira_aluna_id = ?
                WHERE paciente_id = ?
            ''', (
                data.get('paridade'),
                data.get('uso_contraceptivo'),
                data.get('qual_metodo_contraceptivo'),
                data.get('citologia'),
                data.get('usb'),
                data.get('beta_hcg'),
                data.get('metodo_escolhido'),
                data.get('elegivel_metodo'),
                data.get('elegivel_metodo_escolha'),
                data.get('data_consulta'),
                data.get('enfermeira_aluna_id'),
                id
            ))
        else:
            cursor.execute('''
                INSERT INTO dados_ginecologicos_capacitacao
                (paciente_id, paridade, uso_contraceptivo, qual_metodo_contraceptivo,
                 citologia, usb, beta_hcg, metodo_escolhido, elegivel_metodo,
                 elegivel_metodo_escolha, data_consulta, enfermeira_aluna_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                id,
                data.get('paridade'),
                data.get('uso_contraceptivo'),
                data.get('qual_metodo_contraceptivo'),
                data.get('citologia'),
                data.get('usb'),
                data.get('beta_hcg'),
                data.get('metodo_escolhido'),
                data.get('elegivel_metodo'),
                data.get('elegivel_metodo_escolha'),
                data.get('data_consulta'),
                data.get('enfermeira_aluna_id')
            ))

        metodo_escolhido = data.get('metodo_escolhido')
        enfermeira_aluna_id = data.get('enfermeira_aluna_id')
        if metodo_escolhido in ('DIU', 'Implanon') and enfermeira_aluna_id:
            try:
                cursor.execute('SELECT nome_completo, cpf, data_nascimento, municipio_endereco, municipio FROM pacientes_capacitacao WHERE id = ?', (id,))
                paciente_row = cursor.fetchone()

                cursor.execute('''
                    SELECT id FROM fichas_atendimento_pdf
                    WHERE dados_ginecologicos_id = (
                        SELECT id FROM dados_ginecologicos_capacitacao WHERE paciente_id = ?
                    ) AND origem = 'automatico'
                ''', (id,))
                ficha_existente = cursor.fetchone()

                if paciente_row and not ficha_existente:
                    nome_paciente = paciente_row['nome_completo'] or ''
                    cpf_paciente = paciente_row['cpf'] or ''
                    data_nascimento = paciente_row['data_nascimento'] or ''
                    municipio_paciente = paciente_row['municipio_endereco'] or ''
                    data_consulta = data.get('data_consulta') or agora_brasilia()[:10]
                    nome_arquivo = f"Atendimento_{nome_paciente.replace(' ', '_')}_{data_consulta}.sistema"

                    cursor.execute('''
                        SELECT id FROM dados_ginecologicos_capacitacao WHERE paciente_id = ?
                    ''', (id,))
                    dados_gin_row = cursor.fetchone()
                    dados_gin_id = dados_gin_row['id'] if dados_gin_row else None

                    cursor.execute('''
                        INSERT INTO fichas_atendimento_pdf
                        (enfermeira_aluna_id, nome_arquivo, pdf_content, nome_paciente, cpf_paciente,
                         data_nascimento_paciente, municipio_paciente, metodo_inserido, origem, dados_ginecologicos_id)
                        VALUES (?, ?, NULL, ?, ?, ?, ?, ?, 'automatico', ?)
                    ''', (
                        enfermeira_aluna_id,
                        nome_arquivo,
                        nome_paciente,
                        cpf_paciente,
                        data_nascimento,
                        municipio_paciente,
                        metodo_escolhido,
                        dados_gin_id
                    ))
                elif paciente_row and ficha_existente:
                    nome_paciente = paciente_row['nome_completo'] or ''
                    cpf_paciente = paciente_row['cpf'] or ''
                    data_nascimento = paciente_row['data_nascimento'] or ''
                    municipio_paciente = paciente_row['municipio_endereco'] or ''
                    data_consulta = data.get('data_consulta') or agora_brasilia()[:10]
                    nome_arquivo = f"Atendimento_{nome_paciente.replace(' ', '_')}_{data_consulta}.sistema"

                    cursor.execute('''
                        UPDATE fichas_atendimento_pdf
                        SET enfermeira_aluna_id = ?, nome_arquivo = ?, nome_paciente = ?,
                            cpf_paciente = ?, data_nascimento_paciente = ?,
                            municipio_paciente = ?, metodo_inserido = ?
                        WHERE id = ?
                    ''', (
                        enfermeira_aluna_id,
                        nome_arquivo,
                        nome_paciente,
                        cpf_paciente,
                        data_nascimento,
                        municipio_paciente,
                        metodo_escolhido,
                        ficha_existente['id']
                    ))

                if enfermeira_aluna_id:
                    verificar_e_marcar_capacitacao(cursor, enfermeira_aluna_id)
            except Exception as e:
                pass

        usuario_req = request.headers.get('X-User-Id')
        if usuario_req:
            try:
                cursor.execute('SELECT cargo FROM usuarios WHERE id = ?', (int(usuario_req),))
                u = cursor.fetchone()
                inserir_log(cursor, int(usuario_req), 'registro_dados_clinicos',
                           f"Dados ginecológicos/clínicos registrados para paciente ID {id}",
                           cargo_usuario=u['cargo'] if u else None,
                           modulo='Capacitação', tabela_afetada='dados_ginecologicos_capacitacao', registro_id=str(id))
            except Exception:
                pass
        conn.commit()
        conn.close()
        return jsonify({'message': 'Dados ginecológicos salvos com sucesso'}), 201
