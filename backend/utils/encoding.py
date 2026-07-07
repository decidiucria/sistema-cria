"""Utilidades para encoding e decoding em base64."""

import base64


def encode_base64_safe(data):
    """Codifica dados para base64 de forma segura."""
    try:
        if isinstance(data, str):
            return data
        if data is None:
            return None
        return base64.b64encode(data).decode('utf-8')
    except Exception as e:
        print(f"Erro ao codificar base64: {e}")
        return None


def decode_base64_safe(data):
    """Decodifica dados de base64 de forma segura."""
    try:
        if data is None:
            return None
        if isinstance(data, bytes):
            return data
        return base64.b64decode(data)
    except Exception as e:
        print(f"Erro ao decodificar base64: {e}")
        return None
