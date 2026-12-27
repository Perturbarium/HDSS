# Raw Natural-Language Specification: Hyperscale Cloud Infrastructure Control Plane

## Overview
Design a Google-scale, multi-region cloud infrastructure control plane composed of **12 isolated logic domains**, **12 mTLS Protobuf wire planes**, **12 SRE operator console surfaces**, and **22 required agnostic service bindings** covering edge routing, DDoS security, backbone SDN, service mesh, cluster scheduling, distributed storage, caching/queues, zero-trust IAM, secrets/KMS, CI/CD canary releases, observability/SLO alerting, and incident command.

## External Service Bindings (22 Required Services)
1. `DDoSScrubber` (`anycast_scrubbing`): traffic threat scoring and mitigation rule pushing.
2. `GslbRouter` (`bgp_anycast_gslb`): healthy cell selection, regional drain, and traffic shifting.
3. `LoadShedder` (`adaptive_token_bucket`): fallback evaluation under regional overload.
4. `MeshProxy` (`envoy_mtls_mesh`): forwarding accepted edge requests with trace context.
5. `CellState` (`borg_cell_master`): candidate node search, assignment, and cordoning.
6. `Preemptor` (`priority_eviction`): finding and evicting lower-priority victim tasks.
7. `QuorumLedger` (`paxos_raft_log`): leader check, append, and quorum replication.
8. `TrueTime` (`gps_atomic_clock`): bounded commit-wait timestamp assignment.
9. `PlacementController` (`shard_allocator`): moving shard replicas across zones.
10. `SloEngine` (`burn_rate_evaluator`): error-budget burn-rate evaluation.
11. `Pager` (`oncall_router`): paging on-call responders and executive bridges.
12. `TsdbStore` (`monarch_tsdb`): ingesting telemetry batches.
13. `RolloutOrchestrator` (`staged_wave_deployer`): wave rollout, canary evaluation, promotion, and rollback.
14. `WafEngine` (`cloud_armor_waf`): attack classification and CIDR/ASN block rules.
15. `CertAuthority` (`acme_internal_ca`): edge TLS certificate rotation.
16. `SdnController` (`b4_sdn_te`): congestion checks, traffic-engineering recomputation, and link draining.
17. `XdsControlPlane` (`envoy_xds_cp`): cluster convergence checks, canary weights, and circuit breakers.
18. `IamPolicyEngine` (`zanzibar_iam`): access evaluation, break-glass elevation, and session revocation.
19. `KmsHsm` (`fips_140_3_hsm`): HSM attestation verification and primary key rotation.
20. `QueueBroker` (`global_pubsub`): lag backpressure checks and dead-letter replay.
21. `EdgeCache` (`anycast_cdn`): global CDN URL prefix invalidation.
22. `IncidentTracker` (`sev_war_room`): war room creation, escalation, and incident resolution.

## Plane-by-Plane Logic, Wire Protocols, and Operator Surfaces

All 12 wire planes use `network` channels with `$Proto` encoding and `mTLS` security. All 12 UI surfaces use `compact` density, top-to-bottom flow, document-order tabbing, `$surface-primary` background, and `85%` max width. Presentation tokens define densities `compact` (4, 0.9) and `comfortable` (8, 1.0), emphasis 1=body/2=heading/3=display, and roles `PrimaryAction` (`$accent`, 2), `DestructiveAction` (`$danger`, 2), and `Field` (`$surface-border`, `$spacing-2`).

### 1. Global Edge (`GlobalEdge` / `GlobalEdgePipe` / `FleetOverview`)
- **Wire:** UTF-8 NFC; inbound `edge_req` (`EdgeRequest`: `region`, `client_ip`, `pop_id`, `service_name`, `trace_id`, `conn_id` strings) → `OnEdgeRequestReceived`; outbound `EdgeRouteAck` → `edge_route_ack` (`cell_id`, `trace_id`, `pop_id`), `EdgeReject` → `edge_reject` (`reason` string, `retry_after_ms` int32), `RegionDrainCmd` → `region_drain` (`region`, `reason`).
- **Logic:** `OnEdgeRequestReceived` requires non-empty `region` and `client_ip`; calls `DDoSScrubber.ScoreTraffic`, rejecting blocked traffic with `EdgeStatus:Blocked` (retry 60000 ms); calls `GslbRouter.SelectHealthyCell`, calling `LoadShedder.EvaluateFallback` and rejecting unavailable regions with `EdgeStatus:ShedLoad` (retry 500 ms); otherwise forwards via `MeshProxy.Forward` and emits `EdgeRouteAck`. `RequestRegionalDrain` requires non-empty `region` and `reason`, marks region draining, and emits `RegionDrainCmd`.
- **Surface (`FleetOverview`, hub with narrow breakpoint delta):** Header with brand icon and "Hyperscale Fleet Control"; `ControlLinks` cluster linking all 11 sibling consoles (`Scheduler`, `Storage`, `Edge WAF`, `Backbone`, `Service Mesh`, `IAM`, `KMS`, `Cache & Queues`, `CI/CD`, `Observability`, `Incidents`); `RolloutPanel` (`release_id`, `target_wave`, primary "Start Rollout Wave" → `TriggerFleetRollout`); `FailoverPanel` (`from_region`, `to_region`, destructive "Shift Global Traffic" → `TriggerGlobalFailover`, primary "Drain Region" → `RequestRegionalDrain`); `SloStatus` alerts guarded on `edge_status` (`ShedLoad` danger, `Blocked` danger).

### 2. Edge Security (`EdgeSecurity` / `EdgeSecurityPipe` / `EdgeWafConsole`)
- **Wire:** `waf_alert` → `OnWafAlertReceived`; outbound `WafRuleAck` → `waf_rule_ack`, `CertRotateCmd` → `cert_rotate`, `WafBlockCmd` → `waf_block`.
- **Logic:** `OnWafAlertReceived` requires `pop_id` and `signature_id`; calls `WafEngine.ClassifyAttack`; on `critical` severity pushes mitigation via `DDoSScrubber.PushMitigationRule` and emits `WafStatus:Mitigated`, else `WafStatus:Monitoring`. Client events: `RequestCertRotation` (`domain_pattern`, `pop_group`) and `PushWafBlockRule` (`cidr_or_asn`, `reason`).
- **Surface (`EdgeWafConsole`):** Back link to `FleetOverview`; WAF rule form (`cidr`, `reason`, destructive "Push Edge Block Rule"); cert form (`domain`, `pops`, primary "Rotate Edge TLS Cert"); `WafStatus` alerts (`Mitigated` danger, `Monitoring` info).

### 3. B4 SDN Backbone (`NetworkBackbone` / `BackbonePipe` / `NetworkBackbone`)
- **Wire:** `link_telemetry` (`link_id` string, `utilization_pct` float) → `OnLinkTelemetryReceived`; outbound `TePathAck` → `te_path_ack`, `LinkDrainCmd` → `link_drain`.
- **Logic:** `OnLinkTelemetryReceived` requires `link_id` and `utilization_pct`; checks congestion; if congested recomputes TE paths and emits `NetStatus:Rerouted`, else `NetStatus:Healthy`. Client event `RequestLinkDrain` requires `link_id` and `ticket_id`.
- **Surface (`NetworkBackbone`):** Back link; form (`link_id`, `ticket_id`, destructive "Drain Subsea / Fiber Link"); alerts (`Rerouted` warning, `Healthy` success).

### 4. Service Mesh (`ServiceMesh` / `MeshPipe` / `ServiceMeshConsole`)
- **Wire:** `xds_ack` → `OnXdsAckReceived`; outbound `XdsStatusAck` → `xds_status_ack`, `TrafficSplitCmd` → `traffic_split` (`service_name`, `canary_weight` int32), `CircuitBreakerCmd` → `circuit_breaker`.
- **Logic:** Verifies xDS convergence (`Diverged` vs `Synced`). Client events: `ApplyTrafficSplit` (`service_name`, `canary_weight`) and `TripCircuitBreaker` (`service_name`).
- **Surface (`ServiceMeshConsole`):** Back link; split form (`service`, `weight`, primary "Apply xDS Split", destructive "Trip Circuit Breaker"); alerts (`Diverged` warning, `Synced` success).

### 5. Cell Scheduler (`ClusterScheduler` / `SchedulerPipe` / `SchedulerConsole`)
- **Wire:** `sched_alloc` (`job_id`, `cell_id`, `cpu_millicores` int32, `mem_mb` int32, `priority` int32) → `OnAllocRequestReceived`; outbound `AllocDecision` → `sched_decision`, `NodeDrainCmd` → `node_drain`.
- **Logic:** Requires `job_id`, `cell_id`, `cpu_millicores`. Calls `CellState.FindCandidates`; if none found calls `Preemptor.FindEvictable`, returning `Queued` if no victims or evicting victims and returning `PreemptedAssigned`; otherwise assigns node and returns `Scheduled`. Client event `RequestNodeDrain` requires `node_id` and `cell_id`.
- **Surface (`SchedulerConsole`):** Back link; drain form (`cell_id`, `node_id`, primary "Cordon & Drain Node"); alerts (`Queued` warning, `PreemptedAssigned` warning, `Scheduled` success).

### 6. Distributed Storage (`DistributedStorage` / `StoragePipe` / `StorageConsole`)
- **Wire:** `paxos_write` (`shard_id`, `tx_id`, cumulative overload adding `payload_hash` string and `fencing_token` int64) → `OnPaxosWriteReceived`; outbound `WriteCommitAck` → `write_ack` (includes `commit_ts` int64), `ShardRebalanceCmd` → `shard_rebalance`.
- **Logic:** Requires `shard_id` and `tx_id`. Checks leader; if not leader emits `NotLeader`. Otherwise waits on `TrueTime.CommitWait`, replicates via `QuorumLedger.AppendAndReplicate`, and emits `Committed` or `QuorumLost`. Client event `RequestShardRebalance` requires `shard_id` and `target_zone`.
- **Surface (`StorageConsole`):** Back link; rebalance form (`shard_id`, `target_zone`, primary "Move Replica"); alerts (`Committed` success, `QuorumLost` danger, `NotLeader` warning).

### 7. Cache & Queues (`CacheQueue` / `CachePipe` / `CacheQueueConsole`)
- **Wire:** `queue_lag` (`topic`, `lag_messages` int64) → `OnQueueLagReceived`; outbound `QueueLagAck`, `DlqReplayCmd` (`topic`, `max_batch` int32), `CdnPurgeCmd` (`url_prefix`).
- **Logic:** Evaluates backpressure (`Backpressure` vs `Nominal`). Client events: `ReplayDeadLetters` (`topic`, `max_batch`) and `PurgeCdnPrefix` (`url_prefix`).
- **Surface (`CacheQueueConsole`):** Back link; DLQ form (`topic`, `max_batch`, primary "Replay Dead Letters"); purge form (`prefix`, destructive "Purge Global CDN Prefix"); alerts (`Backpressure` warning, `Nominal` success).

### 8. Identity & IAM (`IdentityIam` / `IamPipe` / `IdentityIamConsole`)
- **Wire:** `access_req` → `OnAccessRequestReceived`; outbound `AccessDecisionAck`, `BreakGlassCmd`, `RevokeTokensCmd`.
- **Logic:** Evaluates access (`Denied` vs `Granted`). Client events: `RequestBreakGlass` (`principal`, `justification`) and `RevokePrincipalTokens` (`principal`).
- **Surface (`IdentityIamConsole`):** Back link; break-glass form (`principal`, `justification`, primary "Grant Temporary Role", destructive "Revoke All Sessions"); alerts (`Denied` danger, `Granted` success).

### 9. Secrets & KMS (`SecretsKms` / `KmsPipe` / `SecretsKmsConsole`)
- **Wire:** `key_audit` → `OnKeyAuditReceived`; outbound `KmsAuditAck`, `RotateKeyCmd`.
- **Logic:** Verifies HSM attestation (`AttestationFailed` vs `Attested`). Client event `RotateKmsKeyRing` requires `key_ring`.
- **Surface (`SecretsKmsConsole`):** Back link; KMS form (`key_ring`, primary "Rotate Primary Key"); alerts (`AttestationFailed` danger, `Attested` success).

### 10. Release Pipeline (`ReleasePipeline` / `ReleasePipe` / `CiCdReleaseConsole`)
- **Wire:** `canary_report` (`release_id`, `error_delta` float) → `OnCanaryReportReceived`; outbound `CanaryVerdictAck`, `PromoteReleaseCmd`, `RollbackCmd`.
- **Logic:** Evaluates canary; if regressed auto-rolls back and emits `RolledBack`, else `Approved`. Client events: `PromoteRelease` (`release_id`, `target_stage`) and `AbortAndRollback` (`release_id`, `reason`).
- **Surface (`CiCdReleaseConsole`):** Back link; form (`release_id`, `target_stage`, `reason`, primary "Promote Release Stage", destructive "Abort & Rollback"); alerts (`RolledBack` danger, `Approved` success).

### 11. Observability & SLO (`ObservabilitySlo` / `TelemetryPipe` / `ObservabilityConsole`)
- **Wire:** `telemetry_batch` (`service_name`, `region`, `error_rate` float, `latency_p99_ms` int32) → `OnTelemetryBatchReceived`; outbound `SloAlertEvent` (`burn_rate` float), `RolloutWaveCmd`, `FailoverCmd`.
- **Logic:** Evaluates burn rate; if breached pages on-call and emits `SloAlertEvent`, else ingests batch into `TsdbStore`. Client events: `TriggerFleetRollout` (`release_id`, `target_wave`) and `TriggerGlobalFailover` (`from_region`, `to_region`).
- **Surface (`ObservabilityConsole`):** Back link; controls (`obs_from`, `obs_to`, destructive "Failover on Burn Breach"); alert (`ShedLoad` danger).

### 12. Incident Command (`IncidentCommand` / `IncidentPipe` / `IncidentCommand`)
- **Wire:** `incident_page` → `OnIncidentPaged`; outbound `IncidentStatusAck`, `DeclareIncidentCmd`, `ResolveIncidentCmd`.
- **Logic:** Opens war room; if escalated pages executive bridge and emits `Escalated`, else `Active`. Client events: `DeclareIncident` (`title`, `severity`) and `ResolveIncident` (`incident_id`, `summary`).
- **Surface (`IncidentCommand`):** Back link; declare form (`inc_title`, `severity`, destructive "Declare Incident"); resolve form (`inc_id`, `summary`, primary "Resolve Incident"); alerts (`Escalated` danger, `Active` warning).
