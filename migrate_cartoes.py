#!/usr/bin/env python3
"""
Migração: Adicionar suporte a Cartões de Crédito
Adiciona campos: tipo_conta, limite_total, dia_fechamento, dia_vencimento
"""
import sqlite3
import shutil
from datetime import datetime

DB_FILE = 'financas.db'

def migrate():
    print("=" * 60)
    print("MIGRACAO: Sistema de Cartoes de Credito")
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
        # Verificar se colunas já existem
        cursor.execute("PRAGMA table_info(contas)")
        cols = [row[1] for row in cursor.fetchall()]
        
        # Adicionar tipo_conta
        if 'tipo_conta' not in cols:
            cursor.execute('ALTER TABLE contas ADD COLUMN tipo_conta TEXT DEFAULT "corrente"')
            print("OK - Coluna tipo_conta adicionada")
        else:
            print("AVISO - Coluna tipo_conta ja existe")
        
        # Adicionar limite_total
        if 'limite_total' not in cols:
            cursor.execute('ALTER TABLE contas ADD COLUMN limite_total REAL DEFAULT 0.0')
            print("OK - Coluna limite_total adicionada")
        else:
            print("AVISO - Coluna limite_total ja existe")
        
        # Adicionar dia_fechamento
        if 'dia_fechamento' not in cols:
            cursor.execute('ALTER TABLE contas ADD COLUMN dia_fechamento INTEGER DEFAULT 10')
            print("OK - Coluna dia_fechamento adicionada")
        else:
            print("AVISO - Coluna dia_fechamento ja existe")
        
        # Adicionar dia_vencimento
        if 'dia_vencimento' not in cols:
            cursor.execute('ALTER TABLE contas ADD COLUMN dia_vencimento INTEGER DEFAULT 15')
            print("OK - Coluna dia_vencimento adicionada")
        else:
            print("AVISO - Coluna dia_vencimento ja existe")
        
        print()
        
        # Garantir que contas existentes sejam do tipo "corrente"
        cursor.execute('UPDATE contas SET tipo_conta = "corrente" WHERE tipo_conta IS NULL')
        print("OK - Contas existentes marcadas como 'corrente'")
        print()
        
        # Listar contas
        cursor.execute("SELECT id, nome, tipo_conta, saldo_atual, limite_total FROM contas")
        contas = cursor.fetchall()
        print(f"Total: {len(contas)} conta(s) no sistema:")
        for conta in contas:
            tipo = "Corrente" if conta[2] == "corrente" else "Cartao"
            if conta[2] == "corrente":
                print(f"   {tipo} - {conta[1]}: R$ {conta[3]:.2f}")
            else:
                print(f"   {tipo} - {conta[1]}: Limite R$ {conta[4]:.2f}")
        print()
        
        conn.commit()
        
        print("=" * 60)
        print("MIGRACAO CONCLUIDA COM SUCESSO!")
        print("=" * 60)
        print()
        print("OK - Sistema pronto para cartoes de credito")
        print("OK - Contas existentes continuam funcionando")
        print(f"Backup salvo em: {backup_file}")
        print()
        
    except Exception as e:
        print(f"ERRO: {e}")
        print()
        print(f"Restaure o backup se necessario:")
        print(f"   cp {backup_file} {DB_FILE}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()
