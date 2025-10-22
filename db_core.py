# -*- coding: utf-8 -*-
import os
import psycopg2
from psycopg2.extras import DictCursor # Para retornar resultados como dicionários
from flask import g, current_app

DATABASE_URL = os.environ.get('DATABASE_URL') # Lê a string de conexão do ambiente

def get_db():
    """
    Conecta ao banco de dados PostgreSQL configurado.
    A conexão é armazenada em 'g' para reutilização na mesma requisição.
    """
    if 'db' not in g:
        if not DATABASE_URL:
            # Lança um erro se a variável de ambiente não estiver configurada
            # Em produção, isso deve ser configurado no Cloud Run
            current_app.logger.error("A variável de ambiente 'DATABASE_URL' não está definida!")
            raise ValueError("A variável de ambiente 'DATABASE_URL' não está definida!")
        try:
            # Tenta conectar usando a URL lida do ambiente
            # current_app.logger.info(f"Tentando conectar ao PostgreSQL usando: {DATABASE_URL[:DATABASE_URL.find('@')] + '@...'}") # Log sem a senha
            # Usar DictCursor para que as linhas retornadas se comportem como dicionários
            g.db = psycopg2.connect(DATABASE_URL, cursor_factory=DictCursor)
            # current_app.logger.info("Conexão com PostgreSQL estabelecida.")
        except psycopg2.OperationalError as e:
            current_app.logger.error(f"Erro CRÍTICO ao conectar ao PostgreSQL: {e}")
            # Em um app real, poderia tentar reconectar ou retornar um erro 500
            raise # Re-lança o erro para indicar falha na conexão
        except Exception as e:
             current_app.logger.error(f"Erro inesperado ao conectar ao DB: {e}")
             raise
    return g.db

def close_db(e=None):
    """Fecha a conexão com o banco de dados, se existir."""
    db = g.pop('db', None)
    if db is not None:
        try:
            db.close()
            # current_app.logger.info("Conexão com PostgreSQL fechada.")
        except Exception as e:
             current_app.logger.error(f"Erro ao fechar conexão DB: {e}")


def init_app(app):
    """Registra funções de gerenciamento do banco com a aplicação Flask."""
    # Garante que close_db seja chamado ao final de cada requisição
    app.teardown_appcontext(close_db)
    # Aqui você poderia adicionar comandos CLI para gerenciar o DB, como 'flask init-db'
    # Ex: app.cli.add_command(init_db_command)
