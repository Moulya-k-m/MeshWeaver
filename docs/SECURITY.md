# Security Notes

MeshWeaver is an educational prototype, not a hardened public distributed-compute service.

- The wire format is JSON-only; arbitrary pickle/cloudpickle deserialization is not used.
- Messages are capped at 1 MiB during serialization/deserialization.
- Remote tasks are restricted to built-in arithmetic operations or explicitly registered function names. Never register a function that accepts untrusted input and performs shell execution, unrestricted file access, dynamic evaluation, or privileged actions.
- There is currently no node authentication, authorization, message signing, or TLS. Run on localhost or a trusted private network only.
- The FastAPI dashboard API has no authentication. Bind it to `127.0.0.1`; do not use `0.0.0.0` on an untrusted network.
- Resource limits, per-peer quotas, and abuse controls remain future work.

Before production use, implement mutual TLS or another strong node identity mechanism, authorization policies, rate limiting, audit logging, and isolation of task execution.
