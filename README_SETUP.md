# DeciDIU - Sistema de Gestão de Insumos

## 📋 Descrição

Sistema completo de gestão de distribuição de insumos contraceptivos (DIU e Implanon) para o Programa DeciDIU de Alagoas. Inclui dashboards, relatórios, auditoria e gerenciamento de profissionais.

**Stack:**
- **Frontend:** React 18 + TypeScript + Vite + Tailwind CSS
- **Backend:** Python + Flask
- **Banco de Dados:** PostgreSQL (ou SQLite para desenvolvimento local)
- **Autenticação:** JWT (implementado no backend)

---

## 🚀 Pré-requisitos

### Obrigatório
- **Node.js** 16+ e npm (para frontend)
- **Python** 3.9+ (para backend)
- **Git** (opcional, para clonar o projeto)

### Para PostgreSQL (recomendado para produção)
- **PostgreSQL** 12+ instalado e rodando

### Para desenvolvimento simples
- SQLite (já incluído no Python)

---

## 📦 Setup Inicial

### 1. Clonar/Preparar o Projeto

```bash
cd /caminho/do/projeto/decidiunovos
```

---

## 🔧 Setup Backend (Python + Flask)

### 1.1 Criar ambiente virtual Python

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

**Linux/Mac:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 1.2 Instalar dependências

```bash
cd backend
pip install -r requirements.txt
```

### 1.3 Configurar variáveis de ambiente

Crie/edite o arquivo `.env` na pasta `backend/`:

#### Opção A: Com SQLite (desenvolvimento simples)
```env
# Database
DB_TYPE=sqlite

# Email Configuration
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=seu_email@gmail.com
MAIL_PASSWORD=sua_senha_app
MAIL_DEFAULT_SENDER=seu_email@gmail.com

# Frontend URL
FRONTEND_URL=http://localhost:5173
```

#### Opção B: Com PostgreSQL (recomendado)
```env
# Database
DB_TYPE=postgresql
DB_HOST=localhost
DB_PORT=5432
DB_NAME=decidiunovos
DB_USER=postgres
DB_PASSWORD=postgres

# Email Configuration
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=seu_email@gmail.com
MAIL_PASSWORD=sua_senha_app
MAIL_DEFAULT_SENDER=seu_email@gmail.com

# Frontend URL
FRONTEND_URL=http://localhost:5173
```

### 1.4 Inicializar banco de dados (se usar PostgreSQL)

```bash
# Criar banco de dados PostgreSQL
psql -U postgres -c "CREATE DATABASE decidiunovos;"

# Inicializar estrutura
Na na pasta `backend/`, use o comando:

python database/init_postgresql.py

ou

python -m database.init_postgresql
```

### 1.5 Iniciar servidor backend

```bash
# Ainda na pasta backend
python app.py
```

O servidor rodará em: **http://localhost:5000**

---

## ⚛️ Setup Frontend (React + Vite)

### 2.1 Instalar dependências

**Abrir outro terminal na raiz do projeto:**

```bash
npm install
```

### 2.2 Configurar variáveis de ambiente

Crie/edite o arquivo `.env` na raiz do projeto:

```env
VITE_API_BASE_URL=http://localhost:5000/api
```

### 2.3 Iniciar servidor de desenvolvimento

```bash
npm run dev
```

O frontend rodará em: **http://localhost:5173**

---

## 🚀 Rodando o Projeto Completo

### Terminal 1 - Backend Python

```bash
cd backend
# Ativar ambiente virtual (se necessário)
# venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

python app.py
# Mensagem esperada: "Running on http://127.0.0.1:5000"
```

### Terminal 2 - Frontend React

```bash
npm run dev
# Mensagem esperada: "Local: http://localhost:5173"
```

### Acessar o aplicativo

Abra no navegador: **http://localhost:5173**

---

## 📂 Estrutura do Projeto

```
decidiunovos/
├── backend/                      # Flask API
│   ├── app.py                   # App principal
│   ├── app_old.py              # Versão anterior (backup)
│   ├── requirements.txt          # Dependências Python
│   ├── .env                      # Variáveis de ambiente
│   ├── config/
│   │   ├── flask_config.py      # Configuração Flask
│   │   └── email_config.py      # Configuração de email
│   ├── database/
│   │   ├── connection.py         # Conexão SQLite/PostgreSQL
│   │   ├── init_postgresql.py   # Script inicialização PG
│   │   └── municipios.py        # Dados de municípios
│   ├── routes/                   # Endpoints API
│   │   ├── auth.py              # Autenticação
│   │   ├── ambulatorial.py      # Módulo ambulatorial
│   │   ├── capacitacao.py       # Módulo capacitação
│   │   ├── distribuicao.py      # Módulo distribuição
│   │   ├── gestao.py            # Módulo gestão
│   │   └── util.py              # Rotas utilitárias
│   ├── services/
│   │   ├── auth_service.py      # Lógica de autenticação
│   │   ├── password_reset_service.py
│   │   └── audit_service.py     # Auditoria
│   └── utils/
│       ├── datetime.py
│       ├── encoding.py
│       └── responses.py         # Formatação de respostas
│
├── src/                          # React Frontend
│   ├── App.tsx                  # Componente raiz
│   ├── main.tsx                 # Entrada principal
│   ├── pages/                   # Páginas (rotas)
│   │   ├── Login.tsx
│   │   ├── ambulatorial/        # Módulo ambulatorial
│   │   ├── capacitacao/         # Módulo capacitação
│   │   ├── distribuicao/        # Módulo distribuição
│   │   └── gestao/              # Módulo gestão
│   ├── components/              # Componentes reutilizáveis
│   ├── contexts/                # Context API (Auth, Toast)
│   ├── hooks/                   # Custom hooks
│   ├── lib/                     # Utilitários
│   │   └── api.ts               # Cliente API
│   ├── services/                # Serviços frontend
│   └── utils/                   # Funções utilitárias
│
├── public/                       # Arquivos estáticos
├── package.json                  # Dependências Node
├── tsconfig.json                # Configuração TypeScript
├── vite.config.ts               # Configuração Vite
├── tailwind.config.js           # Configuração Tailwind
└── .env                         # Variáveis frontend
```

---

## 🔐 Configuração de Email (Opcional)

Para ativar recuperação de senha por email:

### Gmail
```env
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=seu_email@gmail.com
MAIL_PASSWORD=sua_senha_app  # Gerar em: https://myaccount.google.com/apppasswords
```

### Outlook
```env
MAIL_SERVER=smtp-mail.outlook.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=seu_email@outlook.com
MAIL_PASSWORD=sua_senha_outlook
```

---

## 🗄️ Migrando de SQLite para PostgreSQL

Se começou com SQLite e quer migrar:

```bash
cd backend
python database/migrate_sqlite_to_postgres.py
```

Depois ajuste o `.env` para usar PostgreSQL.

---

## 📊 Acessando os Módulos

Após login, acesse os módulos:

- **Ambulatorial:** Gestão de pacientes e consultas
- **Capacitação:** Agendamentos e treinamento
- **Distribuição:** Solicitações e autorização de insumos
- **Gestão:** Usuários, profissionais e auditoria

---

## 🛠️ Comandos Úteis

### Frontend

```bash
# Desenvolvimento
npm run dev

# Build para produção
npm run build

# Preview da build
npm run preview

# Verificar tipos TypeScript
npm run typecheck

# Linting
npm run lint
```

### Backend

```bash
# Dentro da pasta backend com venv ativo

# Iniciar servidor
python app.py

# Inicializar banco PostgreSQL
python database/init_postgresql.py

# Migrar dados SQLite → PostgreSQL
python database/migrate_sqlite_to_postgres.py
```

---

## 🐛 Troubleshooting

### Backend não conecta ao PostgreSQL

```bash
# Verificar se PostgreSQL está rodando
# Windows: Verificar Services
# Linux: sudo systemctl status postgresql
# Mac: brew services list | grep postgres

# Se não estiver instalado:
# Windows: Baixar em https://www.postgresql.org/download/windows/
# Mac: brew install postgresql
# Linux: sudo apt-get install postgresql
```

### Frontend não conecta ao backend

- Verifique se `.env` tem: `VITE_API_BASE_URL=http://localhost:5000/api`
- Certifique que backend está rodando em http://localhost:5000
- Verifique CORS no `backend/config/flask_config.py`

### Erro de módulo Python

```bash
# Reinstale as dependências
pip install --upgrade -r requirements.txt
```

### Porta já em uso

```bash
# Backend (mudar porta em app.py)
python app.py  # Alterar app.run(port=5000)

# Frontend (Vite avisa automaticamente de porta alternativa)
npm run dev
```

---

## 📝 Notas Importantes

- ✅ Use PostgreSQL para produção
- ✅ SQLite funciona bem para desenvolvimento local
- ✅ Sempre defina variáveis de email se quiser recuperação de senha
- ✅ Não commite o `.env` com credenciais reais no Git
- ✅ Frontend precisa estar na porta 5173 para CORS funcionar (ou configure em flask_config.py)

---

## 📞 Suporte

Para dúvidas sobre o setup, verifique:
- Documentação Flask: https://flask.palletsprojects.com/
- Documentação React: https://react.dev/
- Documentação Vite: https://vitejs.dev/
- Documentação PostgreSQL: https://www.postgresql.org/docs/

---

**Última atualização:** Maio 2026
