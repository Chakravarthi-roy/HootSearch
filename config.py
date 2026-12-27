import os
from dataclasses import dataclass

METHODS = ("fixed", "structure", "recursive", "semantic")
PROVIDERS = ("groq", "nvidia")
BASE_URLS = {"groq": "https://api.groq.com/openai/v1",
             "nvidia": "https://integrate.api.nvidia.com/v1"}
KEY_NAMES = {"groq": "GROQ_API_KEY", "nvidia": "NVIDIA_API_KEY"}
DEFAULT_MODELS = {"groq": "llama-3.3-70b-versatile", "nvidia": "meta/llama-3.3-70b-instruct"}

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
    provider: str = "groq"
    model: str = ""            # empty = the provider's default
    base_url: str = ""         # overrides the Groq / NVIDIA address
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

def model_name(cfg):
    return cfg.model or DEFAULT_MODELS[cfg.provider]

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

def load_config(env_file=".env", **overrides):
    """Real environment variables win over .env, which wins over the defaults."""
    for key, value in read_env_file(env_file).items():
        os.environ.setdefault(key, value)

    names = {
        "METHOD": ("method", str.lower), "K": ("k", int),
        "API_TIMEOUT": ("api_timeout", float), "LOG_LEVEL": ("log_level", str.upper),
        "PROVIDER": ("provider", str.lower), "MODEL": ("model", str),
        "BASE_URL": ("base_url", str), "MAX_CHUNK": ("max_chunk", int),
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
    if cfg.provider not in PROVIDERS:
        raise ConfigError(f"PROVIDER must be one of: {', '.join(PROVIDERS)}")
    if cfg.k < 1 or cfg.api_timeout <= 0:
        raise ConfigError("K and API_TIMEOUT must be positive")
    if not 0 <= cfg.min_chunk < cfg.max_chunk:
        raise ConfigError("MIN_CHUNK must be smaller than MAX_CHUNK")
    if not (0 <= cfg.overlap < cfg.max_chunk // 2 and 0 <= cfg.recursive_overlap < cfg.max_chunk // 2):
        raise ConfigError("Overlap must be less than half of MAX_CHUNK")
    if cfg.log_level not in ("DEBUG", "INFO", "WARNING", "ERROR"):
        raise ConfigError("LOG_LEVEL must be DEBUG, INFO, WARNING or ERROR")
    return cfg