"""Serviço de recuperação de senha com tokens seguros."""

import secrets
import hashlib
from datetime import datetime, timedelta
from database import get_db
from config.email_config import send_password_reset_email
import os
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, '.env'))

FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:5173')
TOKEN_EXPIRATION_MINUTES = 60  # Token expira em 1 hora


def generate_secure_token():
    """
    Gera um token seguro e criptografado para recuperação de senha.
    
    Returns:
        tuple: (token, token_hash)
            - token: string para enviar ao usuário (usar em URLs)
            - token_hash: hash do token para armazenar no banco
    """
    # Gerar token aleatório e seguro
    token = secrets.token_urlsafe(32)  # 32 bytes = ~42 caracteres base64
    
    # Hash do token para armazenar no banco
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    
    return token, token_hash


def request_password_reset(email):
    """
    Solicita recuperação de senha por email.
    
    Args:
        email (str): Email do usuário
        
    Returns:
        tuple: (sucesso, mensagem)
    """
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        # Procurar usuário por email
        cursor.execute('SELECT id, nome_completo, email FROM usuarios WHERE email = ? AND status = ?', 
                      (email, 'ativo'))
        usuario = cursor.fetchone()
        
        if not usuario:
            # Por segurança, não revelar se email existe ou não
            # Retornar mensagem genérica
            conn.close()
            return True, 'Se o email existe, você receberá um link de recuperação'
        
        usuario_dict = dict(usuario)
        usuario_id = usuario_dict['id']
        
        # Invalidar tokens anteriores não utilizados
        cursor.execute('''
            UPDATE password_reset_tokens 
            SET used = 1 
            WHERE usuario_id = ? AND used = 0 AND expires_at > ?
        ''', (usuario_id, datetime.now()))
        
        # Gerar novo token
        token, token_hash = generate_secure_token()
        
        # Calcular expiração
        expires_at = datetime.now() + timedelta(minutes=TOKEN_EXPIRATION_MINUTES)
        
        # Armazenar token no banco
        cursor.execute('''
            INSERT INTO password_reset_tokens (usuario_id, token_hash, expires_at)
            VALUES (?, ?, ?)
        ''', (usuario_id, token_hash, expires_at))
        
        conn.commit()
        conn.close()
        
        # Enviar email com link de recuperação
        send_password_reset_email(
            email=email,
            nome=usuario_dict['nome_completo'],
            token=token,
            front_end_url=FRONTEND_URL
        )
        
        return True, 'Se o email existe, você receberá um link de recuperação'
        
    except Exception as e:
        print(f"Erro ao solicitar recuperação de senha: {str(e)}")
        return False, 'Erro ao processar solicitação'


def verify_password_reset_token(token):
    """
    Verifica e valida um token de recuperação de senha.
    
    Args:
        token (str): Token de recuperação
        
    Returns:
        tuple: (usuario_id ou None, mensagem_erro ou None)
    """
    try:
        # Hash do token
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        
        conn = get_db()
        cursor = conn.cursor()
        
        # Procurar token válido e não expirado
        cursor.execute('''
            SELECT usuario_id, expires_at, used 
            FROM password_reset_tokens 
            WHERE token_hash = ?
        ''', (token_hash,))
        
        token_record = cursor.fetchone()
        conn.close()
        
        if not token_record:
            return None, 'Token inválido ou expirado'
        
        token_dict = dict(token_record)
        
        # Verificar se token foi usado
        if token_dict['used'] == 1:
            return None, 'Este token de recuperação já foi utilizado'
        
        # Verificar expiração
        if datetime.fromisoformat(token_dict['expires_at']) < datetime.now():
            return None, 'Token expirado'
        
        return token_dict['usuario_id'], None
        
    except Exception as e:
        print(f"Erro ao verificar token: {str(e)}")
        return None, 'Erro ao processar token'


def reset_password_with_token(token, nova_senha):
    """
    Redefine a senha usando um token válido.
    
    Args:
        token (str): Token de recuperação
        nova_senha (str): Nova senha do usuário
        
    Returns:
        tuple: (sucesso, mensagem)
    """
    try:
        # Validar senha
        if not nova_senha or len(nova_senha) < 6:
            return False, 'Senha deve ter pelo menos 6 caracteres'
        
        # Verificar token
        usuario_id, erro = verify_password_reset_token(token)
        if erro:
            return False, erro
        
        # Hash da nova senha
        senha_hash = hashlib.sha256(nova_senha.encode()).hexdigest()
        
        conn = get_db()
        cursor = conn.cursor()
        
        # Atualizar senha do usuário
        cursor.execute('''
            UPDATE usuarios 
            SET senha_hash = ?, 
                password_last_changed_at = ?,
                must_change_password = 0,
                temporary_password_hash = NULL,
                temporary_password_expires_at = NULL
            WHERE id = ?
        ''', (senha_hash, datetime.now(), usuario_id))
        
        # Marcar token como usado
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        cursor.execute('''
            UPDATE password_reset_tokens 
            SET used = 1 
            WHERE token_hash = ?
        ''', (token_hash,))
        
        conn.commit()
        conn.close()
        
        return True, 'Senha redefinida com sucesso'
        
    except Exception as e:
        print(f"Erro ao redefinir senha: {str(e)}")
        return False, 'Erro ao redefinir senha'


def cleanup_expired_tokens():
    """
    Remove tokens expirados do banco (pode ser executado periodicamente).
    """
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        cursor.execute('''
            DELETE FROM password_reset_tokens 
            WHERE expires_at < ?
        ''', (datetime.now(),))
        
        conn.commit()
        deleted_count = cursor.rowcount
        conn.close()
        
        if deleted_count > 0:
            print(f"Limpeza de tokens expirados: {deleted_count} tokens removidos")
        
    except Exception as e:
        print(f"Erro ao limpar tokens expirados: {str(e)}")
