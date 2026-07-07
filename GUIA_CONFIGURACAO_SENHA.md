## 🚀 GUIA DE CONFIGURAÇÃO - RECUPERAÇÃO DE SENHA

### ⚙️ Configuração Backend

#### 1. Instalar Dependências

```bash
cd backend
pip install -r requirements.txt
```

#### 2. Configurar Variáveis de Ambiente (.env)

Atualize o arquivo `.env` com as credenciais SMTP:

**Para Gmail:**
```env
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=seu_email@gmail.com
MAIL_PASSWORD=sua_senha_app_google
MAIL_DEFAULT_SENDER=seu_email@gmail.com
FRONTEND_URL=http://localhost:5173
```

**Obter Senha de Aplicativo Google:**
1. Ative **2FA** na conta Google
2. Acesse: https://myaccount.google.com/apppasswords
3. Selecione "Mail" e "Windows Computer"
4. Copie a senha de 16 caracteres gerada
5. Cole em `MAIL_PASSWORD`

**Para Outlook/Hotmail:**
```env
MAIL_SERVER=smtp-mail.outlook.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=seu_email@outlook.com
MAIL_PASSWORD=sua_senha_outlook
MAIL_DEFAULT_SENDER=seu_email@outlook.com
```

**Para Servidor SMTP Local/Customizado:**
```env
MAIL_SERVER=seu_servidor_smtp
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=seu_usuario
MAIL_PASSWORD=sua_senha
MAIL_DEFAULT_SENDER=noreply@seudominio.com
```

#### 3. Reiniciar a Aplicação

```bash
python app.py
```

A aplicação criará automaticamente a tabela `password_reset_tokens` no primeiro acesso.

---

### 🎨 Configuração Frontend

#### 1. Frontend já está configurado

Não é necessário nenhuma configuração adicional. As páginas estão prontas:
- `/recuperar-senha` - Solicita email
- `/reset-password?token=...` - Redefine senha

#### 2. CORS (se necessário ajustar)

Se o frontend estiver em domínio diferente, adicione em `backend/config/flask_config.py`:

```python
"origins": [
    "http://seu-dominio.com",
    "https://seu-dominio.com"
]
```

---

### 🧪 Testes

#### 1. Teste Local

```bash
# Terminal 1 - Backend
cd backend
python app.py

# Terminal 2 - Frontend
npm run dev
```

Acesse: http://localhost:5173

#### 2. Teste com Mailtrap (para desenvolvimento)

Se não quer usar email real durante testes:

1. Criar conta em https://mailtrap.io
2. Copiar configurações SMTP
3. Adicionar ao `.env`:

```env
MAIL_SERVER=smtp.mailtrap.io
MAIL_PORT=465
MAIL_USE_TLS=False
MAIL_USERNAME=seu_mailtrap_username
MAIL_PASSWORD=sua_mailtrap_password
```

#### 3. Teste de Fluxo Completo

1. Acesse `/login`
2. Clique "Esqueci minha senha"
3. Digite um email cadastrado
4. Verifique a caixa de entrada
5. Clique no link do email (ou copie a URL)
6. Redefina a senha
7. Faça login com a nova senha

---

### 🔒 Segurança em Produção

#### Checklist de Segurança

- [ ] Usar variáveis de ambiente seguras (não commitar `.env`)
- [ ] Ativar HTTPS em produção
- [ ] Implementar rate limiting: `pip install flask-limiter`
- [ ] Adicionar CAPTCHA: Google reCAPTCHA
- [ ] Usar certificados SSL válidos
- [ ] Atualizar FRONTEND_URL para domínio de produção
- [ ] Testar envio de emails em produção
- [ ] Monitorar logs de erro
- [ ] Agendar limpeza de tokens (job cron)

#### Exemplo Rate Limiting

```python
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)

@auth_bp.route('/forgot-password', methods=['POST'])
@limiter.limit("5 per hour")
def forgot_password_route():
    # ...
```

---

### 📊 Monitoramento

#### Verificar Tokens no Banco

```sql
-- PostgreSQL
SELECT * FROM password_reset_tokens 
WHERE created_at > NOW() - INTERVAL '1 day' 
ORDER BY created_at DESC;
```

#### Limpar Tokens Expirados

```python
# No backend
from services.password_reset_service import cleanup_expired_tokens
cleanup_expired_tokens()
```

#### Agendar Limpeza Automática

```python
from apscheduler.schedulers.background import BackgroundScheduler
from services.password_reset_service import cleanup_expired_tokens

scheduler = BackgroundScheduler()
scheduler.add_job(func=cleanup_expired_tokens, trigger="interval", hours=1)
scheduler.start()
```

---

### 🐛 Troubleshooting

#### Problema: "530 Authentication failed"

**Solução:**
- Verifique credenciais SMTP
- Para Gmail: use senha de aplicativo, não senha comum
- Verifique se 2FA está ativado

#### Problema: "SMTPServerDisconnected"

**Solução:**
- Verifique MAIL_PORT (geralmente 587 ou 465)
- Verifique MAIL_USE_TLS (True para porta 587, False para 465)

#### Problema: "Email não é enviado mas sem erro"

**Solução:**
- Verifique console do Flask
- Teste conexão SMTP manualmente
- Verifique spam do email

#### Problema: "Token expirado muito rápido"

**Solução:**
- Altere `TOKEN_EXPIRATION_MINUTES` em `password_reset_service.py`
- Padrão é 60 minutos

---

### 📱 Personalizações

#### Mudar Expiração do Token

Arquivo: `backend/services/password_reset_service.py`

```python
TOKEN_EXPIRATION_MINUTES = 120  # 2 horas
```

#### Mudar Template do Email

Arquivo: `backend/config/email_config.py`

Edite a função `send_password_reset_email()` para customizar:
- Título do email
- Corpo do email
- Logo/imagens
- Cores e styling

#### Validações de Senha

Arquivo: `backend/services/password_reset_service.py`

```python
if len(nova_senha) < 12:  # Aumentar de 6 para 12
    return False, 'Senha deve ter pelo menos 12 caracteres'
```

---

### 🌐 Deploy em Produção

#### Heroku

```bash
# Adicionar buildpack
heroku buildpacks:add heroku/python
heroku buildpacks:add heroku/nodejs

# Configurar variáveis de ambiente
heroku config:set MAIL_SERVER=smtp.gmail.com
heroku config:set MAIL_USERNAME=seu_email@gmail.com
# ... (outras variáveis)

# Deploy
git push heroku main
```

#### AWS/DigitalOcean

1. Instalar dependências no servidor
2. Configurar `.env` em produção
3. Usar nginx como proxy reverso
4. Ativar HTTPS com Let's Encrypt
5. Usar systemd/supervisor para manter app rodando

#### Docker

```dockerfile
FROM python:3.11

WORKDIR /app

COPY backend/requirements.txt .
RUN pip install -r requirements.txt

COPY backend/ .

ENV FLASK_APP=app.py
CMD ["python", "app.py"]
```

---

### 📞 Support & FAQ

**P: Posso usar meu próprio servidor SMTP?**
R: Sim! Configure as credenciais em `.env`

**P: Quantos emails posso enviar por dia?**
R: Depende do seu provedor SMTP (Gmail: 500/dia, servidor próprio: ilimitado)

**P: Posso customizar o design do email?**
R: Sim! Edite `send_password_reset_email()` em `config/email_config.py`

**P: O token pode ser reutilizado?**
R: Não! Após primeira use, fica marcado como `used=1`

**P: Quanto tempo dura o token?**
R: 60 minutos por padrão (configurável)

---

### ✅ Resumo

1. ✅ Backend instalado e dependências OK
2. ✅ Variáveis `.env` configuradas
3. ✅ Banco de dados criado (tabela password_reset_tokens)
4. ✅ Emails funcionando
5. ✅ Frontend pronto para uso
6. ✅ Fluxo de recuperação completo e seguro

**Sua implementação está pronta! 🎉**
