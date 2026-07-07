from flask import Blueprint, request, jsonify
from database import get_db
from database.connection import DB_TYPE
from decorators import verificar_permissao_admin, verificar_permissao_admin_ou_coordenador, verificar_permissao_gestao, pode_gerenciar_usuario
from utils import agora_brasilia
from services import inserir_log
import sqlite3
import hashlib
from datetime import datetime, timedelta

# Criar o Blueprint
gestao_bp = Blueprint('gestao', __name__, url_prefix='/api')

# ===========================================================================
# CARGOS QUE REPRESENTAM PROFISSIONAIS OPERACIONAIS (não-administrativos)
# Usados para excluir da contagem e listagem geral cargos puramente de gestão.
# Ajuste esta lista conforme os cargos reais do seu sistema.
# ===========================================================================
CARGOS_ADMINISTRATIVOS = ['Administrador', 'Super Admin']

# Cargos que vêm de tabelas específicas de Capacitação e NÃO devem ser
# buscados na tabela `usuarios` quando se lista/conta profissionais.
CARGOS_CAPACITACAO = ['Enfermeiro(a) Aluno(a)', 'Enfermeiro(a) Instrutor(a)', 'Paciente de Capacitação']

# ==================== USUARIOS ====================

@gestao_bp.route('/usuarios', methods=['GET', 'POST'])
def usuarios():
    if request.method == 'GET':
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM usuarios ORDER BY created_at DESC')
        rows = cursor.fetchall()
        conn.close()
        return jsonify([dict(row) for row in rows])

    elif request.method == 'POST':
        data = request.json

        # Validações
        if not data.get('nome_completo') or not data.get('email') or not data.get('cpf') or not data.get('senha_hash') or not data.get('cargo'):
            return jsonify({'error': 'Campos obrigatórios faltando'}), 400

        conn = get_db()
        cursor = conn.cursor()

        # Verificar se email já existe
        cursor.execute('SELECT id FROM usuarios WHERE email = ?', (data['email'].lower(),))
        if cursor.fetchone():
            conn.close()
            return jsonify({'error': 'Email já cadastrado'}), 400

        # Verificar se CPF já existe
        cpf_limpo = ''.join(filter(str.isdigit, data['cpf']))
        cursor.execute('SELECT id FROM usuarios WHERE cpf = ?', (cpf_limpo,))
        if cursor.fetchone():
            conn.close()
            return jsonify({'error': 'CPF já cadastrado'}), 400

        # Hash da senha
        senha_hash = hashlib.sha256(data['senha_hash'].encode()).hexdigest()

        try:
            query = '''
                INSERT INTO usuarios (
                    nome_completo, email, senha_hash, cpf, telefone,
                    profissao, vinculo_empregaticio, cep, municipio, logradouro,
                    bairro, numero, complemento, cargo, status, primeiro_acesso, criado_por
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            '''
            if DB_TYPE == 'postgresql':
                query = query.strip() + ' RETURNING id'

            cursor.execute(query, (
                data['nome_completo'],
                data['email'].lower(),
                senha_hash,
                data['cpf'],
                data.get('telefone'),
                data.get('profissao'),
                data.get('vinculo_empregaticio'),
                data.get('cep'),
                data.get('municipio'),
                data.get('logradouro'),
                data.get('bairro'),
                data.get('numero'),
                data.get('complemento'),
                data['cargo'],
                'ativo',
                1,
                data.get('criado_por')
            ))

            if DB_TYPE == 'postgresql':
                usuario_id = cursor.fetchone()['id']
            else:
                usuario_id = cursor.lastrowid

            # Sincronização com tabelas específicas de Capacitação
            if data['cargo'] == 'Enfermeiro(a) Aluno(a)':
                cursor.execute('''
                    INSERT INTO enfermeiras_alunas (
                        nome, cpf, telefone, email, municipio,
                        cep, logradouro, bairro, numero, complemento, status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    data['nome_completo'],
                    data['cpf'],
                    data.get('telefone'),
                    data['email'].lower(),
                    data.get('municipio'),
                    data.get('cep'),
                    data.get('logradouro'),
                    data.get('bairro'),
                    data.get('numero'),
                    data.get('complemento'),
                    'ativo'
                ))

            elif data['cargo'] == 'Enfermeiro(a) Instrutor(a)':
                cursor.execute('''
                    INSERT INTO enfermeiras_instrutoras (
                        nome, cpf, telefone, email, municipio,
                        cep, logradouro, bairro, numero, complemento,
                        senha_hash, status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    data['nome_completo'],
                    data['cpf'],
                    data.get('telefone'),
                    data['email'].lower(),
                    data.get('municipio'),
                    data.get('cep'),
                    data.get('logradouro'),
                    data.get('bairro'),
                    data.get('numero'),
                    data.get('complemento'),
                    senha_hash,
                    'ativo'
                ))

            # Registrar log de criação
            if data.get('criado_por'):
                criador = request.usuario_autenticado if hasattr(request, 'usuario_autenticado') and request.usuario_autenticado else None
                cursor.execute('''
                    INSERT INTO logs_auditoria (usuario_id, cargo_usuario, acao, modulo, tabela_afetada, registro_id, descricao, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    data['criado_por'],
                    criador.get('cargo') if criador else None,
                    'criacao_usuario',
                    'Gestão',
                    'usuarios',
                    str(usuario_id),
                    f"Criação do usuário {data['nome_completo']} com cargo {data['cargo']}",
                    agora_brasilia()
                ))

            conn.commit()

            cursor.execute('SELECT * FROM usuarios WHERE id = ?', (usuario_id,))
            novo_usuario = cursor.fetchone()
            conn.close()

            return jsonify(dict(novo_usuario)), 201

        except sqlite3.IntegrityError as e:
            conn.rollback()
            conn.close()
            print(f'Erro de integridade ao cadastrar usuário: {str(e)}')
            return jsonify({'error': 'Erro ao cadastrar usuário. Verifique se os dados não estão duplicados.'}), 400
        except Exception as e:
            conn.rollback()
            conn.close()
            print(f'Erro inesperado ao cadastrar usuário: {str(e)}')
            return jsonify({'error': f'Erro ao cadastrar usuário: {str(e)}'}), 500


@gestao_bp.route('/usuarios/<int:id>', methods=['GET', 'PUT', 'DELETE'])
def usuario_especifico(id):
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute('SELECT * FROM usuarios WHERE id = ?', (id,))
        usuario = cursor.fetchone()
        conn.close()

        if not usuario:
            return jsonify({'error': 'Usuário não encontrado'}), 404

        return jsonify(dict(usuario))

    elif request.method == 'PUT':
        data = request.json

        cursor.execute('SELECT * FROM usuarios WHERE id = ?', (id,))
        usuario_anterior = cursor.fetchone()

        if not usuario_anterior:
            conn.close()
            return jsonify({'error': 'Usuário não encontrado'}), 404

        if data.get('senha_hash'):
            senha_hash = hashlib.sha256(data['senha_hash'].encode()).hexdigest()
            cursor.execute('''
                UPDATE usuarios
                SET senha_hash = ?, primeiro_acesso = 0, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (senha_hash, id))

            if data.get('usuario_id'):
                executor = request.usuario_autenticado if hasattr(request, 'usuario_autenticado') and request.usuario_autenticado else None
                cursor.execute('''
                    INSERT INTO logs_auditoria (usuario_id, cargo_usuario, acao, modulo, tabela_afetada, registro_id, descricao, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    data['usuario_id'],
                    executor.get('cargo') if executor else None,
                    'alteracao_senha',
                    'Gestão',
                    'usuarios',
                    str(id),
                    f"Senha alterada para {usuario_anterior['nome_completo']}",
                    agora_brasilia()
                ))

        if data.get('cargo') and data['cargo'] != usuario_anterior['cargo']:
            cursor.execute('''
                UPDATE usuarios
                SET cargo = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (data['cargo'], id))

            if data.get('usuario_id'):
                executor = request.usuario_autenticado if hasattr(request, 'usuario_autenticado') and request.usuario_autenticado else None
                cursor.execute('''
                    INSERT INTO logs_auditoria (usuario_id, cargo_usuario, acao, modulo, tabela_afetada, registro_id, descricao, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    data['usuario_id'],
                    executor.get('cargo') if executor else None,
                    'alteracao_hierarquia',
                    'Gestão',
                    'usuarios',
                    str(id),
                    f"Hierarquia alterada de {usuario_anterior['cargo']} para {data['cargo']}",
                    agora_brasilia()
                ))

        if 'status' in data:
            cursor.execute('''
                UPDATE usuarios
                SET status = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (data['status'], id))

        conn.commit()

        cursor.execute('SELECT * FROM usuarios WHERE id = ?', (id,))
        usuario_atualizado = cursor.fetchone()
        conn.close()

        return jsonify(dict(usuario_atualizado))

    elif request.method == 'DELETE':
        cursor.execute('SELECT * FROM usuarios WHERE id = ?', (id,))
        usuario = cursor.fetchone()

        if not usuario:
            conn.close()
            return jsonify({'error': 'Usuário não encontrado'}), 404

        data = request.json
        if data and data.get('usuario_id'):
            executor = request.usuario_autenticado if hasattr(request, 'usuario_autenticado') and request.usuario_autenticado else None
            cursor.execute('''
                INSERT INTO logs_auditoria (usuario_id, cargo_usuario, acao, modulo, tabela_afetada, registro_id, descricao, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                data['usuario_id'],
                executor.get('cargo') if executor else None,
                'exclusao_usuario',
                'Gestão',
                'usuarios',
                str(id),
                f"Exclusão do usuário {usuario['nome_completo']} ({usuario['email']})",
                agora_brasilia()
            ))

        cursor.execute('DELETE FROM usuarios WHERE id = ?', (id,))
        conn.commit()
        conn.close()

        return jsonify({'message': 'Usuário excluído com sucesso'})


# ==================== LOGS AUDITORIA ====================

@gestao_bp.route('/logs-auditoria', methods=['GET', 'POST'])
@verificar_permissao_admin_ou_coordenador
def logs_auditoria():
    if request.method == 'GET':
        conn = get_db()
        cursor = conn.cursor()

        usuario_filtro = request.args.get('usuario', '').strip()
        acao_filtro = request.args.get('acao', '').strip()
        modulo_filtro = request.args.get('modulo', '').strip()
        data_inicio = request.args.get('data_inicio', '').strip()
        data_fim = request.args.get('data_fim', '').strip()
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 50))
        offset = (page - 1) * per_page

        conditions = []
        params = []

        if usuario_filtro:
            conditions.append('(u.nome_completo LIKE ? OR u.email LIKE ?)')
            params.extend([f'%{usuario_filtro}%', f'%{usuario_filtro}%'])
        if acao_filtro:
            conditions.append('l.acao = ?')
            params.append(acao_filtro)
        if modulo_filtro:
            conditions.append('l.modulo = ?')
            params.append(modulo_filtro)
        if data_inicio:
            conditions.append("DATE(l.created_at) >= DATE(?)")
            params.append(data_inicio)
        if data_fim:
            conditions.append("DATE(l.created_at) <= DATE(?)")
            params.append(data_fim)

        where_clause = ('WHERE ' + ' AND '.join(conditions)) if conditions else ''

        cursor.execute(f'''
            SELECT COUNT(*) as total
            FROM logs_auditoria l
            LEFT JOIN usuarios u ON l.usuario_id = u.id
            {where_clause}
        ''', params)
        total = cursor.fetchone()['total']

        cursor.execute(f'''
            SELECT l.*, u.nome_completo as usuario_nome, u.cargo as usuario_cargo_atual
            FROM logs_auditoria l
            LEFT JOIN usuarios u ON l.usuario_id = u.id
            {where_clause}
            ORDER BY l.created_at DESC
            LIMIT ? OFFSET ?
        ''', params + [per_page, offset])

        rows = cursor.fetchall()
        conn.close()
        return jsonify({'logs': [dict(row) for row in rows], 'total': total, 'page': page, 'per_page': per_page})

    elif request.method == 'POST':
        data = request.json
        if not data or not data.get('acao') or not data.get('descricao'):
            return jsonify({'error': 'acao e descricao são obrigatórios'}), 400

        usuario = request.usuario_autenticado
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO logs_auditoria (usuario_id, cargo_usuario, acao, modulo, tabela_afetada, registro_id, descricao, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            usuario['id'],
            usuario.get('cargo'),
            data['acao'],
            data.get('modulo'),
            data.get('tabela_afetada'),
            data.get('registro_id'),
            data['descricao'],
            agora_brasilia()
        ))
        conn.commit()
        conn.close()
        return jsonify({'message': 'Log registrado com sucesso'}), 201


# ==================== PROFISSIONAIS ====================

def _build_profissionais_query(busca, categoria, cargo_usuario):
    """
    Constrói as partes da UNION query de profissionais de forma centralizada.
    Retorna (union_queries, params, include_alunas, include_instrutoras).

    Regras de visibilidade por cargo do usuário logado:
      - Administrador      → tudo
      - Coordenador        → apenas alunas e instrutoras (capacitação)
      - Instrutor(a)       → apenas alunas

    Regras de filtragem por `categoria`:
      - 'Todos'            → todas as fontes permitidas ao usuário
      - 'Enfermeiro(a) Aluno(a)'    → apenas tabela enfermeiras_alunas
      - 'Enfermeiro(a) Instrutor(a)' → apenas tabela enfermeiras_instrutoras
      - outro valor        → apenas tabela usuarios, filtrado por cargo = categoria
                            (nunca inclui alunas/instrutoras das tabelas específicas)
    """
    union_queries = []
    params = []

    # --- Permissões de visibilidade ---
    pode_ver_usuarios = cargo_usuario not in ['Coordenador', 'Enfermeiro(a) Instrutor(a)']
    pode_ver_alunas = True   # todos os cargos com acesso ao módulo podem ver alunas
    pode_ver_instrutoras = cargo_usuario != 'Enfermeiro(a) Instrutor(a)'

    # Coordenador não acessa tabela usuarios no módulo gestão
    if cargo_usuario == 'Coordenador':
        pode_ver_usuarios = False

    # --- Aplicar filtro de categoria ---
    if categoria == 'Enfermeiro(a) Aluno(a)':
        # Apenas tabela específica de alunas
        pode_ver_usuarios = False
        pode_ver_instrutoras = False
    elif categoria == 'Enfermeiro(a) Instrutor(a)':
        # Apenas tabela específica de instrutoras
        pode_ver_usuarios = False
        pode_ver_alunas = False
    elif categoria not in ('Todos', ''):
        # Categoria genérica da tabela usuarios (ex: Administrador, Coordenador…)
        # Nunca deve trazer registros das tabelas de capacitação
        pode_ver_alunas = False
        pode_ver_instrutoras = False

    # --- Bloco usuarios ---
    if pode_ver_usuarios:
        cond_usuarios = [
            'status = ?',
            # Nunca misturar cargos que vivem em tabelas próprias
            'cargo NOT IN (?, ?, ?)',
            '(nome_completo LIKE ? OR cpf LIKE ?)',
        ]
        p_usuarios = [
            'ativo',
            'Enfermeiro(a) Aluno(a)', 'Enfermeiro(a) Instrutor(a)', 'Paciente de Capacitação',
            f'%{busca}%', f'%{busca}%',
        ]

        if categoria not in ('Todos', ''):
            # Filtro exato por cargo — não usa LIKE, não duplica condição
            cond_usuarios.append('cargo = ?')
            p_usuarios.append(categoria)

        where_usuarios = ' AND '.join(cond_usuarios)
        union_queries.append(f'''
            SELECT id, nome_completo, cpf, cargo, status, profissao,
                   telefone, email, municipio, created_at, 'usuario' AS source
            FROM usuarios
            WHERE {where_usuarios}
        ''')
        params.extend(p_usuarios)

    # --- Bloco enfermeiras_alunas ---
    if pode_ver_alunas:
        union_queries.append('''
            SELECT id, nome AS nome_completo, cpf,
                   'Enfermeiro(a) Aluno(a)' AS cargo,
                   status, NULL AS profissao,
                   telefone, email, municipio, created_at, 'aluna' AS source
            FROM enfermeiras_alunas
            WHERE status = 'ativo'
              AND (nome LIKE ? OR cpf LIKE ?)
        ''')
        params.extend([f'%{busca}%', f'%{busca}%'])

    # --- Bloco enfermeiras_instrutoras ---
    if pode_ver_instrutoras:
        union_queries.append('''
            SELECT id, nome AS nome_completo, cpf,
                   'Enfermeiro(a) Instrutor(a)' AS cargo,
                   status, especialidade AS profissao,
                   telefone, email, municipio, created_at, 'instrutora' AS source
            FROM enfermeiras_instrutoras
            WHERE status = 'ativo'
              AND (nome LIKE ? OR cpf LIKE ?)
        ''')
        params.extend([f'%{busca}%', f'%{busca}%'])

    return union_queries, params


@gestao_bp.route('/profissionais', methods=['GET'])
@verificar_permissao_gestao
def listar_profissionais():
    conn = get_db()
    cursor = conn.cursor()

    busca = request.args.get('busca', '').strip()
    categoria = request.args.get('categoria', 'Todos').strip()
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 10))
    offset = (page - 1) * per_page

    usuario = request.usuario_autenticado
    cargo = usuario.get('cargo', '')

    # Enforçar restrições de cargo independente do que o frontend manda
    if cargo == 'Enfermeiro(a) Instrutor(a)':
        categoria = 'Enfermeiro(a) Aluno(a)'
    elif cargo == 'Coordenador' and categoria not in ('Todos', 'Enfermeiro(a) Aluno(a)', 'Enfermeiro(a) Instrutor(a)'):
        categoria = 'Todos'

    union_queries, params = _build_profissionais_query(busca, categoria, cargo)

    if not union_queries:
        profissionais = []
        total = 0
    else:
        union_sql = ' UNION ALL '.join(union_queries)

        cursor.execute(f'SELECT COUNT(*) as total FROM ({union_sql}) AS combined', params)
        total = cursor.fetchone()['total']

        cursor.execute(f'''
            SELECT id, nome_completo, cpf, cargo, status, profissao,
                   telefone, email, municipio, created_at, source
            FROM ({union_sql}) AS combined
            ORDER BY nome_completo ASC
            LIMIT ? OFFSET ?
        ''', params + [per_page, offset])
        profissionais = [dict(row) for row in cursor.fetchall()]

    # Categorias disponíveis (para o dropdown do frontend)
    cursor.execute('''
        SELECT DISTINCT cargo FROM usuarios
        WHERE cargo NOT IN (?, ?, ?)
        ORDER BY cargo
    ''', ('Enfermeiro(a) Aluno(a)', 'Enfermeiro(a) Instrutor(a)', 'Paciente de Capacitação'))
    categorias_usuarios = [row['cargo'] for row in cursor.fetchall()]
    categorias_capacitacao = ['Enfermeiro(a) Aluno(a)', 'Enfermeiro(a) Instrutor(a)']
    todas_categorias = sorted(set(categorias_usuarios + categorias_capacitacao))

    if cargo == 'Enfermeiro(a) Instrutor(a)':
        categorias = ['Enfermeiro(a) Aluno(a)']
    elif cargo == 'Coordenador':
        categorias = ['Enfermeiro(a) Aluno(a)', 'Enfermeiro(a) Instrutor(a)']
    else:
        categorias = todas_categorias

    conn.close()

    return jsonify({
        'profissionais': profissionais,
        'total': total,
        'page': page,
        'per_page': per_page,
        'total_pages': (total + per_page - 1) // per_page,
        'categorias': categorias,
        'cargo_usuario': cargo,
    })


@gestao_bp.route('/profissionais/<int:id>', methods=['GET'])
@verificar_permissao_gestao
def obter_profissional(id):
    conn = get_db()
    cursor = conn.cursor()

    def row_to_profissional(row, source):
        if not row:
            return None
        profissional = dict(row)
        if source == 'aluna':
            profissional['nome_completo'] = profissional.pop('nome')
            profissional['cargo'] = 'Enfermeiro(a) Aluno(a)'
            profissional['profissao'] = profissional.get('profissao') or ''
            profissional['source'] = 'aluna'
        elif source == 'instrutora':
            profissional['nome_completo'] = profissional.pop('nome')
            profissional['cargo'] = 'Enfermeiro(a) Instrutor(a)'
            profissional['profissao'] = profissional.get('especialidade') or ''
            profissional['source'] = 'instrutora'
        else:
            profissional['source'] = 'usuario'
        return profissional

    source = request.args.get('source', 'usuario')
    profissional = None

    if source == 'usuario':
        cursor.execute('SELECT * FROM usuarios WHERE id = ?', (id,))
        profissional = row_to_profissional(cursor.fetchone(), 'usuario')
        if not profissional:
            cursor.execute('SELECT * FROM enfermeiras_alunas WHERE id = ?', (id,))
            profissional = row_to_profissional(cursor.fetchone(), 'aluna')
        if not profissional:
            cursor.execute('SELECT * FROM enfermeiras_instrutoras WHERE id = ?', (id,))
            profissional = row_to_profissional(cursor.fetchone(), 'instrutora')
    elif source == 'aluna':
        cursor.execute('SELECT * FROM enfermeiras_alunas WHERE id = ?', (id,))
        profissional = row_to_profissional(cursor.fetchone(), 'aluna')
    elif source == 'instrutora':
        cursor.execute('SELECT * FROM enfermeiras_instrutoras WHERE id = ?', (id,))
        profissional = row_to_profissional(cursor.fetchone(), 'instrutora')

    conn.close()

    if not profissional:
        return jsonify({'error': 'Profissional não encontrado'}), 404

    # Validar permissões de Coordenador
    usuario_autenticado = request.usuario_autenticado
    cargo_alvo = profissional.get('cargo')
    if usuario_autenticado.get('cargo') == 'Coordenador' and cargo_alvo not in ['Enfermeiro(a) Aluno(a)', 'Enfermeiro(a) Instrutor(a)']:
        return jsonify({'error': 'Coordenador não tem acesso a este profissional.'}), 403

    return jsonify(profissional)


@gestao_bp.route('/profissionais/<int:id>/status', methods=['PUT'])
@verificar_permissao_admin_ou_coordenador
def atualizar_status_profissional(id):
    conn = get_db()
    cursor = conn.cursor()
    data = request.json
    source = request.args.get('source', 'usuario')

    novo_status = data.get('status')
    if novo_status not in ['ativo', 'inativo', 'bloqueado']:
        conn.close()
        return jsonify({'error': 'Status inválido'}), 400

    usuario = None
    cargo_alvo = None
    usuario_dict = None

    if source == 'usuario':
        cursor.execute('SELECT * FROM usuarios WHERE id = ?', (id,))
        usuario = cursor.fetchone()
        if usuario:
            usuario_dict = dict(usuario)
            cargo_alvo = usuario_dict.get('cargo')
    elif source == 'aluna':
        cursor.execute('SELECT * FROM enfermeiras_alunas WHERE id = ?', (id,))
        usuario = cursor.fetchone()
        if usuario:
            usuario_dict = dict(usuario)
        cargo_alvo = 'Enfermeiro(a) Aluno(a)'
    elif source == 'instrutora':
        cursor.execute('SELECT * FROM enfermeiras_instrutoras WHERE id = ?', (id,))
        usuario = cursor.fetchone()
        if usuario:
            usuario_dict = dict(usuario)
        cargo_alvo = 'Enfermeiro(a) Instrutor(a)'
    else:
        conn.close()
        return jsonify({'error': 'Source inválido'}), 400

    if not usuario:
        conn.close()
        return jsonify({'error': 'Profissional não encontrado'}), 404

    usuario_autenticado = request.usuario_autenticado
    if usuario_autenticado.get('cargo') == 'Coordenador' and cargo_alvo not in ['Enfermeiro(a) Aluno(a)', 'Enfermeiro(a) Instrutor(a)']:
        conn.close()
        return jsonify({'error': 'Coordenador só pode alterar status de Enfermeiro(a) Aluno(a) e Enfermeiro(a) Instrutor(a).'}), 403

    if not pode_gerenciar_usuario(usuario_autenticado.get('cargo'), cargo_alvo):
        conn.close()
        return jsonify({'error': 'Você não tem permissão para alterar o status deste usuário.'}), 403

    try:
        if source == 'usuario':
            cursor.execute('''
                UPDATE usuarios SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?
            ''', (novo_status, id))
        elif source == 'aluna':
            cursor.execute('UPDATE enfermeiras_alunas SET status = ? WHERE id = ?', (novo_status, id))
        elif source == 'instrutora':
            cursor.execute('UPDATE enfermeiras_instrutoras SET status = ? WHERE id = ?', (novo_status, id))

        executor = request.usuario_autenticado if hasattr(request, 'usuario_autenticado') and request.usuario_autenticado else None
        nome_alvo = usuario_dict.get('nome_completo') if source == 'usuario' else (usuario_dict.get('nome') if usuario_dict else 'Desconhecido')
        cursor.execute('''
            INSERT INTO logs_auditoria (usuario_id, cargo_usuario, acao, modulo, tabela_afetada, registro_id, descricao, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            executor.get('id') if executor else None,
            executor.get('cargo') if executor else None,
            'alteracao_status',
            'Gestão',
            'usuarios' if source == 'usuario' else ('enfermeiras_alunas' if source == 'aluna' else 'enfermeiras_instrutoras'),
            str(id),
            f"Status alterado para {novo_status} para {nome_alvo}",
            agora_brasilia()
        ))

        conn.commit()
        conn.close()
        return jsonify({'ok': True, 'message': 'Status alterado com sucesso', 'novo_status': novo_status})
    except Exception as e:
        conn.rollback()
        conn.close()
        print(f"Erro ao alterar status: {str(e)}")
        return jsonify({'error': f'Erro ao alterar status: {str(e)}'}), 500


@gestao_bp.route('/profissionais/<int:id>', methods=['PUT'])
@verificar_permissao_gestao
def editar_profissional(id):
    conn = get_db()
    cursor = conn.cursor()
    data = request.json
    source = request.args.get('source', 'usuario')

    def row_to_profissional(row, source):
        if not row:
            return None
        profissional = dict(row)
        if source == 'aluna':
            profissional['nome_completo'] = profissional.pop('nome')
            profissional['cargo'] = 'Enfermeiro(a) Aluno(a)'
            profissional['profissao'] = profissional.get('profissao') or ''
            profissional['source'] = 'aluna'
        elif source == 'instrutora':
            profissional['nome_completo'] = profissional.pop('nome')
            profissional['cargo'] = 'Enfermeiro(a) Instrutor(a)'
            profissional['profissao'] = profissional.get('especialidade') or ''
            profissional['source'] = 'instrutora'
        else:
            profissional['source'] = 'usuario'
        return profissional

    if source == 'usuario':
        cursor.execute('SELECT * FROM usuarios WHERE id = ?', (id,))
        usuario = cursor.fetchone()
        cargo_alvo = usuario['cargo'] if usuario else None
    elif source == 'aluna':
        cursor.execute('SELECT * FROM enfermeiras_alunas WHERE id = ?', (id,))
        usuario = cursor.fetchone()
        cargo_alvo = 'Enfermeiro(a) Aluno(a)'
    elif source == 'instrutora':
        cursor.execute('SELECT * FROM enfermeiras_instrutoras WHERE id = ?', (id,))
        usuario = cursor.fetchone()
        cargo_alvo = 'Enfermeiro(a) Instrutor(a)'
    else:
        usuario = None
        cargo_alvo = None

    if not usuario:
        conn.close()
        return jsonify({'error': 'Profissional não encontrado'}), 404

    usuario_autenticado = request.usuario_autenticado
    if not pode_gerenciar_usuario(usuario_autenticado.get('cargo'), cargo_alvo):
        conn.close()
        return jsonify({'error': 'Você não tem permissão para editar este usuário.'}), 403

    campos_atualizacao = []
    valores = []

    if source == 'usuario':
        campos_permitidos = ['nome_completo', 'cpf', 'email', 'telefone', 'profissao', 'municipio', 'cep', 'logradouro', 'numero', 'complemento', 'bairro']
        for campo in campos_permitidos:
            if campo in data:
                campos_atualizacao.append(f'{campo} = ?')
                valores.append(data[campo])

        if 'cargo' in data and usuario_autenticado.get('cargo') == 'Administrador':
            campos_atualizacao.append('cargo = ?')
            valores.append(data['cargo'])

        if not campos_atualizacao:
            conn.close()
            return jsonify({'error': 'Nenhum campo para atualizar'}), 400

        campos_atualizacao.append('updated_at = CURRENT_TIMESTAMP')
        valores.append(id)
        cursor.execute(f"UPDATE usuarios SET {', '.join(campos_atualizacao)} WHERE id = ?", valores)

    elif source == 'aluna':
        mapeamento = {'nome_completo': 'nome', 'cpf': 'cpf', 'email': 'email', 'telefone': 'telefone',
                      'municipio': 'municipio', 'cep': 'cep', 'logradouro': 'logradouro',
                      'numero': 'numero', 'complemento': 'complemento', 'bairro': 'bairro'}
        for campo, coluna in mapeamento.items():
            if campo in data:
                campos_atualizacao.append(f'{coluna} = ?')
                valores.append(data[campo])

        if not campos_atualizacao:
            conn.close()
            return jsonify({'error': 'Nenhum campo para atualizar'}), 400

        valores.append(id)
        cursor.execute(f"UPDATE enfermeiras_alunas SET {', '.join(campos_atualizacao)} WHERE id = ?", valores)

    else:  # instrutora
        mapeamento = {'nome_completo': 'nome', 'cpf': 'cpf', 'email': 'email', 'telefone': 'telefone',
                      'municipio': 'municipio', 'cep': 'cep', 'logradouro': 'logradouro',
                      'numero': 'numero', 'complemento': 'complemento', 'bairro': 'bairro'}
        for campo, coluna in mapeamento.items():
            if campo in data:
                campos_atualizacao.append(f'{coluna} = ?')
                valores.append(data[campo])
        if 'profissao' in data:
            campos_atualizacao.append('especialidade = ?')
            valores.append(data['profissao'])

        if not campos_atualizacao:
            conn.close()
            return jsonify({'error': 'Nenhum campo para atualizar'}), 400

        valores.append(id)
        cursor.execute(f"UPDATE enfermeiras_instrutoras SET {', '.join(campos_atualizacao)} WHERE id = ?", valores)

    executor = request.usuario_autenticado if hasattr(request, 'usuario_autenticado') and request.usuario_autenticado else None
    nome_alvo = usuario['nome_completo'] if source == 'usuario' else usuario.get('nome')
    cursor.execute('''
        INSERT INTO logs_auditoria (usuario_id, cargo_usuario, acao, modulo, tabela_afetada, registro_id, descricao, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        executor['id'] if executor else data.get('usuario_id'),
        executor.get('cargo') if executor else None,
        'edicao_profissional',
        'Gestão',
        'usuarios',
        str(id),
        f"Edição do profissional {nome_alvo}",
        agora_brasilia()
    ))

    conn.commit()

    if source == 'usuario':
        cursor.execute('SELECT * FROM usuarios WHERE id = ?', (id,))
        usuario_atualizado = row_to_profissional(cursor.fetchone(), 'usuario')
    elif source == 'aluna':
        cursor.execute('SELECT * FROM enfermeiras_alunas WHERE id = ?', (id,))
        usuario_atualizado = row_to_profissional(cursor.fetchone(), 'aluna')
    else:
        cursor.execute('SELECT * FROM enfermeiras_instrutoras WHERE id = ?', (id,))
        usuario_atualizado = row_to_profissional(cursor.fetchone(), 'instrutora')

    conn.close()
    return jsonify(usuario_atualizado)


@gestao_bp.route('/profissionais/<int:id>', methods=['DELETE'])
@verificar_permissao_gestao
def excluir_profissional(id):
    conn = get_db()
    cursor = conn.cursor()
    data = request.json
    source = request.args.get('source', 'usuario')

    if source == 'usuario':
        cursor.execute('SELECT * FROM usuarios WHERE id = ?', (id,))
        usuario = cursor.fetchone()
        tabela = 'usuarios'
        cargo_alvo = usuario['cargo'] if usuario else None
    elif source == 'aluna':
        cursor.execute('SELECT * FROM enfermeiras_alunas WHERE id = ?', (id,))
        usuario = cursor.fetchone()
        tabela = 'enfermeiras_alunas'
        cargo_alvo = 'Enfermeiro(a) Aluno(a)'
    elif source == 'instrutora':
        cursor.execute('SELECT * FROM enfermeiras_instrutoras WHERE id = ?', (id,))
        usuario = cursor.fetchone()
        tabela = 'enfermeiras_instrutoras'
        cargo_alvo = 'Enfermeiro(a) Instrutor(a)'
    else:
        usuario = None
        tabela = 'usuarios'
        cargo_alvo = None

    if not usuario:
        conn.close()
        return jsonify({'error': 'Profissional não encontrado'}), 404

    usuario_autenticado = request.usuario_autenticado
    if usuario_autenticado.get('cargo') == 'Coordenador' and cargo_alvo not in ['Enfermeiro(a) Aluno(a)', 'Enfermeiro(a) Instrutor(a)']:
        conn.close()
        return jsonify({'error': 'Coordenador só pode excluir usuários de Enfermeiro(a) Aluno(a) e Enfermeiro(a) Instrutor(a).'}), 403

    if not pode_gerenciar_usuario(usuario_autenticado.get('cargo'), cargo_alvo):
        conn.close()
        return jsonify({'error': 'Você não tem permissão para excluir este usuário.'}), 403

    executor = request.usuario_autenticado if hasattr(request, 'usuario_autenticado') and request.usuario_autenticado else None
    nome_alvo = usuario['nome_completo'] if source == 'usuario' else usuario.get('nome')
    cursor.execute('''
        INSERT INTO logs_auditoria (usuario_id, cargo_usuario, acao, modulo, tabela_afetada, registro_id, descricao, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        executor['id'] if executor else (data.get('usuario_id') if data else None),
        executor.get('cargo') if executor else None,
        'exclusao_profissional',
        'Gestão',
        tabela,
        str(id),
        f"Profissional {nome_alvo} (CPF: {usuario['cpf']}) foi excluído",
        agora_brasilia()
    ))

    if source == 'usuario':
        cursor.execute('DELETE FROM usuarios WHERE id = ?', (id,))
    elif source == 'aluna':
        cursor.execute('DELETE FROM enfermeiras_alunas WHERE id = ?', (id,))
    elif source == 'instrutora':
        cursor.execute('DELETE FROM enfermeiras_instrutoras WHERE id = ?', (id,))

    conn.commit()
    conn.close()
    return jsonify({'message': 'Profissional excluído com sucesso'})


# ==================== DASHBOARD GESTAO ====================

@gestao_bp.route('/dashboard/gestao', methods=['GET'])
def dashboard_gestao():
    """
    Todas as contagens usam exatamente os mesmos critérios da listagem:
      - usuarios: status = 'ativo', cargo NOT IN cargos de capacitação
      - enfermeiras_alunas: status = 'ativo'
      - enfermeiras_instrutoras: status = 'ativo'
    Registros excluídos fisicamente não aparecem; registros com status != 'ativo' não são contados.
    """
    print("DEBUG: dashboard_gestao called")
    conn = get_db()
    cursor = conn.cursor()

    # ------------------------------------------------------------------
    # 1. Contagens das tabelas específicas de Capacitação (status ativo)
    # ------------------------------------------------------------------
    cursor.execute("SELECT COUNT(*) as total FROM enfermeiras_alunas WHERE status = 'ativo'")
    total_enfermeiras_alunas = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) as total FROM enfermeiras_instrutoras WHERE status = 'ativo'")
    total_enfermeiras_instrutoras = cursor.fetchone()['total']

    # ------------------------------------------------------------------
    # 2. Contagem de usuários da tabela `usuarios`
    #    Mesmos critérios da listagem: status ativo + excluir cargos de capacitação
    # ------------------------------------------------------------------
    cursor.execute('''
        SELECT COUNT(*) as total FROM usuarios
        WHERE status = 'ativo'
          AND cargo NOT IN (?, ?, ?)
    ''', ('Enfermeiro(a) Aluno(a)', 'Enfermeiro(a) Instrutor(a)', 'Paciente de Capacitação'))
    total_profissionais_usuarios = cursor.fetchone()['total']

    # Total geral = mesma lógica da UNION da listagem
    total_profissionais = total_profissionais_usuarios + total_enfermeiras_alunas + total_enfermeiras_instrutoras

    # ------------------------------------------------------------------
    # 3. Por especialização (profissão) — apenas registros ativos
    # ------------------------------------------------------------------
    cursor.execute('''
        SELECT profissao AS label, COUNT(*) AS total
        FROM usuarios
        WHERE status = 'ativo'
          AND cargo NOT IN (?, ?, ?)
          AND profissao IS NOT NULL AND profissao != ''
        GROUP BY profissao
    ''', ('Enfermeiro(a) Aluno(a)', 'Enfermeiro(a) Instrutor(a)', 'Paciente de Capacitação'))
    profissionais_por_especializacao = {row['label']: row['total'] for row in cursor.fetchall()}

    cursor.execute('''
        SELECT especialidade AS label, COUNT(*) AS total
        FROM enfermeiras_instrutoras
        WHERE status = 'ativo'
          AND especialidade IS NOT NULL AND especialidade != ''
        GROUP BY especialidade
    ''')
    for row in cursor.fetchall():
        label = row['label']
        profissionais_por_especializacao[label] = profissionais_por_especializacao.get(label, 0) + row['total']

    # ------------------------------------------------------------------
    # 4. Total de enfermeiros (profissão) — apenas registros ativos
    # ------------------------------------------------------------------
    cursor.execute('''
        SELECT COUNT(*) AS total FROM usuarios
        WHERE status = 'ativo'
          AND cargo NOT IN (?, ?, ?)
          AND (profissao LIKE '%Enfermeiro%' OR profissao LIKE '%Enfermeira%')
    ''', ('Enfermeiro(a) Aluno(a)', 'Enfermeiro(a) Instrutor(a)', 'Paciente de Capacitação'))
    total_enfermeiros = cursor.fetchone()['total'] + total_enfermeiras_alunas + total_enfermeiras_instrutoras

    # ------------------------------------------------------------------
    # 5. Total de médicos — apenas registros ativos
    # ------------------------------------------------------------------
    cursor.execute('''
        SELECT COUNT(*) AS total FROM usuarios
        WHERE status = 'ativo'
          AND cargo NOT IN (?, ?, ?)
          AND (profissao LIKE '%Médico%' OR profissao LIKE '%Médica%')
    ''', ('Enfermeiro(a) Aluno(a)', 'Enfermeiro(a) Instrutor(a)', 'Paciente de Capacitação'))
    total_medicos = cursor.fetchone()['total']

    # ------------------------------------------------------------------
    # 6. Por módulo — mesmos critérios de exclusão de cargos de capacitação
    # ------------------------------------------------------------------
    cursor.execute('''
        SELECT
            CASE
                WHEN cargo = 'Médico(a) / Enfermeiro(a) Ambulatorial' THEN 'Ambulatorial'
                WHEN cargo = 'Responsável por Insumos'                THEN 'Distribuição/Insumos'
                ELSE 'Gestão'
            END AS modulo,
            COUNT(*) AS total
        FROM usuarios
        WHERE status = 'ativo'
          AND cargo NOT IN (?, ?, ?)
        GROUP BY modulo
    ''', ('Enfermeiro(a) Aluno(a)', 'Enfermeiro(a) Instrutor(a)', 'Paciente de Capacitação'))
    profissionais_por_modulo = {row['modulo']: row['total'] for row in cursor.fetchall()}

    # Adicionar capacitação com os mesmos totais já calculados
    profissionais_por_modulo['Capacitação - Alunos'] = total_enfermeiras_alunas
    profissionais_por_modulo['Capacitação - Instrutores'] = total_enfermeiras_instrutoras

    # ------------------------------------------------------------------
    # 7. Pacientes
    # ------------------------------------------------------------------
    cursor.execute("SELECT COUNT(*) AS total FROM pacientes_ambulatorial")
    total_pacientes_ambulatorial = cursor.fetchone()['total']

    # Contar pacientes de capacitação que foram cadastrados (status != 'rascunho')
    # Pacientes em 'rascunho' estão em edição/incompletos
    # Pacientes em 'em_andamento' ou 'finalizado' são os cadastrados
    cursor.execute("SELECT COUNT(*) AS total FROM pacientes_capacitacao WHERE status IN ('em_andamento', 'finalizado')")
    total_pacientes_capacitacao = cursor.fetchone()['total']

    total_pacientes = total_pacientes_ambulatorial + total_pacientes_capacitacao

    # ------------------------------------------------------------------
    # 8. Agendamentos pendentes
    # ------------------------------------------------------------------
    cursor.execute("SELECT COUNT(*) AS total FROM agendamentos_municipios WHERE status = 'agendado'")
    agendamentos_pendentes = cursor.fetchone()['total']

    conn.close()

    return jsonify({
        'total_profissionais': total_profissionais,
        'total_enfermeiros': total_enfermeiros,
        'total_medicos': total_medicos,
        'profissionais_por_especializacao': profissionais_por_especializacao,
        'profissionais_por_modulo': profissionais_por_modulo,
        'total_pacientes': total_pacientes,
        'total_pacientes_ambulatorial': total_pacientes_ambulatorial,
        'total_pacientes_capacitacao': total_pacientes_capacitacao,
        'agendamentos_pendentes': agendamentos_pendentes,
    })