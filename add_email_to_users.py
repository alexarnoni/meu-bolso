#!/usr/bin/env python3
"""
Migração: Adicionar campo email na tabela usuarios
SEGURO: Permite NULL para usuários existentes
"""
import sqlite3
from contextlib import contextmanager

@contextmanager
def get_db():
    conn = sqlite3.connect('financas.db')
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def migrate():
    print("=" * 60)
    print("MIGRACAO: Adicionando campo email")
    print("=" * 60)
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Verificar se coluna já existe
        cursor.execute("PRAGMA table_info(usuarios)")
        cols = [row[1] for row in cursor.fetchall()]
        
        if 'email' in cols:
            print("AVISO - Coluna email ja existe - nada a fazer")
            return
        
        # Adicionar coluna email (permite NULL)
        try:
            cursor.execute('ALTER TABLE usuarios ADD COLUMN email TEXT')
            print("OK - Coluna email adicionada com sucesso")
        except sqlite3.OperationalError as e:
            print(f"ERRO: {e}")
            return
        
        # Verificar quantos usuários existem
        cursor.execute("SELECT COUNT(*) FROM usuarios")
        total = cursor.fetchone()[0]
        print(f"INFO - {total} usuario(s) existente(s) - email sera NULL (opcional)")
        
        # Listar usuários sem email
        cursor.execute("SELECT username FROM usuarios")
        users = [row[0] for row in cursor.fetchall()]
        print("\nUsuarios que precisarao cadastrar email:")
        for user in users:
            print(f"   • {user}")
    
    print("\nOK - Migracao concluida com sucesso!")
    print("=" * 60)

if __name__ == "__main__":
    migrate()
