from collections import OrderedDict
from threading import Lock

from app.schemas.analysis import AnalysisResult


class InMemoryRepositoryStore:
    """Thread-safe bounded in-memory store for analysis results."""

    def __init__(self, max_items: int = 50) -> None:
        self._max_items = max(1, max_items)
        self._data: OrderedDict[str, AnalysisResult] = OrderedDict()
        self._lock = Lock()

    def save(self, result: AnalysisResult) -> None:
        with self._lock:
            if result.repository_id in self._data:
                self._data.move_to_end(result.repository_id)
            self._data[result.repository_id] = result
            while len(self._data) > self._max_items:
                self._data.popitem(last=False)

    def get(self, repository_id: str) -> AnalysisResult | None:
        with self._lock:
            return self._data.get(repository_id)

    def exists(self, repository_id: str) -> bool:
        with self._lock:
            return repository_id in self._data
