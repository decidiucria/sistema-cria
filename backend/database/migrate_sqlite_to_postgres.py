"""Migração de dados do banco SQLite para PostgreSQL."""

import os
import sqlite3
import psycopg2
from psycopg2 import sql
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, '.env'))
os.environ.setdefault('DB_TYPE', 'postgresql')

from database.init_postgresql import init_postgresql_db

SQLITE_PATH = os.path.join(BASE_DIR, 'database.db')
POSTGRES_HOST = os.getenv('DB_HOST', 'localhost')
POSTGRES_PORT = int(os.getenv('DB_PORT', 5432))
POSTGRES_DB = os.getenv('DB_NAME', 'decidiunovos')
POSTGRES_USER = os.getenv('DB_USER', 'postgres')
POSTGRES_PASSWORD = os.getenv('DB_PASSWORD', '')

TABLES = [
    'municipios',
    'usuarios',
    'pacientes',
    'dados_ginecologicos',
    'consultas',
    'enfermeiras_instrutoras',
    'enfermeiras_alunas',
    'pacientes_capacitacao',
    'dados_ginecologicos_capacitacao',
    'consultas_capacitacao',
    'insercoes_diu',
    'fichas_atendimento_pdf',
    'pacientes_ambulatorial',
    'dados_ginecologicos_obstetricos',
    'consultas_ambulatorial',
    'enfermeiras_instrutoras_ambulatorial',
    'agendamentos_municipios',
    'notificacoes',
    'solicitacoes_insumos',
    'responsaveis_municipios',
    'logs_auditoria'
]


def connect_sqlite():
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def connect_postgres(dbname=None):
    return psycopg2.connect(
        host=POSTGRES_HOST,
        port=POSTGRES_PORT,
        database=dbname or POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        connect_timeout=10
    )


def ensure_postgres_database():
    try:
        return connect_postgres()
    except psycopg2.OperationalError as exc:
        message = str(exc)
        if 'does not exist' not in message.lower():
            raise

        print(f"Banco de dados '{POSTGRES_DB}' não encontrado. Criando...")
        admin_conn = psycopg2.connect(
            host=POSTGRES_HOST,
            port=POSTGRES_PORT,
            database='postgres',
            user=POSTGRES_USER,
            password=POSTGRES_PASSWORD,
            connect_timeout=10
        )
        admin_conn.autocommit = True
        admin_cursor = admin_conn.cursor()
        admin_cursor.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(POSTGRES_DB)))
        admin_cursor.close()
        admin_conn.close()
        print(f"Banco de dados '{POSTGRES_DB}' criado com sucesso.")
        return connect_postgres()


def copy_table(sqlite_cursor, pg_cursor, table_name):
    sqlite_cursor.execute(f'SELECT * FROM {table_name}')
    rows = sqlite_cursor.fetchall()
    if not rows:
        return

    columns = [column[0] for column in sqlite_cursor.description]
    insert_query = sql.SQL('INSERT INTO {} ({}) VALUES ({})').format(
        sql.Identifier(table_name),
        sql.SQL(', ').join(sql.Identifier(column) for column in columns),
        sql.SQL(', ').join(sql.Placeholder() for _ in columns)
    )

    values = [tuple(row[column] for column in columns) for row in rows]
    pg_cursor.executemany(insert_query, values)


def update_sequences(pg_cursor):
    for table_name in TABLES:
        pg_cursor.execute(
            sql.SQL("SELECT setval(pg_get_serial_sequence(%s, 'id'), COALESCE(MAX(id), 0), true) FROM {}")
                .format(sql.Identifier(table_name)),
            [table_name]
        )


def main():
    print('Iniciando migração do SQLite para PostgreSQL...')
    sqlite_conn = connect_sqlite()
    pg_conn = ensure_postgres_database()

    try:
        init_postgresql_db()

        pg_cursor = pg_conn.cursor()
        sqlite_cursor = sqlite_conn.cursor()

        pg_cursor.execute("SET session_replication_role = 'replica'")

        for table_name in TABLES:
            print(f"Migrando tabela: {table_name}")
            copy_table(sqlite_cursor, pg_cursor, table_name)

        pg_cursor.execute("SET session_replication_role = 'origin'")
        update_sequences(pg_cursor)
        pg_conn.commit()

        print('Migração concluída com sucesso.')
        print('Verifique o PostgreSQL e execute o backend com DB_TYPE=postgresql.')
    finally:
        sqlite_conn.close()
        pg_conn.close()


if __name__ == '__main__':
    main()
