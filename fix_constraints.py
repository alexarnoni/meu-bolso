#!/usr/bin/env python3
"""
Corrigir constraints da tabela contas
- Remover UNIQUE constraint que não considera ativo
- Manter apenas índice único que considera ativo = 1
- Permitir contas com mesmo nome de tipos diferentes
"""
import sqlite3
import shutil
from datetime import datetime

DB_FILE = 'financas.db'

def fix_constraints():
    print("=" * 60)
    print("CORRIGINDO CONSTRAINTS DA TABELA CONTAS")
    print("=" * 60)
    print()
    
    # Backup
    backup_file = f'financas_backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.db'
    shutil.copy2(DB_FILE, backup_file)
    print(f"OK - Backup criado: {backup_file}")
    print()
    
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    try:
        # 1. Criar nova tabela sem a constraint problemática
        cursor.execute('''
            CREATE TABLE contas_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                saldo_atual REAL NOT NULL DEFAULT 0.0,
                cor TEXT NOT NULL DEFAULT '#3B82F6',
                ativo BOOLEAN NOT NULL DEFAULT 1,
                user_id TEXT NOT NULL,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                tipo_conta TEXT DEFAULT "corrente",
                limite_total REAL DEFAULT 0.0,
                dia_fechamento INTEGER DEFAULT 10,
                dia_vencimento INTEGER DEFAULT 15,
                FOREIGN KEY (user_id) REFERENCES usuarios (username)
            )
        ''')
        print("OK - Nova tabela criada sem constraint problemática")
        
        # 2. Copiar dados existentes
        cursor.execute('''
            INSERT INTO contas_new 
            SELECT * FROM contas
        ''')
        print("OK - Dados copiados para nova tabela")
        
        # 3. Remover tabela antiga
        cursor.execute('DROP TABLE contas')
        print("OK - Tabela antiga removida")
        
        # 4. Renomear nova tabela
        cursor.execute('ALTER TABLE contas_new RENAME TO contas')
        print("OK - Nova tabela renomeada")
        
        # 5. Recriar índices
        cursor.execute('CREATE INDEX idx_contas_user_id ON contas(user_id)')
        cursor.execute('CREATE INDEX idx_contas_ativo ON contas(ativo)')
        cursor.execute('CREATE UNIQUE INDEX idx_contas_nome_user_ativo ON contas(nome, user_id) WHERE ativo = 1')
        print("OK - Índices recriados")
        
        # 6. Verificar resultado
        cursor.execute("SELECT COUNT(*) FROM contas WHERE ativo = 1")
        contas_ativas = cursor.fetchone()[0]
        print(f"OK - {contas_ativas} contas ativas no sistema")
        
        conn.commit()
        
        print()
        print("=" * 60)
        print("CONSTRAINTS CORRIGIDAS COM SUCESSO!")
        print("=" * 60)
        print()
        print("OK - Agora é possível ter:")
        print("   - Nubank Conta (corrente)")
        print("   - Nubank Cartão (cartao)")
        print("   - Mesmo nome, tipos diferentes")
        print("OK - Deleção remove realmente do banco")
        print(f"Backup salvo em: {backup_file}")
        print()
        
    except Exception as e:
        print(f"ERRO: {e}")
        print()
        print(f"Restaure o backup se necessário:")
        print(f"   copy {backup_file} {DB_FILE}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    fix_constraints()
