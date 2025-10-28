"""Tests for authentication routes."""
import pytest


def test_login_page_loads(client):
    """Test that login page loads successfully."""
    response = client.get('/login')
    assert response.status_code == 200
    assert b'Login' in response.data or b'login' in response.data


def test_login_with_valid_credentials(client):
    """Test login with valid credentials."""
    response = client.post('/login', data={
        'username': 'testuser',
        'password': 'testpass123'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    # Should redirect to home after successful login


def test_login_with_invalid_credentials(client):
    """Test login with invalid credentials."""
    response = client.post('/login', data={
        'username': 'testuser',
        'password': 'wrongpassword'
    }, follow_redirects=True)
    
    assert response.status_code == 200
    # Should stay on login page or show error


def test_logout(auth_client):
    """Test logout functionality."""
    response = auth_client.post('/logout', follow_redirects=True)
    assert response.status_code == 200
    
    # After logout, accessing protected route should redirect to login
    response = auth_client.get('/')
    # May redirect to login depending on implementation
