#!/usr/bin/env python3
"""Script para popular o banco com dados de demonstração.

Cria transações de exemplo para os últimos 3 meses para o usuário admin.
"""

import sys
import os
from datetime import datetime, timedelta
import random

# Adicionar o diretório pai ao path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db_core import get_db

def seed_demo_data(username='admin', meses=3):
    """Cria dados de demonstração para um usuário."""
    
    hoje = datetime.now()
    
    # Categorias e exemplos de transações
    receitas_exemplos = [
        ('Receita', 'Salário', 5000.00),
        ('Receita', 'Freelance', 800.00),
        ('Receita', 'Investimentos', 150.00),
    ]
    
    despesas_exemplos = [
        ('Alimentação', 'Supermercado', (80, 200)),
        ('Alimentação', 'Restaurante', (30, 80)),
        ('Transporte', 'Combustível', (100, 200)),
        ('Transporte', 'Uber', (20, 50)),
        ('Moradia', 'Aluguel', 1500.00),
        ('Moradia', 'Condomínio', 350.00),
        ('Moradia', 'Energia', (100, 200)),
        ('Moradia', 'Água', (50, 100)),
        ('Lazer', 'Cinema', (30, 60)),
        ('Lazer', 'Streaming', 39.90),
        ('Saúde', 'Farmácia', (50, 150)),
        ('Educação', 'Livros', (40, 100)),
        ('Imprevisto', 'Conserto', (100, 300)),
    ]
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Verificar se usuário existe
        cursor.execute('SELECT id FROM usuarios WHERE username = ?', (username,))
        if not cursor.fetchone():
            print(f"❌ Usuário '{username}' não encontrado!")
            return False
        
        # Buscar contas do usuário
        cursor.execute('SELECT id FROM contas WHERE user_id = ? AND ativo = 1 LIMIT 1', (username,))
        conta = cursor.fetchone()
        if not conta:
            print(f"❌ Usuário '{username}' não possui contas ativas!")
            return False
        
        conta_id = conta[0]
        
        # Limpar transações antigas do usuário (opcional)
        cursor.execute('SELECT COUNT(*) FROM transacoes WHERE user_id = ?', (username,))
        count = cursor.fetchone()[0]
        if count > 0:
            resposta = input(f"⚠️  Existem {count} transações. Deseja limpar antes? (s/N): ").strip().lower()
            if resposta == 's':
                cursor.execute('DELETE FROM transacoes WHERE user_id = ?', (username,))
                print(f"✅ {count} transações removidas.")
        
        total_criadas = 0
        
        # Gerar transações para os últimos N meses
        for mes_offset in range(meses):
            data_ref = hoje - timedelta(days=30 * mes_offset)
            mes = data_ref.month
            ano = data_ref.year
            
            print(f"\n📅 Gerando transações para {mes:02d}/{ano}...")
            
            # Receitas (1-2 por mês)
            for categoria, descricao, valor in receitas_exemplos[:2]:
                if isinstance(valor, tuple):
                    valor = random.uniform(*valor)
                
                cursor.execute('''
                    INSERT INTO transacoes (user_id, tipo, descricao, valor, categoria, conta_id, mes, ano, pago)
                    VALUES (?, 'receita', ?, ?, ?, ?, ?, ?, 1)
                ''', (username, descricao, valor, categoria, conta_id, mes, ano))
                total_criadas += 1
            
            # Despesas (5-10 por mês)
            num_despesas = random.randint(8, 12)
            despesas_mes = random.sample(despesas_exemplos, min(num_despesas, len(despesas_exemplos)))
            
            for categoria, descricao, valor in despesas_mes:
                if isinstance(valor, tuple):
                    valor = random.uniform(*valor)
                
                pago = random.choice([0, 1]) if mes_offset == 0 else 1  # Mês atual pode ter pendentes
                
                cursor.execute('''
                    INSERT INTO transacoes (user_id, tipo, descricao, valor, categoria, conta_id, mes, ano, pago)
                    VALUES (?, 'despesa', ?, ?, ?, ?, ?, ?, ?)
                ''', (username, descricao, valor, categoria, conta_id, mes, ano, pago))
                total_criadas += 1
        
        conn.commit()
        
        print(f"\n✅ {total_criadas} transações criadas com sucesso para '{username}'!")
        
        # Mostrar resumo
        cursor.execute('''
            SELECT 
                SUM(CASE WHEN tipo = 'receita' THEN valor ELSE 0 END) as receitas,
                SUM(CASE WHEN tipo = 'despesa' THEN valor ELSE 0 END) as despesas
            FROM transacoes 
            WHERE user_id = ?
        ''', (username,))
        
        resumo = cursor.fetchone()
        print(f"\n📊 Resumo geral:")
        print(f"   Receitas: R$ {resumo[0]:.2f}")
        print(f"   Despesas: R$ {resumo[1]:.2f}")
        print(f"   Saldo:    R$ {(resumo[0] - resumo[1]):.2f}")
        
        return True

if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Popular banco com dados de demonstração')
    parser.add_argument('-u', '--username', default='admin', help='Nome do usuário (padrão: admin)')
    parser.add_argument('-m', '--meses', type=int, default=3, help='Número de meses (padrão: 3)')
    
    args = parser.parse_args()
    
    print(f"🌱 Criando dados de demonstração...")
    print(f"   Usuário: {args.username}")
    print(f"   Meses: {args.meses}\n")
    
    success = seed_demo_data(args.username, args.meses)
    sys.exit(0 if success else 1)
