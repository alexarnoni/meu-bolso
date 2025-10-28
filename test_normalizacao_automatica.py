#!/usr/bin/env python3
"""Teste rápido da normalização automática."""

from routes.transacoes import normalizar_categoria, buscar_ou_criar_categoria
from db_core import get_db

print('🧪 Teste de Normalização Inteligente\n')
print('=' * 60)

# Teste 1: Normalização básica
casos = [
    ('salário', 'Salário', 'SALÁRIO'),
    ('vale transporte', 'Vale Transporte', 'VALE TRANSPORTE'),
    ('alimentação', 'Alimentacao', 'ALIMENTAÇÃO'),
    ('conta de luz', 'Conta De Luz', 'CONTA DE LUZ'),
]

print('\n1️⃣  Teste: Variações devem normalizar para o mesmo valor\n')
print(f'{"Variação 1":20} {"Variação 2":20} {"Variação 3":20} -> Resultado')
print('=' * 90)

for c1, c2, c3 in casos:
    n1 = normalizar_categoria(c1)
    n2 = normalizar_categoria(c2)
    n3 = normalizar_categoria(c3)
    
    iguais = (n1 == n2 == n3)
    status = '✅' if iguais else '❌'
    
    print(f'{c1:20} {c2:20} {c3:20} -> {status} "{n1}"')

# Teste 2: Buscar ou criar (banco de dados)
print('\n\n2️⃣  Teste: Buscar ou criar categorias (evitar duplicatas)\n')
print('=' * 60)

with get_db() as conn:
    cursor = conn.cursor()
    
    # Testar com user fictício
    test_user = 'test_normalização'
    
    # Limpar dados de teste anteriores
    cursor.execute('DELETE FROM categorias WHERE user_id = ?', (test_user,))
    conn.commit()
    
    # Criar com variação 1
    cat1 = buscar_ou_criar_categoria(cursor, 'salário', test_user)
    print(f'1ª tentativa ("salário"):      Categoria criada: "{cat1}"')
    
    # Tentar criar com variação 2 (deve reutilizar)
    cat2 = buscar_ou_criar_categoria(cursor, 'Salário', test_user)
    print(f'2ª tentativa ("Salário"):      Categoria retornada: "{cat2}"')
    
    # Tentar criar com variação 3 (deve reutilizar)
    cat3 = buscar_ou_criar_categoria(cursor, 'SALÁRIO', test_user)
    print(f'3ª tentativa ("SALÁRIO"):      Categoria retornada: "{cat3}"')
    
    # Verificar quantas categorias foram criadas
    cursor.execute('''
        SELECT COUNT(*) as total 
        FROM categorias 
        WHERE user_id = ? AND LOWER(nome) LIKE '%salari%'
    ''', (test_user,))
    
    total = cursor.fetchone()['total']
    
    print(f'\n📊 Total de categorias "salário" criadas: {total}')
    print(f'   Esperado: 1 (sem duplicatas)')
    print(f'   Resultado: {"✅ SUCESSO" if total == 1 else "❌ FALHA - Há duplicatas!"}')
    
    # Limpar dados de teste
    cursor.execute('DELETE FROM categorias WHERE user_id = ?', (test_user,))
    conn.commit()

print('\n' + '=' * 60)
print('✅ Testes concluídos!')
