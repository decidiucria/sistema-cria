"""Serviço de autenticação - Login, senha, permissões."""

import hashlib
from datetime import datetime, timedelta
from database import get_db, validar_senha_provisoria
from utils import agora_brasilia, gerar_senha_provisoria, verificar_expiracao_senha
from services.audit_service import inserir_log


def login(cpf, senha):
    """Realiza login do usuário."""
    cpf = cpf.replace('.', '').replace('-', '')
    
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM usuarios WHERE cpf = ? AND status = ?', (cpf, 'ativo'))
    usuario = cursor.fetchone()

    if not usuario:
        conn.close()
        return None, 'Credenciais inválidas'

    usuario_dict = dict(usuario)
    senha_hash = hashlib.sha256(senha.encode()).hexdigest()
    senha_valida = False
    usando_provisoria = False

    if usuario_dict['senha_hash'] == senha_hash:
        senha_valida = True
    elif validar_senha_provisoria(usuario_dict, senha):
        senha_valida = True
        usando_provisoria = True

        cursor.execute('''
            UPDATE usuarios SET temporary_password_used = 1 WHERE id = ?
        ''', (usuario_dict['id'],))
        conn.commit()

    if not senha_valida:
        conn.close()
        return None, 'Credenciais inválidas'

    # Fazer SELECT final ANTES de fechar a conexão
    cursor.execute('SELECT * FROM usuarios WHERE id = ?', (usuario_dict['id'],))
    usuario_atualizado = dict(cursor.fetchone())
    
    # Agora sim fechar a conexão
    conn.commit()
    conn.close()

    # Registrar auditoria em conexão separada
    inserir_log(
        usuario_dict['id'],
        'login',
        f"Login realizado por {usuario_dict['nome_completo']}",
        cargo_usuario=usuario_dict.get('cargo'),
        modulo='Sistema'
    )

    senha_expirada = verificar_expiracao_senha(usuario_atualizado)
    must_change = usuario_atualizado.get('must_change_password', 0) == 1 or usando_provisoria or senha_expirada

    usuario_atualizado['must_change_password'] = 1 if must_change else 0
    usuario_atualizado['password_expired'] = senha_expirada
    usuario_atualizado['using_temporary'] = usando_provisoria

    return usuario_atualizado, None


def logout(usuario_id):
    """Registra logout do usuário."""
    inserir_log(usuario_id, 'logout', 'Logout realizado', modulo='Sistema')


def recuperar_senha(cpf, data_nascimento):
    """Gera senha provisória para recuperação de senha."""
    cpf = cpf.replace('.', '').replace('-', '')
    
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT * FROM usuarios
        WHERE cpf = ? AND data_nascimento = ? AND status = ?
    ''', (cpf, data_nascimento, 'ativo'))

    usuario = cursor.fetchone()

    if not usuario:
        conn.close()
        return None, 'Dados inválidos. Verifique CPF e data de nascimento.'

    senha_provisoria = gerar_senha_provisoria()
    senha_provisoria_hash = hashlib.sha256(senha_provisoria.encode()).hexdigest()
    expira_em = datetime.now() + timedelta(hours=24)

    cursor.execute('''
        UPDATE usuarios
        SET temporary_password_hash = ?,
            temporary_password_expires_at = ?,
            temporary_password_used = 0,
            must_change_password = 1
        WHERE id = ?
    ''', (senha_provisoria_hash, expira_em.isoformat(), usuario['id']))

    conn.commit()
    conn.close()  # Fechar ANTES de chamar inserir_log para evitar 'database is locked'

    # Registrar auditoria em conexão separada
    inserir_log(
        usuario['id'],
        'recuperacao_senha',
        f"Senha provisória gerada para {usuario['nome_completo']}",
        cargo_usuario=usuario['cargo'],
        modulo='Sistema'
    )

    return {
        'senha_provisoria': senha_provisoria,
        'validade_horas': 24,
        'expira_em': expira_em.strftime('%d/%m/%Y às %H:%M')
    }, None


def alterar_senha(usuario_id, nova_senha, senha_atual=None):
    """Altera a senha do usuário."""
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM usuarios WHERE id = ?', (usuario_id,))
    usuario = cursor.fetchone()

    if not usuario:
        conn.close()
        return False, 'Usuário não encontrado'

    usuario_dict = dict(usuario)

    # Se senha_atual foi fornecida, validar
    if senha_atual:
        senha_atual_hash = hashlib.sha256(senha_atual.encode()).hexdigest()
        if usuario_dict['senha_hash'] != senha_atual_hash and not validar_senha_provisoria(usuario_dict, senha_atual):
            conn.close()
            return False, 'Senha atual incorreta'

    nova_senha_hash = hashlib.sha256(nova_senha.encode()).hexdigest()
    agora = datetime.now()
    expira_em = agora + timedelta(days=90)

    cursor.execute('''
        UPDATE usuarios
        SET senha_hash = ?,
            password_expires_at = ?,
            must_change_password = 0,
            primeiro_acesso = 0,
            temporary_password_hash = NULL,
            temporary_password_expires_at = NULL,
            temporary_password_used = 0
        WHERE id = ?
    ''', (nova_senha_hash, expira_em.isoformat(), usuario_id))

    conn.commit()
    conn.close()  # Fechar ANTES de chamar inserir_log para evitar 'database is locked'

    # Registrar auditoria em conexão separada
    inserir_log(
        usuario_id,
        'alteracao_senha',
        f"Senha alterada por {usuario_dict['nome_completo']}",
        cargo_usuario=usuario_dict.get('cargo'),
        modulo='Sistema'
    )

    return True, 'Senha alterada com sucesso'
