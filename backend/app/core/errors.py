class RepoDNAError(Exception):
    """Base domain exception for RepoDNA."""

    def __init__(self, code: str, message: str, http_status: int = 500) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class InvalidRepositoryUrl(RepoDNAError):
    def __init__(self, message: str = "Invalid GitHub repository URL.") -> None:
        super().__init__(code="INVALID_URL", message=message, http_status=400)


class RepositoryInaccessible(RepoDNAError):
    def __init__(
        self,
        message: str = "Repository not found or private. Only public GitHub repositories are supported.",
    ) -> None:
        super().__init__(code="REPOSITORY_INACCESSIBLE", message=message, http_status=404)


class RepositoryNotFound(RepoDNAError):
    def __init__(self, message: str = "Analysis result not found.") -> None:
        super().__init__(code="REPOSITORY_NOT_FOUND", message=message, http_status=404)


class RepositoryTooLarge(RepoDNAError):
    def __init__(self, message: str = "Repository exceeds the maximum allowed size.") -> None:
        super().__init__(code="REPOSITORY_TOO_LARGE", message=message, http_status=413)


class CloneTimeout(RepoDNAError):
    def __init__(self, message: str = "Repository clone timed out.") -> None:
        super().__init__(code="CLONE_TIMEOUT", message=message, http_status=504)


class NetworkError(RepoDNAError):
    def __init__(self, message: str = "Network error while accessing GitHub.") -> None:
        super().__init__(code="NETWORK_ERROR", message=message, http_status=502)


class CloneFailed(RepoDNAError):
    def __init__(self, message: str = "Failed to clone repository.") -> None:
        super().__init__(code="CLONE_FAILED", message=message, http_status=502)


class ServerBusy(RepoDNAError):
    def __init__(
        self,
        message: str = "Server is currently busy with other analyses. Please try again shortly.",
    ) -> None:
        super().__init__(code="SERVER_BUSY", message=message, http_status=429)


class AnalysisFailed(RepoDNAError):
    def __init__(self, message: str = "Repository analysis failed due to an internal error.") -> None:
        super().__init__(code="ANALYSIS_FAILED", message=message, http_status=500)
