# -*- coding: utf-8 -*-
import os
import psycopg2
import sqlite3
from psycopg2.extras import DictCursor
from flask import g, current_app

# Decisão do tipo de DB baseada na variável de ambiente DB_TYPE
DB_TYPE = os.environ.get('DB_TYPE', 'postgres').lower()

def get_db_type():
    """Retorna o tipo de banco de dados configurado."""
    return DB_TYPE

def get_db():
    """
    Conecta ao banco de dados configurado (PostgreSQL ou SQLite).
    A conexão é armazenada em 'g' para reutilização na mesma requisição.
    """
    if 'db' not in g:
        try:
            if DB_TYPE == 'sqlite':
                # Conexão com SQLite
                db_path = 'financas.db'
                conn = sqlite3.connect(db_path, detect_types=sqlite3.PARSE_DECLTYPES)
                conn.row_factory = sqlite3.Row
                g.db = conn
            else:
                # Conexão com PostgreSQL
                database_url = os.environ.get('DATABASE_URL')
                if not database_url:
                    current_app.logger.error("DB_TYPE é 'postgres', mas 'DATABASE_URL' não está definida!")
                    raise ValueError("DATABASE_URL não definida para conexão PostgreSQL.")
                g.db = psycopg2.connect(database_url, cursor_factory=DictCursor)

        except Exception as e:
            current_app.logger.error(f"Erro CRÍTICO ao conectar ao banco de dados ({DB_TYPE}): {e}")
            raise

    return g.db

def close_db(e=None):
    """Fecha a conexão com o banco de dados, se existir."""
    db = g.pop('db', None)
    if db is not None:
        try:
            db.close()
        except Exception as e:
            current_app.logger.error(f"Erro ao fechar conexão DB: {e}")

def init_app(app):
    """Registra funções de gerenciamento do banco com a aplicação Flask."""
    app.teardown_appcontext(close_db)
