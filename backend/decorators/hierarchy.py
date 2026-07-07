"""Utilidades para hierarquia e validação de permissões de usuários."""


def get_cargo_hierarquia():
    """Retorna o mapa de hierarquia dos cargos."""
    return {
        'Administrador': 1,
        'Coordenador': 2,
        'Enfermeiro(a) Instrutor(a)': 3,
        'Médico(a) / Enfermeiro(a) Ambulatorial': 4,
        'Enfermeiro(a) Aluno(a)': 5,
        'Responsável por Insumos': 6,
        'Visitante': 7,
        'Recepcionista': 8
    }


def pode_gerenciar_usuario(usuario_autenticado_cargo, usuario_alvo_cargo):
    """
    Verifica se um usuário autenticado pode gerenciar outro usuário.
    
    Regra: Administrador pode gerenciar qualquer um.
    Outros usuários só podem gerenciar usuários de nível inferior (número maior na hierarquia).
    """
    # Administrador pode gerenciar qualquer usuário
    if usuario_autenticado_cargo == 'Administrador':
        return True

    hierarquia = get_cargo_hierarquia()
    nivel_autenticado = hierarquia.get(usuario_autenticado_cargo, 999)
    nivel_alvo = hierarquia.get(usuario_alvo_cargo, 999)

    # Só pode gerenciar usuários de nível inferior
    return nivel_autenticado < nivel_alvo
