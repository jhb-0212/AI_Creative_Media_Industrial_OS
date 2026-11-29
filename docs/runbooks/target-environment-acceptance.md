# 目标环境验收矩阵与证据模板（ADR-R48 §9）

本文件回答一个问题：**哪些结论只能在目标环境证明，本机 CI 再绿也不能替代？**

裁决：在本文件四项全部完成前，相关准入条目只能记 `UNPROVEN`。本机 2026-11-29
的证据（迁移往返、全量 pytest、空集群 fail-closed、镜像冒烟、契约/负向/角色
onboarding、SCA）是**基线证据**，不是目标环境验收。

---

## 1. 验收矩阵

| 编号 | 项目 | 目标环境最低配置 | 通过判据 | 当前 |
|---|---|---|---|---|
| E1 | 多实例并发 | API ≥ 2 实例 + 同一 PostgreSQL/Redis；worker ≥ 2 | 同一任务租约只有一个持有者；无重复产物版本；outbox 无重复消费；错误率 < 0.1% | `UNPROVEN` |
| E2 | 故障注入 | 停 Redis、断 PostgreSQL 连接、杀 worker、网关 5xx/超时 | 任务回到可重试态或明确失败；无「租约泄漏」；DLQ 可重放；无丢事件 | `UNPROVEN` |
| E3 | 备份恢复 | 目标环境同版本 PG + 对象存储 | 全量备份 + WAL 恢复到新库；迁移头一致；抽样资产可读；RPO/RTO 达标 | `UNPROVEN` |
| E4 | 性能 B/C | 与生产同规格；数据集 ≥ 10 万任务/100 万事件 | P50/P95/P99 延迟、吞吐、错误率、DB 连接池等待、outbox 延迟全部达标且可复跑 | `UNPROVEN` |

> 性能目标值来自 `docs/perf/performance-acceptance-plan.md`；本文件不重复定义，只定义
> **证据必须包含什么**。若两者冲突，以性能方案的目标值为准，并修订本表。

---

## 2. 证据格式（缺一项即不算通过）

每条证据必须包含：

1. **环境指纹**：集群/命名空间、实例数、PG/Redis 版本、镜像 digest（不是 tag）、迁移头 revision；
2. **原始命令**：可直接复跑的完整命令（含环境变量名，不写明文密钥）；
3. **原始日志**：文件路径或对象存储 URI + SHA256；不接受截图/摘录替代；
4. **时间窗**：开始/结束 UTC 时间与采样间隔；
5. **结果**：通过/失败、关键指标表、异常计数；
6. **判定人**：姓名/角色 + 日期；
7. **反证**：失败样本至少一条（证明判据不是只看绿）。

禁止：

- 用本机 `docker compose` 结果替代目标环境；
- 只给「全部通过」结论而不给原始日志；
- 用平均延迟替代 P95/P99；
- 把 CI 的 6/6 当作 E1–E4 的证据。

---

## 3. 执行顺序

1. **E3 备份恢复**先做：没有可恢复备份，故障注入的失败不可回退；
2. **E2 故障注入**其次：先证明系统会失败得正确，再谈性能；
3. **E1 多实例并发**：在 E2 的可重试语义稳定后做；
4. **E4 性能 B/C**最后：数据量与实例数固定后再压，否则指标不可比。

---

## 4. 证据登记模板

```yaml
evidence_id: E1-2026-12-XX-01
item: E1
environment:
  cluster: <name>
  api_instances: 2
  worker_instances: 2
  postgres: "16.x"
  redis: "7.x"
  image_digest: "sha256:..."
  migration_head: "<revision>"
commands:
  - "<完整命令，不含密钥>"
logs:
  - uri: "s3://.../e1-api.log"
    sha256: "..."
window:
  start_utc: "2026-12-XXT00:00:00Z"
  end_utc: "2026-12-XXT02:00:00Z"
metrics:
  error_rate: "0.02%"
  duplicate_artifacts: 0
  outbox_duplicate_consumptions: 0
result: PASS
judged_by: "<name/role>"
judged_at: "2026-12-XX"
counter_evidence:
  - "失败样本：worker-2 在 lease 过期后重试，任务未重复提交，见 e1-retry.log#L120"
```

---

## 5. 与准入清单的关系

`docs/runbooks/production-readiness-checklist.md` 中 E1–E4 对应条目：

- 未执行 → `UNPROVEN`；
- 执行但失败 → `FAILED`，不得写「部分通过」；
- 执行通过 → 附 `evidence_id`，否则视为未执行。

本文件不授权任何生产变更；执行 E1–E4 仍需按变更流程申请目标环境窗口。
