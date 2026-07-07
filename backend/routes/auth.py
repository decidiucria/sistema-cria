"""Rotas de autenticação - Login, logout, recuperação de senha."""

from flask import Blueprint, request, jsonify
from services.auth_service import login, logout, recuperar_senha, alterar_senha
from services.password_reset_service import request_password_reset, verify_password_reset_token, reset_password_with_token
from decorators.auth import verificar_permissao_admin
from database import get_db
import hashlib
from datetime import timedelta, datetime
from utils import agora_brasilia
from services.audit_service import inserir_log

auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')


@auth_bp.route('/login', methods=['POST'])
def login_route():
    """Realiza login do usuário."""
    data = request.json
    cpf = data.get('cpf', '')
    senha = data.get('senha', '')

    if not cpf or not senha:
        return jsonify({'error': 'CPF e senha são obrigatórios'}), 400

    usuario, erro = login(cpf, senha)

    if erro:
        return jsonify({'error': erro}), 401

    return jsonify(usuario), 200


@auth_bp.route('/logout', methods=['POST'])
def logout_route():
    """Realiza logout do usuário."""
    data = request.json
    usuario_id = data.get('usuario_id')

    if usuario_id:
        logout(usuario_id)

    return jsonify({'message': 'Logout realizado com sucesso'}), 200


@auth_bp.route('/recuperar-senha', methods=['POST'])
def recuperar_senha_route():
    """Gera senha provisória para recuperação de senha."""
    data = request.json
    cpf = data.get('cpf', '')
    data_nascimento = data.get('data_nascimento', '')

    if not cpf or not data_nascimento:
        return jsonify({'error': 'CPF e data de nascimento são obrigatórios'}), 400

    resultado, erro = recuperar_senha(cpf, data_nascimento)

    if erro:
        return jsonify({'error': erro}), 404

    return jsonify({'message': 'Senha provisória gerada com sucesso', **resultado}), 200


@auth_bp.route('/alterar-senha', methods=['POST', 'OPTIONS'])
def alterar_senha_route():
    """Altera a senha do usuário."""
    if request.method == 'OPTIONS':
        return '', 204

    print('[BACKEND] Recebendo requisição para alterar senha...')
    print(f'[BACKEND] Headers: {dict(request.headers)}')
    print(f'[BACKEND] Origin: {request.headers.get("Origin")}')

    data = request.json
    print(f'[BACKEND] Dados recebidos: usuario_id={data.get("usuario_id")}, tem_senha_atual={bool(data.get("senha_atual"))}, tem_nova_senha={bool(data.get("nova_senha"))}')

    usuario_id = data.get('usuario_id')
    senha_atual = data.get('senha_atual', '')
    nova_senha = data.get('nova_senha', '')

    if not usuario_id or not nova_senha:
        print('[BACKEND] Erro: Dados incompletos')
        return jsonify({'error': 'Dados incompletos'}), 400

    sucesso, mensagem = alterar_senha(usuario_id, nova_senha, senha_atual if senha_atual else None)

    if not sucesso:
        print(f'[BACKEND] Erro: {mensagem}')
        return jsonify({'error': mensagem}), 400 if mensagem == 'Dados incompletos' else 401

    # Recuperar usuário atualizado
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM usuarios WHERE id = ?', (usuario_id,))
    usuario_atualizado = dict(cursor.fetchone())
    conn.close()

    print('[BACKEND] Sucesso: Senha alterada com sucesso!')
    return jsonify({
        'message': 'Senha alterada com sucesso',
        'usuario': usuario_atualizado
    }), 200


@auth_bp.route('/forgot-password', methods=['POST'])
def forgot_password_route():
    """
    Solicita recuperação de senha por email.
    
    Endpoint seguro que não revela se email existe ou não.
    """
    try:
        data = request.json
        email = data.get('email', '').strip().lower()
        
        if not email:
            return jsonify({'error': 'Email é obrigatório'}), 400
        
        # Validar formato básico de email
        if '@' not in email or '.' not in email:
            return jsonify({'message': 'Se o email existe, você receberá um link de recuperação'}), 200
        
        sucesso, mensagem = request_password_reset(email)
        
        # Sempre retornar mensagem genérica por segurança
        return jsonify({
            'message': 'Se o email existe, você receberá um link de recuperação'
        }), 200
        
    except Exception as e:
        print(f"Erro em forgot-password: {str(e)}")
        return jsonify({
            'message': 'Se o email existe, você receberá um link de recuperação'
        }), 200


@auth_bp.route('/reset-password/verify/<token>', methods=['GET'])
def verify_reset_token_route(token):
    """
    Verifica se um token de recuperação é válido.
    """
    try:
        usuario_id, erro = verify_password_reset_token(token)
        
        if erro:
            return jsonify({'error': erro}), 400
        
        return jsonify({
            'message': 'Token válido',
            'usuario_id': usuario_id
        }), 200
        
    except Exception as e:
        print(f"Erro em verify token: {str(e)}")
        return jsonify({'error': 'Erro ao validar token'}), 500


@auth_bp.route('/reset-password', methods=['POST'])
def reset_password_route():
    """
    Redefine a senha usando um token de recuperação.
    
    Requisições:
        token (str): Token de recuperação
        nova_senha (str): Nova senha
    """
    try:
        data = request.json
        token = data.get('token', '').strip()
        nova_senha = data.get('nova_senha', '')
        
        if not token or not nova_senha:
            return jsonify({'error': 'Token e nova senha são obrigatórios'}), 400
        
        # Validar força da senha
        if len(nova_senha) < 6:
            return jsonify({'error': 'Senha deve ter pelo menos 6 caracteres'}), 400
        
        sucesso, mensagem = reset_password_with_token(token, nova_senha)
        
        if not sucesso:
            return jsonify({'error': mensagem}), 400
        
        # Log de sucesso
        usuario_id, _ = verify_password_reset_token(token)
        if usuario_id:
            try:
                inserir_log(
                    usuario_id,
                    'password_reset',
                    'Senha redefinida via email',
                    modulo='Autenticação'
                )
            except:
                pass
        
        return jsonify({
            'message': 'Senha redefinida com sucesso. Você pode fazer login com sua nova senha.'
        }), 200
        
    except Exception as e:
        print(f"Erro em reset-password: {str(e)}")
        return jsonify({'error': 'Erro ao redefinir senha'}), 500


@auth_bp.route('/redefinir-senha/<int:usuario_id>', methods=['POST'])
@verificar_permissao_admin
def redefinir_senha_admin_route(usuario_id):
    """Redefine a senha do usuário (apenas admin)."""
    data = request.json
    nova_senha = data.get('nova_senha')

    if not nova_senha:
        return jsonify({'error': 'Nova senha é obrigatória'}), 400

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM usuarios WHERE id = ?', (usuario_id,))
    usuario = cursor.fetchone()

    if not usuario:
        conn.close()
        return jsonify({'error': 'Usuário não encontrado'}), 404

    nova_senha_hash = hashlib.sha256(nova_senha.encode()).hexdigest()
    agora = datetime.now()
    expira_em = agora + timedelta(days=90)

    cursor.execute('''
        UPDATE usuarios
        SET senha_hash = ?,
            password_last_changed_at = ?,
            password_expires_at = ?,
            must_change_password = 1,
            temporary_password_hash = NULL,
            temporary_password_expires_at = NULL,
            temporary_password_used = 0
        WHERE id = ?
    ''', (nova_senha_hash, agora.isoformat(), expira_em.isoformat(), usuario_id))

    admin = request.usuario_autenticado
    inserir_log(
        admin['id'],
        'redefinicao_senha_admin',
        f"Admin {admin['nome_completo']} redefiniu senha de {usuario['nome_completo']}",
        cargo_usuario=admin.get('cargo'),
        modulo='Gestão',
        tabela_afetada='usuarios',
        registro_id=str(usuario_id)
    )

    conn.commit()
    conn.close()

    return jsonify({'message': 'Senha redefinida com sucesso. O usuário deverá alterá-la no próximo login.'}), 200
