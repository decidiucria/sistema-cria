#!/bin/bash
# ============================================================================
# SCRIPT DE VALIDAÇÃO RÁPIDA - Refatoração Backend
# ============================================================================
# Este script valida rapidamente se a refatoração foi bem-sucedida
#
# Uso: bash validate.sh
# ============================================================================

echo "🔍 VALIDANDO REFATORAÇÃO DO BACKEND"
echo "===================================="
echo ""

# Cores para output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Contadores
PASS=0
FAIL=0

# Função para verificar arquivo
check_file() {
    if [ -f "$1" ]; then
        echo -e "${GREEN}✓${NC} $1"
        ((PASS++))
    else
        echo -e "${RED}✗${NC} $1 - NÃO ENCONTRADO"
        ((FAIL++))
    fi
}

# Função para verificar diretório
check_dir() {
    if [ -d "$1" ]; then
        echo -e "${GREEN}✓${NC} $1/"
        ((PASS++))
    else
        echo -e "${RED}✗${NC} $1/ - NÃO ENCONTRADO"
        ((FAIL++))
    fi
}

echo "📁 VERIFICANDO ESTRUTURA DE DIRETÓRIOS"
echo "────────────────────────────────────────"
check_dir "config"
check_dir "database"
check_dir "decorators"
check_dir "utils"
check_dir "services"
check_dir "routes"
echo ""

echo "📄 VERIFICANDO ARQUIVOS CONFIG"
echo "────────────────────────────────────────"
check_file "config/__init__.py"
check_file "config/flask_config.py"
echo ""

echo "📄 VERIFICANDO ARQUIVOS DATABASE"
echo "────────────────────────────────────────"
check_file "database/__init__.py"
check_file "database/connection.py"
check_file "database/init.py"
check_file "database/municipios.py"
echo ""

echo "📄 VERIFICANDO ARQUIVOS DECORATORS"
echo "────────────────────────────────────────"
check_file "decorators/__init__.py"
check_file "decorators/auth.py"
check_file "decorators/hierarchy.py"
echo ""

echo "📄 VERIFICANDO ARQUIVOS UTILS"
echo "────────────────────────────────────────"
check_file "utils/__init__.py"
check_file "utils/datetime.py"
check_file "utils/encoding.py"
check_file "utils/responses.py"
echo ""

echo "📄 VERIFICANDO ARQUIVOS SERVICES"
echo "────────────────────────────────────────"
check_file "services/__init__.py"
check_file "services/auth_service.py"
check_file "services/audit_service.py"
echo ""

echo "📄 VERIFICANDO ARQUIVOS ROUTES"
echo "────────────────────────────────────────"
check_file "routes/__init__.py"
check_file "routes/auth.py"
check_file "routes/util.py"
check_file "routes/municipios.py"
check_file "routes/gestao.py"
check_file "routes/ambulatorial.py"
check_file "routes/capacitacao.py"
check_file "routes/distribuicao.py"
echo ""

echo "📄 VERIFICANDO ARQUIVO PRINCIPAL"
echo "────────────────────────────────────────"
check_file "app_new.py"
check_file "requirements.txt"
echo ""

echo "📚 VERIFICANDO DOCUMENTAÇÃO"
echo "────────────────────────────────────────"
check_file "ESTRUTURA_MODULAR.md"
check_file "GUIA_MIGRACAO.md"
check_file "CHECKLIST_VALIDACAO.md"
check_file "RESUMO_EXECUTIVO.md"
echo ""

# Resumo
echo "════════════════════════════════════════"
echo "RESULTADO DA VALIDAÇÃO"
echo "════════════════════════════════════════"
TOTAL=$((PASS + FAIL))
echo -e "✓ Passou:  ${GREEN}${PASS}${NC}"
echo -e "✗ Falhou:  ${RED}${FAIL}${NC}"
echo -e "Total:     ${TOTAL}"
echo ""

if [ $FAIL -eq 0 ]; then
    echo -e "${GREEN}🎉 REFATORAÇÃO VALIDADA COM SUCESSO!${NC}"
    echo ""
    echo "Próximos passos:"
    echo "1. cd backend"
    echo "2. python app_new.py"
    echo "3. curl http://localhost:5000/api/health"
    echo ""
    echo "Para migrar:"
    echo "1. mv app.py app_old.py"
    echo "2. mv app_new.py app.py"
    exit 0
else
    echo -e "${RED}❌ VALIDAÇÃO FALHOU!${NC}"
    echo "Verifique os arquivos faltantes acima"
    exit 1
fi
