#!/usr/bin/env python3
"""
Script para testar login e APIs
"""

import requests
import json

def test_login_and_apis():
    """Testa login e APIs"""
    session = requests.Session()
    
    # Dados de login
    login_data = {
        'username': 'admin',
        'password': 'admin123',
        'action': 'login'
    }
    
    try:
        print("=== TESTE DE LOGIN E APIs ===")
        
        # Fazer login
        print("Fazendo login...")
        response = session.post('http://localhost:5000/login', data=login_data)
        print(f"Status do login: {response.status_code}")
        
        if response.status_code == 200:
            print("Login bem-sucedido!")
            
            # Testar API de categorias
            print("\nTestando API de categorias...")
            response = session.get('http://localhost:5000/api/categorias')
            print(f"Status: {response.status_code}")
            if response.status_code == 200:
                categorias = response.json()
                print(f"Categorias retornadas: {categorias}")
            else:
                print(f"Erro: {response.text}")
            
            # Testar API de contas
            print("\nTestando API de contas...")
            response = session.get('http://localhost:5000/api/contas')
            print(f"Status: {response.status_code}")
            if response.status_code == 200:
                contas = response.json()
                print(f"Contas retornadas: {len(contas)}")
                for conta in contas:
                    print(f"  - {conta['nome']} (ID: {conta['id']})")
            else:
                print(f"Erro: {response.text}")
            
            # Testar API de user-info
            print("\nTestando API de user-info...")
            response = session.get('http://localhost:5000/api/user-info')
            print(f"Status: {response.status_code}")
            if response.status_code == 200:
                user_info = response.json()
                print(f"User info: {user_info}")
            else:
                print(f"Erro: {response.text}")
                
        else:
            print(f"Falha no login: {response.status_code}")
            print(f"Resposta: {response.text}")
            
    except Exception as e:
        print(f"Erro durante o teste: {e}")

if __name__ == "__main__":
    test_login_and_apis()
