#!/usr/bin/env python3
"""
Script para listar usuários
Uso: python scripts/list_users.py
"""
import os
import sqlite3
import sys

def get_db_path():
    """Get database path from environment or default"""
    return os.environ.get('DATABASE_PATH', 'financas.db')

def list_users():
    """List all users"""
    db_path = get_db_path()
    if not os.path.exists(db_path):
        print(f"Erro: Banco de dados não encontrado: {db_path}")
        sys.exit(1)
    
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Get all users
        cursor.execute("""
            SELECT id, username, email, ativo, criado_em, ultimo_login
            FROM usuarios 
            ORDER BY id
        """)
        
        users = cursor.fetchall()
        
        if not users:
            print("Nenhum usuário encontrado.")
            return
        
        # Print header
        print("ID | Username | Email | Ativo | Criado em | Último login")
        print("-" * 80)
        
        # Print users
        for user in users:
            ativo = "Sim" if user['ativo'] else "Não"
            criado_em = user['criado_em'] or "N/A"
            ultimo_login = user['ultimo_login'] or "Nunca"
            print(f"{user['id']} | {user['username']} | {user['email']} | {ativo} | {criado_em} | {ultimo_login}")
        
    except Exception as e:
        print(f"Erro: {e}")
        sys.exit(1)
    finally:
        if 'conn' in locals():
            conn.close()

def main():
    list_users()

if __name__ == '__main__':
    main()
