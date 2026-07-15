"""Unit tests for application error classes."""

from app.middleware.error_handler import (
    ApplicationError,
    ExternalServiceError,
    ForbiddenError,
    IngestionError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
)


class TestApplicationError:
    def test_defaults(self):
        err = ApplicationError(code="X", message="boom")
        assert err.status_code == 500
        assert err.details == {}
        assert str(err) == "boom"

    def test_details_preserved(self):
        err = ApplicationError(code="X", message="boom", status_code=418, details={"k": "v"})
        assert err.status_code == 418
        assert err.details == {"k": "v"}


class TestSpecializedErrors:
    def test_ingestion_error(self):
        err = IngestionError("clone failed")
        assert err.code == "INGESTION_ERROR"
        assert err.status_code == 400

    def test_validation_error(self):
        assert ValidationError("bad").status_code == 400

    def test_not_found_error_message(self):
        err = NotFoundError("Repo", "123")
        assert err.status_code == 404
        assert "Repo not found: 123" == err.message

    def test_unauthorized_defaults(self):
        err = UnauthorizedError()
        assert err.status_code == 401
        assert err.code == "UNAUTHORIZED"

    def test_forbidden_defaults(self):
        assert ForbiddenError().status_code == 403

    def test_external_service_error_message(self):
        err = ExternalServiceError("Gemini", "timeout")
        assert err.status_code == 503
        assert "Gemini" in err.message
