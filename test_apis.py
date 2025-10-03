#!/usr/bin/env python3
import requests
import json

# URL base do servidor
BASE_URL = "http://localhost:5000"

# Criar uma sessão para manter os cookies
session = requests.Session()

def login():
    """Faz login no sistema"""
    login_data = {
        "username": "admin",
        "password": "admin123",
        "action": "login"
    }
    
    response = session.post(f"{BASE_URL}/login", data=login_data, allow_redirects=False)
    print(f"Login response status: {response.status_code}")
    print(f"Response headers: {dict(response.headers)}")
    
    if response.status_code == 302:  # Redirect após login bem-sucedido
        print("✅ Login realizado com sucesso!")
        return True
    else:
        print("❌ Falha no login")
        print(f"Response text: {response.text[:200]}")
        return False

def test_categorias():
    """Testa a API de categorias"""
    print("\n🔍 Testando API de categorias...")
    response = session.get(f"{BASE_URL}/api/categorias")
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        categorias = response.json()
        print(f"✅ Categorias encontradas: {len(categorias)}")
        for cat in categorias:
            print(f"  - {cat}")
        return True
    else:
        print(f"❌ Erro: {response.text}")
        return False

def test_contas():
    """Testa a API de contas"""
    print("\n🔍 Testando API de contas...")
    response = session.get(f"{BASE_URL}/api/contas")
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        contas = response.json()
        print(f"✅ Contas encontradas: {len(contas)}")
        for conta in contas:
            print(f"  - {conta['nome']}: R$ {conta['saldo_atual']}")
        return True
    else:
        print(f"❌ Erro: {response.text}")
        return False

def test_resumo():
    """Testa a API de resumo"""
    print("\n🔍 Testando API de resumo...")
    response = session.get(f"{BASE_URL}/api/resumo")
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        resumo = response.json()
        print("✅ Resumo carregado:")
        print(f"  - Receitas: R$ {resumo['receitas']}")
        print(f"  - Despesas: R$ {resumo['despesas']}")
        print(f"  - Economia: R$ {resumo['economia']}")
        print(f"  - Saldo Total: R$ {resumo['saldo']}")
        print(f"  - Contas: {len(resumo['contas'])}")
        return True
    else:
        print(f"❌ Erro: {response.text}")
        return False

def main():
    print("🚀 Iniciando testes das APIs...")
    
    # Fazer login
    if not login():
        return
    
    # Testar APIs
    categorias_ok = test_categorias()
    contas_ok = test_contas()
    resumo_ok = test_resumo()
    
    print("\n📊 Resumo dos testes:")
    print(f"Categorias: {'✅ OK' if categorias_ok else '❌ FALHOU'}")
    print(f"Contas: {'✅ OK' if contas_ok else '❌ FALHOU'}")
    print(f"Resumo: {'✅ OK' if resumo_ok else '❌ FALHOU'}")
    
    if categorias_ok and contas_ok and resumo_ok:
        print("\n🎉 Todos os testes passaram! Os problemas foram corrigidos.")
    else:
        print("\n⚠️ Alguns testes falharam. Verificar os problemas.")

if __name__ == "__main__":
    main()