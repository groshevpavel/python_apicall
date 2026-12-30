"""Error messages shared by request validation, execution and processors."""

# Client configuration and lifecycle
INVALID_CLIENT_NAME = "Expected a non-empty client name"
INVALID_BASE_URL = "Invalid base URL"
INVALID_SSL_CONTEXT = "Expected a boolean or SSLContext"
INVALID_TIMEOUT = "Timeout must be finite and positive"
CLIENT_CLOSED = "API client is closed"
WRONG_EVENT_LOOP = "API client belongs to another event loop"
CLOSE_DURING_CALL = "Cannot close a client from its own call"

# Paths and query parameters
EXPECTED_PATH_STRING = "Expected a path string"
INVALID_PATH = "Invalid request path"
UNSAFE_PATH = "Unsafe request path"
EXCESSIVE_URL_ENCODING = "Too many URL encoding levels"
INVALID_PLACEHOLDER = "Invalid path placeholder"
INVALID_PATH_VALUE_TYPE = "Expected a string or integer path value"
INVALID_PATH_VALUE = "Invalid path value"
PATH_PARAMETER_MISMATCH = "Path parameters do not match the template"
PATH_OUTSIDE_BASE_URL = "Path outside base URL"
INVALID_QUERY_PARAMETER = "Invalid query parameter"
INVALID_QUERY_VALUE = "Invalid query value"

# Headers and authentication
INVALID_HEADERS = "Invalid HTTP headers"
DUPLICATE_HEADERS = "Duplicate HTTP headers"
INVALID_HEADER_NAME = "Invalid or reserved header"
INVALID_HEADER_VALUE = "Invalid HTTP header value"
INVALID_CREDENTIALS = "Expected a username and password pair"
CONFLICTING_AUTHORIZATION = "Conflicting authorization"
INVALID_TOKEN_PROVIDER = "Expected a callable token provider"
INVALID_BEARER_TOKEN = "Invalid bearer token"

# Pending calls and request bodies
CALL_ALREADY_STARTED = "Pending call already started"
DUPLICATE_PARAMETER = "Duplicate call parameter"
CONFLICTING_CHANNELS = "Conflicting request channels"
EXPECTED_MAPPING = "Expected a mapping"
CONFLICTING_BODIES = "Conflicting request bodies"
INVALID_JSON = "Invalid JSON value"
INVALID_CONTENT = "Expected text, bytes or an async byte stream"
STREAM_ALREADY_USED = "Request stream already used"

# Forms and file uploads
INVALID_FORM_FIELD = "Invalid form field"
EMPTY_FORM_SEQUENCE = "Empty form field sequence"
INVALID_FORM_VALUE = "Invalid form value"
INVALID_FORM_NUMBER = "Invalid form number"
EMPTY_FILES = "Expected at least one file"
INVALID_FILE_FIELD = "Invalid file field"
INVALID_FILE_TUPLE = "Invalid file tuple"
INVALID_FILENAME = "Expected a filename"
INVALID_MEDIA_TYPE = "Expected a media type"
INVALID_FILE_CONTENT = "Expected a binary file or bytes"

# Processor pipelines
INVALID_PROCESSOR = "Expected a single-argument processor"
AMBIGUOUS_PROCESSOR = "Ambiguous processor signature"
INVALID_PREPROCESSOR_RESULT = "A preprocessor must return RequestSpec"
TARGET_CHANGED = "A preprocessor changed the target"
GRAPHQL_DATA_CHANGED = "A preprocessor changed GraphQL data"
EXPECTED_FIELD_MAPPING = "Expected a mapping for field selection"
MISSING_FIELD = "Missing field"

# GraphQL documents and builders
INVALID_GRAPHQL_PATH = "Expected a static GraphQL path"
INVALID_GRAPHQL_DOCUMENT = "Expected a non-empty GraphQL document"
INVALID_OPERATION_NAME = "Expected a non-empty GraphQL operation name"
CONFLICTING_GRAPHQL_SOURCES = "Conflicting GraphQL sources"
ASYNC_GRAPHQL_BUILDER = "Expected a synchronous GraphQL builder"
POSITIONAL_BUILDER_ARGUMENTS = "Only named builder arguments are supported"
INVALID_GRAPHQL_PAYLOAD = "Invalid GraphQL request body"
INVALID_GRAPHQL_HEADERS = "Expected HTTPX headers for GraphQL"

# Retry policies
INVALID_INTERVAL = "Expected a finite non-negative interval"
INVALID_MAX_ATTEMPTS = "max_attempts must be a positive integer"
UNSUPPORTED_RETRY_METHOD = "Unsupported retry method"
INVALID_RETRY_POLICY = "Expected RetryPolicy, AsyncRetrying or None"
UNSUPPORTED_RETRY_CALLBACK = "Unsupported AsyncRetrying callback"
MISSING_STOP_STRATEGY = "AsyncRetrying requires an explicit stop strategy"
INVALID_RETRY_STRATEGY = "Invalid AsyncRetrying strategy"
INVALID_RETRY_DECISION = "Expected a boolean from retry or stop"


def invalid_graphql_header(name: str) -> str:
    """
    Identify the reserved header without exposing its value.
    """

    return f"Invalid GraphQL header {name}"
