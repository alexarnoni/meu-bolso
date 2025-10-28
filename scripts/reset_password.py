#!/usr/bin/env python3
"""
Script para resetar senha de usuário
Uso: python scripts/reset_password.py -u <username> [-p <new_password>]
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

def reset_password(username: str, new_password: str = None):
    """Reset password for a user"""
    if not new_password:
        new_password = getpass.getpass("Nova senha: ")
        confirm_password = getpass.getpass("Confirmar senha: ")
        if new_password != confirm_password:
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
        
        # Check if user exists
        cursor.execute("SELECT id FROM usuarios WHERE username = ?", (username,))
        user = cursor.fetchone()
        
        if not user:
            print(f"Erro: Usuário '{username}' não encontrado.")
            sys.exit(2)
        
        # Hash the new password
        password_hash = hash_password(new_password)
        
        # Update password
        cursor.execute("""
            UPDATE usuarios 
            SET password_hash = ?, salt = '' 
            WHERE username = ?
        """, (password_hash, username))
        
        conn.commit()
        print(f"[OK] Senha atualizada para '{username}'.")
        
    except Exception as e:
        print(f"Erro: {e}")
        sys.exit(1)
    finally:
        if 'conn' in locals():
            conn.close()

def main():
    parser = argparse.ArgumentParser(description='Reset user password')
    parser.add_argument('-u', '--username', required=True, help='Username')
    parser.add_argument('-p', '--password', help='New password (will prompt if not provided)')
    
    args = parser.parse_args()
    reset_password(args.username, args.password)

if __name__ == '__main__':
    main()
