"""Pytest fixtures for testing."""
import pytest
from app import app as flask_app
from models.database import db, Usuario
from werkzeug.security import generate_password_hash
import os
import tempfile


@pytest.fixture
def app():
    """Create and configure a test app instance."""
    # Create a temporary database
    db_fd, db_path = tempfile.mkstemp()
    
    flask_app.config.update({
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': f'sqlite:///{db_path}',
        'WTF_CSRF_ENABLED': False,  # Disable CSRF for testing
        'SECRET_KEY': 'test-secret-key'
    })

    # Create tables
    with flask_app.app_context():
        db.create_all()
        
        # Create test user
        test_user = Usuario(
            username='testuser',
            email='test@example.com',
            password_hash=generate_password_hash('testpass123')
        )
        db.session.add(test_user)
        db.session.commit()

    yield flask_app

    # Cleanup
    os.close(db_fd)
    os.unlink(db_path)


@pytest.fixture
def client(app):
    """Test client for making requests."""
    return app.test_client()


@pytest.fixture
def auth_client(client):
    """Authenticated test client."""
    # Login
    client.post('/login', data={
        'username': 'testuser',
        'password': 'testpass123'
    }, follow_redirects=True)
    
    return client
