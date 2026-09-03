import logging
import os
from dataclasses import dataclass, field
from typing import List, Optional

from dbgpt.agent.core.context.budget import DEFAULT_MAX_CONTEXT_TOKENS
from dbgpt.datasource.parameter import BaseDatasourceParameters
from dbgpt.model.parameter import (
    ModelsDeployParameters,
    ModelServiceConfig,
)
from dbgpt.storage.cache.manager import ModelCacheParameters
from dbgpt.storage.vector_store.base import VectorStoreConfig
from dbgpt.util.configure import HookConfig
from dbgpt.util.i18n_utils import _
from dbgpt.util.parameter_utils import BaseParameters
from dbgpt.util.tracer import TracerParameters
from dbgpt.util.utils import LoggingParameters
from dbgpt_ext.datasource.rdbms.conn_sqlite import SQLiteConnectorParameters
from dbgpt_ext.storage.graph_store.tugraph_store import TuGraphStoreConfig
from dbgpt_ext.storage.vector_store.chroma_store import ChromaVectorConfig
from dbgpt_ext.storage.vector_store.elastic_store import ElasticsearchStoreConfig
from dbgpt_serve.core import BaseServeConfig
from dbgpt_serve.core.config import GPTsAppConfig

logger = logging.getLogger(__name__)

_DEFAULT_MAX_PARALLEL_SUBAGENTS = 3
_MAX_PARALLEL_SUBAGENTS_ENV_VAR = "DBGPT_MAX_PARALLEL_SUBAGENTS"


@dataclass
class SystemParameters:
    """System parameters."""

    language: str = field(
        default="en",
        metadata={
            "help": _("Language setting"),
            "valid_values": ["en", "zh", "fr", "ja", "ko", "ru"],
        },
    )
    log_level: str = field(
        default="INFO",
        metadata={
            "help": _("Logging level"),
            "valid_values": ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        },
    )
    api_keys: List[str] = field(
        default_factory=list,
        metadata={
            "help": _("API keys"),
        },
    )
    encrypt_key: Optional[str] = field(
        default="your_secret_key",
        metadata={"help": _("The key to encrypt the data")},
    )


@dataclass
class AuthParameters(BaseParameters):
    """Local invitation-based email authentication configuration."""

    __cfg_type__ = "auth"

    enabled: bool = field(
        default=False,
        metadata={"help": _("Whether local authentication is enabled")},
    )
    provider: str = field(
        default="local_email",
        metadata={"help": _("Authentication provider")},
    )
    registration_enabled: bool = field(
        default=False,
        metadata={"help": _("Whether self-service registration is enabled")},
    )
    allowed_email_domains: List[str] = field(
        default_factory=list,
        metadata={"help": _("Allowed email domains for invitations")},
    )
    password_min_length: int = field(
        default=12,
        metadata={"help": _("Minimum password length")},
    )
    temporary_password_length: int = field(
        default=16,
        metadata={"help": _("Length of generated temporary passwords")},
    )
    password_hash_algorithm: str = field(
        default="argon2id",
        metadata={"help": _("Password hashing algorithm")},
    )
    max_login_failures: int = field(
        default=5,
        metadata={"help": _("Maximum failed logins before lockout")},
    )
    lock_minutes: int = field(
        default=15,
        metadata={"help": _("Account lockout duration in minutes")},
    )
    invite_ttl_hours: int = field(
        default=72,
        metadata={"help": _("Invitation validity in hours")},
    )
    temporary_session_ttl_seconds: int = field(
        default=600,
        metadata={"help": _("Temporary password-change session TTL")},
    )
    session_ttl_seconds: int = field(
        default=28800,
        metadata={"help": _("Authenticated session TTL")},
    )
    cookie_name: str = field(
        default="dbgpt_session",
        metadata={"help": _("Session cookie name")},
    )
    cookie_secure: bool = field(
        default=False,
        metadata={"help": _("Whether the session cookie requires HTTPS")},
    )
    cookie_http_only: bool = field(
        default=True,
        metadata={"help": _("Whether JavaScript access to the cookie is blocked")},
    )
    cookie_same_site: str = field(
        default="lax",
        metadata={"help": _("Session cookie SameSite policy")},
    )
    cookie_domain: str = field(
        default="",
        metadata={"help": _("Optional session cookie domain")},
    )
    session_signing_key: Optional[str] = field(
        default=None,
        metadata={"help": _("Session signing/encryption key")},
    )

    def __post_init__(self):
        if self.provider not in {"local_email"}:
            raise ValueError(f"Unsupported authentication provider: {self.provider}")
        if self.password_hash_algorithm not in {"argon2id", "bcrypt"}:
            raise ValueError(
                "password_hash_algorithm must be either 'argon2id' or 'bcrypt'"
            )
        if self.password_min_length < 8:
            raise ValueError("password_min_length must be at least 8")
        if self.temporary_password_length < self.password_min_length:
            raise ValueError(
                "temporary_password_length must not be shorter than "
                "password_min_length"
            )
        for name in (
            "max_login_failures",
            "lock_minutes",
            "invite_ttl_hours",
            "temporary_session_ttl_seconds",
            "session_ttl_seconds",
        ):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be greater than 0")
        if not self.cookie_name.strip():
            raise ValueError("cookie_name must not be empty")
        if self.cookie_same_site.lower() not in {"strict", "lax", "none"}:
            raise ValueError("cookie_same_site must be strict, lax, or none")
        self.cookie_same_site = self.cookie_same_site.lower()
        if self.cookie_same_site == "none" and not self.cookie_secure:
            raise ValueError(
                "cookie_secure must be enabled when cookie_same_site is none"
            )
        self.allowed_email_domains = [
            domain.strip().lower().lstrip("@")
            for domain in self.allowed_email_domains
            if domain.strip()
        ]


@dataclass
class StorageConfig(BaseParameters):
    __cfg_type__ = "app"

    vector: Optional[VectorStoreConfig] = field(
        default_factory=lambda: ChromaVectorConfig(),
        metadata={
            "help": _("default vector type"),
        },
    )
    graph: Optional[TuGraphStoreConfig] = field(
        default=None,
        metadata={
            "help": _("default graph type"),
        },
    )
    full_text: Optional[ElasticsearchStoreConfig] = field(
        default=None,
        metadata={
            "help": _("default full text type"),
        },
    )


@dataclass
class RagParameters(BaseParameters):
    """Rag configuration."""

    __cfg_type__ = "app"

    chunk_size: Optional[int] = field(
        default=500,
        metadata={"help": _("Whether to verify the SSL certificate of the database")},
    )
    chunk_overlap: Optional[int] = field(
        default=50,
        metadata={
            "help": _(
                "The default thread pool size, If None, use default config of python "
                "thread pool"
            )
        },
    )
    similarity_top_k: Optional[int] = field(
        default=10,
        metadata={"help": _("knowledge search top k")},
    )
    similarity_score_threshold: Optional[float] = field(
        default=0.0,
        metadata={"help": _("knowledge search top similarity score")},
    )
    query_rewrite: Optional[bool] = field(
        default=False,
        metadata={"help": _("knowledge search rewrite")},
    )
    max_chunks_once_load: Optional[int] = field(
        default=10,
        metadata={"help": _("knowledge max chunks once load")},
    )
    max_threads: Optional[int] = field(
        default=1,
        metadata={"help": _("knowledge max load thread")},
    )
    rerank_top_k: Optional[int] = field(
        default=3,
        metadata={"help": _("knowledge rerank top k")},
    )
    storage: StorageConfig = field(
        default_factory=lambda: StorageConfig(),
        metadata={"help": _("Storage configuration")},
    )
    knowledge_graph_chunk_search_top_k: Optional[int] = field(
        default=5,
        metadata={"help": _("knowledge graph search top k")},
    )
    kg_enable_summary: Optional[bool] = field(
        default=False,
        metadata={"help": _("graph community summary enabled")},
    )
    llm_model: Optional[str] = field(
        default=None,
        metadata={"help": _("kg extract llm model")},
    )
    kg_extract_top_k: Optional[int] = field(
        default=5,
        metadata={"help": _("kg extract top k")},
    )
    kg_extract_score_threshold: Optional[float] = field(
        default=0.3,
        metadata={"help": _("kg extract score threshold")},
    )
    kg_community_top_k: Optional[int] = field(
        default=50,
        metadata={"help": _("kg community top k")},
    )
    kg_community_score_threshold: Optional[float] = field(
        default=0.3,
        metadata={"help": _("kg_community_score_threshold")},
    )
    kg_triplet_graph_enabled: Optional[bool] = field(
        default=True,
        metadata={"help": _("kg_triplet_graph_enabled")},
    )
    kg_document_graph_enabled: Optional[bool] = field(
        default=True,
        metadata={"help": _("kg_document_graph_enabled")},
    )
    kg_chunk_search_top_k: Optional[int] = field(
        default=5,
        metadata={"help": _("kg_chunk_search_top_k")},
    )
    kg_extraction_batch_size: Optional[int] = field(
        default=3,
        metadata={"help": _("kg_extraction_batch_size")},
    )
    kg_community_summary_batch_size: Optional[int] = field(
        default=20,
        metadata={"help": _("kg_community_summary_batch_size")},
    )
    kg_embedding_batch_size: Optional[int] = field(
        default=20,
        metadata={"help": _("kg_embedding_batch_size")},
    )
    kg_similarity_top_k: Optional[int] = field(
        default=5,
        metadata={"help": _("kg_similarity_top_k")},
    )
    kg_similarity_score_threshold: Optional[float] = field(
        default=0.7,
        metadata={"help": _("kg_similarity_score_threshold")},
    )
    kg_enable_text_search: Optional[bool] = field(
        default=False,
        metadata={"help": _("kg_enable_text_search")},
    )
    kg_text2gql_model_enabled: Optional[bool] = field(
        default=False,
        metadata={"help": _("kg_text2gql_model_enabled")},
    )
    kg_text2gql_model_name: Optional[str] = field(
        default=None,
        metadata={"help": _("text2gql_model_name")},
    )
    bm25_k1: Optional[float] = field(
        default=2.0,
        metadata={"help": _("bm25_k1")},
    )
    bm25_b: Optional[float] = field(
        default=0.75,
        metadata={"help": _("bm25_b")},
    )


@dataclass
class AgentContextParameters(BaseParameters):
    """Agent context-window management configuration."""

    __cfg_type__ = "service"

    max_context_tokens: Optional[int] = field(
        default=DEFAULT_MAX_CONTEXT_TOKENS,
        metadata={
            "help": _(
                "Maximum context-window tokens for agent calls. "
                "Non-positive values fall back to the default context budget."
            )
        },
    )
    reserved_tokens: int = field(
        default=4096,
        metadata={"help": _("Tokens reserved for model output")},
    )
    warning_threshold: float = field(
        default=0.70,
        metadata={"help": _("Context usage ratio that triggers light compaction")},
    )
    error_threshold: float = field(
        default=0.90,
        metadata={"help": _("Context usage ratio that triggers LLM compaction")},
    )
    critical_threshold: float = field(
        default=0.95,
        metadata={"help": _("Context usage ratio considered critical")},
    )
    min_keep_recent_rounds: int = field(
        default=3,
        metadata={"help": _("Minimum recent ReAct rounds to keep uncompressed")},
    )
    max_observation_age_rounds: int = field(
        default=5,
        metadata={"help": _("Observation age before micro-compaction can truncate")},
    )
    truncated_observation_max_chars: int = field(
        default=200,
        metadata={"help": _("Maximum chars kept for old compacted observations")},
    )
    min_keep_tokens: int = field(
        default=10000,
        metadata={"help": _("Minimum tokens to keep when dropping old rounds")},
    )
    max_compact_failures: int = field(
        default=3,
        metadata={"help": _("Consecutive compaction failures before circuit break")},
    )
    max_parallel_subagents: int = field(
        default=_DEFAULT_MAX_PARALLEL_SUBAGENTS,
        metadata={
            "help": _(
                "Max concurrent sub-agents per dispatch_parallel_tasks call. "
                "Higher values fan out more sub-tasks at once but multiply "
                "token cost. The DBGPT_MAX_PARALLEL_SUBAGENTS environment "
                "variable overrides this value."
            )
        },
    )

    def __post_init__(self):
        if self.max_context_tokens is None or self.max_context_tokens <= 0:
            self.max_context_tokens = DEFAULT_MAX_CONTEXT_TOKENS

        env_value = os.getenv(_MAX_PARALLEL_SUBAGENTS_ENV_VAR)
        if env_value is not None:
            try:
                parsed_env_value = int(env_value)
            except ValueError:
                logger.warning(
                    "Ignoring invalid %s=%r; using configured value %s",
                    _MAX_PARALLEL_SUBAGENTS_ENV_VAR,
                    env_value,
                    self.max_parallel_subagents,
                )
            else:
                if parsed_env_value > 0:
                    self.max_parallel_subagents = parsed_env_value
                else:
                    logger.warning(
                        "Ignoring non-positive %s=%r; using configured value %s",
                        _MAX_PARALLEL_SUBAGENTS_ENV_VAR,
                        env_value,
                        self.max_parallel_subagents,
                    )

        if self.max_parallel_subagents <= 0:
            logger.warning(
                "Invalid max_parallel_subagents=%s; using default %s",
                self.max_parallel_subagents,
                _DEFAULT_MAX_PARALLEL_SUBAGENTS,
            )
            self.max_parallel_subagents = _DEFAULT_MAX_PARALLEL_SUBAGENTS


@dataclass
class ServiceWebParameters(BaseParameters):
    __cfg_type__ = "service"
    host: str = field(default="0.0.0.0", metadata={"help": _("Webserver deploy host")})
    port: int = field(
        default=5670, metadata={"help": _("Webserver deploy port, default is 5670")}
    )
    light: Optional[bool] = field(
        default=False, metadata={"help": _("Run Webserver in light mode")}
    )
    controller_addr: Optional[str] = field(
        default=None,
        metadata={
            "help": _(
                "The Model controller address to connect. If None, read model "
                "controller address from environment key `MODEL_SERVER`."
            )
        },
    )
    database: BaseDatasourceParameters = field(
        default_factory=lambda: SQLiteConnectorParameters(
            path="pilot/meta_data/dbgpt.db"
        ),
        metadata={
            "help": _(
                "Database connection config, now support SQLite, OceanBase and MySQL"
            )
        },
    )
    model_storage: Optional[str] = field(
        default=None,
        metadata={
            "help": _(
                "The storage type of model configures, if None, use the default "
                "storage(current database). When you run in light mode, it will not "
                "use any storage."
            ),
            "valid_values": ["database", "memory"],
        },
    )
    trace: Optional[TracerParameters] = field(
        default=None,
        metadata={
            "help": _("Tracer config for web server, if None, use global tracer config")
        },
    )
    log: Optional[LoggingParameters] = field(
        default=None,
        metadata={
            "help": _(
                "Logging configuration for web server, if None, use global config"
            )
        },
    )
    disable_alembic_upgrade: Optional[bool] = field(
        default=False,
        metadata={
            "help": _(
                "Whether to disable alembic to initialize and upgrade database metadata"
            )
        },
    )
    db_ssl_verify: Optional[bool] = field(
        default=False,
        metadata={"help": _("Whether to verify the SSL certificate of the database")},
    )
    default_thread_pool_size: Optional[int] = field(
        default=None,
        metadata={
            "help": _(
                "The default thread pool size, If None, use default config of python "
                "thread pool"
            )
        },
    )
    remote_embedding: Optional[bool] = field(
        default=False,
        metadata={
            "help": _(
                "Whether to enable remote embedding models. If it is True, you need"
                " to start a embedding model through `dbgpt start worker --worker_type "
                "text2vec --model_name xxx --model_path xxx`"
            )
        },
    )
    remote_rerank: Optional[bool] = field(
        default=False,
        metadata={
            "help": _(
                "Whether to enable remote rerank models. If it is True, you need"
                " to start a rerank model through `dbgpt start worker --worker_type "
                "text2vec --rerank --model_name xxx --model_path xxx`"
            )
        },
    )
    awel_dirs: Optional[str] = field(
        default=None,
        metadata={"help": _("The directories to search awel files, split by `,`")},
    )
    new_web_ui: bool = field(
        default=True,
        metadata={"help": _("Whether to use the new web UI, default is True")},
    )
    model_cache: ModelCacheParameters = field(
        default_factory=ModelCacheParameters,
        metadata={"help": _("Model cache configuration")},
    )
    embedding_model_max_seq_len: Optional[int] = field(
        default=512,
        metadata={
            "help": _("The max sequence length of the embedding model, default is 512")
        },
    )
    agent_context: AgentContextParameters = field(
        default_factory=AgentContextParameters,
        metadata={"help": _("Agent context-window management configuration")},
    )
    cors_allowed_origins: str = field(
        default="*",
        metadata={
            "help": _(
                "Comma-separated allowed CORS origins. Default '*' allows all "
                "(any website can read API responses cross-origin). Set to "
                "explicit origins to restrict, e.g. "
                "http://localhost:3000,https://your-app.com."
            )
        },
    )


@dataclass
class ServiceConfig(BaseParameters):
    __cfg_type__ = "service"

    web: ServiceWebParameters = field(
        default_factory=ServiceWebParameters,
        metadata={"help": _("Web service configuration")},
    )
    model: ModelServiceConfig = field(
        default_factory=ModelServiceConfig,
        metadata={"help": _("Model service configuration")},
    )


@dataclass
class ApplicationConfig(BaseParameters):
    """Application configuration."""

    hooks: List[HookConfig] = field(
        default_factory=list,
        metadata={
            "help": _(
                "Configuration hooks, which will be executed before the configuration "
                "loading"
            ),
        },
    )

    system: SystemParameters = field(
        default_factory=SystemParameters,
        metadata={
            "help": _("System configuration"),
        },
    )
    auth: AuthParameters = field(
        default_factory=AuthParameters,
        metadata={"help": _("Authentication configuration")},
    )
    service: ServiceConfig = field(default_factory=ServiceConfig)
    models: ModelsDeployParameters = field(
        default_factory=ModelsDeployParameters,
        metadata={
            "help": _("Model deployment configuration"),
        },
    )
    serves: List[BaseServeConfig] = field(
        default_factory=list,
        metadata={
            "help": _("Serve configuration"),
        },
    )
    rag: RagParameters = field(
        default_factory=lambda: RagParameters(),
        metadata={"help": _("Rag Knowledge Parameters")},
    )
    app: GPTsAppConfig = field(
        default_factory=lambda: GPTsAppConfig(),
        metadata={"help": _("GPTs application configuration")},
    )
    trace: TracerParameters = field(
        default_factory=TracerParameters,
        metadata={
            "help": _("Global tracer configuration"),
        },
    )
    log: LoggingParameters = field(
        default_factory=LoggingParameters,
        metadata={
            "help": _("Logging configuration"),
        },
    )
