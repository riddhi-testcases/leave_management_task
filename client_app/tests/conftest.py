import pytest
import os
import tempfile
from client_app.app import create_app


@pytest.fixture
def app():
    session_dir = tempfile.mkdtemp(prefix="leave-session-test-")
    application = create_app({
        "TESTING": True,
        "SECRET_KEY": "client-test-secret",
        "WTF_CSRF_ENABLED": False,
        "SESSION_TYPE": "filesystem",
        "SESSION_FILE_DIR": session_dir,
    })
    yield application


@pytest.fixture
def client(app):
    return app.test_client()
