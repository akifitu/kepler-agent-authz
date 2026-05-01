# Kepler Agent Authorization Infrastructure - Complete Project Overview

Hazırlanma tarihi: 2026-04-27

Bu belge, Kepler Agent Authorization Infrastructure projesinin uçtan uca teknik açıklamasıdır. Amaç; mimariyi, servisleri, veri modellerini, endpointleri, güvenlik kontrollerini, mobil onay akışını, token/consent mekanizmasını, deployment detaylarını ve doğrulama senaryolarını tek bir yerde toplamaktır.

Bu belge production secret değerlerini içermez. `client_secret` olarak belirtilen değerler demo seed verisindeki test değerleridir ve gerçek production credential olarak kullanılmamalıdır.

## 1. Projenin Amacı

Proje, üçüncü parti AI agent'ların bir üniversite öğrenci bilgi sistemi üzerinde kullanıcı adına işlem yapmasını ama kullanıcıyı taklit etmemesini sağlayan bir yetkilendirme altyapısıdır.

Temel fikir şudur: Agent hiçbir zaman Kepler'e doğrudan veya kullanıcının session cookie'siyle erişmez. Agent önce Auth Server'dan kullanıcı onayı ister, kullanıcı güvenilir mobil kanalda onay verir, Auth Server agent'a sınırları belli bir delegated JWT verir, agent bu token ile Gateway'e gelir, Gateway PDP'den policy kararı alır ve sadece izin çıkarsa Kepler Twin'e servis-to-servis çağrı yapar.

Bu yaklaşım şu güvenlik hedeflerini sağlar:

- Agent impersonation yapmaz; token'da kullanıcı `sub`, agent ise `act.sub` olarak ayrı tutulur.
- Kullanıcının Kepler browser session'ı agent'a verilmez.
- Low-risk ve high-risk işlemler farklı güvenlik seviyelerinden geçer.
- High-risk işlemler kısa ömürlü, action-bound, single-use ve DPoP-bound token ister.
- Her karar ve işlem audit log'a `request_id` korelasyonu ile yazılır.
- Kullanıcı mobil uygulamada aktif izinleri görebilir, revoke edebilir ve işlem geçmişini izleyebilir.

## 2. Kısa Özet

Proje beş backend servisi, bir Flutter mobil uygulaması, bir shared Python library, contract dosyaları ve deployment altyapısından oluşur.

| Bileşen | Görev | Port |
| - | - | - |
| `kepler-twin/` | Mock ITU-style öğrenci bilgi sistemi | `9000` |
| `services/auth_server` | Identity, agent registry, CIBA, approval, consent, JWT minting | `8001` |
| `services/gateway` | PEP, token validation, DPoP, PDP consult, Kepler proxy | `8000` |
| `services/pdp` | AuthZEN benzeri policy karar motoru | `8002` |
| `services/mobile_simulator` | Demo trusted channel ve webhook receiver | `8005` |
| `mobile-app/` | Gerçek Android mobil onay uygulaması | APK |
| `shared/kepler_common` | Ortak JWT, audit, DPoP, catalog ve logging kodları | Library |
| `contracts/` | Action catalog ve JSON schema sözleşmeleri | YAML/JSON |

Production-like deployment şu anda AWS EC2 üzerinde Docker Compose + Caddy ile çalışır.

| Public URL | Amaç |
| - | - |
| `https://auth.notkepler.app` | Auth Server public endpointleri |
| `https://gateway.notkepler.app` | Agent action gateway |
| `https://kepler.notkepler.app` | Kepler Twin web UI |
| `https://kepler.notkepler.app/downloads/app-release.apk` | Android APK indirme linki |

## 3. Temel Güvenlik Prensipleri

| Prensip | Uygulama |
| - | - |
| No impersonation | Kullanıcı `sub`, agent `act.sub`, caller `azp` olarak ayrı tutulur. |
| Least privilege | Agent sadece seed veya admin registry'de tanımlı scope'ları isteyebilir. |
| Action binding | Token action/resource claim'leri Gateway request'iyle birebir eşleşmek zorundadır. |
| Subject binding | `student_id` kullanıcının Auth Server'daki `kepler_student_id` değeriyle eşleşir. |
| PEP/PDP ayrımı | Gateway enforcement yapar, PDP policy kararı verir. |
| High-risk step-up | `course.add` ve `course.drop` fresh approval, DPoP ve single-use ister. |
| Revocation awareness | Gateway her delegated call'da introspection cache bypass eder. |
| Service-to-service isolation | Internal endpointler `X-Service-Token` ile korunur. |
| Trusted mobile channel | Mobile decision Ed25519 device key ile imzalanır. |
| Auditability | Auth, Gateway, PDP ve Mobile eventleri JSONL audit log'a yazılır. |

## 4. Ana Veri Kavramları

| Kavram | Açıklama |
| - | - |
| User | Auth Server'daki insan kullanıcı kaydıdır. Örnek: `user-alice`. |
| Student | Kepler Twin'deki öğrenci kaydıdır. Örnek: `090220101`. |
| Agent | Üçüncü parti AI agent client kaydıdır. `client_id`, secret hash, scope ve trust tier taşır. |
| Device | Mobil uygulamanın Ed25519 public key kaydıdır. Kullanıcıya bağlıdır. |
| MobileSession | Mobil login sonrası üretilen session token kaydıdır. |
| ApprovalRequest | CIBA request sonucunda oluşan pending/approved/denied/expired onay kaydıdır. |
| ApprovalEvidence | Mobil cihaz tarafından imzalanan onay veya ret kanıtıdır. |
| Consent | Token exchange sırasında oluşan aktif izin kaydıdır. Aktif izinler mobilde buradan gelir. |
| TokenRecord | Mint edilen JWT'nin server-side revocation ve introspection kaydıdır. |
| ActionSpec | `contracts/action-catalog.yaml` içinde tanımlı action sözleşmesidir. |
| PDP Decision | `permit`, `deny` veya `step_up` kararıdır. |

## 5. Demo Kullanıcıları

Demo kullanıcıları `data/shared-demo-users.yaml` içindedir. Bu dosya hem Auth Server hem Kepler Twin seed işleminde kullanılır.

| user_id | student_number | Ad Soyad | Şifre |
| - | - | - | - |
| `user-alice` | `090220101` | Demo Alice | local seed value |
| `user-bob` | `090220102` | Demo Bob | local seed value |

Kepler UI ve mobil APK login için aynı demo credential'lar kullanılır. Public repo ve rapor içinde canlı parola paylaşılmamalıdır; production-like ortamda seed değerleri rotate edilmelidir.

## 6. Demo Agent'lar

Agent seed verisi `services/auth_server/data/seed-data.yaml` içindedir.

| client_id | Secret | Model | Trust | Risk Cap | Scope'lar |
| - | - | - | - | - | - |
| `agent-schedule-viewer` | local seed value | `gpt-4o-mini` | `tier1` | `low` | `schedule.read`, `student.info`, `course.search` |
| `agent-course-helper` | local seed value | `claude-sonnet-4` | `tier2` | `high` | `schedule.read`, `student.info`, `course.search`, `course.add`, `course.drop` |

Bu secret'lar public demo için zayıftır. Gerçek production senaryosunda agent registration endpoint'i ile yeni agent oluşturulmalı, secret sadece bir defa gösterilmeli ve güvenli secret manager'da saklanmalıdır.

## 7. Action Catalog

Action catalog tek yetki ve downstream mapping kaynağıdır. Dosya: `contracts/action-catalog.yaml`.

| Action | Scope | Risk | Kepler Method | Kepler Path | Max Uses | TTL | Trust |
| - | - | - | - | - | - | - | - |
| `schedule.read` | `schedule.read` | low | `GET` | `/internal/schedule/{student_id}` | 100 | 3600s | tier1 |
| `student.info` | `student.info` | low | `GET` | `/internal/students/{student_id}` | 50 | 3600s | tier1 |
| `course.search` | `course.search` | low | `GET` | `/internal/courses` | 200 | 1800s | tier1 |
| `course.add` | `course.add` | high | `POST` | `/internal/enrollments` | 1 | 300s | tier2 |
| `course.drop` | `course.drop` | high | `DELETE` | `/internal/enrollments/{student_id}/{course_id}` | 1 | 300s | tier2 |

Agent/Gateway namespace `student_id` ve `course_id` kullanır. Kepler internal namespace `student_number` ve `crn` kullanır. `course.add` için Gateway body mapping yapar: `student_id -> student_number`, `course_id -> crn`.

`student.info` catalog'da vardır ama Kepler Twin internal endpoint'i henüz gerçek implement edilmediği için çağrıda 501 benzeri downstream destek eksikliği oluşabilir.

## 8. Yüksek Seviye Mimari

```text
Third-party Agent
  |
  | POST /v1/authz/ciba
  v
Auth Server
  |
  | push approval / inbox polling
  v
Mobile APK
  |
  | signed approval evidence
  v
Auth Server
  |
  | delegated JWT
  v
Third-party Agent
  |
  | POST /v1/actions/{action}
  v
Gateway PEP
  |
  | AuthZEN decision request
  v
PDP
  |
  | permit / deny / step_up
  v
Gateway PEP
  |
  | internal service-token call
  v
Kepler Twin
```

## 9. Servis Bazında Detaylar

### 9.1 Auth Server

Path: `services/auth_server`

Sorumlulukları:

- Agent client authentication yapar.
- CIBA-style approval request oluşturur.
- Mobil onayları doğrular.
- Consent oluşturur.
- Ed25519 JWT mint eder.
- JWKS yayınlar.
- Token introspection ve revocation state üretir.
- Agent admin registry ve kill switch sağlar.
- Mobile login, device registration, inbox, grants ve history endpointlerini sunar.

Önemli dosyalar:

| Dosya | Görev |
| - | - |
| `app/api/authz.py` | `/v1/authz/ciba` ve `/v1/authz/token` |
| `app/api/mobile.py` | Mobile login, inbox, decision, grants, history |
| `app/api/introspect.py` | RFC 7662-benzeri introspection |
| `app/api/consents.py` | Consent read, consume, revoke |
| `app/api/admin.py` | User, agent, device admin registry |
| `app/api/internal.py` | Gateway approval binding lookup |
| `app/crypto/keys.py` | Ed25519 key load/create ve JWKS |
| `app/services/token_minter.py` | Delegated JWT minting |
| `app/services/ciba_orchestrator.py` | Approval state machine |
| `app/services/consent_manager.py` | Consent lifecycle |
| `app/services/rate_limiter.py` | Sliding-window rate limiting |

### 9.2 Gateway

Path: `services/gateway`

Sorumlulukları:

- Agent action endpointlerini karşılar.
- Bearer JWT validation yapar.
- Auth Server introspection çağırır.
- High-risk DPoP proof doğrular.
- Resource hardening ve cross-user deny uygular.
- Action binding enforcement yapar.
- Step-up approval binding doğrular.
- Risk signal toplar.
- PDP decision request oluşturur.
- Permit çıkarsa Kepler Twin'e internal call yapar.
- Consent consume obligation'larını uygular.

Önemli dosyalar:

| Dosya | Görev |
| - | - |
| `app/api/actions.py` | Universal `POST /v1/actions/{action}` endpointi |
| `app/pep/token_validator.py` | JWT signature, issuer, audience, nbf/exp kontrolü |
| `app/pep/introspection_client.py` | Auth Server introspection client |
| `app/pep/resource_harden.py` | Student ownership hardening |
| `app/pep/action_binding.py` | Scope/action/resource binding enforcement |
| `app/pep/step_up_binding.py` | Approval lookup ve freshness kontrolü |
| `app/pep/risk_collector.py` | Risk signal üretimi |
| `app/pep/kepler_proxy.py` | Kepler internal API proxy |
| `app/pep/obligations.py` | Consent consume obligation execution |

### 9.3 PDP

Path: `services/pdp`

Sorumlulukları:

- AuthZEN-aligned decision request alır.
- Policy pipeline kurallarını sırayla çalıştırır.
- İlk deny durumunda short-circuit yapar.
- Step-up gerekiyorsa `step_up` döner.
- Permit durumunda obligation listesi üretir.

Policy dosyası: `config/policies/default.yaml`

Risk config dosyası: `config/risk-signals.yaml`

### 9.4 Kepler Twin

Path: `kepler-twin`

Sorumlulukları:

- Mock üniversite SIS davranışı sağlar.
- İnsan kullanıcısı için web UI ve session login sunar.
- Gateway için `/internal/*` servis yüzeyi sunar.
- Schedule, course search, enrollment add/drop ve registration period endpointleri sağlar.

Kepler public UI session cookie kullanır. Internal endpointler browser session kabul etmez, sadece `X-Service-Token` kabul eder.

### 9.5 Mobile Simulator

Path: `services/mobile_simulator`

Sorumlulukları:

- Local demo ve CLI smoke test için webhook-based approval channel sağlar.
- Auth Server push webhook'unu alır.
- Demo device key ile approval imzası üretebilir.
- Production APK yerine test otomasyonu için kullanılır.

Production deployment'ta mobile simulator public Caddy route'a çıkarılmaz. Sadece internal Docker network içinde kalır.

### 9.6 Flutter Mobile App

Path: `mobile-app`

Sorumlulukları:

- Kullanıcı login yapar.
- Device-bound Ed25519 key üretir ve secure storage'da tutar.
- Auth Server'a device registration yapar.
- Pending approval request'leri long-polling ile alır.
- Kullanıcı approve/deny verir.
- Kararı canonical JSON üzerinden Ed25519 ile imzalar.
- Aktif izinleri gösterir ve revoke eder.
- İşlem geçmişini gösterir.

Önemli Flutter dosyaları:

| Dosya | Görev |
| - | - |
| `lib/core/config.dart` | `AUTH_SERVER_URL`, app client id, timeouts, PIN config |
| `lib/infrastructure/api/auth_server_api.dart` | Auth Server API client |
| `lib/infrastructure/keystore/device_key_store.dart` | Ed25519 seed/public key/device id yönetimi |
| `lib/infrastructure/keystore/ed25519_signer.dart` | Approval decision imzalama |
| `lib/presentation/screens/inbox_screen.dart` | Onaylar, aktif izinler ve geçmiş UI |
| `lib/presentation/screens/approval_detail_screen.dart` | Onay detay ve PIN keypad |

## 10. Veri Modelleri

### 10.1 Auth Server DB

Auth Server SQLite DB path production'da `/data/auth/auth.sqlite3` olarak mount edilir.

| Model | Alanlar | Anlam |
| - | - | - |
| `User` | `user_id`, `email`, `kepler_student_id`, `display_name`, `mobile_password_hash`, `status` | Kullanıcı kimliği ve Kepler bağlantısı |
| `Agent` | `client_id`, `client_secret_hash`, `allowed_scopes`, `risk_tier_cap`, `trust_tier`, `is_active` | Agent registry ve policy metadata |
| `Device` | `device_id`, `user_id`, `public_key_pem`, `status`, `platform`, `model`, `registered_via` | Mobil cihaz kaydı |
| `MobileSession` | `session_id`, `user_id`, `session_token_hash`, `expires_at`, `revoked_at` | Mobil app session state |
| `ApprovalRequest` | `auth_req_id`, `scope`, `action`, `resource`, `status`, `approval_evidence`, `consent_id`, `consumed_at` | CIBA approval state |
| `Consent` | `consent_id`, `scope`, `action`, `resource`, `status`, `expires_at`, `max_uses`, `current_uses` | Aktif izin state |
| `TokenRecord` | `jti`, `user_id`, `agent_client_id`, `consent_id`, `expires_at`, `revoked_at`, `action`, `resource` | Mint edilen JWT registry |

### 10.2 Kepler Twin DB

Kepler Twin SQLite DB path production'da `/data/kepler-twin.sqlite3` olarak mount edilir.

| Model | Alanlar | Anlam |
| - | - | - |
| `Student` | `student_number`, `first_name`, `last_name`, `email`, `department`, `faculty`, `max_credits`, `password_hash` | Öğrenci profili ve web login |
| `Course` | `crn`, `course_code`, `course_number`, `title`, `instructor`, `credits`, `capacity`, `day`, `time_start`, `time_end` | Ders katalog kaydı |
| `Enrollment` | `student_number`, `crn`, `semester`, `enrolled_at` | Öğrenci ders kaydı |
| `RegistrationPeriod` | `semester`, `starts_at`, `ends_at`, `is_active` | Add/drop dönem kontrolü |

## 11. Delegated JWT Formatı

Delegated access token Ed25519 JWS olarak mint edilir. Model: `shared/kepler_common/jwt_types.py`.

| Claim | Açıklama |
| - | - |
| `iss` | Auth Server issuer. Production: `https://auth.notkepler.app` |
| `sub` | İnsan kullanıcı. Örnek: `user-alice` |
| `act.sub` | Agent client id. Örnek: `agent-course-helper` |
| `azp` | Authorized party, agent client id |
| `aud` | `kepler-gateway` |
| `scope` | Space-separated scope string |
| `consent_id` | Consent kaydı |
| `approval_id` | Mobile approval kaydı |
| `action` | Action-bound token için action adı |
| `resource` | Resource binding. Örnek: `{type,enrollment,student_id,course_id}` |
| `risk_tier` | `low` veya `high` |
| `max_uses` | Consent kullanım limiti |
| `jti` | Token unique id |
| `iat`, `nbf`, `exp` | Standard temporal claim'ler |
| `cnf.jkt` | High-risk token için DPoP public key thumbprint |

Gateway şu validation'ları yapar:

- JWT EdDSA signature geçerli olmalıdır.
- JWKS Auth Server'dan alınabilmelidir.
- `aud` değeri `kepler-gateway` olmalıdır.
- `iss` production'da `https://auth.notkepler.app` olmalıdır.
- `exp` geçmemiş olmalıdır.
- `nbf` gelecekte olmamalıdır.
- Token shape `AccessTokenPayload` modeline uymalıdır.

## 12. Mobile Approval Evidence

Mobile app onay veya ret kararını canonical JSON üzerinden imzalar.

Canonical payload sırası:

```json
{
  "auth_req_id": "...",
  "decision": "approve|deny",
  "device_id": "...",
  "ts": "..."
}
```

Evidence schema:

| Alan | Açıklama |
| - | - |
| `device_id` | Auth Server'da kayıtlı cihaz id |
| `auth_req_id` | CIBA approval id |
| `decision` | `approve` veya `deny` |
| `ts` | UTC ISO timestamp |
| `signature` | Base64url Ed25519 signature |
| `signature_alg` | `Ed25519` |
| `decision_channel` | `mobile_session` veya `mobile_simulator` |

Auth Server decision endpointinde şu kontroller yapılır:

- Mobile session geçerli olmalıdır.
- Approval kullanıcıya ait olmalıdır.
- Approval `pending` durumda olmalıdır.
- Approval expire olmamış olmalıdır.
- Device kullanıcıya bağlı olmalıdır.
- Device `active` olmalıdır.
- Signature kayıtlı public key ile doğrulanmalıdır.
- Aynı approval'a ikinci karar verilirse conflict döner.

## 13. DPoP Mekanizması

DPoP high-risk işlemler için zorunludur. Kod: `shared/kepler_common/dpop.py`, helper script: `scripts/dpop_proof.py`.

High-risk token exchange sırasında:

- Agent `/v1/authz/token` çağrısında `DPoP` header gönderir.
- Auth Server proof signature, `htm`, `htu`, `iat`, `jti` ve replay state doğrular.
- Auth Server JWT içine `cnf.jkt` yazar.

High-risk Gateway action sırasında:

- Agent `/v1/actions/course.add` veya `/v1/actions/course.drop` çağrısında yeni `DPoP` header gönderir.
- Proof içindeki `ath`, access token hash ile eşleşmelidir.
- Proof public key thumbprint'i token'daki `cnf.jkt` ile eşleşmelidir.
- Proof replay store tarafından daha önce görülmemiş olmalıdır.

DPoP error kodları:

| Kod | Anlam |
| - | - |
| `dpop.required` | High-risk işlemde DPoP header yok |
| `dpop.malformed` | Proof JWT üç parçalı değil |
| `dpop.bad_typ` | Header `typ` yanlış |
| `dpop.bad_alg` | Algoritma EdDSA değil |
| `dpop.bad_jwk` | Public JWK OKP Ed25519 değil |
| `dpop.invalid_signature` | Proof imzası geçersiz |
| `dpop.bad_htm` | HTTP method uyuşmuyor |
| `dpop.bad_htu` | HTTP URL uyuşmuyor |
| `dpop.bad_iat` | Proof çok eski veya gelecekte |
| `dpop.replay` | Aynı proof jti tekrar kullanıldı |
| `dpop.bad_ath` | Access token hash uyuşmuyor |
| `dpop.bad_jkt` | Token-bound key ve proof key farklı |

## 14. Low-Risk Veri Akışı

Örnek action: `schedule.read`.

1. Agent Auth Server'a CIBA request gönderir.

```http
POST https://auth.notkepler.app/v1/authz/ciba
Content-Type: application/json

{
  "client_id": "agent-schedule-viewer",
  "client_secret": "<agent-client-secret>",
  "user_hint": "user-alice",
  "scope": "schedule.read",
  "action": "schedule.read",
  "resource": {
    "type": "schedule",
    "student_id": "090220101"
  }
}
```

2. Auth Server agent secret, user, scope ve action catalog kontrolü yapar.

3. Auth Server `ApprovalRequest` oluşturur ve mobile inbox'a düşürür.

4. Mobil APK pending request'i `/v1/mobile/inbox` ile alır.

5. Kullanıcı onay verir ve app signed evidence gönderir.

6. Agent `/v1/authz/token` ile `auth_req_id` exchange eder.

7. Auth Server consent oluşturur, token record yazar, delegated JWT döner.

8. Agent Gateway'e action çağrısı yapar.

```http
POST https://gateway.notkepler.app/v1/actions/schedule.read
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "resource": {
    "student_id": "090220101"
  }
}
```

9. Gateway token validate, introspect, resource harden ve PDP consult yapar.

10. PDP permit dönerse Gateway Kepler `/internal/schedule/090220101` çağırır.

11. Gateway response agent'a `decision`, `reasons` ve Kepler data ile döner.

## 15. High-Risk Veri Akışı

Örnek action: `course.add`.

High-risk action'lar:

- `course.add`
- `course.drop`

High-risk ek kontroller:

- Agent `risk_tier_cap=high` olmalıdır.
- Agent trust tier action minimum tier'i karşılamalıdır.
- Approval resource içermelidir.
- Approval token exchange sırasında DPoP ister.
- Gateway write action sırasında DPoP ister.
- Token `max_uses=1` olur.
- Consent tek kullanımlı olur.
- Approval single-use atomic claim edilir.
- Gateway step-up freshness kontrol eder.
- Registration window açık olmalıdır.

High-risk token exchange örneği:

```bash
python scripts/dpop_proof.py \
  --method POST \
  --url https://auth.notkepler.app/v1/authz/token \
  --key-path /tmp/agent-dpop.pem
```

High-risk Gateway action örneği:

```bash
python scripts/dpop_proof.py \
  --method POST \
  --url https://gateway.notkepler.app/v1/actions/course.add \
  --key-path /tmp/agent-dpop.pem \
  --access-token "$ACCESS_TOKEN"
```

Gateway `course.add` body:

```json
{
  "resource": {
    "student_id": "090220101",
    "course_id": "22784"
  }
}
```

## 16. Active Grants Davranışı

Mobil uygulamada `Aktif İzinler` listesi `Consent` kayıtlarından gelir. Bir approval onaylandı diye hemen aktif izin oluşmaz.

Aktif izin oluşma zamanı:

1. Kullanıcı mobile app'te approval approve eder.
2. Agent `/v1/authz/token` exchange yapar.
3. Auth Server bu sırada `Consent` oluşturur.
4. Mobile app `/v1/mobile/grants` çağırınca consent listelenir.

Bu yüzden screenshot/demo sırasında sadece `Onayla` yapmak yetmez. Agent token exchange yapmadıysa `Aktif İzinler` boş kalabilir.

## 17. Ret Geçmişi Davranışı

Kullanıcı `deny` verdiğinde approval status `denied` olur ve Auth Server `authz.approval_denied` audit event yazar.

Action history endpoint'i ağırlıklı olarak Gateway audit log'undaki gerçekleşmiş action eventlerini gösterir. Approval geçmişi UI tarafında local history veya approval state ile de desteklenir. Ret screenshot'u için pending approval açılıp mobilde reddedilmesi yeterlidir.

## 18. Gateway PEP Execution Order

Gateway `services/gateway/app/api/actions.py` içinde şu sırayı uygular:

1. Action name normalize edilir.
2. Action catalog'dan `ActionSpec` bulunur.
3. Bearer token alınır.
4. JWT signature, issuer, audience ve temporal claim'ler doğrulanır.
5. High-risk ise DPoP proof doğrulanır.
6. Auth Server introspection çağrılır.
7. Resource hardening yapılır.
8. Scope, action ve resource binding enforcement yapılır.
9. High-risk için approval id ve step-up binding doğrulanır.
10. Idempotency cache kontrol edilir.
11. Risk signals toplanır.
12. PDP decision request oluşturulur.
13. PDP `permit`, `deny` veya `step_up` döner.
14. Permit ise Kepler internal endpoint çağrılır.
15. Kepler response başarılıysa obligations çalıştırılır.
16. Consent consume edilir.
17. Response agent'a döner.

## 19. PDP Policy Pipeline

Policy dosyası `config/policies/default.yaml`.

| Order | Rule | Açıklama |
| - | - | - |
| 10 | `scope_match` | Token scope action required scope'u içermeli |
| 20 | `action_binding_match` | Token action/resource request ile uyuşmalı |
| 30 | `resource_ownership` | Kullanıcı sadece kendi student_id kaynağına erişmeli |
| 40 | `consent_usage` | Consent active, expire olmamış ve kullanım hakkı kalmış olmalı |
| 50 | `agent_active` | Agent aktif olmalı |
| 60 | `trust_tier` | Agent trust tier action minimum tier'i karşılamalı |
| 70 | `user_status` | Kullanıcı active olmalı |
| 80 | `velocity_limit` | Velocity threshold aşılmamalı |
| 90 | `risk_threshold` | Risk score threshold altında kalmalı |
| 92 | `registration_window` | High-risk add/drop için registration açık olmalı |
| 95 | `step_up_required` | High-risk contextual durumlarda fresh step-up aranmalı |

PDP davranışı:

- İlk `deny` kararı evaluation'ı durdurur.
- `step_up` daha sonra deny gelmezse final decision olarak döner.
- Permit durumunda obligations toplanır.
- Consent consume obligation permit sonrası Gateway tarafından çalıştırılır.

## 20. Risk Signals

Risk config: `config/risk-signals.yaml`.

| Signal | Score | Açıklama |
| - | - | - |
| `new_device` | 0.3 | DPoP key veya device pattern yeni olabilir |
| `unusual_hour` | 0.2 | UTC 23-06 arası istek |
| `high_velocity` | 0.4 | Kısa sürede çok fazla action |
| `cross_resource_pattern` | 0.5 | Çok farklı resource hedefleme paterni |
| `replay_suspected` | 0.3 | Aynı JTI tekrar gözlenmiş olabilir |

PDP risk threshold: `0.7`.

Velocity config:

| Parametre | Değer |
| - | - |
| `velocity_window_seconds` | 60 |
| `velocity_max_actions` | 20 |

## 21. Endpoint Referansı

### 21.1 Agent-Facing Auth Server

| Method | Path | Amaç | Auth |
| - | - | - | - |
| `POST` | `/v1/authz/ciba` | Approval request başlatır | `client_id` + `client_secret` |
| `POST` | `/v1/authz/token` | `auth_req_id` -> access token exchange | `client_id` + `client_secret`, high-risk için DPoP |
| `GET` | `/.well-known/jwks.json` | JWKS yayınlar | Public |
| `GET` | `/.well-known/openid-configuration` | Discovery metadata | Public |

### 21.2 Gateway Agent Action

| Method | Path | Amaç | Auth |
| - | - | - | - |
| `POST` | `/v1/actions/{action_name}` | Universal delegated action endpoint | Bearer JWT, high-risk için DPoP |

Request body:

```json
{
  "resource": {},
  "query": {}
}
```

### 21.3 Mobile App Auth Server

| Method | Path | Amaç |
| - | - | - |
| `POST` | `/v1/mobile/login` | Mobile session token üretir |
| `POST` | `/v1/mobile/logout` | Mobile session revoke eder |
| `POST` | `/v1/mobile/register-device` | Device public key kaydeder |
| `DELETE` | `/v1/mobile/devices/{device_id}` | Device revoke eder |
| `GET` | `/v1/mobile/inbox?wait=25` | Pending approval listesi |
| `GET` | `/v1/mobile/grants` | Aktif consent listesi |
| `POST` | `/v1/mobile/grants/{consent_id}/revoke` | Consent revoke eder |
| `GET` | `/v1/mobile/history` | Gateway action geçmişi |
| `GET` | `/v1/approvals/{auth_req_id}` | Approval detay |
| `POST` | `/v1/approvals/{auth_req_id}/decision` | Signed approve/deny gönderir |

### 21.4 Auth Server Internal/Admin

| Method | Path | Amaç | Guard |
| - | - | - | - |
| `POST` | `/v1/introspect` | Token state introspection | `X-Service-Token` |
| `POST` | `/v1/revoke` | Token revoke | Token form body |
| `GET` | `/v1/consents/{id}` | Consent view | `X-Service-Token` |
| `POST` | `/v1/consents/{id}/consume` | Consent usage increment | `X-Service-Token` |
| `POST` | `/v1/consents/{id}/revoke` | Consent revoke | `X-Service-Token` |
| `GET` | `/v1/internal/approvals/{auth_req_id}` | Gateway step-up binding lookup | `X-Service-Token` |
| `POST` | `/v1/agents` | Agent register | `X-Admin-Token` |
| `PATCH` | `/v1/agents/{client_id}` | Agent update/kill switch | `X-Admin-Token` |
| `POST` | `/v1/users` | User create | `X-Admin-Token` |
| `POST` | `/v1/users/{user_id}/devices` | Admin device pairing | `X-Admin-Token` |

### 21.5 Kepler Twin Internal

| Method | Path | Amaç | Guard |
| - | - | - | - |
| `GET` | `/internal/schedule/{student_number}` | Schedule read | `X-Service-Token` |
| `GET` | `/internal/courses` | Course search | `X-Service-Token` |
| `GET` | `/internal/courses/{crn}` | Course detail | `X-Service-Token` |
| `POST` | `/internal/enrollments` | Course add | `X-Service-Token` |
| `DELETE` | `/internal/enrollments/{student_number}/{crn}` | Course drop | `X-Service-Token` |
| `GET` | `/internal/registration-period` | Registration window | `X-Service-Token` |

### 21.6 Health and Readiness

| Service | Health | Readiness |
| - | - | - |
| Auth Server | `/healthz` | `/readyz`, DB ve JWT key kontrolü |
| Gateway | `/healthz` | `/readyz`, Auth JWKS, PDP ve Kepler health kontrolü |
| PDP | `/healthz` | `/readyz`, policy ve risk config dosyası kontrolü |
| Kepler Twin | `/healthz` | `/readyz`, DB kontrolü |
| Mobile Simulator | `/healthz` | `/readyz`, Auth Server ve device key kontrolü |

## 22. Configuration Parametreleri

### 22.1 Auth Server Env

| Env | Default | Production Notu |
| - | - | - |
| `APP_ENV` | `development` | Production'da `production` |
| `AUTH_PORT` | `8001` | Container içinde 8001 |
| `AUTH_DB_PATH` | `./data/auth.sqlite3` | `/data/auth/auth.sqlite3` |
| `AUTH_JWT_ISSUER` | `http://localhost:8001` | `https://auth.notkepler.app` |
| `AUTH_JWT_SIGNING_KEY_PATH` | `./data/keys/ed25519_private.pem` | `/data/keys/auth_ed25519.pem` |
| `AUTH_JWT_KEY_ID` | `kepler-auth-2025` | `notkepler-auth-2026` |
| `AUTH_JWT_ALG` | `EdDSA` | EdDSA |
| `AUTH_DEFAULT_TOKEN_TTL` | `3600` | Generic default |
| `AUTH_APPROVAL_REQUEST_TTL` | `120` | Approval inbox TTL |
| `AUTH_MOBILE_SESSION_TTL` | `43200` | 12 saat |
| `AUTH_CIBA_RATE_LIMIT_WINDOW_SECONDS` | `60` | CIBA rate window |
| `AUTH_CIBA_RATE_LIMIT_PER_PAIR` | `10` | client/user pair limit |
| `AUTH_TOKEN_RATE_LIMIT_WINDOW_SECONDS` | `10` | Token exchange rate window |
| `AUTH_TOKEN_RATE_LIMIT_PER_AUTH_REQ` | `10` | Per approval token exchange limit |
| `AUTH_MOBILE_LOGIN_RATE_LIMIT_WINDOW_SECONDS` | `300` | Mobile login rate window |
| `AUTH_MOBILE_LOGIN_RATE_LIMIT_PER_USER` | `5` | Per username login attempt |
| `AUTH_MOBILE_DECISION_RATE_LIMIT_WINDOW_SECONDS` | `60` | Mobile decision rate window |
| `AUTH_MOBILE_DECISION_RATE_LIMIT_PER_DEVICE` | `20` | Per device decision limit |
| `AUTH_DPOP_PROOF_MAX_AGE_SECONDS` | `60` | DPoP proof max age |
| `AUTH_DPOP_REPLAY_TTL_SECONDS` | `120` | DPoP replay store TTL |
| `AUTH_MOBILE_PUSH_WEBHOOK_URL` | `http://localhost:8005/_webhook/push` | `http://mobile:8005/_webhook/push` |
| `AUTH_AUTO_APPROVE` | `false` | Production'da false zorunlu |
| `AUTH_GATEWAY_SERVICE_TOKEN` | dev placeholder | Production secret |
| `AUTH_ADMIN_TOKEN` | dev placeholder | Production secret |
| `AUDIT_LOG_PATH` | `./audit/storage` | `/audit` |
| `LOG_LEVEL` | `INFO` | `INFO` |

### 22.2 Gateway Env

| Env | Default | Production Notu |
| - | - | - |
| `GATEWAY_PORT` | `8000` | Container içinde 8000 |
| `GATEWAY_AUTH_SERVER_URL` | `http://localhost:8001` | `http://auth:8001` internal |
| `GATEWAY_PDP_URL` | `http://localhost:8002` | `http://pdp:8002` internal |
| `GATEWAY_KEPLER_URL` | `http://localhost:9000` | `http://kepler-twin:9000` internal |
| `GATEWAY_KEPLER_SERVICE_TOKEN` | dev placeholder | Kepler token ile aynı |
| `GATEWAY_AUTH_SERVER_SERVICE_TOKEN` | dev placeholder | Auth gateway token ile aynı |
| `GATEWAY_STEP_UP_FRESHNESS_SECONDS` | `120` | High-risk fresh approval window |
| `GATEWAY_IDEMPOTENCY_TTL_SECONDS` | `300` | High-risk retry cache |
| `GATEWAY_EXPECTED_ISSUER` | `http://localhost:8001` | `https://auth.notkepler.app` |
| `GATEWAY_EXPECTED_AUDIENCE` | `kepler-gateway` | Sabit |
| `GATEWAY_INTROSPECTION_CACHE_TTL` | `30` | Delegated calls bypass eder |
| `GATEWAY_DPOP_PROOF_MAX_AGE_SECONDS` | `60` | Action proof max age |
| `GATEWAY_DPOP_REPLAY_TTL_SECONDS` | `120` | Action proof replay TTL |
| `GATEWAY_ACTION_RATE_LIMIT_WINDOW_SECONDS` | `60` | Gateway action rate window |
| `GATEWAY_ACTION_RATE_LIMIT_PER_PAIR` | `60` | Agent/user pair action limit |
| `GATEWAY_STUB_PDP` | `false` | Production'da false zorunlu |

### 22.3 Kepler Twin Env

| Env | Default | Production Notu |
| - | - | - |
| `KEPLER_TWIN_PORT` | `9000` | Container içinde 9000 |
| `KEPLER_TWIN_DB_PATH` | `./kepler_twin.sqlite3` | `/data/kepler-twin.sqlite3` |
| `KEPLER_TWIN_SEED_PATH` | `./app/data/seed.yaml` | Image içi seed |
| `KEPLER_TWIN_SESSION_SECRET` | dev placeholder | Production secret |
| `KEPLER_TWIN_COOKIE_NAME` | `kepler_twin_sid` | Varsayılan |
| `KEPLER_TWIN_SESSION_COOKIE_SECURE` | `false` | Production'da true zorunlu |
| `KEPLER_TWIN_SERVICE_TOKEN` | dev placeholder | Gateway service token ile aynı |

### 22.4 PDP Env

| Env | Default | Production Notu |
| - | - | - |
| `PDP_PORT` | `8002` | Container içinde 8002 |
| `PDP_AUTH_SERVER_URL` | `http://localhost:8001` | `http://auth:8001` |
| `PDP_POLICY_FILE_PATH` | `./config/policies/default.yaml` | `/app/config/policies/default.yaml` |
| `PDP_RISK_CONFIG_PATH` | `./config/risk-signals.yaml` | `/app/config/risk-signals.yaml` |

### 22.5 Mobile App Build Config

| Parametre | Değer |
| - | - |
| `AUTH_SERVER_URL` | Build time `--dart-define` ile verilir |
| Production Auth URL | `https://auth.notkepler.app` |
| Default emulator URL | `http://10.0.2.2:8001` |
| `appClientId` | `kepler-mobile-approver` |
| Inbox long-poll wait | 25 saniye |
| PIN min length | 6 |
| PIN max attempts | 5 |
| PBKDF2 iterations | 600000 |
| HTTP timeout | 15 saniye |

APK build:

```bash
cd mobile-app
flutter build apk --release --dart-define=AUTH_SERVER_URL=https://auth.notkepler.app
```

## 23. Deployment Mimarisi

Production-like ortam AWS EC2 üzerinde çalışır.

```text
Internet
  |
  | HTTPS 443 / HTTP 80
  v
Caddy container
  |
  | internal Docker network
  +--> auth:8001
  +--> gateway:8000
  +--> kepler-twin:9000
  +--> pdp:8002 private only
  +--> mobile:8005 private only
```

Mevcut doğrulanan DNS kayıtları:

| Host | Hedef |
| - | - |
| `auth.notkepler.app` | EC2 public/Elastic IP |
| `gateway.notkepler.app` | EC2 public/Elastic IP |
| `kepler.notkepler.app` | EC2 public/Elastic IP |

Opsiyonel olarak `notkepler.app` için `@` A kaydı eklenirse Caddy bu hostu `https://kepler.notkepler.app` adresine 308 ile yönlendirecek şekilde hazırdır. Mevcut doğrulanan public akış subdomainler üzerinden çalışır.

Security group:

| Port | Source | Açıklama |
| - | - | - |
| 22 | Kullanıcı IP | SSH |
| 80 | Internet | ACME challenge ve redirect |
| 443 | Internet | HTTPS |

Açılmaması gereken portlar:

- `8000`
- `8001`
- `8002`
- `8005`
- `9000`

## 24. Docker Compose Production

Production compose dosyası: `docker-compose.prod.yml`.

Servisler:

| Service | Image/Build | Public mi | Persistent Mount |
| - | - | - | - |
| `caddy` | `caddy:2-alpine` | Evet, 80/443 | `caddy_data`, `caddy_config`, `downloads` |
| `auth` | `ops/Dockerfile` | Hayır | `runtime/auth`, `runtime/keys`, `runtime/audit` |
| `gateway` | `ops/Dockerfile` | Hayır | `runtime/audit` |
| `pdp` | `ops/Dockerfile` | Hayır | `runtime/audit` |
| `kepler-twin` | `ops/Dockerfile.kepler-twin` | Hayır | `runtime/kepler` |
| `mobile` | `ops/Dockerfile` | Hayır | `runtime/keys`, `runtime/audit` |

Caddy route'ları:

| Domain | Route |
| - | - |
| `notkepler.app` | DNS `@` kaydı varsa `kepler.notkepler.app` adresine 308 redirect |
| `auth.notkepler.app` | `auth:8001` reverse proxy |
| `gateway.notkepler.app` | `gateway:8000` reverse proxy |
| `kepler.notkepler.app` | `/downloads/*` static file, diğerleri `kepler-twin:9000` |

## 25. Production Scripts

| Script | Amaç |
| - | - |
| `scripts/server-bootstrap-ubuntu.sh` | Ubuntu'da Docker, Compose, UFW kurulumu |
| `scripts/generate-prod-env.sh` | `.env.prod` ve random secret üretir |
| `scripts/check-prod-env.sh` | Production env placeholder ve consistency kontrolü |
| `scripts/rsync-to-server.sh` | Projeyi EC2'ye kopyalar |
| `scripts/backup-prod.sh` | `.env.prod`, DB, keys ve audit backup alır |
| `scripts/prod-smoke.sh` | Public health URL'lerini test eder |
| `scripts/demo-low-risk.sh` | Local/prod low-risk demo akışı |
| `scripts/demo-high-risk.sh` | Local/prod high-risk DPoP demo akışı |
| `scripts/dpop_proof.py` | DPoP proof üretir |
| `scripts/rotate-jwt-keys.sh` | JWT signing key rotation helper |

## 26. Audit Logging

Audit writer: `shared/kepler_common/audit_types.py`.

Her servis kendi JSONL dosyasına yazar:

| Service | Dosya |
| - | - |
| Auth Server | `auth-server.jsonl` |
| Gateway | `gateway.jsonl` |
| PDP | PDP decision audit eventleri |
| Mobile Simulator | `mobile-simulator.jsonl` |

Audit event alanları:

| Alan | Açıklama |
| - | - |
| `event_id` | UUID |
| `event_type` | Contract enum |
| `ts` | UTC timestamp |
| `request_id` | Servisler arası korelasyon id |
| `service` | Event'i yazan servis |
| `actor` | Agent bilgisi |
| `subject` | User bilgisi |
| `token_jti` | Token id, genelde redacted/short |
| `consent_id` | Consent id |
| `action` | Action name |
| `resource` | Redacted resource |
| `decision` | `permit` veya `deny` |
| `reasons` | Machine-readable reason listesi |
| `result` | `success`, `failure`, `pending` |
| `error_code` | Hata kodu |
| `extra` | Ek metadata |

Önemli event tipleri:

- `authz.ciba_initiated`
- `authz.approval_approved`
- `authz.approval_denied`
- `authz.token_issued`
- `consent.created`
- `consent.consumed`
- `consent.revoked`
- `action.requested`
- `policy.evaluated`
- `action.permitted`
- `action.denied`
- `action.kepler_called`
- `action.kepler_response`
- `security.rate_limit_exceeded`

## 27. Güvenlik Kontrolleri

| Kontrol | Nerede | Etki |
| - | - | - |
| Client secret hash | Auth Server | Agent secret bcrypt hash olarak saklanır |
| Scope allow-list | Auth Server | Agent izinli olmadığı scope'u isteyemez |
| Risk cap | Auth Server | Low-risk agent high-risk action isteyemez |
| Approval TTL | Auth Server | Pending approval 120 saniye içinde kullanılmalı |
| Atomic approval consume | Auth Server | Aynı approval iki token üretemez |
| Consent max uses | Auth Server/Gateway | Token kullanımı sınırlanır |
| Introspection guard | Auth Server | `X-Service-Token` olmadan introspection yok |
| Internal consent guard | Auth Server | Consent endpointleri public kullanılamaz |
| Admin token guard | Auth Server | Agent/user/device admin endpointleri korunur |
| Mobile session auth | Auth Server | Mobile endpointleri session token ister |
| Device binding | Auth Server | Decision device user'a bağlı olmalı |
| Ed25519 signature | Mobile/Auth Server | Approval evidence non-repudiation sağlar |
| DPoP | Auth/Gateway | High-risk proof-of-possession sağlar |
| JWKS + issuer check | Gateway | Token kaynak doğrulaması |
| Resource hardening | Gateway | Cross-user access explicit deny |
| Action binding | Gateway/PDP | Token ve request action/resource uyuşmalı |
| Step-up binding | Gateway | High-risk approval fresh ve matching olmalı |
| Registration window | PDP | Add/drop dönem dışı engellenir |
| Agent kill switch | Auth Server/Gateway | Agent deactivate mevcut tokenları da revoke eder |
| Rate limiting | Auth/Gateway | CIBA, token, mobile login, decision, action rate limit |
| Production guard | Config | Dev secret ve insecure config ile production boot etmez |
| TLS | Caddy | Public traffic HTTPS üzerinden gider |

## 28. Önemli Error/Reason Kodları

| Kod | Anlam |
| - | - |
| `invalid_client` | Agent auth başarısız |
| `unknown_user` | `user_hint` çözülemedi |
| `scope_not_allowed:<scope>` | Agent scope yetkisine sahip değil |
| `unknown_action:<action>` | Catalog action bulunamadı |
| `resource_required` | High-risk action resource olmadan istendi |
| `authorization_pending` | Kullanıcı henüz onay vermedi |
| `access_denied` | Kullanıcı approval reddetti |
| `expired_token` | Approval veya token expired |
| `approval_already_consumed` | Aynı approval ikinci token exchange'e kapalı |
| `missing_bearer_token` | Gateway Authorization header yok |
| `token.invalid_signature` | JWT signature veya decode başarısız |
| `token.bad_iss` | Issuer uyuşmuyor |
| `token.bad_aud` | Audience uyuşmuyor |
| `token.nbf` | Token henüz geçerli değil |
| `resource.cross_user_access:*` | Başka öğrencinin kaynağına erişim denemesi |
| `consent.revoked` | Consent revoke edilmiş |
| `consent.exhausted` | Consent kullanım limiti dolmuş |
| `agent.inactive` | Agent deactivate edilmiş |
| `dpop.required` | High-risk DPoP eksik |
| `dpop.bad_jkt` | DPoP key binding uyuşmuyor |
| `dpop.replay` | DPoP proof tekrar kullanıldı |
| `step_up.expired` | Step-up freshness window geçti |
| `step_up.satisfied` | High-risk fresh approval geçerli |
| `registration_window.open` | Add/drop dönem açık |
| `registration_window.closed` | Add/drop dönem kapalı |

## 29. Test ve Doğrulamalar

### 29.1 Otomatik Testler

Son backend doğrulama:

```text
pytest tests/auth_server tests/gateway tests/e2e -q
126 passed
```

Son full local doğrulama durumu:

```text
pytest -q
188 passed in 91.50s
Flutter test: passed
Flutter analyze: only info-level lint remained
```

Test kapsamından örnekler:

- CIBA valid request.
- Invalid client secret.
- Unknown client id.
- Unknown user.
- Empty scope.
- Scope escalation denial.
- Unknown action.
- High-risk missing resource.
- Low-risk agent high-risk request denial.
- Pending token exchange rejection.
- Denied approval token exchange rejection.
- Single approval cannot be exchanged twice.
- High-risk token exchange requires DPoP.
- Introspection active/inactive states.
- Introspection service-token guard.
- Consent consume/exhaust/revoke.
- Atomic approval and consent transitions.
- Mobile login happy path.
- Mobile invalid credentials.
- Mobile login rate limiting.
- Mobile session expiry/revoke rejection.
- Wrong device rejection.
- Revoked device rejection.
- Bad signature rejection.
- Real mobile sessionless decision rejection.
- Gateway missing bearer rejection.
- Cross-user access explicit deny.
- High-risk single-use enforcement.
- DPoP missing/wrong jkt/replay rejection.
- Risk collector new device and cross-resource pattern.
- PDP scope, trust, consent, ownership, velocity, risk, registration, step-up rules.

### 29.2 Production Smoke Doğrulaması

Public health doğrulandı:

```text
https://auth.notkepler.app/healthz -> {"status":"ok"}
https://gateway.notkepler.app/healthz -> {"status":"ok"}
https://kepler.notkepler.app/healthz -> {"status":"ok"}
```

Docker servisleri healthy olarak doğrulandı:

```text
auth healthy
gateway healthy
kepler-twin healthy
pdp healthy
mobile healthy
caddy up
```

APK download doğrulandı:

```text
https://kepler.notkepler.app/downloads/app-release.apk
HTTP 200
Content-Type: application/vnd.android.package-archive
Size: 60.5 MB
```

### 29.3 Production Manuel Akışlar

Prod ortamda doğrulanan akışlar:

- Mobile APK login with the current demo credentials.
- `schedule.read` approval, mobile approve, token exchange, Gateway permit.
- `course.search` approval, mobile approve, catalog search.
- Uygun ders seçimi: `22784 MAT 202E Numerical Methods`.
- `course.add` high-risk approval, DPoP token exchange, Gateway permit, Kepler enrollment.
- `course.drop` high-risk approval, DPoP token exchange, Gateway permit, Kepler enrollment removal.
- Approval deny screenshot akışı.
- Active grants davranışı: token exchange sonrası consent görünür.
- APK publish ve gerçek cihazdan indirme.

Prod `schedule.read` permit reason örneği:

```text
scope.matched
action_binding.matched
resource_ownership.matched
consent.available
agent.active
trust_tier.sufficient
user.active
velocity.ok:1
risk.ok:0.20
registration_window.not_applicable
step_up.not_required:low_risk
```

Prod `course.add` ve `course.drop` permit reason örneği:

```text
scope.matched
action_binding.matched
resource_ownership.matched
consent.available
agent.active
trust_tier.sufficient
user.active
velocity.ok:1
risk.ok:0.50
registration_window.open
step_up.satisfied
```

## 30. Örnek Agent Entegrasyonu

Low-risk schedule read:

```bash
AUTH_REQ_ID=$(curl -fsS -X POST "https://auth.notkepler.app/v1/authz/ciba" \
  -H "Content-Type: application/json" \
  -d '{
    "client_id":"agent-schedule-viewer",
    "client_secret":"<agent-client-secret>",
    "user_hint":"user-alice",
    "scope":"schedule.read",
    "action":"schedule.read",
    "resource":{"type":"schedule","student_id":"090220101"}
  }' | python3 -c 'import json,sys; print(json.load(sys.stdin)["auth_req_id"])')
```

Token exchange:

```bash
TOKEN_JSON=$(curl -fsS -X POST "https://auth.notkepler.app/v1/authz/token" \
  -H "Content-Type: application/json" \
  -d "{\"client_id\":\"agent-schedule-viewer\",\"client_secret\":\"<agent-client-secret>\",\"auth_req_id\":\"$AUTH_REQ_ID\"}")
ACCESS_TOKEN=$(printf '%s' "$TOKEN_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
```

Gateway action:

```bash
curl -fsS -X POST "https://gateway.notkepler.app/v1/actions/schedule.read" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"resource":{"student_id":"090220101"}}'
```

High-risk DPoP exchange:

```bash
DPOP_TOKEN=$(python scripts/dpop_proof.py \
  --method POST \
  --url https://auth.notkepler.app/v1/authz/token \
  --key-path /tmp/agent-dpop.pem)

TOKEN_JSON=$(curl -fsS -X POST "https://auth.notkepler.app/v1/authz/token" \
  -H "DPoP: $DPOP_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"client_id\":\"agent-course-helper\",\"client_secret\":\"<agent-client-secret>\",\"auth_req_id\":\"$AUTH_REQ_ID\"}")
```

High-risk DPoP action:

```bash
DPOP_ACTION=$(python scripts/dpop_proof.py \
  --method POST \
  --url https://gateway.notkepler.app/v1/actions/course.add \
  --key-path /tmp/agent-dpop.pem \
  --access-token "$ACCESS_TOKEN")

curl -fsS -X POST "https://gateway.notkepler.app/v1/actions/course.add" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "DPoP: $DPOP_ACTION" \
  -H "Content-Type: application/json" \
  -d '{"resource":{"student_id":"090220101","course_id":"22784"}}'
```

## 31. Operasyon Komutları

EC2'ye SSH:

```bash
ssh -i /path/to/your-key.pem ubuntu@<ec2-public-ip-or-dns>
```

Stack durumu:

```bash
cd ~/notkepler
docker compose --env-file .env.prod -f docker-compose.prod.yml ps
```

Log izleme:

```bash
cd ~/notkepler
docker compose --env-file .env.prod -f docker-compose.prod.yml logs -f caddy auth gateway kepler-twin
```

Stack güncelleme:

```bash
cd ~/notkepler
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
```

Sadece Caddy reload/recreate:

```bash
cd ~/notkepler
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d caddy
```

Backup:

```bash
cd ~/notkepler
bash scripts/backup-prod.sh
```

Production smoke:

```bash
cd ~/notkepler
bash scripts/prod-smoke.sh notkepler.app
```

## 32. Yeni Action Ekleme Rehberi

Yeni action eklemek için genel sıra:

1. `contracts/action-catalog.yaml` içine action spec eklenir.
2. Gerekirse Kepler Twin `/internal/*` endpoint'i eklenir.
3. Gateway `KeplerProxy` mapping ihtiyacı varsa güncellenir.
4. PDP rule ihtiyacı varsa `services/pdp/app/engine/rules` altına rule eklenir.
5. Mobile UI action label için `_ACTION_LABELS` veya Flutter mapping güncellenir.
6. Contract schema gerekiyorsa `contracts/schemas` güncellenir.
7. Auth Server seed agent scope listesi güncellenir.
8. Unit ve e2e test eklenir.

Yeni action için catalog örneği:

```yaml
my.action:
  description: "Human-readable action description."
  required_scope: my.action
  risk_tier: low
  kepler_method: GET
  kepler_path: "/internal/my-resource/{student_id}"
  resource_type: my_resource
  default_ttl_seconds: 1800
  default_max_uses: 50
  requires_action_binding: false
  min_trust_tier: tier1
```

## 33. Yeni Agent Kaydı

Admin endpoint ile agent oluşturulabilir:

```http
POST /v1/agents
X-Admin-Token: <AUTH_ADMIN_TOKEN>
Content-Type: application/json

{
  "client_name": "Example Agent",
  "provider": "example.com",
  "version": "1.0",
  "model": "example-model",
  "allowed_scopes": ["schedule.read", "course.search"],
  "risk_tier_cap": "low",
  "trust_tier": "tier1"
}
```

Response içindeki `client_secret` sadece bir kere gösterilir. DB'de bcrypt hash olarak saklanır.

Agent disable/kill switch:

```http
PATCH /v1/agents/{client_id}
X-Admin-Token: <AUTH_ADMIN_TOKEN>
Content-Type: application/json

{
  "is_active": false
}
```

Bu işlem mevcut token record'lara `revoked_at` basar ve Gateway introspection sonrası tokenları reddeder.

## 34. Bilinen Sınırlamalar

| Sınırlama | Açıklama |
| - | - |
| Demo credentials public | Tez/demo için seed secret'lar basit tutuldu. Gerçek prod'da rotate edilmeli. |
| SQLite | Demo ve tez için yeterli, yüksek concurrency production için Postgres önerilir. |
| Mobile push | Gerçek FCM/APNS yok; app long-polling ve simulator webhook kullanıyor. |
| Audit JSONL local | Retention/central shipping minimum runbook seviyesinde. |
| Metrics endpoint yok | Structured log ve audit var; Prometheus metrics sonraki faz olabilir. |
| Release APK debug key ile imzalı | Store'a çıkılmayacak sideload demo için yeterli; store için release keystore gerekir. |
| Consent history ayrımı | Aktif izin consent sonrası oluşur; approval-only history ayrı UI/veri modeliyle genişletilebilir. |

## 35. Gelecek Geliştirme Önerileri

Önerilen production hardening adımları:

- Demo agent secret'larını rotate et.
- Admin endpointleri public Auth Server domain altında route edilmemeli veya ek network allow-list ile korunmalı.
- SQLite yerine Postgres opsiyonu ekle.
- Audit log rotation ve merkezi shipping ekle.
- FCM/APNS push entegrasyonu ekle.
- Release APK için private keystore ekle.
- Prometheus metrics ve alerting ekle.
- Admin dashboard veya CLI ile agent disable, consent revoke, audit export yapılabilir hale getir.
- Terraform veya AWS CDK ile EC2, security group, Elastic IP ve DNS otomasyonu ekle.

## 36. Dosya Haritası

| Path | Açıklama |
| - | - |
| `README.md` | Ana proje özeti |
| `contracts/action-catalog.yaml` | Action scope/risk/downstream sözleşmesi |
| `contracts/schemas/` | JSON schema sözleşmeleri |
| `config/policies/default.yaml` | PDP rule pipeline |
| `config/risk-signals.yaml` | Risk score config |
| `data/shared-demo-users.yaml` | Ortak demo kullanıcı seed'i |
| `services/auth_server/` | Auth, CIBA, mobile, consent, token servisleri |
| `services/gateway/` | PEP ve Kepler proxy |
| `services/pdp/` | Policy decision engine |
| `services/mobile_simulator/` | Demo trusted channel |
| `kepler-twin/` | Mock SIS backend ve UI |
| `mobile-app/` | Flutter mobile approver |
| `shared/kepler_common/` | Ortak Python library |
| `ops/Dockerfile` | Auth/Gateway/PDP/Mobile ortak image |
| `ops/Dockerfile.kepler-twin` | Kepler Twin image |
| `ops/Caddyfile` | Public TLS reverse proxy |
| `docker-compose.prod.yml` | Production-like compose stack |
| `.env.prod.example` | Production env template |
| `docs/deployment/aws-ec2-caddy.md` | AWS deploy runbook |
| `scripts/` | Demo, deploy, backup, DPoP helper scriptleri |
| `tests/` | Unit, contract ve e2e tests |

## 37. Sonuç

Proje, AI agent'ların kullanıcı adına üniversite SIS üzerinde güvenli ve denetlenebilir işlem yapması için delegated authorization mimarisi sunar. Uygulama CIBA benzeri approval, mobile trusted channel, Ed25519 JWT, DPoP proof-of-possession, PEP/PDP ayrımı, action/resource binding, explicit ownership control, consent lifecycle, audit logging ve production-like Docker/Caddy deployment kontrollerini tek sistemde birleştirir.

Production ortamda doğrulanan temel akış şudur:

```text
Agent request -> Auth Server approval -> Mobile APK approve/deny -> JWT mint -> Gateway PEP -> PDP policy -> Kepler internal action -> audit/history
```

Bu proje tez kapsamında hem mimari fikirleri hem de çalışan uçtan uca prototipi göstermeye uygundur.
