"""
EndPointBlank Python Library
============================

Endpoint tracking, authorization, and error reporting for Python web applications.

Quick start::

    import end_point_blank as epb

    epb.configure(
        client_id="your-client-id",
        client_secret="your-client-secret",
        app_name="my-app",
        application_version="1.0.0",  # required to register endpoints
        environment="production",
    )

    # WSGI middleware. This is Flask; for any other WSGI app, use
    # app = ReportInteractionMiddleware(app)
    from end_point_blank.middleware.report_interaction import ReportInteractionMiddleware
    app.wsgi_app = ReportInteractionMiddleware(app.wsgi_app)

    # Flask decorators
    from end_point_blank.flask import authenticated, authorized, versioned

    # Register your endpoints once, after every route is defined
    from end_point_blank.flask import register_flask_endpoints
    register_flask_endpoints(app)

    # Django middleware: add "end_point_blank.django.ReportInteractionMiddleware"
    # to settings.MIDDLEWARE

"""

from .configuration import (
    _UNSET,
    Configuration,
    LogMode,
    _Unset,
    _validate_cache_ttl,
    _validate_derive_base_url,
)
from .configuration_error import ConfigurationError
from .token_unavailable_error import TokenUnavailableError
from .tokens.token_result import TokenOutcome, TokenResult
from .unauthorized_error import UnauthorizedError

VERSION = "0.14.1"


def configure(
    *,
    client_id: str = None,
    client_secret: str = None,
    base_url: str = None,
    environment: str = None,
    app_name: str = None,
    worker_count: int = None,
    log_mode: LogMode = None,
    version_finder=None,
    application_version: str = None,
    token_ttl: int = None,
    cache_ttl: int | _Unset = _UNSET,
    trust_proxy_headers: bool = None,
    masking_rules=None,
    mask_hook=None,
    derive_base_url_from_client_id: bool = None,
) -> None:
    """
    Configure the EndPointBlank library.

    All parameters are optional; only supplied values are updated. Passing
    ``None`` is the same as omitting an argument, except for ``cache_ttl``,
    where ``None`` raises.

    :param client_id: Your EndPointBlank client ID.
    :param client_secret: Your EndPointBlank client secret.
    :param base_url: Override the API base URL (default: ``https://endpointblank.com/api``).
    :param environment: Runtime environment name (e.g. ``"production"``).
    :param app_name: Application name reported to the API.
    :param worker_count: Number of background worker threads for delayed writing (default: 4).
    :param log_mode: :class:`~end_point_blank.configuration.LogMode` — ``DIRECT`` or ``DELAYED``.
    :param version_finder: Optional callable ``(environ) -> str | None`` for custom version detection.
    :param application_version: Override application version sent in endpoint updates.
    :param token_ttl: Optional access token TTL in seconds sent to the token endpoint.
    :param cache_ttl: Seconds a successful authorization is cached. Omit it
        for the default of 300; ``0`` disables the cache. ``None``, a negative
        number, or anything that is not an ``int`` (a ``float``, a ``str``, a
        ``bool``) raises ``ValueError`` here, before any setting from this
        call is applied.
    :param trust_proxy_headers: Whether the per-request ``scheme``/``host``/``port``
        report honors ``X-Forwarded-Proto``/``-Host``/``-Port`` (default: ``True``).
        Set to ``False`` on a directly-exposed deployment with no proxy in front.
    :param masking_rules: List of masking rule dicts (``target``/``path``/``regex``/``replacement_value``).
    :param mask_hook: Optional callable ``(payload, record_type) -> payload`` run after rule-based masking.
    :param derive_base_url_from_client_id: When neither ``base_url`` nor
        ``ENDPOINTBLANK_BASE_URL`` is set, call ``https://<slug>.in.endpointblank.com``
        for a slug-prefixed ``client_id`` (default: ``False``; see the README's
        "Intake hostname from ``client_id``"). Anything but ``True`` or ``False``
        raises ``ValueError`` here, before any setting from this call is applied.
    """
    # Checked before anything is assigned, so a rejected call leaves the
    # configuration exactly as it was.
    if cache_ttl is not _UNSET:
        _validate_cache_ttl(cache_ttl)
    if derive_base_url_from_client_id is not None:
        _validate_derive_base_url(derive_base_url_from_client_id)

    config = Configuration()
    if client_id is not None:
        config.client_id = client_id
    if client_secret is not None:
        config.client_secret = client_secret
    if base_url is not None:
        config.base_url = base_url
    if environment is not None:
        config.environment = environment
    if app_name is not None:
        config.app_name = app_name
    if worker_count is not None:
        config.worker_count = worker_count
    if log_mode is not None:
        config.log_mode = log_mode
    if version_finder is not None:
        config.version_finder = version_finder
    if application_version is not None:
        config.application_version = application_version
    if token_ttl is not None:
        config.token_ttl = token_ttl
    if cache_ttl is not _UNSET:
        config.cache_ttl = cache_ttl
    if trust_proxy_headers is not None:
        config.trust_proxy_headers = trust_proxy_headers
    if masking_rules is not None:
        config.masking_rules = masking_rules
    if mask_hook is not None:
        config.mask_hook = mask_hook
    if derive_base_url_from_client_id is not None:
        config.derive_base_url_from_client_id = derive_base_url_from_client_id


__all__ = [
    "configure",
    "Configuration",
    "ConfigurationError",
    "LogMode",
    # Named alongside ``UnauthorizedError`` for the same reason: a caller has to
    # be able to write the type down in order to handle the failure.
    "TokenOutcome",
    "TokenResult",
    "TokenUnavailableError",
    "UnauthorizedError",
    "VERSION",
]
