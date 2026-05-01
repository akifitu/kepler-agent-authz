# Kepler Agent Authorization Infrastructure — Dosya Düzeni

Bu doküman projenin tam dizin yapısını ve her dosyanın sorumluluğunu tanımlar. **Kod içermez**; implementasyon başladığında her dosya için spec olarak kullanılır.

## Stack Kararları

- **Dil:** Python 3.12+
- **HTTP framework:** FastAPI (OpenAPI out-of-the-box + Pydantic)
- **Şema doğrulama:** Pydantic v2
- **Persistence:** SQLite (PoC için; zero-setup). Her servis kendi dosyasına yazar.
- **ORM:** SQLAlchemy 2.0 (async)
- **JWT:** `authlib` (JWS + JWK desteği) veya `python-jose`
- **Kripto:** `cryptography` (Ed25519 imza, RSA, anahtar yönetimi)
- **Loglama:** `structlog` (structured JSON logs)
- **Test:** pytest + httpx (async client)
- **Paket yönetimi:** `uv` (hızlı + workspace desteği)
- **Containerization:** Docker + docker-compose

---

## Top-Level Tree

```
Lisans Bitirme Projesi/
├── README.md
├── ARCHITECTURE.md
├── .gitignore
├── .env.example
├── docker-compose.yml
├── Makefile
├── pyproject.toml                  # workspace root
│
├── docs/                           # tüm tasarım dokümanları
├── contracts/                      # single source of truth (şemalar, action catalog)
├── services/                       # her servis bağımsız paket
│   ├── kepler/
│   ├── gateway/
│   ├── pdp/
│   ├── auth-server/
│   └── mobile-simulator/
├── shared/                         # cross-service ortak kütüphane
├── audit/                          # runtime audit log storage (gitignored)
├── tests/                          # end-to-end test harness
├── scripts/                        # bootstrap, seed, demo shell scriptleri
└── config/                         # policy ve risk config YAML'ları
```

---

## Root-Level Dosyalar

### `README.md`
Proje tanıtımı: ne çözüyor, neden var, nasıl ayağa kaldırılır. Whitepaper referansı. Hızlı başlangıç komutları. Mimari özet diyagramı. Demo senaryoları için link'ler.

### `ARCHITECTURE.md`
Tek sayfa mimari özet. Komponent diyagramı, flow summary, `docs/architecture/` altındaki detay dokümanlarına link'ler. Jüri/reviewer için giriş noktası.

### `.gitignore`
Python artefact'leri (`__pycache__`, `.venv`, `*.egg-info`), IDE dosyaları, SQLite db dosyaları, `audit/storage/*`, `.env`, JWKS özel anahtar dosyaları.

### `.env.example`
Örnek environment değişkenleri: service portları, DB yolları, JWT issuer URL, JWKS key path'leri, log seviyesi, CORS origin'ler. Gerçek `.env` gitignored.

### `docker-compose.yml`
5 servisi (auth-server, gateway, pdp, kepler, mobile-simulator) ayağa kaldırır. Network isolation: yalnızca gateway dışa açık, kepler iç ağda. Health check'ler. Volume mount'ları (audit storage, JWKS keys).

### `Makefile`
Shortcut komutları: `make bootstrap` (install + seed), `make up` (docker-compose up), `make test` (pytest), `make demo-low`, `make demo-high`, `make clean`, `make reset-audit`, `make fmt`, `make lint`.

### `pyproject.toml`
Workspace root. `[tool.uv.workspace]` altında tüm alt paketleri listeler. Ortak dev dependencies (pytest, ruff, mypy). Python version pin.

---

## `docs/` — Tasarım Dokümantasyonu

```
docs/
├── README.md
├── file-layout.md                  # bu doküman
├── architecture/
│   ├── 00-overview.md
│   ├── 01-token-schema.md
│   ├── 02-consent-model.md
│   ├── 03-ciba-flow.md
│   ├── 04-pdp-contract.md
│   ├── 05-audit-schema.md
│   ├── 06-risk-model.md
│   ├── 07-gateway-vs-pdp.md
│   └── 08-trust-boundaries.md
├── security/
│   ├── threat-model.md
│   └── security-principles.md
└── thesis-notes/
    ├── related-work.md
    └── design-decisions.md
```

### `docs/architecture/00-overview.md`
Üst düzey mimari: komponent diyagramı, veri akışı, değişmezler. Önceki plan dosyasının §1-2'sinin canlı versiyonu.

### `docs/architecture/01-token-schema.md`
JWT claim şeması (`sub`, `act`, `azp`, `scope`, `consent_id`, `action_binding`, `max_uses`, `cnf`). `act` claim'inin RFC 8693 kaynağı. Örnek low-risk ve high-risk token payload'ları. Signature algoritması (Ed25519) gerekçesi.

### `docs/architecture/02-consent-model.md`
Consent entity alanları. Lifecycle state machine (pending → active → exhausted/revoked/expired). `approval_evidence` alanı ve device-bound signature rolü. Non-repudiation argümanı.

### `docs/architecture/03-ciba-flow.md`
CIBA state transitions (pending → approved/denied/expired). Sekans diyagramı (Agent → Auth Server → Mobile → Auth Server → Agent). Polling vs push trade-off. Binding message içeriği.

### `docs/architecture/04-pdp-contract.md`
AuthZEN-aligned request/response şeması. Obligation türleri. Kural listesi ve değerlendirme sırası. Deny-by-default postulatı.

### `docs/architecture/05-audit-schema.md`
Audit event türleri (enum). Zorunlu alanlar sözlüğü. `request_id` correlation. `prev_event_hash` reserved field açıklaması.

### `docs/architecture/06-risk-model.md`
Risk signal türleri (new_device, unusual_hour, velocity, cross_resource). Threshold'lar ve scoring formülü. Statik kural bazlı scoring gerekçesi.

### `docs/architecture/07-gateway-vs-pdp.md`
Gateway ve PDP arasında kontrol ayrımı tablosu. "Format/crypto" vs "business/authz" sınırı. Hangi fail mode hangi status code'a maplenir.

### `docs/architecture/08-trust-boundaries.md`
Network isolation haritası: Gateway dışa açık, Kepler iç ağ, Auth Server iç ağ, PDP iç ağ. Hangi servis hangisine güvenir. mTLS/shared secret önerileri.

### `docs/security/threat-model.md`
STRIDE benzeri threat katalog. Spoofing (token forgery), Tampering (token replay), Repudiation (audit gap), Information disclosure (cross-user leak), Denial of service (auth prompt flood), Elevation of privilege (scope escalation). Her threat'e karşı mitigation.

### `docs/security/security-principles.md`
Temel prensipler: deny-by-default, least privilege, PEP/PDP ayrımı, no-impersonation, auditable actions, fresh approval for high-risk. Her prensibin neyi garanti ettiği.

### `docs/thesis-notes/related-work.md`
Whitepaper bölümleri (§2.6 Authorization, §2.7 CIBA, §2.10 PEP/PDP, §3.2 Delegation, §3.4 Consent Governance) → bu projedeki implementasyon mapping. RFC'ler (7591 DCR, 7636 PKCE, 7662 Introspection, 7009 Revocation, 8693 Token Exchange, CIBA Core 1.0) → hangi dosyada uygulandığı.

### `docs/thesis-notes/design-decisions.md`
ADR-lite (Architecture Decision Records) formatında her büyük karar: bağlam, seçenekler, tercih, gerekçe, trade-off. Örn. "Neden custom rule engine (Rego/Cedar değil)", "Neden CIBA-only (OAuth code flow değil)", "Neden Ed25519 (RS256 değil)".

---

## `contracts/` — Single Source of Truth

Her servis bu dizindeki şema dosyalarını ayrı ayrı parse eder. Servisler arası uyum buradan gelir.

```
contracts/
├── README.md
├── action-catalog.yaml
├── openapi/
│   ├── auth-server.yaml
│   ├── gateway.yaml
│   ├── pdp.yaml
│   └── kepler.yaml
└── schemas/
    ├── jwt-claims.schema.json
    ├── consent.schema.json
    ├── decision-request.schema.json
    ├── decision-response.schema.json
    ├── audit-event.schema.json
    └── approval-evidence.schema.json
```

### `contracts/README.md`
Bu dizinin rolü: tek doğruluk kaynağı. Hangi şemanın hangi servis tarafından tüketildiği. Değişiklik prosedürü ("contracts'a değiştiriyorsan tüm servisler güncellenmeli").

### `contracts/action-catalog.yaml`
Tüm action'ların kanonik tanımı. Her action için: `name`, `description`, `required_scope`, `risk_tier` (low/high), `kepler_endpoint` (HTTP method + path template), `resource_template` (örn. `{"type":"enrollment","student_id":"{sub}"}`), `default_token_ttl_seconds`, `default_max_uses`, `requires_action_binding` (bool), `min_trust_tier`, `obligations_default`.

Örnek action'lar:
- `schedule.read` (low, `GET /students/{student_id}/schedule`, ttl=3600, max_uses=100)
- `student.info` (low, `GET /students/{student_id}`, ttl=3600, max_uses=50)
- `course.search` (low, `GET /courses?q=`, ttl=1800, max_uses=200)
- `course.add` (high, `POST /students/{student_id}/enrollments`, ttl=300, max_uses=1, requires_action_binding=true)
- `course.drop` (high, `DELETE /students/{student_id}/enrollments/{course_id}`, ttl=300, max_uses=1, requires_action_binding=true)

### `contracts/openapi/*.yaml`
Her servis için OpenAPI 3.1 spec. FastAPI endpoint'lerinin "beklenen" kontratı. Sürüm değişikliği buradan izlenir.

### `contracts/schemas/jwt-claims.schema.json`
JWT payload için JSON Schema. Pydantic modeli bu şemadan türetilir (veya test tarafında doğrulanır).

### `contracts/schemas/consent.schema.json`
Consent entity'sinin JSON Schema hali.

### `contracts/schemas/decision-request.schema.json`
PDP'nin kabul ettiği AuthZEN-aligned request şeması.

### `contracts/schemas/decision-response.schema.json`
PDP'nin döndüğü response şeması (`decision`, `obligations[]`, `reasons[]`, `metadata`).

### `contracts/schemas/audit-event.schema.json`
Audit log satırının standart şeması. Her servis log yazarken bu şemaya uyar.

### `contracts/schemas/approval-evidence.schema.json`
Mobile onay imzasının şeması (`device_id`, `auth_req_id`, `decision`, `timestamp`, `signature`).

---

## `kepler-twin/` — Mock University SIS (Kepler Twin)

Standalone FastAPI app that mimics the ITU-style SIS. It is the only Kepler
surface in the project. The Gateway proxies all approved agent actions to
its ``/internal/*`` endpoints under a shared ``X-Service-Token``; human
users reach it directly at http://127.0.0.1:9000 for login / course list /
search / add / drop.

Layout (summary):

```
kepler-twin/
├── README.md
├── pyproject.toml      # its own venv; keeps SIS domain deps isolated
├── app/
│   ├── main.py         # FastAPI app + Jinja UI
│   ├── api/
│   │   ├── auth.py         # web login/logout (session cookie)
│   │   ├── students.py
│   │   ├── courses.py
│   │   ├── enrollments.py  # add/drop with capacity + time-conflict checks
│   │   └── internal.py     # X-Service-Token protected API for Gateway
│   ├── db/             # async SQLAlchemy + aiosqlite + seed loader
│   ├── domain/         # Student / Course / Section / Enrollment models
│   └── templates/      # Jinja2 HTML templates for the SIS UI
└── data/seed.yaml      # students + courses + active semester window
```

Two key surfaces:

- **Browser UI** (Jinja templates) for human users. This is how the thesis
  demo shows Kepler from a student's perspective.
- **`/internal/*` service API** consumed by the Gateway. Every call MUST
  include ``X-Service-Token``. See `kepler-twin/app/api/internal.py`.

The earlier `services/kepler/` mock was removed in favour of this twin;
there is no parallel SIS implementation.

---

## `services/gateway/` — Policy Enforcement Point

```
services/gateway/
├── README.md
├── Dockerfile
├── pyproject.toml
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── actions.py
│   │   ├── catalog.py
│   │   └── health.py
│   ├── pep/
│   │   ├── __init__.py
│   │   ├── token_validator.py
│   │   ├── introspection_client.py
│   │   ├── context_enricher.py
│   │   ├── pdp_client.py
│   │   └── kepler_proxy.py
│   ├── catalog/
│   │   ├── __init__.py
│   │   └── loader.py
│   └── audit/
│       ├── __init__.py
│       └── writer.py
└── tests/
```

### `services/gateway/README.md`
Gateway'in PEP rolü. Kontrol sırası (signature → exp → aud → introspect → PDP → proxy). "Policy yazmaz" prensibi. Fail mode tablosu.

### `services/gateway/app/main.py`
FastAPI app. Middleware: `request_id` injection, correlation logging. Router kayıtları. Startup: JWKS prefetch, Action Catalog yükleme, HTTP client'lar (auth-server, pdp, kepler) pool setup.

### `services/gateway/app/config.py`
`AUTH_SERVER_URL`, `PDP_URL`, `KEPLER_INTERNAL_URL`, `JWKS_CACHE_TTL`, `INTROSPECTION_CACHE_TTL` (default 30s), `GATEWAY_PORT`, `AUDIT_LOG_PATH`.

### `services/gateway/app/api/actions.py`
`POST /v1/actions/{action_name}` tek endpoint. Flow: action catalog'dan lookup → body validation → token validator çağır → introspection client çağır → context enricher → pdp client → karar `permit` ise kepler proxy, `deny` ise 403. Her adımda audit event yazar.

### `services/gateway/app/api/catalog.py`
`GET /v1/actions` — action catalog'un public view'ı (risk_tier, required_scope, description). Agent discovery için.

### `services/gateway/app/api/health.py`
`GET /healthz` — basit liveness check.

### `services/gateway/app/pep/token_validator.py`
JWT crypto/format kontrolü. JWKS'i auth-server'dan lazy-fetch + cache. Signature verify, `exp`, `aud == "kepler-gateway"`, `iss`, `nbf`, `jti` format. Local `jti` revocation list'te mi (kısa TTL memory).

### `services/gateway/app/pep/introspection_client.py`
Auth Server `/v1/introspect` wrapper. Cache: low-risk için 30s TTL, high-risk için cache BYPASS (her çağrıda fresh). TTL expire'da background refresh + stale-while-revalidate.

### `services/gateway/app/pep/context_enricher.py`
Request'e ek context ekler: `request_id`, client IP, `user_agent`, zaman damgası, action catalog lookup (risk_tier, resource_template interpolation), risk signal toplama (ileride risk servisi ayrılabilir).

### `services/gateway/app/pep/pdp_client.py`
PDP'ye AuthZEN-aligned request builder + HTTP client. Response parsing. PDP down ise fail-closed (deny). Retry policy (1 retry max, sonrasında deny).

### `services/gateway/app/pep/kepler_proxy.py`
Permit alındıysa action catalog'daki `kepler_endpoint`'e proxy. HTTP method + path template interpolation. Request body forward. Response body agent'a döndürülür (Kepler'dan gelen hata tiplerini gateway error'una maple).

### `services/gateway/app/catalog/loader.py`
`contracts/action-catalog.yaml`'ı boot'ta yükler, cache'ler. Action name → ActionSpec dataclass. Hot reload (opsiyonel, SIGHUP ile).

### `services/gateway/app/audit/writer.py`
`shared.kepler_common.audit_types` kullanarak structured JSON log satırı yazar. Append-only dosya (`config.AUDIT_LOG_PATH`) + opsiyonel stdout. Her action için event sırası: `action_requested`, (`action_permitted` veya `action_denied`), `kepler_response_received`.

---

## `services/pdp/` — Policy Decision Point

```
services/pdp/
├── README.md
├── Dockerfile
├── pyproject.toml
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── api/
│   │   ├── __init__.py
│   │   └── decision.py
│   ├── engine/
│   │   ├── __init__.py
│   │   ├── evaluator.py
│   │   ├── rule_registry.py
│   │   ├── decision_builder.py
│   │   └── rules/
│   │       ├── __init__.py
│   │       ├── scope_match.py
│   │       ├── action_binding_match.py
│   │       ├── resource_ownership.py
│   │       ├── consent_usage.py
│   │       ├── agent_active.py
│   │       ├── trust_tier.py
│   │       ├── risk_threshold.py
│   │       ├── velocity_limit.py
│   │       └── user_status.py
│   ├── risk/
│   │   ├── __init__.py
│   │   └── signals.py
│   ├── clients/
│   │   ├── __init__.py
│   │   ├── consent_reader.py
│   │   └── registry_reader.py
│   └── policies/
│       ├── __init__.py
│       └── loader.py
└── tests/
```

### `services/pdp/README.md`
PDP'nin pure decision service rolü. Kural registry + evaluator pattern. Deny-by-default. AuthZEN contract uyumu.

### `services/pdp/app/main.py`
FastAPI app. Startup: policies/default.yaml yükle, kural registry initialize et, clients (consent/registry) health check.

### `services/pdp/app/config.py`
`AUTH_SERVER_URL` (consent lookup için), `POLICY_FILE_PATH`, `RISK_CONFIG_PATH`, `PDP_PORT`.

### `services/pdp/app/api/decision.py`
`POST /v1/decision` — request'i doğrula (Pydantic), evaluator'a ver, response build et. `GET /v1/policies` — aktif policy metadata (read-only debug).

### `services/pdp/app/engine/evaluator.py`
**Ana motor.** Registry'den kural listesini alır, sırayla çalıştırır. Herhangi bir kural deny dönerse kısa devre yap ve reason'ları topla. Tüm kurallar permit dönerse final permit. Stateless pure function.

### `services/pdp/app/engine/rule_registry.py`
Kuralları decorator ile kaydeder (`@register_rule("scope_match", order=1)`). Policy config'ten gelen aktif/pasif state'leri yönetir. Rule ordering buradadır.

### `services/pdp/app/engine/decision_builder.py`
Rule sonuçlarını AuthZEN response formuna dönüştürür. `decision`, `reasons[]`, `obligations[]`, `metadata` doldurur.

### `services/pdp/app/engine/rules/scope_match.py`
Token `scope` içinde action catalog'daki `required_scope` var mı. Yoksa deny + reason `scope.insufficient`.

### `services/pdp/app/engine/rules/action_binding_match.py`
Token `action_binding` alanı varsa (high-risk için) request'teki action + resource ile bire bir eşleşiyor mu. Değilse deny + reason `action_binding.mismatch`.

### `services/pdp/app/engine/rules/resource_ownership.py`
Request'teki resource'un sahibi (`student_id`) token `sub` ile eşleşiyor mu. Cross-user access guard. Değilse deny + reason `resource.cross_user_access`.

### `services/pdp/app/engine/rules/consent_usage.py`
`consent_reader` ile consent `current_uses < max_uses`. Atomic increment buraya ait değil (action executed'tan sonra gateway veya auth server yapar). Sadece read.

### `services/pdp/app/engine/rules/agent_active.py`
`registry_reader` ile agent `status == "active"`. Değilse deny.

### `services/pdp/app/engine/rules/trust_tier.py`
Action catalog'daki `min_trust_tier`'ı agent `trust_tier` karşılıyor mu.

### `services/pdp/app/engine/rules/risk_threshold.py`
Context'teki risk_signals toplam skoru threshold altı mı. Üstündeyse deny + reason `risk.threshold_exceeded`.

### `services/pdp/app/engine/rules/velocity_limit.py`
Agent'ın son N dakikadaki action sayısı limit altı mı. Window counter (in-memory veya Redis; PoC'de in-memory).

### `services/pdp/app/engine/rules/user_status.py`
User `status == "active"` mi (suspended/deleted değil).

### `services/pdp/app/risk/signals.py`
Statik kural tabanlı scoring: new_device (0.3), unusual_hour (0.2), high_velocity (0.4), cross_resource_pattern (0.5). Config'den okunur.

### `services/pdp/app/clients/consent_reader.py`
Auth Server'ın consent store'una read-only erişim (HTTP veya shared DB — PoC'de shared DB basit).

### `services/pdp/app/clients/registry_reader.py`
Agent registry'ye read-only erişim (aynı şekilde Auth Server DB'sinden).

### `services/pdp/app/policies/loader.py`
`config/policies/default.yaml`'dan kural sırasını + aktif/pasif flagleri + threshold'ları yükler.

---

## `services/auth-server/` — Identity + Consent + Token Authority

```
services/auth-server/
├── README.md
├── Dockerfile
├── pyproject.toml
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── token_request.py
│   │   ├── approvals.py
│   │   ├── introspect.py
│   │   ├── revoke.py
│   │   ├── register.py
│   │   ├── jwks.py
│   │   ├── mobile.py
│   │   └── well_known.py
│   ├── domain/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── agent.py
│   │   ├── consent.py
│   │   ├── token.py
│   │   ├── approval_request.py
│   │   └── device.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── token_minter.py
│   │   ├── envelope_check.py
│   │   ├── ciba_orchestrator.py
│   │   ├── mobile_push.py
│   │   ├── signature_verifier.py
│   │   └── consent_manager.py
│   ├── crypto/
│   │   ├── __init__.py
│   │   ├── keys.py
│   │   └── signer.py
│   ├── repo/
│   │   ├── __init__.py
│   │   ├── users.py
│   │   ├── agents.py
│   │   ├── consents.py
│   │   ├── tokens.py
│   │   ├── devices.py
│   │   └── approvals.py
│   └── db/
│       ├── __init__.py
│       ├── session.py
│       └── migrations/
└── tests/
```

### `services/auth-server/README.md`
Auth Server'ın identity + consent + token authority rolü. "Policy yazmaz" prensibi. Endpoint listesi. CIBA orchestration flow. JWKS key rotation politikası.

### `services/auth-server/app/main.py`
FastAPI app. Router'ları kaydet. Startup: DB init + migrations, key pair yükle veya generate et, JWKS expose et, mobile push webhook URL hazırla.

### `services/auth-server/app/config.py`
`AUTH_DB_PATH`, `AUTH_PORT`, `JWT_ISSUER`, `JWT_SIGNING_KEY_PATH`, `JWT_KEY_ALG` (Ed25519), `MOBILE_PUSH_WEBHOOK_URL`, `DEFAULT_TOKEN_TTL`, `APPROVAL_REQUEST_TTL` (60s).

### `services/auth-server/app/api/token_request.py`
`POST /v1/token-request` — agent CIBA request başlatır. envelope_check → approval_request kaydı yarat → mobile_push tetikle → `202 Accepted` + `auth_req_id` döner. `GET /v1/token-request/{auth_req_id}` — agent polling, hazır ise JWT döner.

### `services/auth-server/app/api/approvals.py`
`POST /v1/approvals/{auth_req_id}/decide` — mobile app (veya simulator) çağırır. Signature verify → decision kaydet → eğer approve: consent record yarat + token mint. eğer deny: request'i denied olarak işaretle.

### `services/auth-server/app/api/introspect.py`
`POST /v1/introspect` (RFC 7662). Token jti lookup → active/expired/revoked + claim'ler döner.

### `services/auth-server/app/api/revoke.py`
`POST /v1/revoke` (RFC 7009). Token veya refresh_token revoke. Cascading: consent revoke → bu consent'e bağlı tüm aktif token'lar revoked işaretlenir.

### `services/auth-server/app/api/register.py`
`POST /v1/register` (RFC 7591 DCR). Agent kayıt. Response: `client_id`, `client_secret`. Initial `trust_tier: unverified`.

### `services/auth-server/app/api/jwks.py`
`GET /.well-known/jwks.json`. Aktif public key'leri (ed25519) JWK formatında yayınlar.

### `services/auth-server/app/api/mobile.py`
`POST /v1/mobile/register-device` — user'a bağlı device registration, device-bound public key upload. `POST /v1/mobile/login` — user authentication (password + device).

### `services/auth-server/app/api/well_known.py`
`GET /.well-known/openid-configuration` — discovery doc (endpoint URL'leri, desteklenen grant types, JWKS URI).

### `services/auth-server/app/domain/user.py`
User Pydantic/SQLAlchemy modeli. `user_id`, `kepler_student_id`, `auth_factors`, `status`, `trust_level`, `created_at`.

### `services/auth-server/app/domain/agent.py`
Agent client registry modeli. `client_id`, `client_secret_hash`, `agent_name`, `developer_id`, `registered_at`, `allowed_scopes`, `trust_tier`, `status`, `jwks_uri?`, `metadata` (model, version).

### `services/auth-server/app/domain/consent.py`
Consent modeli. Alanlar `docs/architecture/02-consent-model.md`'de tanımlı. Atomic counter için optimistic locking.

### `services/auth-server/app/domain/token.py`
Token session modeli (DB tarafı). `jti`, `user_id`, `agent_id`, `agent_instance_id`, `consent_id`, `issued_at`, `expires_at`, `revoked_at`, `refresh_family_id`.

### `services/auth-server/app/domain/approval_request.py`
CIBA state: `auth_req_id`, `agent_id`, `user_id`, `requested_scope`, `action_binding?`, `requested_duration`, `binding_message`, `status` (pending/approved/denied/expired), `created_at`, `expires_at`, `decided_at?`, `approval_evidence?`.

### `services/auth-server/app/domain/device.py`
Mobile device modeli. `device_id`, `user_id`, `public_key` (device-bound), `push_token`, `registered_at`, `last_seen`.

### `services/auth-server/app/services/token_minter.py`
JWT build + sign. Input: user, agent, scope, consent, duration, action_binding. Output: compact JWS string. Token session DB'ye kaydet (`jti` + metadata). JTI generation (UUIDv7).

### `services/auth-server/app/services/envelope_check.py`
token_request pre-validation: agent active? scope ⊆ allowed_scopes? user exists? device registered? trust_tier action için yeterli? Fail → 400 + reason (mobile push tetiklenmez).

### `services/auth-server/app/services/ciba_orchestrator.py`
Approval request lifecycle yönetir. Oluştur → push tetikle → poll cevabı → timeout (60s default) → expired işaretle. Agent polling'e karşılık. State transition'ları atomic.

### `services/auth-server/app/services/mobile_push.py`
Mobile simulator'a webhook POST. Production'da FCM/APNS adapter olur. Interface uyumlu.

### `services/auth-server/app/services/signature_verifier.py`
Mobile'dan gelen decision imzasını device public key ile verify eder. Payload: `{auth_req_id, decision, timestamp}`. Replay koruması (timestamp + auth_req_id tek seferlik).

### `services/auth-server/app/services/consent_manager.py`
Consent CRUD. Atomic `current_uses` increment (revoke edilir consent_exhausted olduğunda). Lifecycle: pending → active (approval sonrası) → exhausted/revoked/expired.

### `services/auth-server/app/crypto/keys.py`
Ed25519 key pair generation + rotation. JWKS formatında publish. Private key dosya sistemi (gitignored) veya env var.

### `services/auth-server/app/crypto/signer.py`
Düşük seviye JWT sign/verify wrapper. `authlib.jose` kullanır.

### `services/auth-server/app/repo/*.py`
Her domain modeli için repository pattern (SQLAlchemy query wrapper'ları). Domain logic service katmanında; repo sadece persistence.

### `services/auth-server/app/db/session.py`
Async SQLAlchemy engine + session factory.

### `services/auth-server/app/db/migrations/`
Alembic migration dosyaları (ya da basit SQL DDL — PoC'de SQLAlchemy `create_all` yeterli).

---

## `services/mobile-simulator/` — CIBA Approval Simulator

Gerçek mobile uygulaması yerine. Terminal/HTTP üzerinden approval basar.

```
services/mobile-simulator/
├── README.md
├── Dockerfile
├── pyproject.toml
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── inbox.py
│   │   ├── approve.py
│   │   └── deny.py
│   ├── device/
│   │   ├── __init__.py
│   │   ├── keypair.py
│   │   └── signer.py
│   └── cli.py
└── tests/
```

### `services/mobile-simulator/README.md`
Simulator'un rolü. Auth Server'dan gelen push'u ne yaptığı. CLI ile terminal-interactive approval.

### `services/mobile-simulator/app/main.py`
FastAPI app. Auth Server webhook endpoint (`POST /_webhook/push`) — gelen approval request'i inbox'a düşür. Startup: device keypair yükle veya generate et, Auth Server'a register et.

### `services/mobile-simulator/app/api/inbox.py`
`GET /inbox` — pending approval request'leri listele (kullanıcıya gösterilecek prompt içeriği).

### `services/mobile-simulator/app/api/approve.py`
`POST /approvals/{auth_req_id}/approve` — device private key ile imzala, Auth Server'ın `/v1/approvals/{id}/decide` endpoint'ine ilet.

### `services/mobile-simulator/app/api/deny.py`
`POST /approvals/{auth_req_id}/deny` — benzer, decision: denied.

### `services/mobile-simulator/app/device/keypair.py`
Device-bound Ed25519 keypair yönetimi. First-run generate. Public key Auth Server'a register edilir.

### `services/mobile-simulator/app/device/signer.py`
Approval decision'ını imzalar (`{auth_req_id, decision, timestamp}` JSON canonicalize + Ed25519 sign).

### `services/mobile-simulator/app/cli.py`
Terminal interaktif tool: inbox'ı çeker, her pending için prompt basar (agent, scope, duration, action_binding), kullanıcı terminalde `y/n` ile cevap verir. Jüri demosu için "mobile onay" simülasyonu.

---

## `shared/` — Cross-Service Ortak Kütüphane

```
shared/
└── kepler_common/
    ├── pyproject.toml
    ├── README.md
    ├── kepler_common/
    │   ├── __init__.py
    │   ├── correlation.py
    │   ├── audit_types.py
    │   ├── jwt_types.py
    │   ├── action_catalog.py
    │   ├── logging_setup.py
    │   └── errors.py
    └── tests/
```

### `shared/kepler_common/correlation.py`
`request_id` generation (UUIDv7) + FastAPI middleware + httpx client propagation. Distributed trace olmadan demo anlatılamaz.

### `shared/kepler_common/audit_types.py`
Audit event Pydantic modelleri. Event type enum. `contracts/schemas/audit-event.schema.json` ile uyumlu. Tüm servisler bu modelleri kullanarak log yazar.

### `shared/kepler_common/jwt_types.py`
JWT claim Pydantic modelleri. `ActClaim`, `ActionBinding`, `AccessTokenPayload`. Parser + validator.

### `shared/kepler_common/action_catalog.py`
`contracts/action-catalog.yaml` yükleyici. `ActionSpec` dataclass. Hem Gateway hem PDP kullanır.

### `shared/kepler_common/logging_setup.py`
structlog configuration (JSON renderer, timestamp, level, correlation injection). Tüm servislerin standart log formatı.

### `shared/kepler_common/errors.py`
Ortak error types: `TokenInvalidError`, `ConsentRevokedError`, `ScopeInsufficientError`, `PolicyDeniedError`. OAuth 2.0 error code mapping (`invalid_token`, `insufficient_scope`, vb.).

---

## `audit/` — Runtime Audit Storage

```
audit/
├── README.md
└── storage/
    └── .gitkeep
```

### `audit/README.md`
Audit log'un nerede tutulduğu, rotation politikası, retention, şema referansı (`contracts/schemas/audit-event.schema.json`), reader script'i.

### `audit/storage/.gitkeep`
Dizin placeholder. Runtime `.jsonl` dosyaları burada birikir. Gitignore'da `audit/storage/*.jsonl` exclude'lu.

---

## `tests/` — End-to-End Test Harness

Tezin "agent'tan bağımsızlık" kanıtı. Herhangi bir agent framework bilmez.

```
tests/
├── README.md
├── pyproject.toml
├── conftest.py
├── e2e/
│   ├── __init__.py
│   ├── test_low_risk_happy_path.py
│   ├── test_high_risk_course_add.py
│   ├── test_missing_token.py
│   ├── test_expired_token.py
│   ├── test_revoked_consent.py
│   ├── test_scope_escalation.py
│   ├── test_cross_user_access.py
│   ├── test_replay_attack.py
│   ├── test_velocity_limit.py
│   ├── test_mobile_deny.py
│   ├── test_audit_chain.py
│   └── test_action_binding_mismatch.py
├── fixtures/
│   ├── __init__.py
│   ├── users.py
│   ├── agents.py
│   └── clients.py
└── postman/
    └── kepler-authz.postman_collection.json
```

### `tests/README.md`
Harness'in felsefesi. Nasıl çalıştırılır (docker-compose up + pytest). Her test senaryosunun hangi güvenlik özelliğini kanıtladığı.

### `tests/conftest.py`
Shared pytest fixture'ları: `http_client_agent` (agent role HTTP client), `http_client_mobile` (mobile approval client), `seeded_user`, `registered_agent`, `fresh_token_low_risk`, `fresh_token_high_risk`. Servislerin up olmasını bekleyen health check.

### `tests/e2e/test_low_risk_happy_path.py`
Tam akış: agent token-request → mobile approve → token al → gateway'e schedule.read → Kepler proxy → response. Ara adımlarda audit log kontrolü.

### `tests/e2e/test_high_risk_course_add.py`
course.add flow: token-request with action_binding → mobile prompt'ta "⚠️ high-risk" görünsün → approve → single-use token → gateway'e post → permit → Kepler enrollment yaratıldı → transactional consent exhausted.

### `tests/e2e/test_missing_token.py`
Gateway'e token'sız istek → 401.

### `tests/e2e/test_expired_token.py`
Süresi dolmuş token → 401 `token_expired`.

### `tests/e2e/test_revoked_consent.py`
Consent revoke edildikten sonra token hala elde ama introspection deny → 401 `consent_revoked`.

### `tests/e2e/test_scope_escalation.py`
Agent token aldığı scope dışına action istiyor → PDP deny → 403 `scope.insufficient`.

### `tests/e2e/test_cross_user_access.py`
User A'nın token'ı ile User B'nin resource'una erişim denemesi → 403 `resource.cross_user_access`.

### `tests/e2e/test_replay_attack.py`
Single-use transactional token ile iki kez aynı action → ikincisi 403 `consent.exhausted`.

### `tests/e2e/test_velocity_limit.py`
Aynı agent'tan kısa sürede çok sayıda action → velocity rule tetiklenir → deny.

### `tests/e2e/test_mobile_deny.py`
Mobile'dan deny gelirse → agent token alamaz → 403/401.

### `tests/e2e/test_audit_chain.py`
E2E flow sonrası audit log'dan delegation zincirini rekonstrüksiyon: `user → agent_instance → consent → action → resource → decision`. Tezin non-repudiation iddiası.

### `tests/e2e/test_action_binding_mismatch.py`
Token `action_binding: course.add CS301` ile agent `course.add CS302` deniyor → 403 `action_binding.mismatch`.

### `tests/fixtures/clients.py`
HTTP client wrapper'ları: `AgentClient` (token_request, action_call), `MobileClient` (inbox, approve, deny), `AdminClient` (agent register, user seed). Testlerin temiz okunması için.

### `tests/postman/kepler-authz.postman_collection.json`
Tez raporunda ekran görüntüsü için Postman collection. Aynı e2e senaryoları ama manuel-tıklanabilir.

---

## `scripts/` — Operasyonel Shortcut'lar

```
scripts/
├── README.md
├── bootstrap.sh
├── seed-data.py
├── generate-jwks.py
├── run-all-dev.sh
├── demo-low-risk.sh
├── demo-high-risk.sh
└── reset-audit.sh
```

### `scripts/bootstrap.sh`
İlk kurulum: uv workspace sync, Docker images build, JWKS key pair generate, Kepler seed data yükle, Auth Server user/agent seed.

### `scripts/seed-data.py`
Demo senaryosu için veri: 3 öğrenci, 10 ders, 2 agent (course-helper, schedule-viewer), her user için 1 mobile device register.

### `scripts/generate-jwks.py`
Auth Server için Ed25519 keypair üretir, `auth-server/keys/` altına yazar, public key'i JWKS formatında verir.

### `scripts/run-all-dev.sh`
docker-compose up + healthcheck bekle + seed-data.py çalıştır + URL'leri yazdır.

### `scripts/demo-low-risk.sh`
End-to-end low-risk demo: agent token-request, mobile simulator CLI'dan approve prompt, token ile gateway action, Kepler response, audit log tail. Jüri demosu.

### `scripts/demo-high-risk.sh`
Aynı mantık ama course.add için. action_binding ve single-use token görünür.

### `scripts/reset-audit.sh`
Audit storage temizle (dev loop için).

---

## `config/` — Policy ve Risk Config YAML'ları

```
config/
├── README.md
├── policies/
│   └── default.yaml
├── risk-signals.yaml
└── dev.env
```

### `config/policies/default.yaml`
PDP kural sırası, aktif/pasif flagleri, threshold'lar:
```
rules:
  - name: scope_match
    enabled: true
    order: 10
  - name: action_binding_match
    enabled: true
    order: 20
  - name: resource_ownership
    enabled: true
    order: 30
  ...
risk_threshold: 0.7
velocity_window_seconds: 60
velocity_max_actions: 20
```

### `config/risk-signals.yaml`
Risk signal scoring katsayıları:
```
signals:
  new_device: 0.3
  unusual_hour:
    start: 23
    end: 6
    score: 0.2
  high_velocity: 0.4
  cross_resource_pattern: 0.5
```

### `config/dev.env`
Development environment değerleri. `.env.example`'ın dev-friendly versiyonu.

---

## Implementasyon Sırası — Dosya Düzeyinde

Önceki plan dosyasındaki sıra (Kepler → Gateway → PDP → Mobile simulator → Auth Server → E2E → CIBA hardening → UI) dosya yaratım sırasıyla birebir:

1. Root: `pyproject.toml`, `.gitignore`, `README.md`, `Makefile`, `docker-compose.yml`
2. `contracts/action-catalog.yaml` + `contracts/schemas/*` (Kepler ve downstream için spec)
3. `shared/kepler_common/` temel modüller (correlation, logging, audit_types)
4. `kepler-twin/` baştan sona (standalone SIS)
5. `services/gateway/` skeleton + action routing + audit writer
6. `services/pdp/` evaluator + temel kurallar (consent, registry client'ları mock)
7. `services/mobile-simulator/` (Auth Server'dan önce, çünkü Auth Server CIBA'sız koşmaz)
8. `services/auth-server/` tam implementasyon
9. `tests/` E2E harness
10. `scripts/` demo automations

## Kritik Uyumluluk Noktaları

- `contracts/action-catalog.yaml` — Kepler endpoint'leri, Gateway routing ve PDP risk_tier bilgisinin **tek kaynağı**. Değişirse üç servis de yeniden yükler.
- `contracts/schemas/jwt-claims.schema.json` — Auth Server mint, Gateway validate, PDP inspect aynı şemaya uyar.
- `contracts/schemas/audit-event.schema.json` — Gateway + Auth Server + PDP aynı formatta yazar.
- `contracts/schemas/decision-request.schema.json` — Gateway emits, PDP consumes.
- `shared/kepler_common/jwt_types.py` — JSON Schema'dan türetilen Pydantic modelleri; her servis bu paketi import eder.

---

## Bu Dokümanın Sonraki Kullanımı

Her servis kodlanırken:
1. O servisin bölümünü aç.
2. `README.md`'yi önce yaz (rol netleşsin).
3. Dosyaları tanımlı sorumluluk sırasına göre oluştur.
4. Her dosya yazıldıktan sonra `docs/architecture/` altındaki ilgili spec ile cross-check et.
5. `contracts/` şemaları değiştiyse önce oraya yaz, sonra implementasyona geç.

İleride context7 MCP'si kullanılarak FastAPI, SQLAlchemy 2.0 async, authlib, pydantic v2 API'lerinin güncel kullanımı doğrulanacak.
