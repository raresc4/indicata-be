class AppException(Exception):
    status_code = 500
    code = "INTERNAL_ERROR"

    def __init__(self, message: str | None = None):
        self.message = message or self.__class__.__name__
        super().__init__(self.message)


class NotFoundError(AppException):
    status_code = 404
    code = "NOT_FOUND"


class ForbiddenError(AppException):
    status_code = 403
    code = "FORBIDDEN"


class ConflictError(AppException):
    status_code = 409
    code = "CONFLICT"


class InvalidInputError(AppException):
    status_code = 422
    code = "INVALID_INPUT"


class PayloadTooLargeError(AppException):
    status_code = 413
    code = "PAYLOAD_TOO_LARGE"


class ProviderError(AppException):
    status_code = 502
    code = "PROVIDER_ERROR"


class ProviderQuotaError(ProviderError):
    code = "PROVIDER_QUOTA"
