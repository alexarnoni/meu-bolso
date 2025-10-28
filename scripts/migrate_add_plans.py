"""
Migração: Adiciona sistema de planos aos usuários
"""
import sqlite3
import sys
import os
from datetime import datetime, timedelta

# Adicionar o diretório raiz ao path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.database import DATABASE_PATH

def migrate():
    """Adiciona colunas de planos à tabela usuarios"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    print("🚀 Iniciando migração: Sistema de Planos")
    
    try:
        # Verificar se as colunas já existem
        cursor.execute("PRAGMA table_info(usuarios)")
        columns = [col[1] for col in cursor.fetchall()]
        
        if 'plan' not in columns:
            print("  ➕ Adicionando coluna 'plan'...")
            cursor.execute("ALTER TABLE usuarios ADD COLUMN plan TEXT DEFAULT 'free'")
            print("  ✅ Coluna 'plan' adicionada")
        else:
            print("  ⏭️  Coluna 'plan' já existe")
        
        if 'plan_expires_at' not in columns:
            print("  ➕ Adicionando coluna 'plan_expires_at'...")
            cursor.execute("ALTER TABLE usuarios ADD COLUMN plan_expires_at TIMESTAMP")
            print("  ✅ Coluna 'plan_expires_at' adicionada")
        else:
            print("  ⏭️  Coluna 'plan_expires_at' já existe")
        
        # Atualizar usuário admin para ter plano PRO permanente
        cursor.execute("UPDATE usuarios SET plan = 'pro' WHERE username = 'admin'")
        print("  👑 Usuário 'admin' atualizado para plano PRO")
        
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
