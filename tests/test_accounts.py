"""Tests for account (contas) routes."""
import pytest
import json


def test_create_checking_account(auth_client):
    """Test creating a checking account (conta corrente)."""
    payload = {
        'nome': 'Conta Teste',
        'tipo_conta': 'corrente',
        'cor': '#3B82F6',
        'saldo_atual': 1000.00
    }
    
    response = auth_client.post(
        '/api/contas',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code in [200, 201]
    data = response.get_json()
    assert 'id' in data or 'success' in data


def test_create_credit_card_account(auth_client):
    """Test creating a credit card account."""
    payload = {
        'nome': 'Cartão de Crédito Teste',
        'tipo_conta': 'cartao',
        'cor': '#EF4444',
        'limite_total': 5000.00,
        'dia_fechamento': 10,
        'dia_vencimento': 15
    }
    
    response = auth_client.post(
        '/api/contas',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code in [200, 201]
    data = response.get_json()
    assert 'id' in data or 'success' in data


def test_list_accounts(auth_client):
    """Test listing user accounts."""
    # First create an account
    payload = {
        'nome': 'Conta Lista',
        'tipo_conta': 'corrente',
        'cor': '#10B981',
        'saldo_atual': 500.00
    }
    
    auth_client.post(
        '/api/contas',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    # Then list accounts
    response = auth_client.get('/api/contas')
    assert response.status_code == 200
    data = response.get_json()
    assert isinstance(data, list)
    assert len(data) > 0


def test_create_account_missing_name(auth_client):
    """Test creating account without name should fail."""
    payload = {
        'tipo_conta': 'corrente',
        'cor': '#3B82F6',
        'saldo_atual': 1000.00
    }
    
    response = auth_client.post(
        '/api/contas',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    # Should return error status
    assert response.status_code >= 400
