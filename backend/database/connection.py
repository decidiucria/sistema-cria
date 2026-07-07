"""Módulo de conexão com banco de dados - Suporta SQLite e PostgreSQL."""

import os
import sqlite3
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, '.env'))

DB_TYPE = os.getenv('DB_TYPE')

if not DB_TYPE:
    raise Exception("DB_TYPE não definido no .env")

# Configurações SQLite
SQLITE_PATH = os.path.join(BASE_DIR, 'database.db')

# Configurações PostgreSQL
POSTGRES_HOST = os.getenv('DB_HOST', 'localhost')
POSTGRES_PORT = int(os.getenv('DB_PORT', 5432))
POSTGRES_DB = os.getenv('DB_NAME', 'decidiunovos')
POSTGRES_USER = os.getenv('DB_USER', 'postgres')
POSTGRES_PASSWORD = os.getenv('DB_PASSWORD', '')

if DB_TYPE == 'postgresql':
    sqlite3.Error = psycopg2.Error
    sqlite3.IntegrityError = psycopg2.IntegrityError
    sqlite3.OperationalError = psycopg2.OperationalError
    sqlite3.DatabaseError = psycopg2.DatabaseError
    sqlite3.ProgrammingError = psycopg2.ProgrammingError


def _translate_query(query: str) -> str:
    """Converte placeholders SQLite (?) para PostgreSQL (%s) quando necessário.
    Também escapa % dentro de strings literais para %% para evitar conflitos com psycopg2."""
    if DB_TYPE != 'postgresql' or '?' not in query:
        return query

    translated = []
    in_single_quote = False
    in_double_quote = False
    escape_next = False

    for char in query:
        if char == '\\' and not escape_next:
            escape_next = True
            translated.append(char)
            continue

        if char == "'" and not in_double_quote and not escape_next:
            in_single_quote = not in_single_quote
        elif char == '"' and not in_single_quote and not escape_next:
            in_double_quote = not in_double_quote

        if char == '?' and not in_single_quote and not in_double_quote:
            translated.append('%s')
        elif char == '%' and in_single_quote and not escape_next:
            # Escapar % dentro de strings literais (LIKE, etc)
            translated.append('%%')
        else:
            translated.append(char)

        escape_next = False

    return ''.join(translated)


class PostgreSQLCursor:
    """Cursor PostgreSQL com tradução de placeholders e comportamento compatível."""

    def __init__(self, cursor):
        self._cursor = cursor
        self.lastrowid = None
        self._pending_row = None

    def execute(self, query, params=None):
        query = _translate_query(query)
        self.lastrowid = None
        self._pending_row = None
        result = self._cursor.execute(query) if params is None else self._cursor.execute(query, params)

        normalized = query.strip().upper()
        if normalized.startswith('INSERT') and 'RETURNING' in normalized:
            row = self._cursor.fetchone()
            if row is not None:
                self._pending_row = row
                self.lastrowid = self._extract_lastrowid(row)

        return result

    def executemany(self, query, seq_of_params):
        query = _translate_query(query)
        return self._cursor.executemany(query, seq_of_params)

    def fetchone(self):
        if self._pending_row is not None:
            row = self._pending_row
            self._pending_row = None
            return row
        return self._cursor.fetchone()

    def fetchall(self):
        if self._pending_row is not None:
            rows = [self._pending_row] + self._cursor.fetchall()
            self._pending_row = None
            return rows
        return self._cursor.fetchall()

    def _extract_lastrowid(self, row):
        if isinstance(row, dict):
            return next(iter(row.values()))
        if isinstance(row, (list, tuple)):
            return row[0]
        return row

    def __getattr__(self, name):
        return getattr(self._cursor, name)


class PostgreSQLConnection:
    """Wrapper para conexão PostgreSQL que simula o comportamento do sqlite3.Row."""

    def __init__(self, connection):
        self.connection = connection
        self.cursor_obj = None

    def cursor(self):
        """Retorna um cursor com row_factory compatível."""
        self.cursor_obj = PostgreSQLCursor(self.connection.cursor(cursor_factory=RealDictCursor))
        return self.cursor_obj

    def commit(self):
        return self.connection.commit()

    def rollback(self):
        return self.connection.rollback()

    def close(self):
        if self.cursor_obj:
            try:
                self.cursor_obj.close()
            except Exception:
                pass
        return self.connection.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


def get_db():
    """Retorna uma conexão com o banco de dados."""

    if DB_TYPE == 'postgresql':
        try:
            conn = psycopg2.connect(
                host=POSTGRES_HOST,
                port=POSTGRES_PORT,
                database=POSTGRES_DB,
                user=POSTGRES_USER,
                password=POSTGRES_PASSWORD,
                connect_timeout=10
            )
            return PostgreSQLConnection(conn)
        except psycopg2.OperationalError as e:
            print(f"Erro ao conectar ao PostgreSQL: {e}")
            raise
    else:
        # SQLite padrão
        conn = sqlite3.connect(SQLITE_PATH, timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn


def get_usuario_by_id(usuario_id):
    """Recupera um usuário pelo ID."""
    conn = get_db()
    cursor = conn.cursor()
    
    if DB_TYPE == 'postgresql':
        cursor.execute('SELECT * FROM usuarios WHERE id = %s', (usuario_id,))
    else:
        cursor.execute('SELECT * FROM usuarios WHERE id = ?', (usuario_id,))
    
    usuario = cursor.fetchone()
    conn.close()
    
    if usuario:
        if DB_TYPE == 'postgresql':
            return dict(usuario)
        else:
            return dict(usuario)
    return None


def validar_senha_provisoria(usuario, senha):
    """Valida se a senha provisória fornecida está correta."""
    import hashlib
    from datetime import datetime
    
    if not usuario.get('temporary_password_hash'):
        return False

    if usuario.get('temporary_password_used') == 1:
        return False

    if usuario.get('temporary_password_expires_at'):
        expires_at = usuario['temporary_password_expires_at']
        if isinstance(expires_at, str):
            expira_em = datetime.fromisoformat(expires_at.replace('Z', '+00:00'))
        else:
            expira_em = expires_at
        if datetime.now(expira_em.tzinfo if hasattr(expira_em, 'tzinfo') else None) >= expira_em:
            return False

    senha_hash = hashlib.sha256(senha.encode()).hexdigest()
    return senha_hash == usuario['temporary_password_hash']
