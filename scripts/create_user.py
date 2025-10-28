#!/usr/bin/env python3
"""
Script para criar novo usuário
Uso: python scripts/create_user.py -u <username> -e <email> [-p <password>] [--role <role>]
"""
import argparse
import getpass
import os
import sqlite3
import sys
from pathlib import Path

# Try to import project's password hashing
try:
    from utils.security import hash_password
except ImportError:
    try:
        from security import hash_password
    except ImportError:
        # Fallback implementation
        def hash_password(pw: str) -> str:
            import secrets
            import hashlib
            s = secrets.token_hex(16)
            d = hashlib.sha256((pw + s).encode()).hexdigest()
            return f"{s}:{d}"

def get_db_path():
    """Get database path from environment or default"""
    return os.environ.get('DATABASE_PATH', 'financas.db')

def create_user(username: str, email: str, password: str = None):
    """Create a new user"""
    if not password:
        password = getpass.getpass("Senha: ")
        confirm_password = getpass.getpass("Confirmar senha: ")
        if password != confirm_password:
            print("Erro: Senhas não conferem.")
            sys.exit(1)
    
    db_path = get_db_path()
    if not os.path.exists(db_path):
        print(f"Erro: Banco de dados não encontrado: {db_path}")
        sys.exit(1)
    
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Check if user already exists
        cursor.execute("SELECT id FROM usuarios WHERE username = ?", (username,))
        if cursor.fetchone():
            print(f"Erro: Usuário '{username}' já existe.")
            sys.exit(2)
        
        # Hash the password
        password_hash = hash_password(password)
        
        # Insert new user
        cursor.execute("""
            INSERT INTO usuarios (username, email, password_hash, salt, ativo)
            VALUES (?, ?, ?, '', 1)
        """, (username, email, password_hash))
        
        conn.commit()
        print(f"[OK] Usuário criado: {username}")
        
    except Exception as e:
        print(f"Erro: {e}")
        sys.exit(1)
    finally:
        if 'conn' in locals():
            conn.close()

def main():
    parser = argparse.ArgumentParser(description='Create new user')
    parser.add_argument('-u', '--username', required=True, help='Username')
    parser.add_argument('-e', '--email', required=True, help='Email')
    parser.add_argument('-p', '--password', help='Password (will prompt if not provided)')
    args = parser.parse_args()
    create_user(args.username, args.email, args.password)

if __name__ == '__main__':
    main()
