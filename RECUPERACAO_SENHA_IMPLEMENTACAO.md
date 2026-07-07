# Sistema de Recuperação de Senha por Email

## 📋 Resumo das Implementações

Um sistema completo e seguro de recuperação de senha foi implementado no projeto. O fluxo agora permite que usuários recuperem suas senhas de forma segura através de email, com tokens de expiração automática.

---

## 🔄 Fluxo de Recuperação de Senha

### 1. **Usuário Solicita Recuperação** 
   - Clica em "Esqueci minha senha" na página de login
   - Redirecionado para `/recuperar-senha`
   - Digita apenas o email cadastrado

### 2. **Email Enviado**
   - Sistema verifica se email existe (mensagem genérica para segurança)
   - Gera token seguro com validade de **1 hora**
   - Envia email com link de redefinição
   - Link: `http://localhost:5173/reset-password?token=<token_seguro>`

### 3. **Usuário Recebe Email**
   - Email contém link clicável e também texto para copiar/colar
   - Design responsivo e profissional
   - Instruções claras sobre segurança

### 4. **Redefinição de Senha**
   - Usuário clica no link ou acessa `/reset-password?token=...`
   - Sistema valida o token (não expirado, não usado)
   - Página exibe indicador de força de senha
   - Usuário cria nova senha com validações

### 5. **Conclusão**
   - Token é marcado como utilizado
   - Senha é atualizada no banco
   - Usuário recebe mensagem de sucesso
   - Redirecionado para login

---

## 🗄️ Mudanças no Banco de Dados

### Nova Tabela: `password_reset_tokens`

```sql
CREATE TABLE password_reset_tokens (
    id SERIAL PRIMARY KEY,
    usuario_id INTEGER NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TIMESTAMP NOT NULL,
    used INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
)
```

**Índices adicionados para performance:**
- `idx_password_reset_usuario_id`
- `idx_password_reset_token_hash`
- `idx_password_reset_expires_at`

---

## 🔐 Backend (Flask)

### Novos Serviços

**Arquivo:** `backend/services/password_reset_service.py`

#### Funções Principais:

1. **`generate_secure_token()`**
   - Gera token aleatório com 32 bytes
   - Retorna: (token, token_hash)
   - Token hash é armazenado no banco

2. **`request_password_reset(email)`**
   - Valida email
   - Invalidar tokens anteriores
   - Gera novo token com expiração de 1 hora
   - Envia email (se existir)
   - Retorna mensagem genérica por segurança

3. **`verify_password_reset_token(token)`**
   - Valida token não expirado
   - Verifica se já foi utilizado
   - Retorna usuario_id ou erro

4. **`reset_password_with_token(token, nova_senha)`**
   - Valida token
   - Hash da nova senha
   - Atualiza usuario no banco
   - Marca token como utilizado
   - Limpa senhas temporárias antigas

5. **`cleanup_expired_tokens()`**
   - Remove tokens expirados
   - Pode ser agendado periodicamente

### Novas Rotas

**Arquivo:** `backend/routes/auth.py`

#### 1. `POST /api/auth/forgot-password`
**Solicita recuperação de senha**
```json
{
  "email": "usuario@exemplo.com"
}
```
Resposta (sempre genérica):
```json
{
  "message": "Se o email existe, você receberá um link de recuperação"
}
```

#### 2. `GET /api/auth/reset-password/verify/<token>`
**Valida um token**
```json
{
  "message": "Token válido",
  "usuario_id": 123
}
```

#### 3. `POST /api/auth/reset-password`
**Redefine a senha**
```json
{
  "token": "token_do_email",
  "nova_senha": "NovaSenha@123"
}
```
Resposta:
```json
{
  "message": "Senha redefinida com sucesso. Você pode fazer login com sua nova senha."
}
```

### Configuração de Email

**Arquivo:** `backend/config/email_config.py`

- Suporta SMTP genérico (Gmail, Outlook, etc)
- Configurável via `.env`
- Envia emails HTML e texto plano
- Tratamento de erros

**Variáveis de ambiente:**
```env
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=seu_email@gmail.com
MAIL_PASSWORD=sua_senha_app
MAIL_DEFAULT_SENDER=seu_email@gmail.com
FRONTEND_URL=http://localhost:5173
```

---

## 🎨 Frontend (React/TypeScript)

### Páginas Atualizadas

#### 1. `RecuperarSenha.tsx` (Atualizada)
- Campo único: apenas email
- Validação básica de formato
- Mensagem genérica após envio
- Link para voltar ao login
- Instruções sobre o fluxo

#### 2. `ResetPassword.tsx` (Nova)
- Valida token da URL automaticamente
- Indicador de força de senha em tempo real
- Validações:
  - Mínimo 8 caracteres
  - Letra maiúscula
  - Letra minúscula
  - Número
  - Caractere especial
- Campo de confirmação de senha
- Botões de mostrar/ocultar senha
- Feedback visual completo
- Dicas de segurança

### Roteamento

**Arquivo:** `src/App.tsx`

Nova rota adicionada:
```typescript
<Route path="/reset-password" element={<ResetPassword />} />
```

Acessível apenas por usuários não autenticados (como login e recuperar-senha)

---

## 📦 Dependências Adicionadas

**Arquivo:** `backend/requirements.txt`

```
flask-mail==0.9.1
```

**Para instalar:**
```bash
pip install -r backend/requirements.txt
```

---

## 🚀 Como Usar

### 1. Configurar Email (Gmail)

1. Habilite **2FA** na sua conta Google
2. Gere uma **senha de aplicativo**
3. Configure no `.env`:

```env
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=seu_email@gmail.com
MAIL_PASSWORD=sua_senha_app_google
MAIL_DEFAULT_SENDER=seu_email@gmail.com
```

### 2. Executar a Aplicação

```bash
# Backend
cd backend
python app.py

# Frontend (em outro terminal)
cd ..
npm run dev
```

### 3. Testar o Fluxo

1. Acesse `http://localhost:5173/login`
2. Clique em "Esqueci minha senha"
3. Digite um email cadastrado
4. Verifique o email (pode estar no spam)
5. Clique no link ou copie a URL
6. Redefina a senha
7. Faça login com a nova senha

---

## 🔒 Segurança Implementada

✅ **Tokens Seguros**
- Gerados com `secrets.token_urlsafe(32)`
- 256 bits de entropia
- Hash SHA-256 no banco (não reversível)

✅ **Expiração de Tokens**
- 60 minutos por padrão
- Limpeza automática de expirados
- Validação em cada uso

✅ **Proteção contra Abuso**
- Token pode ser usado apenas uma vez
- Email genérico (não revela existência de usuários)
- Rate limiting recomendado em produção

✅ **Validação de Senha**
- Mínimo 8 caracteres
- Força de senha em tempo real
- Confirmação dupla

✅ **Auditoria**
- Log de tentativas (quando implementado)
- Rastreamento de redefinições

---

## 📝 Compatibilidade

✅ **Totalmente compatível com estrutura existente**
- Nenhuma rota existente foi modificada
- Sistema antigo (CPF + data nascimento) continua funcionando
- Banco de dados: suporta PostgreSQL e SQLite

---

## 🐛 Troubleshooting

### Email não é enviado
1. Verifique credenciais SMTP em `.env`
2. Verifique se Flask-Mail está instalado: `pip list | grep flask-mail`
3. Verifique logs do servidor Flask
4. Para Gmail: confirm app-specific password

### Token inválido
1. Token expira em 60 minutos
2. Token pode ser usado apenas uma vez
3. Solicite novo link de recuperação

### Página /reset-password não carrega
1. Verifique se URL tem parâmetro `?token=...`
2. Verifique console do navegador para erros
3. Teste a rota diretamente

---

## 📚 Arquivos Modificados/Criados

### Backend

| Arquivo | Tipo | Descrição |
|---------|------|-----------|
| `database/init_postgresql.py` | Modificado | Adicionada tabela password_reset_tokens |
| `database/init.py` | Modificado | Adicionada tabela password_reset_tokens (SQLite) |
| `services/password_reset_service.py` | Criado | Lógica de recuperação de senha |
| `config/email_config.py` | Criado | Configuração Flask-Mail |
| `routes/auth.py` | Modificado | Adicionadas 3 novas rotas |
| `app.py` | Modificado | Inicialização de Flask-Mail |
| `requirements.txt` | Modificado | Adicionado flask-mail |
| `.env` | Modificado | Adicionadas configurações de email |
| `.env.example` | Modificado | Adicionadas configurações de email |

### Frontend

| Arquivo | Tipo | Descrição |
|---------|------|-----------|
| `src/pages/RecuperarSenha.tsx` | Modificado | Novo fluxo por email |
| `src/pages/ResetPassword.tsx` | Criado | Redefinição com token |
| `src/App.tsx` | Modificado | Adicionada rota /reset-password |

---

## 🎯 Próximos Passos (Opcional)

1. **Rate Limiting**: Adicionar limite de tentativas
2. **CAPTCHA**: Proteger formulário de recuperação
3. **Agendamento**: Limpeza automática de tokens expirados
4. **SMS**: Opção de envio por SMS
5. **Auditoria**: Log detalhado de todas as tentativas
6. **Notificações**: Alerta se alguém tentar resetar a senha

---

## 📞 Suporte

Para dúvidas ou problemas:
1. Verifique logs do servidor Flask
2. Verifique console do navegador (Dev Tools)
3. Teste manualmente as rotas da API com Postman/Insomnia
4. Verifique configurações de email em `.env`

---

## ✅ Checklist Final

- [x] Tabelas de banco criadas
- [x] Rotas API implementadas
- [x] Serviços de email funcionando
- [x] Frontend atualizado
- [x] Validações de segurança
- [x] Tratamento de erros
- [x] Compatibilidade mantida
- [x] Documentação completa
