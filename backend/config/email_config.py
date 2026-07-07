"""Configuração de envio de emails via SMTP."""

import os
from flask_mail import Mail
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, '.env'))

def configure_mail(app):
    """Configura Flask-Mail com as variáveis de ambiente."""
    
    # Configurações SMTP padrão (pode usar Gmail, Outlook, etc)
    app.config['MAIL_SERVER'] = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
    app.config['MAIL_PORT'] = int(os.getenv('MAIL_PORT', 587))
    app.config['MAIL_USE_TLS'] = os.getenv('MAIL_USE_TLS', 'True').lower() == 'true'
    app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME', '')
    app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD', '')
    app.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_DEFAULT_SENDER', os.getenv('MAIL_USERNAME', 'noreply@decidiu.com'))
    
    # Configurar Flask-Mail
    mail = Mail(app)
    return mail


def send_password_reset_email(email, nome, token, front_end_url='http://localhost:5173'):
    """
    Envia email de recuperação de senha.
    
    Args:
        email (str): Email do usuário
        nome (str): Nome do usuário
        token (str): Token de recuperação
        front_end_url (str): URL do frontend (padrão: localhost:5173)
    """
    from flask_mail import Message
    from flask import current_app
    
    try:
        # Construir link de redefinição
        reset_link = f"{front_end_url}/reset-password?token={token}"
        
        # Criar mensagem
        subject = "Recuperação de Senha - Decidiu Novos"
        
        html_body = f"""
        <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <div style="background-color: #1a4d2e; color: white; padding: 20px; border-radius: 5px 5px 0 0; text-align: center;">
                        <h1 style="margin: 0;">Decidiu Novos</h1>
                        <p style="margin: 5px 0 0 0;">Recuperação de Senha</p>
                    </div>
                    
                    <div style="background-color: #f9f9f9; padding: 20px; border: 1px solid #ddd; border-radius: 0 0 5px 5px;">
                        <p>Olá <strong>{nome}</strong>,</p>
                        
                        <p>Você solicitou uma recuperação de senha. Clique no link abaixo para definir uma nova senha:</p>
                        
                        <div style="text-align: center; margin: 30px 0;">
                            <a href="{reset_link}" style="background-color: #1a4d2e; color: white; padding: 12px 30px; text-decoration: none; border-radius: 5px; display: inline-block;">
                                Redefinir Senha
                            </a>
                        </div>
                        
                        <p>Ou copie e cole este link no seu navegador:</p>
                        <p style="background-color: white; padding: 10px; border: 1px solid #ddd; word-break: break-all; font-size: 12px;">
                            {reset_link}
                        </p>
                        
                        <hr style="border: none; border-top: 1px solid #ddd; margin: 20px 0;">
                        
                        <p style="color: #666; font-size: 12px;">
                            <strong>⚠️ IMPORTANTE:</strong>
                        </p>
                        <ul style="color: #666; font-size: 12px;">
                            <li>Este link expira em 1 hora</li>
                            <li>Este link é para seu uso exclusivo</li>
                            <li>Se você não solicitou esta recuperação, ignore este email</li>
                            <li>Nunca compartilhe este link com ninguém</li>
                        </ul>
                        
                        <hr style="border: none; border-top: 1px solid #ddd; margin: 20px 0;">
                        
                        <p style="color: #999; font-size: 12px; margin: 0;">
                            Este é um email automático. Por favor, não responda este email.<br>
                            © 2024 Decidiu Novos. Todos os direitos reservados.
                        </p>
                    </div>
                </div>
            </body>
        </html>
        """
        
        text_body = f"""
Olá {nome},

Você solicitou uma recuperação de senha. Acesse este link para definir uma nova senha:

{reset_link}

IMPORTANTE:
- Este link expira em 1 hora
- Este link é para seu uso exclusivo
- Se você não solicitou esta recuperação, ignore este email
- Nunca compartilhe este link com ninguém

---
Este é um email automático. Por favor, não responda este email.
© 2024 Decidiu Novos. Todos os direitos reservados.
        """
        
        # Criar e enviar mensagem
        msg = Message(
            subject=subject,
            recipients=[email],
            html=html_body,
            body=text_body
        )
        
        from flask_mail import Mail
        mail = current_app.extensions.get('mail')
        if mail:
            mail.send(msg)
            print(f"Email de recuperação enviado para {email}")
            return True
        else:
            print("Flask-Mail não configurado corretamente")
            return False
            
    except Exception as e:
        print(f"Erro ao enviar email para {email}: {str(e)}")
        return False
