from flask import Blueprint, request, jsonify, send_file
import sqlite3
from datetime import datetime
import hashlib
import io
import base64
from functools import wraps
import os

# Importar funções auxiliares
from database.connection import get_db, DB_TYPE
from utils.responses import success_response, error_response
from utils.datetime import agora_brasilia
from utils.encoding import encode_base64_safe, decode_base64_safe
from decorators.auth import verificar_permissao_gestao, verificar_permissao_admin, verificar_permissao_admin_ou_coordenador
from services.audit_service import inserir_log

ambulatorial_bp = Blueprint('ambulatorial', __name__, url_prefix='/api/ambulatorial')

def verificar_permissao_ambulatorial(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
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

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('SELECT cargo FROM usuarios WHERE id = ?', (usuario_id,))
        usuario = cursor.fetchone()
        conn.close()

        if not usuario:
            return jsonify({'error': 'Usuário não encontrado'}), 401

        cargo = usuario.get('cargo', '')
        cargos_permitidos = ['Administrador', 'Médico(a) / Enfermeiro(a) Ambulatorial', 'Coordenador']

        if cargo not in cargos_permitidos:
            return jsonify({'error': 'Acesso negado. Você não tem permissão para acessar este módulo.'}), 403

        request.usuario_autenticado = usuario
        return f(*args, **kwargs)

    return decorated_function

def verificar_permissao_escrita_ambulatorial():
    """Verifica se o usuário tem permissão para escrita no módulo ambulatorial"""
    usuario_id = request.headers.get('X-User-Id')
    if not usuario_id:
        return {'erro': 'Não autenticado'}, 401
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT cargo FROM usuarios WHERE id = ?', (usuario_id,))
    usuario = cursor.fetchone()
    conn.close()
    
    if not usuario:
        return {'erro': 'Usuário não encontrado'}, 401
    
    cargo = usuario['cargo']
    cargos_permitidos = ['Administrador', 'Médico(a) / Enfermeiro(a) Ambulatorial', 'Coordenador']
    
    if cargo not in cargos_permitidos:
        return {'erro': 'Acesso negado. Apenas administradores e profissionais ambulatoriais podem criar ou editar dados.'}, 403
    
    return None, None

@ambulatorial_bp.route('/pacientes', methods=['GET', 'POST'])
def pacientes():
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM pacientes_ambulatorial ORDER BY created_at DESC')
        rows = cursor.fetchall()
        conn.close()
        return jsonify([dict(row) for row in rows])

    elif request.method == 'POST':
        # Permitir que recepcionistas cadastrem pacientes, mas manter a validação de escrita restrita para outros dados ambulatoriais
        usuario_id = request.headers.get('X-User-Id')
        if not usuario_id:
            conn.close()
            return jsonify({'error': 'Não autenticado'}), 401

        cursor.execute('SELECT cargo FROM usuarios WHERE id = ?', (usuario_id,))
        usuario = cursor.fetchone()
        if not usuario:
            conn.close()
            return jsonify({'error': 'Usuário não encontrado'}), 401

        cargo = usuario['cargo']
        cargos_permitidos_para_paciente = ['Administrador', 'Médico(a) / Enfermeiro(a) Ambulatorial', 'Coordenador', 'Recepcionista']
        if cargo not in cargos_permitidos_para_paciente:
            conn.close()
            return jsonify({'error': 'Acesso negado. Apenas administradores, recepcionistas e profissionais ambulatoriais podem cadastrar pacientes.'}), 403

        data = request.json
        cpf = (data.get('cpf') or '').replace('.', '').replace('-', '').strip()
        if cpf:
            cursor.execute("SELECT id FROM pacientes_ambulatorial WHERE REPLACE(REPLACE(cpf, '.', ''), '-', '') = ?", (cpf,))
            if cursor.fetchone():
                conn.close()
                return jsonify({'error': 'Já existe uma paciente cadastrada com este CPF.'}), 409
        try:
            query = '''
                INSERT INTO pacientes_ambulatorial (
                    nome_completo, cpf, cartao_sus, data_nascimento, estado_civil,
                    celular, municipio_nascimento, municipio, bairro, endereco, cep, logradouro, numero,
                    complemento, escolaridade, etnia, possui_comorbidade, qual_comorbidade,
                    qual_comorbidade_especifique, renda_mensal,
                    quantos_componentes_familia, recebe_cartao_cria, tipo_familia, tipo_familia_outro,
                    menor_idade, parentesco, cpf_responsavel, nome_completo_responsavel,
                    data_nascimento_responsavel
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            '''
            if DB_TYPE == 'postgresql':
                query = query.strip() + ' RETURNING id'

            cursor.execute(query, (
                data.get('nome_completo'),
                data.get('cpf', ''),
                data.get('cartao_sus', ''),
                data.get('data_nascimento', ''),
                data.get('estado_civil', ''),
                data.get('celular', ''),
                data.get('municipio_nascimento', ''),
                data.get('municipio', ''),
                data.get('bairro', ''),
                data.get('endereco', ''),
                data.get('cep', ''),
                data.get('logradouro', ''),
                data.get('numero', ''),
                data.get('complemento', ''),
                data.get('escolaridade', ''),
                data.get('etnia', ''),
                data.get('possui_comorbidade', ''),
                data.get('qual_comorbidade', ''),
                data.get('qual_comorbidade_especifique', ''),
                data.get('renda_mensal', ''),
                data.get('quantos_componentes_familia', ''),
                data.get('recebe_cartao_cria', ''),
                data.get('tipo_familia', ''),
                data.get('tipo_familia_outro', ''),
                data.get('menor_idade', ''),
                data.get('parentesco', ''),
                data.get('cpf_responsavel', ''),
                data.get('nome_completo_responsavel', ''),
                data.get('data_nascimento_responsavel', '')
            ))
            if DB_TYPE == 'postgresql':
                paciente_id = cursor.fetchone()['id']
            else:
                paciente_id = cursor.lastrowid
            usuario_req = request.headers.get('X-User-Id')
            if usuario_req:
                try:
                    cursor.execute('SELECT cargo FROM usuarios WHERE id = ?', (int(usuario_req),))
                    u = cursor.fetchone()
                    inserir_log(cursor, int(usuario_req), 'cadastro_paciente', 
                               f"Cadastro de paciente: {data.get('nome_completo', 'N/A')}", 
                               cargo_usuario=u['cargo'] if u else None,
                               modulo='Ambulatorial', tabela_afetada='pacientes_ambulatorial', registro_id=str(paciente_id))
                except Exception:
                    pass
            conn.commit()
            conn.close()
            return jsonify({'message': 'Paciente cadastrado com sucesso', 'paciente_id': paciente_id}), 201
        except sqlite3.IntegrityError:
            conn.close()
            return jsonify({'error': 'Já existe uma paciente cadastrada com este CPF.'}), 409
        except Exception as e:
            conn.close()
            return jsonify({'error': str(e)}), 400

@ambulatorial_bp.route('/pacientes/<int:paciente_id>', methods=['GET', 'PUT'])
def paciente_detail(paciente_id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM pacientes_ambulatorial WHERE id = ?', (paciente_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return jsonify(dict(row))
        return jsonify({'error': 'Paciente não encontrado'}), 404

    elif request.method == 'PUT':
        # Verificar permissão para escrita
        erro, status = verificar_permissao_escrita_ambulatorial()
        if erro:
            conn.close()
            return jsonify(erro), status
        
        data = request.json
        cpf_put = (data.get('cpf') or '').replace('.', '').replace('-', '').strip()
        if cpf_put:
            cursor.execute(
                "SELECT id FROM pacientes_ambulatorial WHERE REPLACE(REPLACE(cpf, '.', ''), '-', '') = ? AND id != ?",
                (cpf_put, paciente_id)
            )
            if cursor.fetchone():
                conn.close()
                return jsonify({'error': 'Já existe uma paciente cadastrada com este CPF.'}), 409
        try:
            cursor.execute('''
                UPDATE pacientes_ambulatorial SET
                    nome_completo = ?, cpf = ?, cartao_sus = ?, data_nascimento = ?,
                    estado_civil = ?, celular = ?, municipio_nascimento = ?, municipio = ?, bairro = ?,
                    endereco = ?, cep = ?, logradouro = ?, numero = ?, complemento = ?,
                    escolaridade = ?, etnia = ?, possui_comorbidade = ?, qual_comorbidade = ?,
                    qual_comorbidade_especifique = ?, renda_mensal = ?,
                    quantos_componentes_familia = ?, recebe_cartao_cria = ?, tipo_familia = ?,
                    tipo_familia_outro = ?, menor_idade = ?, parentesco = ?,
                    cpf_responsavel = ?, nome_completo_responsavel = ?, data_nascimento_responsavel = ?
                WHERE id = ?
            ''', (
                data.get('nome_completo'),
                data.get('cpf', ''),
                data.get('cartao_sus', ''),
                data.get('data_nascimento', ''),
                data.get('estado_civil', ''),
                data.get('celular', ''),
                data.get('municipio_nascimento', ''),
                data.get('municipio', ''),
                data.get('bairro', ''),
                data.get('endereco', ''),
                data.get('cep', ''),
                data.get('logradouro', ''),
                data.get('numero', ''),
                data.get('complemento', ''),
                data.get('escolaridade', ''),
                data.get('etnia', ''),
                data.get('possui_comorbidade', ''),
                data.get('qual_comorbidade', ''),
                data.get('qual_comorbidade_especifique', ''),
                data.get('renda_mensal', ''),
                data.get('quantos_componentes_familia', ''),
                data.get('recebe_cartao_cria', ''),
                data.get('tipo_familia', ''),
                data.get('tipo_familia_outro', ''),
                data.get('menor_idade', ''),
                data.get('parentesco', ''),
                data.get('cpf_responsavel', ''),
                data.get('nome_completo_responsavel', ''),
                data.get('data_nascimento_responsavel', ''),
                paciente_id
            ))
            usuario_req = request.headers.get('X-User-Id')
            if usuario_req:
                try:
                    cursor.execute('SELECT cargo FROM usuarios WHERE id = ?', (int(usuario_req),))
                    u = cursor.fetchone()
                    inserir_log(cursor, int(usuario_req), 'edicao_paciente',
                               f"Edição de paciente: {data.get('nome_completo', 'N/A')}",
                               cargo_usuario=u['cargo'] if u else None,
                               modulo='Ambulatorial', tabela_afetada='pacientes_ambulatorial', registro_id=str(paciente_id))
                except Exception:
                    pass
            conn.commit()
            conn.close()
            return jsonify({'message': 'Paciente atualizado com sucesso'}), 200
        except Exception as e:
            conn.close()
            return jsonify({'error': str(e)}), 400

@ambulatorial_bp.route('/pacientes/validar-cpf', methods=['GET'])
def validar_cpf_paciente():
    cpf = (request.args.get('cpf') or '').replace('.', '').replace('-', '').strip()
    exclude_id = request.args.get('excludeId', None)

    if not cpf:
        return jsonify({'valid': False, 'message': 'CPF não fornecido'}), 400

    conn = get_db()
    cursor = conn.cursor()

    if exclude_id:
        cursor.execute(
            "SELECT id FROM pacientes_ambulatorial WHERE REPLACE(REPLACE(cpf, '.', ''), '-', '') = ? AND id != ?",
            (cpf, exclude_id)
        )
    else:
        cursor.execute(
            "SELECT id FROM pacientes_ambulatorial WHERE REPLACE(REPLACE(cpf, '.', ''), '-', '') = ?",
            (cpf,)
        )

    existing = cursor.fetchone()
    conn.close()

    if existing:
        return jsonify({'valid': False, 'message': 'CPF já cadastrado'}), 400

    return jsonify({'valid': True})

@ambulatorial_bp.route('/pacientes/filtrados', methods=['GET'])
def pacientes_filtrados():
    conn = get_db()
    cursor = conn.cursor()

    filtro = request.args.get('filtro', 'todos')

    if filtro == 'com_diu':
        cursor.execute('''
            SELECT DISTINCT p.*
            FROM pacientes_ambulatorial p
            INNER JOIN consultas_ambulatorial c ON p.id = c.paciente_id
            WHERE c.houve_insercao = 'Sim' AND c.tipo_insercao = 'DIU'
            ORDER BY p.created_at DESC
        ''')
    elif filtro == 'com_implanon':
        cursor.execute('''
            SELECT DISTINCT p.*
            FROM pacientes_ambulatorial p
            INNER JOIN consultas_ambulatorial c ON p.id = c.paciente_id
            WHERE c.houve_insercao = 'Sim' AND c.tipo_insercao = 'Implanon'
            ORDER BY p.created_at DESC
        ''')
    elif filtro == 'sem_insercao':
        cursor.execute('''
            SELECT p.*
            FROM pacientes_ambulatorial p
            WHERE p.id NOT IN (
                SELECT DISTINCT paciente_id
                FROM consultas_ambulatorial
                WHERE houve_insercao = 'Sim'
            )
            ORDER BY p.created_at DESC
        ''')
    else:
        cursor.execute('SELECT * FROM pacientes_ambulatorial ORDER BY created_at DESC')

    rows = cursor.fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])

@ambulatorial_bp.route('/dados-ginecologicos', methods=['POST'])
def criar_dados_ginecologicos():
    conn = get_db()
    cursor = conn.cursor()
    
    # Verificar permissão para escrita
    erro, status = verificar_permissao_escrita_ambulatorial()
    if erro:
        conn.close()
        return jsonify(erro), status
    
    data = request.json

    try:
        query = '''
            INSERT INTO dados_ginecologicos_obstetricos (
                paciente_id, paridade, usa_metodo_contraceptivo, qual_metodo_contraceptivo,
                metodo_contraceptivo_outro, gravidez, usa, bare_iug, metodo_escolhido,
                metodo_escolhido_outro, elegivel_metodo_escolhido,
                elegivel_outro_metodo, data_consulta, enfermeira_responsavel_id, realizou_usg
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        '''
        if DB_TYPE == 'postgresql':
            query = query.strip() + ' RETURNING id'

        cursor.execute(query, (
            data.get('paciente_id'),
            data.get('paridade', ''),
            data.get('usa_metodo_contraceptivo', ''),
            data.get('qual_metodo_contraceptivo', ''),
            data.get('metodo_contraceptivo_outro', ''),
            data.get('gravidez', ''),
            data.get('usa', ''),
            data.get('bare_iug', ''),
            data.get('metodo_escolhido', ''),
            data.get('metodo_escolhido_outro', ''),
            data.get('elegivel_metodo_escolhido', ''),
            data.get('elegivel_outro_metodo', ''),
            data.get('data_consulta', ''),
            data.get('enfermeira_responsavel_id'),
            data.get('realizou_usg', '')
        ))
        if DB_TYPE == 'postgresql':
            dados_id = cursor.fetchone()['id']
        else:
            dados_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return jsonify({'message': 'Dados ginecológicos salvos com sucesso', 'dados_id': dados_id}), 201
    except Exception as e:
        conn.close()
        return jsonify({'error': str(e)}), 400

@ambulatorial_bp.route('/dados-ginecologicos/<int:paciente_id>', methods=['GET', 'PUT'])
def dados_ginecologicos_detail(paciente_id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM dados_ginecologicos_obstetricos WHERE paciente_id = ?', (paciente_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return jsonify(dict(row))
        return jsonify({}), 200

    elif request.method == 'PUT':
        # Verificar permissão para escrita
        erro, status = verificar_permissao_escrita_ambulatorial()
        if erro:
            conn.close()
            return jsonify(erro), status
        
        data = request.json
        try:
            cursor.execute('''
                UPDATE dados_ginecologicos_obstetricos SET
                    paridade = ?, usa_metodo_contraceptivo = ?, qual_metodo_contraceptivo = ?,
                    metodo_contraceptivo_outro = ?, gravidez = ?, usa = ?, bare_iug = ?,
                    metodo_escolhido = ?, metodo_escolhido_outro = ?,
                    elegivel_metodo_escolhido = ?, elegivel_outro_metodo = ?, data_consulta = ?,
                    enfermeira_responsavel_id = ?, realizou_usg = ?
                WHERE paciente_id = ?
            ''', (
                data.get('paridade', ''),
                data.get('usa_metodo_contraceptivo', ''),
                data.get('qual_metodo_contraceptivo', ''),
                data.get('metodo_contraceptivo_outro', ''),
                data.get('gravidez', ''),
                data.get('usa', ''),
                data.get('bare_iug', ''),
                data.get('metodo_escolhido', ''),
                data.get('metodo_escolhido_outro', ''),
                data.get('elegivel_metodo_escolhido', ''),
                data.get('elegivel_outro_metodo', ''),
                data.get('data_consulta', ''),
                data.get('enfermeira_responsavel_id'),
                data.get('realizou_usg', ''),
                paciente_id
            ))
            conn.commit()
            conn.close()
            return jsonify({'message': 'Dados ginecológicos atualizados com sucesso'}), 200
        except Exception as e:
            conn.close()
            return jsonify({'error': str(e)}), 400

@ambulatorial_bp.route('/consultas/<int:paciente_id>', methods=['GET', 'POST'])
def consultas(paciente_id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM consultas_ambulatorial WHERE paciente_id = ? ORDER BY data_consulta DESC', (paciente_id,))
        rows = cursor.fetchall()
        conn.close()
        return jsonify([dict(row) for row in rows])

    elif request.method == 'POST':
        # Verificar permissão para escrita
        erro, status = verificar_permissao_escrita_ambulatorial()
        if erro:
            conn.close()
            return jsonify(erro), status
        
        data = request.json
        try:
            query = '''
                INSERT INTO consultas_ambulatorial (
                    paciente_id, data_consulta, houve_insercao, tipo_insercao,
                    tipo_insercao_outro, nova_intercorrencia, qual_intercorrencia, observacoes,
                    houve_retirada, metodo_retirado, motivo_retirada
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            '''
            if DB_TYPE == 'postgresql':
                query = query.strip() + ' RETURNING id'

            cursor.execute(query, (
                paciente_id,
                data.get('data_consulta'),
                data.get('houve_insercao', ''),
                data.get('tipo_insercao', ''),
                data.get('tipo_insercao_outro', ''),
                data.get('nova_intercorrencia', ''),
                data.get('qual_intercorrencia', ''),
                data.get('observacoes', ''),
                data.get('houve_retirada', ''),
                data.get('metodo_retirado', ''),
                data.get('motivo_retirada', '')
            ))
            if DB_TYPE == 'postgresql':
                consulta_id = cursor.fetchone()['id']
            else:
                consulta_id = cursor.lastrowid
            usuario_req = request.headers.get('X-User-Id')
            if usuario_req:
                try:
                    cursor.execute('SELECT cargo FROM usuarios WHERE id = ?', (int(usuario_req),))
                    u = cursor.fetchone()
                    houve_insercao = data.get('houve_insercao', '')
                    tipo_insercao = data.get('tipo_insercao', '')
                    descricao_log = f"Consulta registrada para paciente ID {paciente_id}"
                    if houve_insercao == 'Sim' and tipo_insercao:
                        descricao_log += f" - Inserção de {tipo_insercao}"
                    inserir_log(cursor, int(usuario_req), 'registro_consulta', descricao_log,
                               cargo_usuario=u['cargo'] if u else None,
                               modulo='Ambulatorial', tabela_afetada='consultas_ambulatorial', registro_id=str(consulta_id))
                except Exception:
                    pass
            conn.commit()
            conn.close()
            return jsonify({'message': 'Consulta registrada com sucesso', 'consulta_id': consulta_id}), 201
        except Exception as e:
            conn.close()
            return jsonify({'error': str(e)}), 400

@ambulatorial_bp.route('/enfermeiras-instrutoras', methods=['GET', 'POST'])
def enfermeiras_instrutoras():
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM enfermeiras_instrutoras_ambulatorial ORDER BY nome')
        rows = cursor.fetchall()
        instrutoras = []

        for row in rows:
            instrutora = dict(row)

            if 'diploma_content' in instrutora:
                instrutora['tem_diploma'] = instrutora['diploma_content'] is not None
                del instrutora['diploma_content']

            if 'senha_hash' in instrutora:
                del instrutora['senha_hash']

            instrutoras.append(instrutora)

        conn.close()
        return jsonify(instrutoras)

    elif request.method == 'POST':
        # Verificar permissão para escrita
        erro, status = verificar_permissao_escrita_ambulatorial()
        if erro:
            conn.close()
            return jsonify(erro), status
        
        data = request.json
        try:
            senha = data.get('senha', '')
            senha_hash = hashlib.sha256(senha.encode()).hexdigest() if senha else None

            cpf_limpo = data.get('cpf', '').replace('.', '').replace('-', '')
            email = data.get('email', '')
            nome = data.get('nome', '')

            diploma_content = None
            diploma_filename = None
            if data.get('diploma_content'):
                diploma_content = decode_base64_safe(data.get('diploma_content'))
                diploma_filename = data.get('diploma_filename', 'diploma.pdf')

            cursor.execute('''
                INSERT INTO enfermeiras_instrutoras_ambulatorial (
                    nome, cpf, tipo_registro, numero_registro, telefone, email, especialidade,
                    unidade_saude, cep, logradouro, municipio, bairro, numero, complemento,
                    senha_hash, diploma_filename, diploma_content
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                nome,
                cpf_limpo,
                data.get('tipo_registro', ''),
                data.get('numero_registro', ''),
                data.get('telefone', ''),
                email,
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
                cursor.execute('''
                    INSERT INTO usuarios (
                        nome_completo, email, senha_hash, cpf, telefone,
                        profissao, vinculo_empregaticio,
                        cep, municipio, logradouro, bairro, numero, complemento,
                        cargo, status, primeiro_acesso, must_change_password
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT DO NOTHING
                ''', (
                    nome,
                    email.lower() if email else email,
                    senha_hash,
                    cpf_limpo,
                    data.get('telefone', ''),
                    data.get('especialidade', ''),
                    data.get('unidade_saude', ''),
                    data.get('cep', ''),
                    data.get('municipio', ''),
                    data.get('logradouro', ''),
                    data.get('bairro', ''),
                    data.get('numero', ''),
                    data.get('complemento', ''),
                    'Médico(a) / Enfermeiro(a) Ambulatorial',
                    'ativo',
                    1,
                    1
                ))
            else:
                cursor.execute('''
                    INSERT OR IGNORE INTO usuarios (
                        nome_completo, email, senha_hash, cpf, telefone,
                        profissao, vinculo_empregaticio,
                        cep, municipio, logradouro, bairro, numero, complemento,
                        cargo, status, primeiro_acesso, must_change_password
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    nome,
                    email.lower() if email else email,
                    senha_hash,
                    cpf_limpo,
                    data.get('telefone', ''),
                    data.get('especialidade', ''),
                    data.get('unidade_saude', ''),
                    data.get('cep', ''),
                    data.get('municipio', ''),
                    data.get('logradouro', ''),
                    data.get('bairro', ''),
                    data.get('numero', ''),
                    data.get('complemento', ''),
                    'Médico(a) / Enfermeiro(a) Ambulatorial',
                    'ativo',
                    1,
                    1
                ))

            conn.commit()
            conn.close()
            return jsonify({'message': 'Profissional cadastrado com sucesso'}), 201
        except sqlite3.IntegrityError as e:
            conn.close()
            msg = str(e)
            if 'email' in msg.lower():
                return jsonify({'error': 'E-mail já cadastrado'}), 400
            return jsonify({'error': 'CPF já cadastrado'}), 400

@ambulatorial_bp.route('/enfermeiras-instrutoras/<int:id>/diploma', methods=['GET'])
def download_diploma(id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT diploma_filename, diploma_content FROM enfermeiras_instrutoras_ambulatorial WHERE id = ?', (id,))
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

@ambulatorial_bp.route('/enfermeiras-instrutoras/<int:id>', methods=['GET', 'PATCH'])
def enfermeira_instrutora_detail(id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM enfermeiras_instrutoras_ambulatorial WHERE id = ?', (id,))
        row = cursor.fetchone()
        conn.close()

        if not row:
            return jsonify({'error': 'Profissional não encontrado'}), 404

        instrutora = dict(row)
        if instrutora.get('diploma_content'):
            instrutora['diploma_content'] = encode_base64_safe(instrutora['diploma_content'])
        return jsonify(instrutora)

    elif request.method == 'PATCH':
        # Verificar permissão para escrita
        erro, status = verificar_permissao_escrita_ambulatorial()
        if erro:
            conn.close()
            return jsonify(erro), status
        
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
                        UPDATE enfermeiras_instrutoras_ambulatorial
                        SET nome = ?, cpf = ?, tipo_registro = ?, numero_registro = ?,
                            telefone = ?, email = ?, especialidade = ?, unidade_saude = ?,
                            senha_hash = ?, diploma_filename = ?, diploma_content = ?
                        WHERE id = ?
                    ''', (
                        data.get('nome'),
                        data.get('cpf'),
                        data.get('tipo_registro', ''),
                        data.get('numero_registro', ''),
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
                        UPDATE enfermeiras_instrutoras_ambulatorial
                        SET nome = ?, cpf = ?, tipo_registro = ?, numero_registro = ?,
                            telefone = ?, email = ?, especialidade = ?, unidade_saude = ?, senha_hash = ?
                        WHERE id = ?
                    ''', (
                        data.get('nome'),
                        data.get('cpf'),
                        data.get('tipo_registro', ''),
                        data.get('numero_registro', ''),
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
                        UPDATE enfermeiras_instrutoras_ambulatorial
                        SET nome = ?, cpf = ?, tipo_registro = ?, numero_registro = ?,
                            telefone = ?, email = ?, especialidade = ?, unidade_saude = ?,
                            diploma_filename = ?, diploma_content = ?
                        WHERE id = ?
                    ''', (
                        data.get('nome'),
                        data.get('cpf'),
                        data.get('tipo_registro', ''),
                        data.get('numero_registro', ''),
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
                        UPDATE enfermeiras_instrutoras_ambulatorial
                        SET nome = ?, cpf = ?, tipo_registro = ?, numero_registro = ?,
                            telefone = ?, email = ?, especialidade = ?, unidade_saude = ?
                        WHERE id = ?
                    ''', (
                        data.get('nome'),
                        data.get('cpf'),
                        data.get('tipo_registro', ''),
                        data.get('numero_registro', ''),
                        data.get('telefone', ''),
                        data.get('email', ''),
                        data.get('especialidade', ''),
                        data.get('unidade_saude', ''),
                        id
                    ))

            conn.commit()
            conn.close()
            return jsonify({'message': 'Profissional atualizado com sucesso'}), 200
        except sqlite3.IntegrityError:
            conn.close()
            return jsonify({'error': 'CPF já cadastrado para outro profissional'}), 400
        except Exception as e:
            conn.close()
            return jsonify({'error': str(e)}), 500

@ambulatorial_bp.route('/enfermeiras-instrutoras/buscar', methods=['GET'])
def buscar_enfermeiras():
    conn = get_db()
    cursor = conn.cursor()

    termo = request.args.get('termo', '').strip()

    if not termo:
        cursor.execute('''
            SELECT id, nome, cpf, numero_registro, especialidade
            FROM enfermeiras_instrutoras_ambulatorial
            ORDER BY nome
            LIMIT 50
        ''')
    else:
        cursor.execute('''
            SELECT id, nome, cpf, numero_registro, especialidade
            FROM enfermeiras_instrutoras_ambulatorial
            WHERE nome LIKE ? OR cpf LIKE ?
            ORDER BY nome
            LIMIT 50
        ''', (f'%{termo}%', f'%{termo}%'))

    enfermeiras = []
    for row in cursor.fetchall():
        enfermeiras.append({
            'id': row['id'],
            'nome': row['nome'],
            'cpf': row['cpf'],
            'numero_registro': row['numero_registro'],
            'especialidade': row['especialidade']
        })

    conn.close()
    return jsonify(enfermeiras)

@ambulatorial_bp.route('/enfermeiras-instrutoras/validar', methods=['POST'])
def validar_instrutora():
    conn = get_db()
    cursor = conn.cursor()
    data = request.json

    cpf = data.get('cpf')
    email = data.get('email')
    numero_registro = data.get('numero_registro')
    instrutora_id = data.get('id')

    errors = []

    # Debug logs
    try:
        print(f"DEBUG validar_instrutora called with cpf={cpf!r}, email={email!r}, numero_registro={numero_registro!r}, instrutora_id={instrutora_id!r}")
    except Exception:
        pass

    if cpf:
        cpf_limpo = cpf.replace('.', '').replace('-', '')
        query = 'SELECT id FROM enfermeiras_instrutoras_ambulatorial WHERE cpf = ?'
        params = [cpf_limpo]
        if instrutora_id:
            query += ' AND id != ?'
            params.append(instrutora_id)
        cursor.execute(query, params)
        row = cursor.fetchone()
        if row:
            errors.append('CPF já cadastrado em Ambulatorial')
            try:
                print(f"DEBUG cpf match ambulatorial: {row}")
            except Exception:
                pass

        cursor.execute('SELECT id FROM enfermeiras_instrutoras WHERE cpf = ?', (cpf_limpo,))
        row = cursor.fetchone()
        if row:
            errors.append('CPF já cadastrado em Capacitação')
            try:
                print(f"DEBUG cpf match capacitacao: {row}")
            except Exception:
                pass

        cursor.execute('SELECT id FROM usuarios WHERE cpf = ?', (cpf_limpo,))
        row = cursor.fetchone()
        if row:
            errors.append('CPF já cadastrado no sistema')
            try:
                print(f"DEBUG cpf match usuarios: {row}")
            except Exception:
                pass

    if email:
        query = 'SELECT id FROM enfermeiras_instrutoras_ambulatorial WHERE email = ?'
        params = [email]
        if instrutora_id:
            query += ' AND id != ?'
            params.append(instrutora_id)
        cursor.execute(query, params)
        row = cursor.fetchone()
        if row:
            errors.append('E-mail já cadastrado em Ambulatorial')
            try:
                print(f"DEBUG email match ambulatorial: {row}")
            except Exception:
                pass

        cursor.execute('SELECT id FROM enfermeiras_instrutoras WHERE email = ?', (email,))
        row = cursor.fetchone()
        if row:
            errors.append('E-mail já cadastrado em Capacitação')
            try:
                print(f"DEBUG email match capacitacao: {row}")
            except Exception:
                pass

        cursor.execute('SELECT id FROM usuarios WHERE email = ?', (email.lower(),))
        row = cursor.fetchone()
        if row:
            errors.append('E-mail já cadastrado no sistema')
            try:
                print(f"DEBUG email match usuarios: {row}")
            except Exception:
                pass

    if numero_registro:
        query = 'SELECT id FROM enfermeiras_instrutoras_ambulatorial WHERE numero_registro = ?'
        params = [numero_registro]
        if instrutora_id:
            query += ' AND id != ?'
            params.append(instrutora_id)
        cursor.execute(query, params)
        row = cursor.fetchone()
        if row:
            errors.append('Número de registro já cadastrado em Ambulatorial')
            try:
                print(f"DEBUG numero_registro match ambulatorial: {row}")
            except Exception:
                pass

        cursor.execute('SELECT id FROM enfermeiras_instrutoras WHERE coren = ?', (numero_registro,))
        row = cursor.fetchone()
        if row:
            errors.append('Número de registro já cadastrado em Capacitação')
            try:
                print(f"DEBUG numero_registro match capacitacao: {row}")
            except Exception:
                pass

    conn.close()

    if errors:
        return jsonify({'valid': False, 'errors': errors}), 400
    return jsonify({'valid': True}), 200

@ambulatorial_bp.route('/stats', methods=['GET'])
def stats():
    conn = get_db()
    cursor = conn.cursor()

    year = request.args.get('year', None)

    if DB_TYPE == 'postgresql':
        created_year_expr = "substr(CAST(created_at AS TEXT), 1, 4)"
        consulta_year_expr = "substr(CAST(c.data_consulta AS TEXT), 1, 4)"
        dados_year_expr = "substr(CAST(d.created_at AS TEXT), 1, 4)"
    else:
        created_year_expr = "strftime('%Y', created_at)"
        consulta_year_expr = "strftime('%Y', c.data_consulta)"
        dados_year_expr = "strftime('%Y', d.created_at)"

    try:
        if year and year != 'Todos':
            cursor.execute(f'SELECT COUNT(*) as total FROM pacientes_ambulatorial WHERE {created_year_expr} = ?', (year,))
            total_pacientes = cursor.fetchone()['total']

            cursor.execute(f'''
                SELECT COUNT(*) as total
                FROM consultas_ambulatorial c
                JOIN pacientes_ambulatorial p ON c.paciente_id = p.id
                WHERE {consulta_year_expr} = ?
            ''', (year,))
            total_consultas = cursor.fetchone()['total']

            cursor.execute(f'''
                SELECT COUNT(*) as total
                FROM consultas_ambulatorial c
                JOIN pacientes_ambulatorial p ON c.paciente_id = p.id
                WHERE {consulta_year_expr} = ? AND c.houve_insercao = 'Sim' AND c.tipo_insercao = 'DIU'
            ''', (year,))
            total_dius = cursor.fetchone()['total']

            cursor.execute(f'''
                SELECT COUNT(*) as total
                FROM consultas_ambulatorial c
                JOIN pacientes_ambulatorial p ON c.paciente_id = p.id
                WHERE {consulta_year_expr} = ? AND c.houve_insercao = 'Sim' AND c.tipo_insercao = 'Implanon'
            ''', (year,))
            total_implanons = cursor.fetchone()['total']

            cursor.execute(f'''
                SELECT COUNT(*) as total
                FROM consultas_ambulatorial c
                JOIN pacientes_ambulatorial p ON c.paciente_id = p.id
                WHERE {consulta_year_expr} = ? AND c.houve_insercao = 'Sim'
            ''', (year,))
            total_insercoes = cursor.fetchone()['total']

            cursor.execute(f'''
                SELECT COUNT(*) as total
                FROM consultas_ambulatorial c
                JOIN pacientes_ambulatorial p ON c.paciente_id = p.id
                WHERE {consulta_year_expr} = ? AND c.nova_intercorrencia = 'Sim'
            ''', (year,))
            total_intercorrencias = cursor.fetchone()['total']

            cursor.execute(f'''
                SELECT COUNT(*) as total
                FROM dados_ginecologicos_obstetricos d
                JOIN pacientes_ambulatorial p ON d.paciente_id = p.id
                WHERE {dados_year_expr} = ? AND d.realizou_usg = 'Sim'
            ''', (year,))
            total_usgs = cursor.fetchone()['total']

            if DB_TYPE == 'postgresql':
                cursor.execute(f'''
                    SELECT AVG(
                        EXTRACT(YEAR FROM AGE(CURRENT_DATE, CAST(data_nascimento AS DATE)))
                    ) as media_idade
                    FROM pacientes_ambulatorial
                    WHERE {created_year_expr} = ?
                      AND data_nascimento IS NOT NULL
                      AND data_nascimento != ''
                      AND data_nascimento != 'None'
                ''', (year,))
            else:
                cursor.execute('''
                    SELECT AVG(
                        CAST((julianday('now') - julianday(data_nascimento)) / 365.25 AS INTEGER)
                    ) as media_idade
                    FROM pacientes_ambulatorial
                    WHERE strftime("%Y", created_at) = ?
                      AND data_nascimento IS NOT NULL
                      AND data_nascimento != ''
                      AND data_nascimento != 'None'
                ''', (year,))
        else:
            cursor.execute('SELECT COUNT(*) as total FROM pacientes_ambulatorial')
            total_pacientes = cursor.fetchone()['total']

            cursor.execute('SELECT COUNT(*) as total FROM consultas_ambulatorial')
            total_consultas = cursor.fetchone()['total']

            cursor.execute("SELECT COUNT(*) as total FROM consultas_ambulatorial WHERE houve_insercao = 'Sim' AND tipo_insercao = 'DIU'")
            total_dius = cursor.fetchone()['total']

            cursor.execute("SELECT COUNT(*) as total FROM consultas_ambulatorial WHERE houve_insercao = 'Sim' AND tipo_insercao = 'Implanon'")
            total_implanons = cursor.fetchone()['total']

            cursor.execute("SELECT COUNT(*) as total FROM consultas_ambulatorial WHERE houve_insercao = 'Sim'")
            total_insercoes = cursor.fetchone()['total']

            cursor.execute("SELECT COUNT(*) as total FROM consultas_ambulatorial WHERE nova_intercorrencia = 'Sim'")
            total_intercorrencias = cursor.fetchone()['total']

            cursor.execute("SELECT COUNT(*) as total FROM dados_ginecologicos_obstetricos WHERE realizou_usg = 'Sim'")
            total_usgs = cursor.fetchone()['total']

            if DB_TYPE == 'postgresql':
                cursor.execute('''
                    SELECT AVG(
                        EXTRACT(YEAR FROM AGE(CURRENT_DATE, CAST(data_nascimento AS DATE)))
                    ) as media_idade
                    FROM pacientes_ambulatorial
                    WHERE data_nascimento IS NOT NULL
                      AND data_nascimento != ''
                      AND data_nascimento != 'None'
                ''')
            else:
                cursor.execute('''
                    SELECT AVG(
                        CAST((julianday('now') - julianday(data_nascimento)) / 365.25 AS INTEGER)
                    ) as media_idade
                    FROM pacientes_ambulatorial
                    WHERE data_nascimento IS NOT NULL
                      AND data_nascimento != ''
                      AND data_nascimento != 'None'
                ''')

        media_idade_result = cursor.fetchone()
        media_idade = int(media_idade_result['media_idade']) if media_idade_result['media_idade'] else 0

        cursor.execute('''
            SELECT
                SUM(CASE WHEN possui_comorbidade = 'Sim' THEN 1 ELSE 0 END) as com_comorbidade,
                COUNT(*) as total
            FROM pacientes_ambulatorial
        ''')
        comorbidade_data = cursor.fetchone()
        percentual_comorbidade = 0
        if comorbidade_data and comorbidade_data['total'] and comorbidade_data['total'] > 0:
            com_comorbidade = comorbidade_data['com_comorbidade'] or 0
            percentual_comorbidade = int((com_comorbidade / comorbidade_data['total']) * 100)

        conn.close()

        return jsonify({
            'totalPacientes': total_pacientes,
            'totalConsultas': total_consultas,
            'totalDius': total_dius,
            'totalImplanons': total_implanons,
            'totalInsercoes': total_insercoes,
            'totalIntercorrencias': total_intercorrencias,
            'totalUsgs': total_usgs,
            'mediaIdade': media_idade,
            'percentualComorbidade': percentual_comorbidade
        })
    except Exception as e:
        conn.close()
        return jsonify({'error': str(e)}), 500
