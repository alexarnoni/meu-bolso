#!/usr/bin/env python3
"""
Popular categorias e contas padrão para usuários antigos
Este script deve ser executado UMA VEZ para corrigir usuários que foram
criados antes da implementação de criar_dados_padrao_usuario()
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

def criar_dados_padrao_usuario(username, conn):
    """Cria categorias e contas padrão para um usuário"""
    cursor = conn.cursor()
    
    # Categorias padrão
    categorias_padrao = [
        'PIX',
        'Parcelamento', 
        'Serviço',
        'Variável',
        'Receita',
        'Imprevisto',
        'Alimentação',
        'Transporte',
        'Moradia',
        'Lazer',
        'Saúde',
        'Educação'
    ]
    
    categorias_criadas = 0
    for categoria in categorias_padrao:
        try:
            cursor.execute('''
                INSERT INTO categorias (nome, user_id) 
                VALUES (?, ?)
            ''', (categoria, username))
            categorias_criadas += 1
        except sqlite3.IntegrityError:
            # Já existe, tudo bem
            pass
    
    # Contas padrão (só se não tiver nenhuma)
    cursor.execute('SELECT COUNT(*) FROM contas WHERE user_id = ? AND ativo = 1', (username,))
    if cursor.fetchone()[0] == 0:
        contas_padrao = [
            ('Santander', 0.0, '#EC0000'),
            ('Nubank', 0.0, '#8A05BE'),
            ('Mercado Pago', 0.0, '#00B1EA'),
            ('Inter', 0.0, '#FF8C00')
        ]
        
        contas_criadas = 0
        for nome, saldo, cor in contas_padrao:
            try:
                cursor.execute('''
                    INSERT INTO contas (nome, saldo_atual, cor, user_id) 
                    VALUES (?, ?, ?, ?)
                ''', (nome, saldo, cor, username))
                contas_criadas += 1
            except sqlite3.IntegrityError:
                pass
    else:
        contas_criadas = 0
    
    return categorias_criadas, contas_criadas

def popular_usuarios():
    print("=" * 60)
    print("POPULANDO DADOS PADRAO PARA USUARIOS ANTIGOS")
    print("=" * 60)
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Buscar todos os usuários ativos
        cursor.execute('SELECT username FROM usuarios WHERE ativo = 1')
        usuarios = [row['username'] for row in cursor.fetchall()]
        
        print(f"\nEncontrados {len(usuarios)} usuarios ativos")
        print()
        
        total_categorias = 0
        total_contas = 0
        usuarios_atualizados = 0
        
        for username in usuarios:
            # Verificar se já tem categorias
            cursor.execute('SELECT COUNT(*) FROM categorias WHERE user_id = ?', (username,))
            qtd_categorias = cursor.fetchone()[0]
            
            if qtd_categorias == 0:
                print(f"Processando: {username}")
                cat_criadas, conta_criadas = criar_dados_padrao_usuario(username, conn)
                print(f"   OK - {cat_criadas} categorias criadas")
                print(f"   OK - {conta_criadas} contas criadas")
                total_categorias += cat_criadas
                total_contas += conta_criadas
                usuarios_atualizados += 1
            else:
                print(f"Pulando: {username} - ja tem {qtd_categorias} categorias")
    
    print()
    print("=" * 60)
    print("PROCESSAMENTO CONCLUIDO!")
    print("=" * 60)
    print(f"Resumo:")
    print(f"   • Usuarios processados: {len(usuarios)}")
    print(f"   • Usuarios atualizados: {usuarios_atualizados}")
    print(f"   • Total categorias criadas: {total_categorias}")
    print(f"   • Total contas criadas: {total_contas}")
    print()

if __name__ == "__main__":
    try:
        popular_usuarios()
    except Exception as e:
        print(f"\nERRO: {e}")
        import traceback
        traceback.print_exc()
