# Hyperscale Infrastructure Example

Multi-domain, multi-IO, multi-surface HDSS conformance example modeling a Google-scale infrastructure control plane: **12 logic domains, 12 wire planes, 12 SRE console surfaces, and 22 agnostic service bindings**.

## Layout

### Logic (`logic/*.ulm`, 12 domains)
- `global_edge.ulm` — Anycast GSLB routing, DDoS scrubbing, regional load shedding & drain
- `edge_security.ulm` — WAF mitigation rules, edge TLS cert rotation
- `network_backbone.ulm` — B4 SDN traffic engineering, link congestion reroute & drain
- `service_mesh.ulm` — Envoy xDS convergence, canary weight split, circuit breakers
- `cluster_scheduler.ulm` — Borg-style placement, priority preemption, node cordon/drain
- `distributed_storage.ulm` — Paxos quorum writes, TrueTime commit wait, shard rebalance
- `cache_queue.ulm` — Global CDN purge, Pub/Sub DLQ replay, backpressure
- `identity_iam.ulm` — Zero-trust IAM evaluation, break-glass elevation, session revocation
- `secrets_kms.ulm` — HSM attestation verification, KMS key ring rotation
- `release_pipeline.ulm` — Hermetic canary evaluation, wave promotion, instant rollback
- `observability_slo.ulm` — Burn-rate alerting, staged rollout waves, global traffic failover
- `incident_command.ulm` — SEV war room declaration, escalation bridge, resolution

### Wire Planes (`io/*.uio`, 12 namespaces)
`edge_wire.uio`, `edge_security_wire.uio`, `backbone_wire.uio`, `mesh_wire.uio`, `scheduler_wire.uio`, `storage_wire.uio` (uses cumulative overload `< { ... }`), `cache_wire.uio`, `iam_wire.uio`, `kms_wire.uio`, `release_wire.uio`, `telemetry_wire.uio`, `incident_wire.uio`.

### Operator Console Surfaces (`interface/*.uim`, 12 surfaces)
`FleetOverview`, `SchedulerConsole`, `StorageConsole`, `EdgeWafConsole`, `NetworkBackbone`, `ServiceMeshConsole`, `IdentityIamConsole`, `SecretsKmsConsole`, `CacheQueueConsole`, `CiCdReleaseConsole`, `ObservabilityConsole`, `IncidentCommand`.

### Manifest & Packed Artifacts
- `environment.schema.yaml` — 22 agnostic `<Service:...>` bindings (no secrets)
- `presentation.yaml` — surface & role tokens
- `hyperscale_infra.aio` (~53 KB), `hyperscale_infra.min.aio` (~32 KB), `hyperscale_infra.map` (~32 KB)

## Commands

```bash
cd megaliths/hdss/tooling
hdss lint ../examples/hyperscale-infra/ --strict
hdss pack ../examples/hyperscale-infra/ -o ../examples/hyperscale-infra/hyperscale_infra --id urn:hdss:example:hyperscale-infra@2.0.0
hdss verify ../examples/hyperscale-infra/hyperscale_infra.aio
hdss verify ../examples/hyperscale-infra/hyperscale_infra.min.aio --map ../examples/hyperscale-infra/hyperscale_infra.map
hdss preview ../examples/hyperscale-infra/ --open
```
