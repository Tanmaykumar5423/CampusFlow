"""Test configuration: keep all test writes away from a developer's database."""
import os
import tempfile

_test_db = tempfile.NamedTemporaryFile(prefix="campusflow-tests-", suffix=".sqlite", delete=False)
_test_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_test_db.name}"
os.environ.setdefault("FLASK_ENV", "testing")
os.environ.setdefault("ADMIN_API_TOKEN", "test-admin-token")
