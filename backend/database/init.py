"""Inicialização e migração do banco de dados."""

import sqlite3
import hashlib
from database.connection import get_db, DB_TYPE


def init_db():
    """Inicializa o banco de dados criando tabelas e fazendo migrações necessárias."""
    
    if DB_TYPE == 'postgresql':
        print("Inicializando PostgreSQL...")
        from database.init_postgresql import init_postgresql_db, init_data
        success = init_postgresql_db()
        if success:
            init_data()
        return
    
    # SQLite initialization (original)
    conn = get_db()
    cursor = conn.cursor()

    # Tabelas de Ambulatorial
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pacientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_completo TEXT,
            cartao_sus TEXT,
            cpf TEXT,
            data_nascimento TEXT,
            estado_civil TEXT,
            municipio TEXT,
            raca_cor TEXT,
            celular TEXT,
            escolaridade TEXT,
            possui_comorbidade TEXT,
            qual_comorbidade TEXT,
            renda_mensal REAL,
            componentes_familia INTEGER,
            renec_cartao_cria TEXT,
            cep TEXT,
            municipio_endereco TEXT,
            bairro TEXT,
            logradouro TEXT,
            numero TEXT,
            complemento TEXT,
            menor_idade TEXT,
            parentesco TEXT,
            cpf_responsavel TEXT,
            nome_mae TEXT,
            status TEXT DEFAULT 'rascunho',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS dados_ginecologicos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            paciente_id INTEGER UNIQUE,
            paridade INTEGER,
            uso_contraceptivo TEXT,
            qual_metodo_contraceptivo TEXT,
            citologia TEXT,
            usb TEXT,
            beta_hcg TEXT,
            metodo_escolhido TEXT,
            elegivel_metodo TEXT,
            elegivel_metodo_escolha TEXT,
            data_consulta TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (paciente_id) REFERENCES pacientes(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS consultas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            paciente_id INTEGER,
            data_consulta TEXT NOT NULL,
            houve_insercao TEXT,
            houve_intercorrencia TEXT,
            qual_intercorrencia TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (paciente_id) REFERENCES pacientes(id)
        )
    ''')

    # Tabelas de Capacitação
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS enfermeiras_instrutoras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            cpf TEXT UNIQUE NOT NULL,
            coren TEXT,
            telefone TEXT,
            email TEXT,
            especialidade TEXT,
            unidade_saude TEXT,
            cep TEXT,
            logradouro TEXT,
            municipio TEXT,
            bairro TEXT,
            numero TEXT,
            complemento TEXT,
            status TEXT DEFAULT 'ativo',
            senha_hash TEXT,
            diploma_filename TEXT,
            diploma_content BLOB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS enfermeiras_alunas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            cpf TEXT UNIQUE NOT NULL,
            coren TEXT,
            telefone TEXT,
            email TEXT,
            municipio TEXT,
            cep TEXT,
            logradouro TEXT,
            bairro TEXT,
            numero TEXT,
            complemento TEXT,
            enfermeira_instrutora_id INTEGER,
            status TEXT DEFAULT 'ativo',
            certificado_filename TEXT,
            certificado_content BLOB,
            capacitada_em TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (enfermeira_instrutora_id) REFERENCES enfermeiras_instrutoras(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pacientes_capacitacao (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_completo TEXT,
            cartao_sus TEXT,
            cpf TEXT,
            data_nascimento TEXT,
            estado_civil TEXT,
            municipio TEXT,
            raca_cor TEXT,
            etnia TEXT,
            celular TEXT,
            escolaridade TEXT,
            possui_comorbidade TEXT,
            qual_comorbidade TEXT,
            qual_comorbidade_especifique TEXT,
            renda_mensal REAL,
            componentes_familia INTEGER,
            quantidade_componentes_familia TEXT,
            tipo_familia TEXT,
            tipo_familia_outro TEXT,
            renec_cartao_cria TEXT,
            cep TEXT,
            municipio_endereco TEXT,
            bairro TEXT,
            logradouro TEXT,
            numero TEXT,
            complemento TEXT,
            menor_idade TEXT DEFAULT 'Não',
            parentesco TEXT,
            cpf_responsavel TEXT,
            nome_mae TEXT,
            data_nascimento_responsavel TEXT,
            status TEXT DEFAULT 'rascunho',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS dados_ginecologicos_capacitacao (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            paciente_id INTEGER UNIQUE,
            paridade INTEGER,
            uso_contraceptivo TEXT,
            qual_metodo_contraceptivo TEXT,
            citologia TEXT,
            usb TEXT,
            beta_hcg TEXT,
            metodo_escolhido TEXT,
            elegivel_metodo TEXT,
            elegivel_metodo_escolha TEXT,
            data_consulta TEXT,
            enfermeira_aluna_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (paciente_id) REFERENCES pacientes_capacitacao(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS consultas_capacitacao (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            paciente_id INTEGER,
            data_consulta TEXT NOT NULL,
            houve_insercao TEXT,
            houve_intercorrencia TEXT,
            qual_intercorrencia TEXT,
            observacoes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (paciente_id) REFERENCES pacientes_capacitacao(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS insercoes_diu (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            paciente_id INTEGER,
            enfermeira_instrutora_id INTEGER,
            enfermeira_aluna_id INTEGER,
            data_insercao TEXT NOT NULL,
            tipo_diu TEXT,
            metodo_contraceptivo TEXT,
            metodo_contraceptivo_outro TEXT,
            observacoes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (paciente_id) REFERENCES pacientes_capacitacao(id),
            FOREIGN KEY (enfermeira_instrutora_id) REFERENCES enfermeiras_instrutoras(id),
            FOREIGN KEY (enfermeira_aluna_id) REFERENCES enfermeiras_alunas(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS fichas_atendimento_pdf (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            enfermeira_aluna_id INTEGER NOT NULL,
            nome_arquivo TEXT NOT NULL,
            pdf_content BLOB,
            nome_paciente TEXT,
            cpf_paciente TEXT,
            data_nascimento_paciente TEXT,
            municipio_paciente TEXT,
            metodo_inserido TEXT,
            origem TEXT DEFAULT 'manual',
            dados_ginecologicos_id INTEGER,
            data_anexacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (enfermeira_aluna_id) REFERENCES enfermeiras_alunas(id)
        )
    ''')

    # Tabelas de Ambulatorial (específicas)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pacientes_ambulatorial (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_completo TEXT NOT NULL,
            cpf TEXT,
            cartao_sus TEXT,
            data_nascimento TEXT,
            estado_civil TEXT,
            celular TEXT,
            municipio_nascimento TEXT,
            municipio TEXT,
            bairro TEXT,
            endereco TEXT,
            cep TEXT,
            logradouro TEXT,
            numero TEXT,
            complemento TEXT,
            escolaridade TEXT,
            etnia TEXT,
            possui_comorbidade TEXT,
            qual_comorbidade TEXT,
            qual_comorbidade_especifique TEXT,
            renda_mensal TEXT,
            quantos_componentes_familia TEXT,
            recebe_cartao_cria TEXT,
            tipo_familia TEXT,
            tipo_familia_outro TEXT,
            menor_idade TEXT,
            parentesco TEXT,
            cpf_responsavel TEXT,
            nome_completo_responsavel TEXT,
            data_nascimento_responsavel TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS dados_ginecologicos_obstetricos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            paciente_id INTEGER NOT NULL,
            paridade TEXT,
            usa_metodo_contraceptivo TEXT,
            qual_metodo_contraceptivo TEXT,
            metodo_contraceptivo_outro TEXT,
            gravidez TEXT,
            usa TEXT,
            bare_iug TEXT,
            metodo_escolhido TEXT,
            metodo_escolhido_outro TEXT,
            elegivel_metodo_escolhido TEXT,
            elegivel_outro_metodo TEXT,
            data_consulta TEXT,
            enfermeira_responsavel_id INTEGER,
            realizou_usg TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (paciente_id) REFERENCES pacientes_ambulatorial(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS consultas_ambulatorial (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            paciente_id INTEGER NOT NULL,
            data_consulta TEXT NOT NULL,
            houve_insercao TEXT,
            tipo_insercao TEXT,
            tipo_insercao_outro TEXT,
            nova_intercorrencia TEXT,
            qual_intercorrencia TEXT,
            observacoes TEXT,
            houve_retirada TEXT,
            metodo_retirado TEXT,
            motivo_retirada TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (paciente_id) REFERENCES pacientes_ambulatorial(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS enfermeiras_instrutoras_ambulatorial (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            cpf TEXT UNIQUE NOT NULL,
            tipo_registro TEXT,
            numero_registro TEXT,
            telefone TEXT,
            email TEXT,
            especialidade TEXT,
            unidade_saude TEXT,
            cep TEXT,
            logradouro TEXT,
            municipio TEXT,
            bairro TEXT,
            numero TEXT,
            complemento TEXT,
            senha_hash TEXT,
            diploma_filename TEXT,
            diploma_content BLOB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Tabelas de Agendamentos e Notificações
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS agendamentos_municipios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            municipio TEXT NOT NULL,
            data_agendamento TEXT NOT NULL,
            plano_governanca INTEGER DEFAULT 0,
            status TEXT DEFAULT 'agendado',
            observacoes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notificacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tipo TEXT NOT NULL,
            titulo TEXT NOT NULL,
            mensagem TEXT NOT NULL,
            agendamento_id INTEGER,
            dias_restantes INTEGER,
            lida INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (agendamento_id) REFERENCES agendamentos_municipios(id)
        )
    ''')

    # Tabelas de Distribuição
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS municipios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            estado TEXT NOT NULL,
            codigo_ibge TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS solicitacoes_insumos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            municipio_id INTEGER NOT NULL,
            tipo_insumo TEXT NOT NULL,
            quantidade_solicitada INTEGER NOT NULL,
            quantidade_autorizada INTEGER DEFAULT 0,
            status TEXT DEFAULT 'Aguardando confirmação',
            data_solicitacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            nome_solicitante TEXT,
            observacao TEXT,
            motivo_negacao TEXT,
            data_resposta TIMESTAMP,
            respondido_por TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (municipio_id) REFERENCES municipios(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS responsaveis_municipios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            cpf TEXT UNIQUE NOT NULL,
            cargo TEXT,
            telefone TEXT,
            email TEXT,
            municipio TEXT,
            status TEXT DEFAULT 'ativo',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Tabela de Usuários do Sistema
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_completo TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            senha_hash TEXT NOT NULL,
            cpf TEXT UNIQUE NOT NULL,
            telefone TEXT,
            profissao TEXT,
            vinculo_empregaticio TEXT,
            cep TEXT,
            municipio TEXT,
            logradouro TEXT,
            bairro TEXT,
            numero TEXT,
            complemento TEXT,
            data_nascimento TEXT,
            cargo TEXT NOT NULL,
            status TEXT DEFAULT 'ativo',
            primeiro_acesso INTEGER DEFAULT 1,
            criado_por INTEGER,
            password_last_changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            password_expires_at TIMESTAMP,
            must_change_password INTEGER DEFAULT 1,
            temporary_password_hash TEXT,
            temporary_password_expires_at TIMESTAMP,
            temporary_password_used INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (criado_por) REFERENCES usuarios(id)
        )
    ''')

    # Tabela de Tokens de Recuperação de Senha
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            expires_at TIMESTAMP NOT NULL,
            used INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        )
    ''')

    # Tabela de Logs de Auditoria
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS logs_auditoria (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER,
            cargo_usuario TEXT,
            acao TEXT NOT NULL,
            modulo TEXT,
            tabela_afetada TEXT,
            registro_id TEXT,
            dados_anteriores TEXT,
            dados_novos TEXT,
            ip_address TEXT,
            descricao TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        )
    ''')

    # Criar índices para melhor performance
    try:
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_usuarios_email ON usuarios(email)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_usuarios_cpf ON usuarios(cpf)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_usuarios_cargo ON usuarios(cargo)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_logs_usuario_id ON logs_auditoria(usuario_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_logs_created_at ON logs_auditoria(created_at)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_password_reset_usuario_id ON password_reset_tokens(usuario_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_password_reset_token_hash ON password_reset_tokens(token_hash)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_password_reset_expires_at ON password_reset_tokens(expires_at)')
        cursor.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_pacientes_ambulatorial_cpf ON pacientes_ambulatorial(cpf) WHERE cpf IS NOT NULL AND cpf != ""')
        cursor.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_pacientes_capacitacao_cpf ON pacientes_capacitacao(cpf) WHERE cpf IS NOT NULL AND cpf != ""')
    except sqlite3.OperationalError as e:
        print(f"Aviso ao criar índices: {e}")

    # Criar usuário administrador padrão se não existir
    cursor.execute("SELECT COUNT(*) as count FROM usuarios WHERE cpf = '12345678909'")
    if cursor.fetchone()['count'] == 0:
        senha_hash = hashlib.sha256('Admin@123'.encode()).hexdigest()
        cursor.execute('''
            INSERT INTO usuarios (nome_completo, email, senha_hash, cpf, telefone, cargo, status, primeiro_acesso)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', ('Administrador do Sistema', 'admin@decidiu.com', senha_hash, '12345678909', '(82) 99999-9999', 'Administrador', 'ativo', 1))
        print("Usuário administrador padrão criado com sucesso - CPF: 123.456.789-09")

    # Inserir municípios de Alagoas
    cursor.execute("SELECT COUNT(*) as count FROM municipios WHERE estado = 'AL'")
    municipios_count = cursor.fetchone()['count']

    if municipios_count == 0:
        print("Carregando municípios de Alagoas...")
        from database.municipios import MUNICIPIOS_ALAGOAS
        cursor.executemany('INSERT INTO municipios (nome, codigo_ibge, estado) VALUES (?, ?, ?)', MUNICIPIOS_ALAGOAS)
        print(f"{len(MUNICIPIOS_ALAGOAS)} municípios de Alagoas inseridos com sucesso")

    conn.commit()
    conn.close()
    print("Banco de dados inicializado com sucesso")
