import os
from dataclasses import dataclass

METHODS = ("fixed", "structure", "recursive", "semantic")

class ConfigError(Exception):
    pass

@dataclass(frozen=True)
class Config:
    method: str = "fixed"
    k: int = 6
    api_timeout: float = 60.0
    connect_timeout: float = 10.0
    max_retries: int = 1
    log_level: str = "INFO"
    model: str = "claude-haiku-5-5"
    max_tokens: int = 1024
    extensions: tuple = (".pdf", ".txt", ".md")
    max_chunk: int = 1000
    min_chunk: int = 200
    overlap: int = 150
    recursive_overlap: int = 0
    semantic_percentile: float = 90.0
    watch_interval: float = 60.0
    max_file_mb: int = 50
    docs_dir: str = "docs"
    chroma_path: str = "Chroma_db"
    log_file: str = "logs/doc.log"

def read_env_file(path=".env"):
    values = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    values[key.strip()] = value.strip().strip("\"'")
    return values

# Gives env variables the priority before the defaults
def load_config(env_file=".env", **overrides):
    for key, value in read_env_file(env_file).items():
        os.environ.setdefault(key, value)

    names = {
        "METHOD": ("method", str.lower), "K": ("k", int),
        "API_TIMEOUT": ("api_timeout", float), "LOG_LEVEL": ("log_level", str.upper),
        "MODEL": ("model", str), "MAX_CHUNK": ("max_chunk", int),
        "MIN_CHUNK": ("min_chunk", int), "OVERLAP": ("overlap", int),
        "RECURSIVE_OVERLAP": ("recursive_overlap", int),
    }
    values = {}
    for env_name, (field, cast) in names.items():
        if os.environ.get(env_name):
            try:
                values[field] = cast(os.environ[env_name])
            except ValueError:
                raise ConfigError(f"{env_name} has an invalid value")
    values.update({k: v for k, v in overrides.items() if v is not None})
    cfg = Config(**values)

    if cfg.method not in METHODS:
        raise ConfigError(f"METHOD must be one of: {', '.join(METHODS)}")
    if cfg.k < 1 or cfg.api_timeout <= 0:
        raise ConfigError("K and API_TIMEOUT must be positive")
    if not 0 <= cfg.min_chunk < cfg.max_chunk:
        raise ConfigError("MIN_CHUNK must be smaller than MAX_CHUNK")
    if not (0 <= cfg.overlap < cfg.max_chunk // 2 and 0 <= cfg.recursive_overlap < cfg.max_chunk // 2):
        raise ConfigError("Overlap must be less than half of MAX_CHUNK")
    if cfg.log_level not in ("DEBUG", "INFO", "WARNING", "ERROR"):
        raise ConfigError("LOG_LEVEL must be DEBUG, INFO, WARNING or ERROR")
    return cfg
