# MeshWeaver Security Model & Audit Notes

MeshWeaver is an educational/internship distributed-systems framework. This document accurately describes what security controls are implemented and what limitations remain.

## Implemented Controls

1. **JSON-Only Wire Serialization (`meshweaver/serialization.py`)**
   - Uses strict JSON (`allow_nan=False`, `NaN`/`Infinity` rejected on parse).
   - Arbitrary `pickle` / `cloudpickle` / `eval` / source-code execution over the network is explicitly prohibited.
2. **Bounded Wire Framing (`meshweaver/protocol.py`, `meshweaver/node.py`, `meshweaver/client.py`)**
   - `MAX_MESSAGE_BYTES = 1_048_576` (1 MiB) is enforced both in `StreamReader` (`limit=MAX_MESSAGE_BYTES + 1024`), `read_bounded_line`, and `serialize`/`deserialize`.
   - Invalid UTF-8, oversized lines, or malformed headers return structured `error` envelopes and drop abusive frames without crashing the server loop.
   - Header fields (`type`, `id`, `sender`) have strict type and length limits.
3. **Allowlisted Function Execution (`meshweaver/node.py`)**
   - Only built-in arithmetic operations (`add`, `multiply`, `divide`) and functions explicitly registered locally via `register_task(name, fn)` can run.
   - Private/dunder names (e.g., `_secret`, `__import__`) are rejected by `register_task`.
4. **Optional Shared-Secret Wire Authentication (`auth_token`)**
   - When `MeshNode(..., auth_token="...")` is configured, every protocol message carries an HMAC-SHA256 signature (`sig`) computed over canonical JSON fields and verified with `hmac.compare_digest`.
   - Unsigned or tampered messages from unauthenticated peers are rejected with an authentication error.
5. **Resource Exhaustion Protections**
   - Bounded concurrent TCP connections (`max_connections`, default `128`).
   - Per-IP sliding-window rate limiter (`rate_limit_per_sec`, default `200`).
   - Bounded concurrent task execution semaphore (`max_concurrent_tasks`, default `8`) and per-task execution timeouts.
6. **Optional Control API Authentication (`meshweaver/api.py`)**
   - Setting `MESHWEAVER_API_KEY` (or passing `api_key=...`) enforces `X-API-Key` validation via `hmac.compare_digest` on all Control API endpoints.

## Remaining Security Limitations

- **No Transport Encryption (TLS):** TCP traffic is unencrypted plaintext JSON. Even with `auth_token` (integrity/authenticity), payloads are visible on the wire. Deploy only on localhost, trusted private networks, or inside a TLS/WireGuard tunnel.
- **No Asymmetric Node Identity / PKI:** Node IDs are self-asserted strings unless paired with a shared `auth_token`.
- **No Worker Process Sandboxing:** Registered functions execute in the worker Python process (thread pool or asyncio loop) with the process's OS privileges. Never register functions that expose shell commands, arbitrary filesystem access, or untrusted code execution.
- **Unauthenticated Local API Default:** When `MESHWEAVER_API_KEY` is unset, the FastAPI Control API is unauthenticated for convenience in local demos. Always bind it to `127.0.0.1`.
