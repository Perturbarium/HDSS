# Hyperscale Infrastructure — Architecture Specification

**Package:** `urn:hdss:example:hyperscale-infra@2.0.0`  
**Status:** Complete HDSS manifest package (linted `--strict`, packed, verified, previewable)  
**Scope note:** This document specifies a Google-scale multi-region infrastructure **control plane** in HDSS (ULM, UIO, UIM, `environment.schema.yaml`, `presentation.yaml`). Concrete runtime provisioning, contract-only emission (`hdss emit`: planned for wire schemas, typed stubs, and optional manifests, with AI agents writing implementation bodies), and production traffic benchmarks are **out of scope** for the current HDSS v0.6 tooling.

---

## 1. Topology

```mermaid
flowchart LR
    Client["Global Clients"] --> Edge["GlobalEdge (Anycast GSLB)"]
    Edge --> WAF["EdgeSecurity (WAF / DDoS / TLS)"]
    WAF --> Backbone["NetworkBackbone (B4 SDN TE)"]
    Backbone --> Mesh["ServiceMesh (Envoy xDS / mTLS)"]
    Mesh --> Sched["ClusterScheduler (Borg Cells)"]
    Sched --> Storage["DistributedStorage (Paxos / TrueTime)"]
    Sched --> Cache["CacheQueue (CDN / Pub/Sub)"]
    IAM["IdentityIam (Zanzibar / Break-Glass)"] -.-> Mesh
    IAM -.-> Sched
    KMS["SecretsKms (HSM Attestation)"] -.-> WAF
    KMS -.-> Storage
    CICD["ReleasePipeline (Hermetic Canary)"] -.-> Sched
    CICD -.-> Mesh
    Obs["ObservabilitySlo (TSDB / Burn Rate)"] -.-> Edge
    Obs -.-> Inc["IncidentCommand (SEV War Room)"]
```

---

## 2. Plane Inventory & Cross-Markup Anchor Matrix

| # | Plane | ULM Domain | Inbound (`ServerEvent`) | Operator Actions (`ClientEvent`) | UIO Namespace | UIM Surface | Service Bindings |
|---|---|---|---|---|---|---|---|
| 1 | Global Edge | `GlobalEdge` | `OnEdgeRequestReceived` | `RequestRegionalDrain` | `GlobalEdgePipe` | `FleetOverview` | `DDoSScrubber`, `GslbRouter`, `LoadShedder`, `MeshProxy` |
| 2 | Edge Security | `EdgeSecurity` | `OnWafAlertReceived` | `RequestCertRotation`, `PushWafBlockRule` | `EdgeSecurityPipe` | `EdgeWafConsole` | `WafEngine`, `DDoSScrubber`, `CertAuthority` |
| 3 | Backbone SDN | `NetworkBackbone` | `OnLinkTelemetryReceived` | `RequestLinkDrain` | `BackbonePipe` | `NetworkBackbone` | `SdnController` |
| 4 | Service Mesh | `ServiceMesh` | `OnXdsAckReceived` | `ApplyTrafficSplit`, `TripCircuitBreaker` | `MeshPipe` | `ServiceMeshConsole` | `XdsControlPlane` |
| 5 | Cell Scheduler | `ClusterScheduler` | `OnAllocRequestReceived` | `RequestNodeDrain` | `SchedulerPipe` | `SchedulerConsole` | `CellState`, `Preemptor` |
| 6 | Distributed Storage | `DistributedStorage` | `OnPaxosWriteReceived` | `RequestShardRebalance` | `StoragePipe` | `StorageConsole` | `QuorumLedger`, `TrueTime`, `PlacementController` |
| 7 | Cache & Queues | `CacheQueue` | `OnQueueLagReceived` | `ReplayDeadLetters`, `PurgeCdnPrefix` | `CachePipe` | `CacheQueueConsole` | `QueueBroker`, `EdgeCache` |
| 8 | Identity & IAM | `IdentityIam` | `OnAccessRequestReceived` | `RequestBreakGlass`, `RevokePrincipalTokens` | `IamPipe` | `IdentityIamConsole` | `IamPolicyEngine` |
| 9 | Secrets & KMS | `SecretsKms` | `OnKeyAuditReceived` | `RotateKmsKeyRing` | `KmsPipe` | `SecretsKmsConsole` | `KmsHsm` |
| 10 | Release Pipeline | `ReleasePipeline` | `OnCanaryReportReceived` | `PromoteRelease`, `AbortAndRollback` | `ReleasePipe` | `CiCdReleaseConsole` | `RolloutOrchestrator` |
| 11 | Observability & SLO | `ObservabilitySlo` | `OnTelemetryBatchReceived` | `TriggerFleetRollout`, `TriggerGlobalFailover` | `TelemetryPipe` | `ObservabilityConsole` | `SloEngine`, `Pager`, `TsdbStore`, `GslbRouter`, `RolloutOrchestrator` |
| 12 | Incident Command | `IncidentCommand` | `OnIncidentPaged` | `DeclareIncident`, `ResolveIncident` | `IncidentPipe` | `IncidentCommand` | `IncidentTracker`, `Pager` |

---

## 3. Core Flows & Failure Semantics

### 3.1 Ingress & Load Shedding
1. `::edge_req` arrives on `GlobalEdgePipe` → `OnEdgeRequestReceived`.
2. `DDoSScrubber.ScoreTraffic` blocks malicious sources with `EdgeReject(Blocked, retry_after_ms: 60000)`.
3. `GslbRouter.SelectHealthyCell` routes healthy requests through `MeshProxy.Forward`; unhealthy regions trigger `LoadShedder.EvaluateFallback` and shed with `EdgeReject(ShedLoad, retry_after_ms: 500)`.
4. Operators can drain an entire region via `RequestRegionalDrain` (`FleetOverview`) or push CIDR/ASN block rules and rotate edge TLS certs (`EdgeWafConsole`).

### 3.2 Compute Placement & Preemption
1. `::sched_alloc` arrives on `SchedulerPipe` → `OnAllocRequestReceived`.
2. `CellState.FindCandidates` places work directly when capacity exists (`SchedStatus:Scheduled`).
3. On exhaustion, `Preemptor.FindEvictable` selects lower-priority victims, evicts them, and assigns the node (`SchedStatus:PreemptedAssigned`); otherwise returns `SchedStatus:Queued`.

### 3.3 Strongly Consistent Storage Writes
1. `::paxos_write` (using cumulative overload `< { payload_hash, fencing_token }`) arrives on `StoragePipe` → `OnPaxosWriteReceived`.
2. Non-leaders reject immediately with `StorageStatus:NotLeader`.
3. Leaders call `TrueTime.CommitWait`, replicate via `QuorumLedger.AppendAndReplicate`, and return either `StorageStatus:Committed` (with `commit_ts`) or `StorageStatus:QuorumLost`.

### 3.4 Release Safety & Incident Response
1. `OnCanaryReportReceived` evaluates `error_delta`; regressed canaries automatically call `RolloutOrchestrator.Rollback` and emit `ReleaseStatus:RolledBack`.
2. `OnTelemetryBatchReceived` evaluates SLO burn rates; breaches page on-call and emit `SloAlertEvent`.
3. Operators escalate via `IncidentCommand` (`DeclareIncident` / `ResolveIncident`), fail over global traffic (`TriggerGlobalFailover`), or trip circuit breakers (`TripCircuitBreaker`).

---

## 4. Security & Emit-Time Isolation

- **Zero secrets in AIO:** `environment.schema.yaml` declares only ontology slots and `provider_kind` strings (22 bindings total).
- **Emit-time overlays (excluded from `.aio`):**
  - `target.overlay.yaml.example` — region/cell/runtime binding targets
  - `environment.sealed.yaml.example` — placeholder secret slot names (never real credentials)
- **Zero-trust boundaries:** mTLS declared on every `.uio` transport (`@Transport(encoding: $Proto, security: mTLS)`), break-glass elevation requires justification (`RequestBreakGlass`), and HSM attestation gates KMS rotation (`OnKeyAuditReceived`).

---

## 5. Verification & Measured Artifacts

Run from `megaliths/hdss/tooling/`:

```bash
hdss lint ../examples/hyperscale-infra/ --strict
hdss pack ../examples/hyperscale-infra/ -o ../examples/hyperscale-infra/hyperscale_infra --id urn:hdss:example:hyperscale-infra@2.0.0
hdss verify ../examples/hyperscale-infra/hyperscale_infra.aio
hdss verify ../examples/hyperscale-infra/hyperscale_infra.min.aio --map ../examples/hyperscale-infra/hyperscale_infra.map
```

Observed packed artifact sizes (`urn:hdss:example:hyperscale-infra@2.0.0`):
- `hyperscale_infra.aio`: **53 KB**
- `hyperscale_infra.min.aio`: **32 KB** (**-39.6%** vs `.aio`)
- `hyperscale_infra.map`: **32 KB**
