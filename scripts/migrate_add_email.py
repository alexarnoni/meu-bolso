"""
Migração: Adiciona campo email aos usuários
"""
import sqlite3
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.database import DATABASE_PATH

def migrate():
    """Adiciona coluna email à tabela usuarios"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    print("🚀 Iniciando migração: Adicionar campo email")
    
    try:
        # Verificar se a coluna já existe
        cursor.execute("PRAGMA table_info(usuarios)")
        columns = [col[1] for col in cursor.fetchall()]
        
        if 'email' not in columns:
            print("  ➕ Adicionando coluna 'email'...")
            cursor.execute("ALTER TABLE usuarios ADD COLUMN email TEXT")
            print("  ✅ Coluna 'email' adicionada")
            
            # Atualizar usuário admin com email padrão
            cursor.execute("UPDATE usuarios SET email = 'admin@meubolso.local' WHERE username = 'admin'")
            print("  📧 Email padrão definido para admin")
        else:
            print("  ⏭️  Coluna 'email' já existe")
        
        conn.commit()
        print("\n✅ Migração concluída com sucesso!")
        
    except Exception as e:
        conn.rollback()
        print(f"\n❌ Erro na migração: {e}")
        raise
    finally:
        conn.close()

if __name__ == '__main__':
    migrate()
