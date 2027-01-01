# Changelog

## 0.14.1

### Security

- **Masking rules apply to response bodies over 1024 characters (sc-1795).** The Django middleware's
  response record cut the body to 1024 characters before masking it. A longer JSON body no longer
  parsed, so a rule with a `path` (such as `$.password`) masked nothing and a value in the first
  1024 characters was sent as it was. The body is now masked whole and then cut. `mask_hook` also
  receives the whole body. The WSGI middleware (Flask) never sends a response body, and request
  bodies were already masked whole.

### Documentation

- **Versions are declared as `"1"`, not `"v1"`.** The endpoint registration
  examples used `"v1"`, which never matches the `"1"` read from a request. An
  endpoint already registered as `"v1"` should change to `"1"`: until it does,
  its calls are not counted against that version and its `Deprecation` and
  `Sunset` headers are never sent.

## 0.14.0

### Added

- **Managed clients carry an `owner_email` (sc-1567).** `ManagementClient.create_managed_client`
  and `create_client(managed=True)` take an optional `owner_email`, the person at your customer
  who will own the managed client, and the new `update_client(client_id, owner_email=...)`
  (`PATCH /api/v1/clients/:id`) changes it. Like every PATCH it carries no Idempotency-Key and is
  never retried after a 5xx or a lost connection. `Client` has an `owner_email` attribute.
- **The calling organization's id is kept from `/authorize` (sc-1571).**
  `RequestStore.get_source_organization_id()` returns `data[0].source_organization_id`, the
  caller's EndPointBlank organization id, cached with the source environment id so a cache hit has
  it too. `None`, without a log line, when intake is older than the field or the organization has
  no id. That `None` is cached like the id would be: after intake starts sending the field, a
  cached client and route keeps answering `None` until its entry expires (`cache_ttl`, 300 s by
  default). A cache entry of the earlier `(environment id, deprecation)` shape still authorizes,
  with no organization.
- **`ManagementClient.create_portal_session` signs a managed client's owner in to its
  EndPointBlank portal (sc-1574).** It calls `POST /api/v1/clients/:client_id/portal_sessions`
  and answers a `PortalSession` (`client_id`, `url`, `expires_at`, `return_url`): a single-use
  link that expires 60 seconds after it is minted, so mint it when the user clicks and redirect
  their browser to it. `url` is left out of its `repr`. `return_url` (optional) must equal one of
  your organization's claim return URLs; without it the request has no body. Refused with 404
  for a client that is not yours, and 422 (`client_not_managed`, `client_being_removed`,
  `owner_email_missing`, `return_url_not_registered`) for one that is not an unclaimed managed
  client open to claims with an owner email. The answer is never replayed: each call sends a new
  Idempotency-Key, and a reused one raises `IdempotencyReplayUnavailableError`, whose message now
  also says to create a new portal session with a new key.
- `ErrorCode` lists the API codes it was missing: `ALREADY_INVITED`, `INVITE_ACCEPTED`,
  `INVITE_NOT_OPEN`, `INVITE_RATE_LIMITED`, `NOT_AN_EMAIL_INVITE`, `CLIENT_BEING_REMOVED`,
  `CLIENT_NOT_REMOVABLE`, `RETURN_URL_NOT_REGISTERED` and `OWNER_EMAIL_MISSING`.

### Fixed

- **API key and token headers are never sent (sc-1626).** Request and response records already
  left out `Authorization`, `Proxy-Authorization`, `Cookie` and `Set-Cookie` (sc-1470). They now
  also leave out `X-Api-Key`, `Api-Key`, `X-Auth-Token`, `X-Access-Token`, `X-Refresh-Token`,
  `X-Amz-Security-Token`, `X-Csrf-Token`, `X-Xsrf-Token`, `X-Goog-Api-Key` and
  `Ocp-Apim-Subscription-Key`, in any letter case. Every SDK and intake drop the same set.
- **A failed authorization no longer leaves an earlier caller in the `RequestStore`.**
  `EndpointAuthorize.authorize` clears the source environment id, organization id and
  deprecation before it asks, and `RequestStore.set` (which both middlewares call when a request
  arrives) drops them from the arriving environ, so a refused or failed authorization cannot name
  a previous caller.

## 0.13.1

### Security

- **Request and response records no longer carry credentials or cookies
  (sc-1470).** `RequestWriter` copied every `HTTP_*` key of the WSGI environ
  into the record it sends to EndPointBlank, so unless you had written a
  masking rule for it, a caller's `Authorization` header (Basic
  `client_id:secret` or a bearer token) landed in your request log there.
  `RequestWriter` now drops `Authorization`, `Proxy-Authorization` and
  `Cookie`, and `ResponseWriter` drops `Set-Cookie`, in any letter case,
  before masking runs, so they are not in the payload the rules and hook
  receive, and they are not sent at all. The list is `SENSITIVE_HEADERS` in
  `end_point_blank.sensitive_headers`. A masking rule that targeted one of
  these headers now has nothing to match and can be removed. Records sent by
  earlier versions may hold these values; rotate any client secret a caller
  sent while it was in use.

### Upgrading

- A `mask_hook` that reads `Authorization`, `Proxy-Authorization`, `Cookie` or
  `Set-Cookie` from `headers` now finds it absent; guard the lookup.

### Added

- **`ManagementClient.send_claim_invite` takes an optional `return_to` (sc-1515).** Once your
  customer claims the managed client, EndPointBlank redirects their browser to `return_to`. It
  must equal, byte for byte, a claim return URL your organization registered in EndPointBlank;
  otherwise the API answers 422 `return_to_not_registered`, raised as `RequestRefusedError` and
  now listed in `ErrorCode` as `RETURN_TO_NOT_REGISTERED`. It is sent only when given, so a call
  without it sends the same request as before.

## 0.13.0

### Added

- **`end_point_blank.management.ManagementClient`, a client for the organization management API
  (sc-1502).** A target organization can now script its setup instead of hand-rolling HTTP calls:
  the organization (`get_organization`), API packages and what they publish, the endpoint lookup,
  clients (invites, with optional contacts, pre-assigned `packages` and `grants`, and managed
  clients), package assignments, direct grants, applications, environments, application
  environments, runtime credentials (create, rotate, revoke) and claim invites, plus
  `for_managed_client(id)` for the same application/environment/credential calls on a managed
  client under `/api/v1/clients/<id>/...`. Answers are typed dataclasses; every list has a
  one-page `list_*` returning a `Page` and an auto-paging `iter_*` generator.

  It is separate from the runtime SDK: configured only by its constructor (default base URL
  `https://app.endpointblank.com`), it sends only the management key, as
  `Authorization: Bearer epb_mk_...`, and refuses anything else at construction with
  `ConfigurationError` (including a key with a line break, space or other character app_portal
  never mints). An id that is empty or made only of dots (`.`, `..`) raises `ValueError` before
  any request, so it can never resolve to a different route. The key is redacted from its `repr` and never appears in an error or a
  log line; a credential's `client_secret` is returned to the caller and never logged or shown
  in a `repr`. Every POST carries an `Idempotency-Key` (generated, or the caller's), reused on
  automatic retries: a 429 after `Retry-After`, and a 5xx or lost connection for GET, DELETE and
  POST (never PATCH), up to `max_retries` (default 2, `0` to turn off). Errors are raised as
  `ManagementApiError` subclasses carrying `code`, `message`, `details`, `status` and
  `retry_after`; unknown codes are raised with the code as sent. Uses the SDK's existing
  `requests` session; no new dependency.

## 0.12.0

### Breaking changes

- **Breaking: `Authorization.header` never falls back to HTTP Basic, and raises
  `TokenUnavailableError` when no token can be minted (sc-1469).** Earlier versions answered
  `Basic base64(client_id:client_secret)` whenever a token could not be obtained for the URL
  being called — EndPointBlank unreachable or timing out, a 401 for a revoked credential, a 4xx,
  a 5xx — so this service's own credential was sent to the *provider* it was calling. A client
  must never send its credential to a provider. Now:

  | call | now | before |
  | --- | --- | --- |
  | `Authorization.header(url)`, token available | `"Bearer <token>"` | same |
  | `Authorization.header(url)`, no token | raises `end_point_blank.TokenUnavailableError` | `"Basic <client_id:secret>"` |
  | `Authorization.header()` / `header(None)` / `header("")` | `TypeError` / `ValueError` | `"Basic <client_id:secret>"` |
  | `Authorization.header(url)`, `url` is not http or https with a host | `ValueError`, no request | a mint attempt |
  | `Authorization.header(url)`, `client_id` or `client_secret` missing | raises `end_point_blank.ConfigurationError`, no request | Basic `None:None` to intake, reported as a rejected credential |

  The error's message says the token could not be minted, why (unreachable/timeout, credential
  rejected, request refused, server error, each with its HTTP status when there is one), and that
  credentials are never sent to providers. The reason is one of a fixed set of texts shared by
  every EndPointBlank SDK: intake's response body, an exception's message and its class name are
  never copied into it. It carries `base_url`, `failure` (the outcome and status of the mint made
  for this call, as a `TokenResult` without its payload), `outcome` (its `TokenOutcome`) and
  `status` (its HTTP status, or `None`), and is exported from the package root. A mint that raises
  anything other than `ConfigurationError` is reported as this error with outcome
  `TRANSPORT_ERROR`, `unexpected` true, the text "the token request failed unexpectedly", and the
  exception as `cause`; every other instance has `unexpected` false. The reason is the one captured for this
  call: `AccessTokens.token_result(base_url)` answers it, so a concurrent mint on another thread
  cannot swap in its own reason.

  **userinfo, query and fragment are removed before the token request; they are never sent to
  intake, logged, or kept on the error.** Any of them can carry a secret, and intake refuses a
  `base_url` carrying one (422), so a URL with a query string could never be minted for anyway.
  `Authorization.header`, `AccessTokens.token`, `token_result`, `exists` and `last_failure`, and
  `GenerateAccessToken` all reduce the URL to scheme, host, port and path first, so cache and
  failure keys and log lines use that form, and `error.base_url` holds it (`None` if the URL could
  not be parsed). As in the Ruby gem's `TargetUrl.strip`, the scheme and host are lowercased and a
  default or empty port is dropped (`https://h:443/x` and `https://h:/x` are both sent as
  `https://h/x`); the path keeps the caller's spelling. A URL that is not http or https (`ftp`, `ws`, `wss`, `file`,
  `mailto` ...), has no host, or has a port that is not a number in 1..65535 is refused before any
  request:
  `AccessTokens.token_result` and `GenerateAccessToken.token_result` raise `ValueError`, while
  `AccessTokens.token` and `GenerateAccessToken.token` answer `None` as they do for any failure.
  `AccessTokens.token` and `last_failure` otherwise behave as before.

  **What to change:** always pass the URL you are about to call; catch `TokenUnavailableError`
  where you call `header` and fail or retry the outbound call rather than sending it — never
  build a Basic header yourself as a replacement. If you called `header()` with no argument to
  talk to EndPointBlank directly, the SDK's own intake calls (authorize, token minting, endpoint
  registration, the writers) still use Basic through an internal helper and need nothing from you.

- **A missing `client_id` or `client_secret` raises `end_point_blank.ConfigurationError` (sc-1469)**
  when the SDK builds its own Basic header for intake, instead of sending `None:None` — which
  intake answered with a 401 that was reported as a credential to re-issue. Nothing is sent.
  `Authorization.header` raises it as itself, not wrapped in `TokenUnavailableError`, and so do
  `AccessTokens.token`/`token_result` and `GenerateAccessToken.token`/`token_result`. Paths that
  must not crash the host application log it instead: endpoint registration
  (`register_flask_endpoints`, `register_django_endpoints`, `EndpointUpdate.update`) logs and
  returns; authenticate and authorize log and answer `None`, which `@authenticated` /
  `@authorized` refuse with 503 (it was a 401 from intake before); the writers log, as they did
  for every failure. Exported from the package root.

- **Only a request that never completed is a transport error (sc-1469).** The shared HTTP helper
  retries and answers `None` for a refused or dropped connection, DNS/TLS/proxy failures, a
  timeout or a body cut off mid-stream (`requests.ConnectionError`, `requests.Timeout`,
  `ChunkedEncodingError`). Every other `requests.RequestException` — `MissingSchema`,
  `InvalidURL`, `InvalidHeader`, a body that will not serialize — used to be retried three times
  and reported as `TRANSPORT_ERROR` ("intake could not be reached"). It is now raised at once:
  `GenerateAccessToken.token`/`token_result` and `AccessTokens.token`/`token_result` raise it, and
  `Authorization.header` reports it as `TokenUnavailableError` with `unexpected` true. The boot,
  request and background paths above (registration, authenticate/authorize and the writers) log it
  by class name only and carry on.

- **`Authorization.basic_credentials()` is deprecated (sc-1469)** and emits a
  `DeprecationWarning`: it is this service's own `client_id`/`client_secret`, only valid for its
  own EndPointBlank intake. Never send it to a provider; use `Authorization.header(base_url)`.

- **`BearerGenerate` is deprecated (sc-1469).** `BearerGenerate.generate()` and
  `BearerGenerate.auth_header()` now emit a `DeprecationWarning`: the header they build carries
  this service's own `client_id`/`client_secret` and is only valid for its own EndPointBlank
  intake. Never send it to a provider; use `Authorization.header(base_url)`.

### Added

- **The intake hostname can be derived from `client_id` (sc-1463), off by
  default.** New credentials carry their organization's slug as a prefix
  (`acima-x7k2mq.<random>`), and that organization's intake answers at
  `https://<slug>.in.endpointblank.com`. With the new
  `configure(derive_base_url_from_client_id=True)`, the SDK calls that hostname
  when neither `base_url` nor `ENDPOINTBLANK_BASE_URL` is set. It derives only
  when the part before the first `.` has the exact shape of an organization
  slug and something follows the dot
  (`end_point_blank.configuration.client_id_slug`, the same rule as
  app_portal's `Credentials.client_id_slug/1`); any other `client_id`,
  including a legacy `my.client`, calls `https://in.endpointblank.com` as
  before. The option defaults to `False` because `*.in.endpointblank.com` has
  no DNS or TLS in production yet; with it off, every `client_id` resolves
  exactly as in 0.11.0. It will default to `True` in a later release, once DNS
  and TLS are live. A value other than `True` or `False` is refused by
  `configure()` with `ValueError`, before any argument of that call is
  applied, and by assignment to `Configuration().derive_base_url_from_client_id`.
  `configure(derive_base_url_from_client_id=None)` is the same as leaving it
  out, as for every argument except `cache_ttl`. The logs hostname
  (`log_base_url`) is never derived.
- **Every call to intake sends `x-epb-sdk: python/<version>` (sc-1463)**, with
  this library's `VERSION`. intake ignores it today; it will record the oldest
  version seen per credential for the move gate. **This release is not that
  gate's minimum Python version:** derivation is off by default here, so a host
  on this version with the default config keeps calling `in.endpointblank.com`
  after its organization moves. The minimum is the release that turns
  `derive_base_url_from_client_id` on by default.

### Unchanged

- A 503 or a 429 from intake is never cached (sc-1463 conformance, now pinned
  by tests): the authorization cache stores only a 201, and the token cache
  stores only a minted token, so the next call asks intake again. The token
  cache is still keyed on the `base_url` the mint response returns, and a 2xx
  without one is still a failed mint (`TokenOutcome.SERVER_ERROR` with the real
  2xx status). intake sends `base_url` on every successful mint.

### Security

- **The authenticate command no longer logs the caller's `Authorization`
  header (sc-1469).** Earlier versions wrote `Authenticating request: <method>
  <path> with client_auth: <header>` at INFO for every authenticated request,
  so a caller's Basic `client_id:secret` or bearer token landed in the host
  application's logs. The line now carries only the method and path. If you
  ran an earlier version with INFO logging on, scrub those log lines and
  rotate any client secrets that appear in them.

## 0.11.0

### Changed

- **`cache_ttl` follows the rule sc-970 set for all five SDKs, and a bad value fails in
  `configure()` (sc-970).** The JS, Java, Elixir, Python and Rails SDKs disagreed about what a
  `cache_ttl` that was not a positive integer meant, and this SDK disagreed with itself: an
  explicit `None` did one thing through `configure()` and another when assigned directly. The
  rule now:

  | `cache_ttl` | now | before |
  | --- | --- | --- |
  | omitted | the default, 300 seconds | same |
  | `0` | authorization cache disabled | same |
  | a positive `int` | that many seconds | same |
  | `configure(cache_ttl=None)` | `ValueError` | ignored, as if omitted: the value already set (default 300) stayed |
  | `Configuration().cache_ttl = None` | `ValueError` on assignment | stored; `TypeError` on the next `@authorized` request |
  | a negative number | `ValueError` | cache silently disabled, the same as `0` |
  | a `float` (`3.5`, `300.0`) | `ValueError` | used as a fractional TTL |
  | a `str` (`"60"`) | `ValueError` | stored; `TypeError` on the next `@authorized` request |
  | a `bool` | `ValueError` | `True` was a one-second TTL, `False` disabled the cache |

  **An application that starts today can fail to start on this version.** If you pass a negative
  number to turn the cache off, pass `0`. If you pass `cache_ttl=None` to mean "the default" (for
  example from an unset setting), leave the argument out. If you read the TTL from an environment
  variable, convert it with `int(...)`.

  `configure()` checks `cache_ttl` before it applies any argument, so a rejected call changes
  nothing. `cache_ttl` is the only `configure()` argument where `None` is not the same as leaving
  it out; every other argument still treats `None` as omitted. `Configuration.cache_ttl` is now a
  property, validated on assignment.

### Fixed

- **Runtime `cache_ttl` changes now apply to already-cached entries (sc-755).**
  `AuthenticationCache` only ever consulted `cache_ttl` at `store()` time, baking a fixed expiry
  into each entry. Lowering `cache_ttl` at runtime (e.g. to make a revocation take effect sooner)
  did nothing to entries already cached — they kept answering until their original expiry, up to
  the old TTL, not the new one. Setting `cache_ttl` to `0` or below did nothing either: an entry
  cached before disabling stayed a hit until its original expiry, since `store()` was the only
  place the TTL was ever consulted.

  Each entry now records its write time, and validity is re-derived on every read against the
  *currently* configured `cache_ttl`, anchored to that write time — not by comparing remaining
  time against the entry's original fixed expiry, which can wrongly look valid again once enough
  real time has passed for the remaining-to-original-expiry window to coincidentally fall back
  under a new, shorter TTL. Concretely: lowering `cache_ttl` shortens the remaining life of
  entries already cached (applies on their next read), and raising it never extends an entry past
  the expiry it was written with.

  A `cache_ttl` of `0` disables the cache (so did a negative value, until sc-970 above made it a
  `ValueError`). Whenever a read (`retrieve`/`exists`) or a
  `store()` *observes* the cache disabled, it clears the **entire** cache — every entry, not only
  the one looked up or written — and a `store()` performed while disabled inserts nothing. This
  matches the Elixir SDK's sc-660 `AuthCache.clear/0` and closes the gap a per-entry-only delete
  left open: a revoked grant on an untouched key could otherwise answer again once `cache_ttl` was
  raised back up. Known, documented limit: a disable followed by a re-enable with **no** cache read
  or store in between flushes nothing, since nothing observes the disabled state to trigger the
  clear — there is no configure-time flushing.

  The cache is per **process** (`AuthenticationCache` is a process-local singleton), and so is
  this trigger: under a multi-worker server (gunicorn, uWSGI, …) each worker holds its own cache,
  and a disabled read or store in one worker clears only that worker's cache. There is no single
  action that flushes every worker; each must itself see a disabled read or store before its own
  cache is cleared.

  This story left `Configuration().cache_ttl = None` raising `TypeError` on the next read. sc-970,
  under Changed above, makes it a `ValueError` at assignment and settles `None` across the SDKs.

- **Errors, logs and responses name their caller again (sc-473).**
  `EndpointAuthorize` read only `deprecation` from intake's `201`. The caller's
  source application environment, which intake sends as
  `data[0].source_application_environment_id`, was never read, and nothing
  called `RequestStore.set_source_application_environment_id`. So every
  response, log and error row this SDK wrote sent
  `source_application_environment_id: null`, and EndPointBlank's error page
  showed "—" as the Client of every error it reported. `@authorized` now reads
  the id, in Flask and Django, and stores it on the request. The id is cached
  with the deprecation block, so a cached authorization names the caller too.
  A `201` that carries no id still authorizes the request, but logs an error
  instead of passing silently. This follows the Elixir SDK's fix (sc-463) and
  reads the key the Rails SDK reads.

## 0.10.0

### Fixed

- **Flask's `@authenticated` sent the URL, not the route.** The decorator sent
  `request.path` — `/students/42` — where its own `@authorized` sibling, sitting
  in the next file, recovered the matched rule from Werkzeug and normalized it to
  `/students/{student_id}`. Django's two decorators already shared one helper and
  were never affected.

  EndPointBlank resolves the endpoint row before it considers the credential, and
  `Intake.Apis.get_endpoint/3` matches `path` with SQL `=`. No endpoint is
  registered under `/students/42`, so the lookup found nothing and the caller was
  refused — with a **grant** error. A path problem presented as a permissions
  problem, which is the reason to read this entry even if you thought your
  credentials were the issue.

  Two things kept it hidden:

  - An application whose routes take no parameters was never affected. With
    nothing to lose, `/health` and the pattern `/health` are the same string, so
    the wrong code sent the right value.
  - Until 0.9.0 the authenticate call was refused earlier, for an unrelated
    reason: it posted the request method as `action`, and intake answered `401
    invalid_params` before the path was ever consulted. Fixing that is what let
    the request reach endpoint resolution, so this is the next thing a Flask
    integrator meets on a parameterized route.

  If you worked around this by putting `@authorized` on routes you meant to only
  authenticate, you can now use the decorator you meant.

### Changed

- **One spelling of path normalization, for the whole SDK.** There were two
  byte-identical copies of the conversion — one in `flask/authorized.py`, one in
  `django/decorators.py` — and a third site, `flask/authenticated.py`, that
  needed it and did not have it. They are now a single
  `commands.route_path.normalize_route_pattern`, with `flask/_route_path.py`
  holding the one decision Flask has to make that Django does not (recovering the
  rule from `url_rule`, falling back to the concrete path when nothing matched).
  Both Flask decorators go through it, so they cannot disagree again without
  `tests/flask/test_route_path.py` failing.

  This is a refactor with no behavioural change for `@authorized` or for either
  Django decorator; only Flask's `@authenticated` sends anything different.

- The normalizer's agreement with intake is now pinned rather than assumed.
  `normalize_route_pattern` emits `{name}`; intake's canonical form is `:name`,
  and its `Intake.PathNormalizer` rewrites `{name}` on **both** sides — at
  registration and on the authorize request — so the two spellings meet.
  `tests/commands/test_route_path.py` transcribes that normalizer and asserts
  what the SDK emits survives it, including the two negative cases that matter:
  a raw `<int:id>` passes through intake untouched and matches nothing, and so
  does a concrete `/students/42`. It also pins what the SDK must **not** do —
  intake trims no trailing slash and folds no case, so a path this SDK "tidied"
  would be a path `get_endpoint/3` could never find.

## 0.9.0

### Fixed

- **`@authenticated` could never succeed.** `BasicAuthenticate` posted the
  request method under the key `action`. Intake reads `http_method`: every
  clause of `AuthorizeAccess.authorize/1` pattern-matches that key, so a body
  without it falls through to the catch-all and the authorize controller renders
  401 `invalid_params`. The credential presented never mattered, because the
  request was rejected before any credential was considered. Any application
  using the Flask or Django `@authenticated` decorator against a real
  EndPointBlank was refused on every request; it now reaches the view.

  Two further keys were sent under names intake does not read. Neither failed
  loudly — they simply wrote nothing:

  | was sent as | is now sent as | what intake does with it | what you saw before |
  | --- | --- | --- | --- |
  | `action` | `http_method` | matches the endpoint being called | 401 on every authenticated request |
  | `version` | `endpoint_version` | records the version, and looks up its deprecation | version recorded as null, and the deprecation lookup asked about no version at all |
  | `ip_address` | `source_ip` | records `source_ip_address` on the authorization | the client address recorded as null on every authentication |

  The deprecation lookup is worth a caveat. Intake now performs it for an
  authenticated call, but the `@authenticated` decorators still do not read the
  `deprecation` block back out of the response the way `@authorized` does, so no
  `Deprecation` or `Sunset` header appears on an authenticated route yet. That
  is a separate gap and is unchanged here.

  Nothing else about the call changed. The `ip_address=` keyword argument on
  `BasicAuthenticate.authenticate` keeps its name — only the name it travels
  under on the wire is different — and `application`, which intake ignores, is
  still sent for parity with `EndpointAuthorize`.

  Deployments that were already succeeding are unaffected, because none were:
  this path returned 401 for every request it ever made. Integrators who worked
  around it by using `@authorized` in place of `@authenticated` can now use the
  decorator they meant.

### Changed

- The names intake reads on `POST /api/authorize` are now pinned in one place,
  `tests/test_intake_param_contract.py`, parametrized over both commands that
  call that endpoint. `BasicAuthenticate` and `EndpointAuthorize` post the same
  fields to the same URL but each spelled the body out for itself, which is how
  one of them came to use three names the other did not. The unit test that
  should have caught this asserted `body["action"] == "GET"` against a mock and
  passed for as long as the bug existed — a double agrees with whatever it is
  handed. `tests/test_authenticate_over_http.py` now drives a real Flask route
  behind `@authenticated` over a loopback socket into a stub that refuses a
  body without `http_method` the way intake does.

## 0.8.0

### Added

- **A refusal now says which refusal it was.** `UnauthorizedError` carries a
  `status_code`, and the `authenticated` / `authorized` decorators pass the
  status intake answered with instead of dropping it:

  ```python
  try:
      ...
  except UnauthorizedError as error:
      return JsonResponse({"error": str(error)}, status=error.status_code)
  ```

  | intake answered | `status_code` | what it tells the integrator |
  | --- | --- | --- |
  | 401 | `401` | the credential was not accepted — re-check or re-issue it |
  | 403 | `403` | the credential is fine; no grant covers this endpoint — ask for one |
  | any other non-201 | that status | intake's own verdict, verbatim |
  | nothing at all | `503` | the check could not be made; nothing judged this caller |

  Every Python refusal used to arrive as a 401, because the exception had
  nowhere to put the status and the raise sites threw it away. 401 and 403 send
  an integrator to two different places, so collapsing them sent half of them to
  debug the wrong thing. The other SDKs each carry the same value under their
  own idiomatic name — `statusCode` in JS, `getStatusCode()` in Java, `status`
  in Ruby, and structurally as `{:error, status, body}` in Elixir; this is
  Python's.

  `UnauthorizedError("message")` is unchanged and still means what it meant:
  the status defaults to 401. The status is the optional second positional
  argument, and it survives a pickle round trip rather than quietly reverting
  to the default on the far side.

### Changed

- **An unreachable intake is a 503, not a 401.** When intake does not answer at
  all, nothing refused the caller and no credential was judged, so blaming the
  credential sent integrators to re-issue one that was fine. This is also what
  the other four SDKs already send for the same case.
- **A refusal is no longer recorded to intake with a null status.** Both the
  Django and the WSGI middleware re-raise `UnauthorizedError` without reporting
  it as an application error — but neither recorded a status for it, because the
  refusal never reaches the response object each one reads its status from. The
  response row went out with `status: null`, which intake rejects, so the row for
  a denied request silently never landed. Both now record the refusing status.
  The synthesized `500` stays where it belongs: on a genuine unhandled
  application error, which is what the caller will actually be served.
- The four decorator refusal sites — Flask and Django x authenticate and
  authorize — were four transcriptions of one decision and now share one
  function, `unauthorized_error.refusal_from`. Four copies is how one site
  acquires a fix the other three do not, which is how the status came to be
  dropped at all four at once.

## 0.7.0

### Added

- **A mint failure now says *why*.** `GenerateAccessToken.token_result(base_url)`
  returns a frozen `TokenResult` — `outcome`, `status`, `payload` — where
  `outcome` is a `TokenOutcome`:

  | outcome | status | meaning |
  | --- | --- | --- |
  | `SUCCESS` | 2xx | a token really was minted: the body parsed, and carries a non-empty `token` and the non-empty `base_url` to key it under |
  | `CREDENTIAL_REJECTED` | 401 | permanent; the credential must be re-issued |
  | `REQUEST_REJECTED` | any other 4xx | permanent; the environment is not registered, or the request was malformed |
  | `SERVER_ERROR` | 5xx, or the real 2xx | transient; a 5xx, or a 2xx the SDK cannot use — a body that would not parse, a body that is not a JSON object, no `token`, or a `token` with no `base_url` |
  | `TRANSPORT_ERROR` | — | no usable HTTP status was obtained at all: network failure, timeout, retries exhausted |

  Outcomes are decided by the **status first, body second**: a 401 whose body
  is not JSON — a proxy or WAF answering with an HTML error page — is still
  `CREDENTIAL_REJECTED`, never `TRANSPORT_ERROR`. The status alone classifies
  every non-2xx; only on a 2xx does the body decide anything, and the only
  thing it decides is whether a token was minted. A `SUCCESS` whose token
  turned out to be absent would leave every caller a second check to remember,
  and that is the check that gets forgotten — so it is not a success. The
  parsed body is kept on the result either way, including on a 2xx classified
  `SERVER_ERROR`, so nothing that used to read it stops working.

  There is deliberately no "should I retry?" boolean; callers branch on the
  outcome names, because the remedies differ and a boolean would collapse five
  honest names into two. `TokenOutcome` and `TokenResult` are exported from the
  package root.

- **`AccessTokens().last_failure(base_url)`** returns the most recent failure
  covering that URL, or `None`. It is cleared by a successful mint and by
  `clear()`. `token()` answers `None` for every kind of failure, so this is how
  a caller tells "re-issue the credential" from "wait for intake to come back":

  ```python
  if tokens.token(url) is None:
      failure = tokens.last_failure(url)
      if failure and failure.outcome is epb.TokenOutcome.CREDENTIAL_REJECTED:
          ...  # backing off achieves nothing; the credential is dead
  ```

### Changed

- A rejected credential is logged on its own line, naming the remedy, instead
  of sharing the generic `Failed to generate access token …` line with an
  intake outage.
- A non-2xx response whose body happens to look like a token response is no
  longer cached. It was never reachable against a working intake, but the
  cache is now gated on the classified outcome rather than on the shape of the
  body.
- The generic failure log leads with the HTTP status (`HTTP 422: Missing
  target application`) rather than the message alone, and a 2xx that minted
  nothing says which way it was useless — `HTTP 201 with an unreadable body`,
  `HTTP 201 with no usable body`, `response carried a token but no base_url`,
  `no token in response`.
- A 2xx whose body is valid JSON but not an object — an array or a bare string
  from something in front of intake — is classified rather than raised. It used
  to reach `payload.get(...)` and throw `AttributeError` into the calling
  application's request.

### Changed

**`GenerateAccessToken.token()` now answers `None` unless a token was actually
minted.** It previously returned the parsed body of any response that parsed —
an `{"error": ...}` document from a 401 or 422, or a 2xx that parsed into
something with no usable token in it. Each of those handed the caller a truthy
value for a request that produced no token, which is the failure
`token_result()` was added to remove, one layer down.

This aligns all five SDKs with Elixir, whose equivalent has always answered nil
for anything that was not a mint.

**Upgrade note:** nothing in this package calls `token()` — `AccessTokens`
reads `token_result(base_url).payload` — so no log line or diagnostic changes.
A caller that read an error out of the return value should call
`token_result()` instead: `.payload` is exactly what `token()` used to hand
back, now alongside the outcome that explains it. A caller that only ever read
`["token"]` needs no change, because a body without a usable token was never
something it could act on.

`AccessTokens().token()` and `AccessTokens().exists()` are unchanged — same
arguments, same return values.

## 0.6.0

### Breaking

- **`Authorization.header()` and `AccessTokens().token()` now take a URL, not
  a hostname.** Pass the URL you are about to call —
  `https://api.example.com/orders`, not `api.example.com`. Strip any query
  string or fragment first; they are rejected. Earlier READMEs showed the
  hostname form; those examples no longer work.
- **`AccessTokens().exists()` now requires the same URL argument.** It
  answers for the entry covering that URL; there is no longer a single
  process-wide token for it to answer about.
- **Requires an intake that accepts `base_url`.** An older intake returns
  `400 {"error":"Missing required parameter: base_url"}`.

### Changed

- `endpoint_authorize` authenticates to intake with Basic instead of minting
  an access token for itself. The inbound request path no longer touches the
  token cache at all.
- A 401 from the authorize endpoint is returned to the caller rather than
  retried once. With Basic, a 401 means the credential is wrong.
- Tokens are cached per application environment, keyed on the canonical base
  URL intake resolves the request to, rather than one per process.

### Fixed

- `lib_version` on endpoint-update payloads had been reporting a stale
  `0.2.2` for the last two releases, because `commands/endpoint_update.py`
  carried its own hardcoded `VERSION` literal instead of using the package's
  real version. It now reports the actual installed version. If you relied on
  the portal's "which SDK build is this customer running" data, readings from
  affected releases were wrong.
