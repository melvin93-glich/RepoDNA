from typing import Protocol

from app.schemas.analysis import AnalysisResult


class RepositoryStore(Protocol):
    def save(self, result: AnalysisResult) -> None: ...

    def get(self, repository_id: str) -> AnalysisResult | None: ...

    def exists(self, repository_id: str) -> bool: ...
