#!/usr/bin/env python3
"""
Script para normalizar categorias existentes no banco de dados.
Remove duplicatas causadas por variações de acentuação e capitalização.
"""

import unicodedata
from db_core import get_db

def normalizar_categoria(nome):
    """Normaliza nome de categoria (mesmo código do routes/transacoes.py)"""
    if not nome:
        return nome
    
    # Remove espaços extras
    nome = ' '.join(nome.strip().split())
    
    # Remove acentos
    nome_sem_acento = ''.join(
        c for c in unicodedata.normalize('NFD', nome)
        if unicodedata.category(c) != 'Mn'
    )
    
    # Title Case
    return nome_sem_acento.title()

def migrar_categorias():
    """Normaliza todas as categorias existentes e merge duplicatas."""
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # 1. Buscar todas as categorias
        cursor.execute('SELECT id, nome, user_id FROM categorias ORDER BY user_id, nome')
        categorias = cursor.fetchall()
        
        print(f'\n📊 Encontradas {len(categorias)} categorias no banco\n')
        print('=' * 70)
        
        # 2. Agrupar por (user_id, nome_normalizado)
        grupos = {}
        for cat in categorias:
            cat_id = cat['id']
            nome_original = cat['nome']
            user_id = cat['user_id']
            nome_normalizado = normalizar_categoria(nome_original)
            
            chave = (user_id, nome_normalizado)
            if chave not in grupos:
                grupos[chave] = []
            grupos[chave].append({
                'id': cat_id,
                'nome_original': nome_original,
                'nome_normalizado': nome_normalizado
            })
        
        # 3. Processar duplicatas
        total_duplicadas = 0
        total_atualizadas = 0
        
        for (user_id, nome_normalizado), items in grupos.items():
            if len(items) > 1:
                # Há duplicatas!
                total_duplicadas += len(items) - 1
                
                print(f'\n🔍 Duplicatas encontradas para user_id={user_id}:')
                print(f'   Categoria normalizada: "{nome_normalizado}"')
                print(f'   Variações encontradas:')
                for item in items:
                    print(f'      - "{item["nome_original"]}" (id={item["id"]})')
                
                # Manter a primeira categoria (menor ID) e migrar as outras
                cat_manter = items[0]
                cats_remover = items[1:]
                
                print(f'   ✅ Mantendo: "{cat_manter["nome_original"]}" (id={cat_manter["id"]})')
                
                # Atualizar para nome normalizado se necessário
                if cat_manter['nome_original'] != nome_normalizado:
                    cursor.execute('''
                        UPDATE categorias 
                        SET nome = ? 
                        WHERE id = ?
                    ''', (nome_normalizado, cat_manter['id']))
                    print(f'   📝 Renomeada para: "{nome_normalizado}"')
                
                # Migrar transações das categorias duplicadas
                for cat_dup in cats_remover:
                    cursor.execute('''
                        UPDATE transacoes 
                        SET categoria = ? 
                        WHERE categoria = ? AND user_id = ?
                    ''', (nome_normalizado, cat_dup['nome_original'], user_id))
                    
                    num_migradas = cursor.rowcount
                    total_atualizadas += num_migradas
                    
                    print(f'   🔄 Migrando {num_migradas} transações de "{cat_dup["nome_original"]}"')
                    
                    # Deletar categoria duplicada
                    cursor.execute('DELETE FROM categorias WHERE id = ?', (cat_dup['id'],))
                    print(f'   🗑️  Removida categoria duplicada (id={cat_dup["id"]})')
        
        # 4. Normalizar categorias sem duplicatas
        print(f'\n\n📋 Normalizando categorias únicas...')
        for (user_id, nome_normalizado), items in grupos.items():
            if len(items) == 1:
                cat = items[0]
                if cat['nome_original'] != nome_normalizado:
                    cursor.execute('''
                        UPDATE categorias 
                        SET nome = ? 
                        WHERE id = ?
                    ''', (nome_normalizado, cat['id']))
                    
                    # Atualizar transações também
                    cursor.execute('''
                        UPDATE transacoes 
                        SET categoria = ? 
                        WHERE categoria = ? AND user_id = ?
                    ''', (nome_normalizado, cat['nome_original'], user_id))
                    
                    print(f'   ✏️  "{cat["nome_original"]}" -> "{nome_normalizado}"')
        
        conn.commit()
        
        print('\n' + '=' * 70)
        print(f'\n✅ Migração concluída!')
        print(f'   - Categorias duplicadas removidas: {total_duplicadas}')
        print(f'   - Transações atualizadas: {total_atualizadas}')
        
        # Listar categorias finais
        cursor.execute('SELECT DISTINCT nome FROM categorias ORDER BY nome')
        cats_finais = [row['nome'] for row in cursor.fetchall()]
        
        print(f'\n📚 Categorias finais no banco ({len(cats_finais)}):')
        for cat in cats_finais:
            print(f'   - {cat}')

if __name__ == '__main__':
    print('🚀 Iniciando migração de categorias...')
    migrar_categorias()
