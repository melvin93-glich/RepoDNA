from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


DEFAULT_IGNORE_DIRS: tuple[str, ...] = (
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    "dist",
    "build",
    "coverage",
    ".idea",
    ".vscode",
    ".mypy_cache",
    ".pytest_cache",
    ".tox",
    ".next",
    "target",
    "vendor",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "RepoDNA"
    APP_VERSION: str = "0.1.0"

    WORKSPACE_DIR: Path = Path("./.workspace")
    CLONE_TIMEOUT_SECONDS: int = 120
    MAX_REPO_SIZE_MB: int = 500
    MAX_FILES: int = 50000
    MAX_FILE_SIZE_BYTES: int = 1_000_000
    MAX_COMMITS: int = 20000
    RECENT_CHURN_DAYS: int = 90
    MAX_CONCURRENT_ANALYSES: int = 2
    IGNORE_DIRS: Annotated[list[str], NoDecode] = list(DEFAULT_IGNORE_DIRS)
    CORS_ORIGINS: Annotated[list[str], NoDecode] = ["http://localhost:5173"]
    MAX_STORED_ANALYSES: int = 50
    LOG_LEVEL: str = "INFO"

    # Day 2: Code Intelligence & Dependency Analysis
    CODE_ANALYSIS_ENABLED: bool = True
    MAX_PARSE_FILE_BYTES: int = 500_000
    MAX_PARSED_FILES: int = 5000
    GRAPH_DEFAULT_MAX_NODES: int = 300
    GRAPH_MAX_NODES_LIMIT: int = 1000
    TOP_N_RANKINGS: int = 10

    # Day 3: Change Impact & Risk Intelligence
    RETAIN_CLONE_SECONDS: int = 900
    MAX_RETAINED_CLONES: int = 2
    MAX_SNAPSHOT_CACHE: int = 4
    COMMITS_PAGE_MAX: int = 200
    MAX_COMPARE_FILES: int = 2000
    MAX_DIFF_BYTES: int = 20_000_000
    IMPACT_DEFAULT_MAX_DEPTH: int = 3
    IMPACT_MAX_DEPTH_LIMIT: int = 6
    MAX_AFFECTED_FILES: int = 500
    MAX_HUNK_FILES: int = 300
    IMPACT_TIMEOUT_SECONDS: int = 180

    @field_validator("IGNORE_DIRS", mode="before")
    @classmethod
    def parse_ignore_dirs(cls, v: object) -> list[str]:
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        if isinstance(v, (list, tuple, set)):
            return [str(item).strip() for item in v if str(item).strip()]
        return list(DEFAULT_IGNORE_DIRS)

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: object) -> list[str]:
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        if isinstance(v, (list, tuple, set)):
            return [str(item).strip() for item in v if str(item).strip()]
        return ["http://localhost:5173"]


def get_settings() -> Settings:
    return Settings()
