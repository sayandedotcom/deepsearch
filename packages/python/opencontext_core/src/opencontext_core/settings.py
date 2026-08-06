from dataclasses import dataclass
from os import getenv


@dataclass(frozen=True)
class RuntimeSettings:
    environment: str = getenv("OPENCONTEXT_ENV", "development")
    api_host: str = getenv("OPENCONTEXT_API_HOST", "0.0.0.0")
    api_port: int = int(getenv("OPENCONTEXT_API_PORT", "8000"))
