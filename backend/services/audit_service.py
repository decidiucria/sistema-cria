"""Serviço de auditoria - Registra ações dos usuários."""

from database import get_db
from utils import agora_brasilia


def inserir_log(usuario_id, acao, descricao, cargo_usuario=None, modulo=None, tabela_afetada=None, registro_id=None):
    """Insere registro de auditoria com horário de Brasília."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO logs_auditoria (usuario_id, cargo_usuario, acao, modulo, tabela_afetada, registro_id, descricao, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (usuario_id, cargo_usuario, acao, modulo, tabela_afetada, registro_id, descricao, agora_brasilia()))
    conn.commit()
    conn.close()


def verificar_e_marcar_capacitacao(aluna_id):
    """Marca capacitada_em na enfermeira aluna quando ela atingir 10 fichas (apenas uma vez)."""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute(
        'SELECT COUNT(*) as count FROM fichas_atendimento_pdf WHERE enfermeira_aluna_id = ?',
        (aluna_id,)
    )
    total = cursor.fetchone()['count']
    
    if total >= 10:
        cursor.execute(
            'SELECT capacitada_em FROM enfermeiras_alunas WHERE id = ?',
            (aluna_id,)
        )
        row = cursor.fetchone()
        if row and row['capacitada_em'] is None:
            cursor.execute(
                'UPDATE enfermeiras_alunas SET capacitada_em = ? WHERE id = ?',
                (agora_brasilia(), aluna_id)
            )
            conn.commit()
    
    conn.close()
