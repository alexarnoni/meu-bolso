"""Tests for transaction (transacoes) routes."""
import pytest
import json
from datetime import datetime


@pytest.fixture
def test_account(auth_client):
    """Create a test account for transaction tests."""
    payload = {
        'nome': 'Conta Transações',
        'tipo_conta': 'corrente',
        'cor': '#3B82F6',
        'saldo_atual': 1000.00
    }
    
    response = auth_client.post(
        '/api/contas',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    data = response.get_json()
    return data.get('id') or data.get('conta_id')


def test_create_income_transaction(auth_client, test_account):
    """Test creating an income transaction."""
    now = datetime.now()
    payload = {
        'tipo': 'receita',
        'descricao': 'Salário Teste',
        'valor': 3000.00,
        'categoria': 'Salário',
        'conta_id': test_account,
        'pago': True,
        'mes': now.month,
        'ano': now.year
    }
    
    response = auth_client.post(
        '/api/transacoes',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code in [200, 201]
    data = response.get_json()
    assert 'id' in data or 'success' in data


def test_create_expense_transaction(auth_client, test_account):
    """Test creating an expense transaction."""
    now = datetime.now()
    payload = {
        'tipo': 'despesa',
        'descricao': 'Compra Supermercado',
        'valor': 250.00,
        'categoria': 'Alimentação',
        'conta_id': test_account,
        'pago': True,
        'mes': now.month,
        'ano': now.year
    }
    
    response = auth_client.post(
        '/api/transacoes',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    assert response.status_code in [200, 201]
    data = response.get_json()
    assert 'id' in data or 'success' in data


def test_list_transactions(auth_client, test_account):
    """Test listing transactions."""
    # First create a transaction
    now = datetime.now()
    payload = {
        'tipo': 'receita',
        'descricao': 'Teste Lista',
        'valor': 100.00,
        'categoria': 'Outros',
        'conta_id': test_account,
        'pago': True,
        'mes': now.month,
        'ano': now.year
    }
    
    auth_client.post(
        '/api/transacoes',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    # Then list transactions
    response = auth_client.get('/api/transacoes')
    assert response.status_code == 200
    data = response.get_json()
    assert isinstance(data, list)


def test_create_transaction_missing_fields(auth_client, test_account):
    """Test creating transaction with missing required fields should fail."""
    now = datetime.now()
    payload = {
        'tipo': 'receita',
        # Missing descricao
        'valor': 100.00,
        'conta_id': test_account,
        'mes': now.month,
        'ano': now.year
    }
    
    response = auth_client.post(
        '/api/transacoes',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    # Should return error status
    assert response.status_code >= 400


def test_create_transaction_invalid_value(auth_client, test_account):
    """Test creating transaction with invalid value should fail."""
    now = datetime.now()
    payload = {
        'tipo': 'receita',
        'descricao': 'Teste Inválido',
        'valor': -100.00,  # Negative value
        'categoria': 'Teste',
        'conta_id': test_account,
        'mes': now.month,
        'ano': now.year
    }
    
    response = auth_client.post(
        '/api/transacoes',
        data=json.dumps(payload),
        content_type='application/json'
    )
    
    # Should return error status
    assert response.status_code >= 400
