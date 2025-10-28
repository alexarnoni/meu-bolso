#!/usr/bin/env python3
"""Teste da função de normalização de categorias."""

import unicodedata

def normalizar_categoria(nome):
    """
    Normaliza nome de categoria para evitar duplicatas por variações.
    
    Exemplos:
    - "salário" -> "Salario"
    - "Vale Transporte" -> "Vale Transporte"
    - "CONTA de LUZ" -> "Conta De Luz"
    - "Alimentação" -> "Alimentacao"
    """
    if not nome:
        return nome
    
    # Remove espaços extras
    nome = ' '.join(nome.strip().split())
    
    # Remove acentos (NFD = Normalization Form Canonical Decomposition)
    nome_sem_acento = ''.join(
        c for c in unicodedata.normalize('NFD', nome)
        if unicodedata.category(c) != 'Mn'  # Mn = Nonspacing Mark (acentos)
    )
    
    # Capitaliza cada palavra (Title Case)
    nome_normalizado = nome_sem_acento.title()
    
    return nome_normalizado

if __name__ == '__main__':
    print('🧪 Teste de Normalização de Categorias\n')
    print(f'{"Original":25} -> Normalizado')
    print('=' * 55)
    
    casos_teste = [
        # Acentos
        'salário',
        'Salário', 
        'SALÁRIO',
        'salario',
        'Alimentação',
        'alimentação',
        'ALIMENTAÇÃO',
        
        # Múltiplas palavras
        'vale transporte',
        'Vale Transporte',
        'VALE TRANSPORTE',
        'Vale transporte',
        
        # Preposições
        'conta de luz',
        'Conta De Luz',
        'CONTA DE LUZ',
        'Conta de Luz',
        
        # Espaços extras
        '  Supermercado  ',
        'Super   mercado',
        
        # Edge cases
        'iPod',
        'iPhone',
    ]
    
    # Agrupar por resultado normalizado
    grupos = {}
    for caso in casos_teste:
        normalizado = normalizar_categoria(caso)
        if normalizado not in grupos:
            grupos[normalizado] = []
        grupos[normalizado].append(caso)
    
    # Mostrar resultados
    for caso in casos_teste:
        normalizado = normalizar_categoria(caso)
        print(f'{caso:25} -> {normalizado}')
    
    print('\n📊 Agrupamento (categorias que viram a mesma):')
    print('=' * 55)
    for normalizado, originais in grupos.items():
        if len(originais) > 1:
            print(f'\n✅ "{normalizado}":')
            for orig in originais:
                print(f'   - "{orig}"')
