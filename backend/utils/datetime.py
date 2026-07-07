"""Utilidades para manipulação de data e hora com fuso horário de Brasília."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

_TZ_BRASILIA = ZoneInfo('America/Sao_Paulo')


def agora_brasilia() -> str:
    """Retorna o datetime atual no fuso de Brasília como string ISO 8601."""
    return datetime.now(_TZ_BRASILIA).strftime('%Y-%m-%d %H:%M:%S')


def verificar_expiracao_senha(usuario):
    """Verifica se a senha do usuário expirou (após 90 dias)."""
    if not usuario.get('password_last_changed_at'):
        return True

    last_changed_at = usuario['password_last_changed_at']
    if isinstance(last_changed_at, datetime):
        last_changed = last_changed_at
    elif isinstance(last_changed_at, str):
        if last_changed_at.endswith('Z'):
            last_changed_at = last_changed_at.replace('Z', '+00:00')
        last_changed = datetime.fromisoformat(last_changed_at)
    else:
        raise TypeError('Formato de data inválido para password_last_changed_at')

    agora = datetime.now(last_changed.tzinfo) if last_changed.tzinfo else datetime.now()
    expira_em = last_changed + timedelta(days=90)

    return agora >= expira_em


def gerar_senha_provisoria():
    """Gera uma senha provisória de 12 caracteres alpanuméricos."""
    import random
    import string
    caracteres = string.ascii_letters + string.digits + "!@#$%"
    return ''.join(random.choice(caracteres) for _ in range(12))
