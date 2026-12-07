# P1-WP-03 实施前设计包 v2.3（B-3 / B-5 / B-1 / D4 / D1 / B-4 / B-7）

> **性质**：实施前设计，不是实施方案，不是实施授权。回答「怎么做」，不回答「现在做」。
> **边界**：未连接数据库、未执行迁移、未运行测试、未修改任何代码 / 契约 / 迁移 / 授权矩阵 / Worker / 测试。
> **基准**：`main @ 7d074c3`（与冻结交付包一致）；head `d2c3b4a5f6e7`。
> **上游裁决**：`docs/audits/2026-12-05-owner-rulings.md` v2.6（B-1=B、B-2=C、B-3=甲、B-4=B、B-5=A、B-6=A、B-7=C、D1 立项、D4 立项、Q-1=乙 + 契约 `enum: [1,2]`、O-12 接受、D4 `shot_id` 只作证据、**D1 方向有条件认可**、**V8/D1-N7/N8/V2/V2b 测试预期必须修订**、**RLS 未通过**、**L4「0 行＝无效」口径认可**、**V19 补观测链可靠性后认可**、**V20 认可定位但不认可作并发安全证据**、**O-14 三层表述认可**、**V20 必须改「并发：否」并显式化两阶段与回滚后新事务（第 10 批）**、**V8 的 P1 表达 / 判定表 / P2-L3 边界必须修订（第 10 批）**、**V19 须核对约束名（第 10 批）**、**V8 的通过条件须改为「L3 仅在适用时要求成立」+ 规则 5 须区分前提未成立与行为不符 + 须补采样前等待同步（第 11 批）**、**V20 的共同事务前提须收窄适用范围 + R4 须在只读事务结束后由独立连接核（第 11 批）**、**P2c 的等待成立条件须统一为单一信号、P2a 的「无第三连接」须收窄为「无登记之外的竞争者」、规则 4 不得提前写「通过」、V20 矩阵须区分业务会话与事务阶段（第 12 批）**、**O-43 须按「成功证据路径 / 有效反证路径」闭合，规则 5 的失败分支不得回流规则 6（第 13 批）**、**路径 B 不得以 L4 探针的 P1a/P1b 为前提，须建立自有证据；P2a/P2c 不再是失败门槛；探二 `55P03` 的判定冲突须按「命中 / 有效 / 含义」三级重建（第 14 批）**、**路径 B 的 B1 须证明 A 本次实际进入 BOUND 分支（实际 SQL / 绑定参数 / 修订字段值 / 执行路径四项），仅凭「语句成功 + 命令标签 + catalog」不足以证明持锁（第 15 批）**、**B1b 须取 A 会话运行时的 `session_replication_role`（`tgenabled='O'` 不等于本次会触发）、B1f 须由 `pg_trigger.tgfoid` 证明函数绑定身份并核对触发器定义四项、B1d 的表级锁须精确限定为 `RowShareLock`（不得以「或更强」白名单替代）、A-E 证据组须写明采集会话 / 时点 / 来源 / 预期 / 缺项处置（第 16 批）**、**B1f 的函数身份须改为 OID 比较（`tgfoid::regprocedure::text` 的输出受观察连接 `search_path` 影响、可省略 schema）、`tgisinternal=true` 不得解释为「内部触发器不受 `session_replication_role` 影响」、A-E5 的 `pg_locks` 查询须限定目标数据库（该视图是集群级、`relation` OID 仅在所属库内对应）、`tgattr` 须经 `pg_attribute.attnum` 确定性映射为列名、A-E6 的客户端语句清单不足以排除触发器内部改写 GUC、B1d 与 A-E5 的锁记录数量口径须统一（第 17 批）**、**设计包整体未验收**）。
> **输入证据**：`2026-12-05-p1-wp03-constraint-binding-readonly-evidence.md` v1.1、`2026-12-05-p1-wp03-readonly-supplement-migration-and-scope.md` v1.0。
> **v1.2 的两处自我更正**见 §10：§4.3 的锁顺序论证整体作废重写（上一版把「当前不加锁」当成结构保证），§4.2 的绑定侧锁由 `FOR UPDATE` 改 `FOR SHARE`。
> **v1.3 的四处修订**见 §10：§4.3 结论**限定作用域**（不再隐含全系统无死锁）；§4.8-V8 的观测方式**重写**（行锁不进 `pg_locks`）；§4.6 新增「目标行不可见」测试族的**统一口径**（S1～S4），并据此改正 D1-N7/N8 与 V2/V2b/V5 的预期；§4.9 撤回「前置断言是改包侧 fail-open 的缓解」这一错误举证。
> **v1.4 的三项修订**见 §10：L4 探针补**三个前提**（尤其「零行 ≠ 锁相容」）；V19/V20 补**执行协议**（§4.8.5，两项都要改测试库状态）；O-14 的表述**定稿**为「无运行时缓解，只有结构约束 + 守卫 + 检测」（§4.9）。
> **v1.5 的四项修订**见 §10：§4.8.4 把「通过 / 失败 / 无效」**三分口径**写死，并补齐「命中错误行」「观测记录缺项」两种无效形态（判定表 5 行 → 9 行）；§4.8.5 为 V19 补**观测链可靠性 N1～N6**（含阳性对照）与三终态判读表，为 V20 补**复原判据 R1～R4** 与「不得作为并发安全证据」的结论边界；§4.9 补「禁止写已缓解」的**反向边界**（不得扩解为「结构没有任何风险降低效果」）。
> **v1.6 的五项修订**见 §10（Owner 第 10 批，全部是**可执行性**问题，不是措辞）：①**V20 矩阵「并发」列改「否」**——`ACCESS EXCLUSIVE` 下两连接方案与协议自相矛盾，改为单会话 + `SET ROLE`；②**V20 序列改两阶段八步**——先建有效绑定再制造不对称，且**回滚后在新事务**做复原核验（v1.5 把绑定放在改策略之后，会让绑定本身变成 `UPDATE 0`）；③**V8 的 P1 拆为 P1a/P1b**——`55P03` 是异常终态，不得要求它同时给出行数与主键；④**V8 判定表改有序列则 1～5**，覆盖 4×4=16 组合，补上 v1.5 遗漏的「探一 `55P03` + 探二 0 行」；⑤**P2 拆为 P2a/P2b**，L3 不适用时不再要求不存在的 xid 记录；连带 **V19 补约束名核对与必录五项**、§8 增第 18 条（`SET ROLE` 下的 RLS 行为未实测）。
> **v1.7 的五项修订**见 §10（Owner 第 11 批，仍全部是**可执行性 / 判据自洽性**问题）：①**V8 的「通过」定义改为显式公式** `P1a ∧ P1b ∧ P2a ∧ P2c ∧ (L3适用 ⇒ L3成立)`——v1.6 的「L1/L2/L3 齐备」与同节的「L3 不适用时无需满足」自相矛盾；②**新增前提 P2c 采样前同步**（采样前必须确认 B 已进入 `wait_event_type='Lock'`，含轮询上限与首次观测时刻）——没有它，「采样没看到等待」无法区分「采样太早」与「锁没起作用」，前者应判无效、后者才判失败；③**判定规则 5 拆为规则 5～7**（采样同步 / 归因 P2a / L3 记录 P2b），三者不成立一律判**无效**——v1.6 把「`pg_blocking_pids` 不指回 A」写成「失败：锁虽冲突但不是 A 造成的」，既然不是 A 造成的就不能用它否定 A；④**V20 共同前提的「事务」行按对象性质分域**——结构侧（策略修改、函数体替换）单事务回滚，**数据侧（阶段 0 已提交的绑定）不受该约束**，否则为迁就通则会重新引入 r5 的假阳性；⑤**V20 序列扩为九步**——第 7 步只读事务内做完 R1/R2/R3，**第 8 步结束该事务**，**第 9 步换独立连接核 R4**；R4 若在事务内部读 `idle`，会被事务间瞬态自证成立。连带 §8 增第 20 条（`wait_event_type` 在目标 PG 版本上的可观测性与轮询上限未实测）。
> **v1.8 的四处修订**见 §10（Owner 第 12 批，全部是**判据与执行协议的一致性**问题）：①**P2c 统一为单一信号**——等待是否成立只看 `pg_stat_activity.wait_event_type='Lock'`；`pg_blocking_pids` 只负责 P2a 归因，**不再作为 P2c 的替代成立条件**；「没看到 `Lock` 但 `pg_blocking_pids` 非空」这个 v1.7 未定义的格子，明确判**无效**并落纸；②**P2a 的「无第三连接」收窄为「无登记之外的竞争者」**——A / B / 第三观察连接 / 第四·第五 `NOWAIT` 探针五类逐一登记，探针不算违规，且 **P2a 与 L3 的采样必须早于探针执行**（探针会取 `SHARE` 锁，事后重读 `pg_blocking_pids` 可能变多值）；③**规则 4 的「通过」改为「继续核验」**——探一 `55P03` 只是探针终态符合预期，P2c / P2a / P2b 尚未核，**唯一产出「通过」的是规则 7**，与显式公式的合取式对齐；④**V20 矩阵区分业务会话与事务阶段**——「单会话」指负向实验期间只有一个**业务执行会话**，阶段 0 提交夹具、阶段 1 单事务回滚、阶段 2 新只读事务做复原核验，R4 用**独立观察连接**（非并发业务参与者，不改变「并发：否」）。
> **v1.9 的一项修订**见 §10（Owner 第 13 批，**只闭合 O-43**，不重做已通过的四项）：**规则 5 分两条路径**——路径 A（成功证据）继续核 P2c / P2a / P2b，路径 B（有效反证：A 未提交且持锁、B 在此期间完成 `UPDATE 1` 且时序完整）判**失败**并**立即终止**，不再回流规则 6 / 7；**执行顺序第 3 步同时记录 B 的终态**，区分「B 仍在执行 ⇒ 无效」与「B 已完成 `UPDATE 1` ⇒ 失败」，不得再一律判无效；规则 6 标明**仅适用于路径 A**；处置第 2 条同步收窄（失败不要求三项前提成立）。
> **v2.0 的根因修订**见 §10（Owner 第 14 批，**不是 O-43 的文字补丁**，是判定模型与取证协议的重写）：①**删除「全局五项前提」写法**，改为**三条路径各自独立**——路径 A（成功证据：走规则 1～7）、探针终态型失败、路径 B（`UPDATE 1` 有效反证：走 **B1～B5 自有证据**）；②**路径 B 不再引用 P1a / P1b**——探针在第 5 步、路径 B 在第 3 步终止，用后置证据当前置条件即为不可执行；改为证明「A 持锁 / A 未提交 / 同一 `entity_id=P` / 时序成立 / 时序可复核」；③**P2a / P2c / P2b 不再是失败路径的门槛**（路径 B 记录「不适用」，不记「不成立」）；④**探二 `55P03` 改判为有效负向锁证据**——v1.9 的规则 3 与三分表对同一组结果给出两个终态，根因是把「命中 / 有效 / 含义」压成一条判据；重建 4×4 矩阵，`55P03+55P03` 判**失败**、`1行+55P03` 判**无效**；⑤**第 5 步新增「A 仍未提交」窗口确认**——缺失会把「A 已提交、锁已释放」误判成「绑定侧没取到 `SHARE`」。
> **v2.1 的一项修订**见 §10（Owner 第 15 批，**只闭合 P0-4**，不重开 P0-1～P0-3、B-1～B-7、D1 方向）：**B1 原来把「A 的语句成功 + 命令标签 `UPDATE 1` + 未抛 `23503` + catalog 含 `FOR SHARE`」当作「A 已在包行 `P` 上取得 `SHARE`」的证据，这条推理有一个未被堵住的缺口**——§4.2 的绑定侧函数在 `NEW.constraint_pack_entity_id IS NULL` 时**直接 `RETURN NEW`**，根本不进入 `SELECT ... FOR SHARE`；而触发器又是 `UPDATE OF project_id, shot_id, constraint_pack_id, constraint_pack_entity_id, constraint_pack_applicability`，A 的 `SET` 列表若不触碰这五列，**触发器连触发都不会发生**。两种情形下 A 的语句都可以成功、命令标签都是 `UPDATE 1`、都不会抛 `23503`，但 `P` 上**根本没有 `SHARE` 锁**——此时 B 完成 `UPDATE 1` 是**正常现象**，不是反证。**修法**：B1 拆成 **B1a～B1f**（A 的语句与参数身份 / 分支入口条件 / 修订侧字段值 / 运行时必要条件 / 引理 / 定义一致性与分支证据的区分），把「进入 BOUND 分支」列为**独立可核验的证据项**，并把 A 的执行证据组纳入证据模板；**分支判定以 `constraint_pack_entity_id IS NOT NULL AND = P` 为准，不以 `applicability='BOUND'` 为准**（§4.2 的 CHECK 是单向的：`BOUND ⇒ 非空`，反过来不成立），`BOUND` 属夹具要求、单列为 B1c。

> **v2.2 的一项修订**见 §10（Owner 第 16 批，**只补齐「A 会话本次确实执行了指定触发函数并取得目标包行锁」这条证据链**，不重开 P0-1～P0-4、B1a、B1c、B1e 的推理方向、B-1～B-7 与 D1）：v2.1 已把「进入取锁分支」拆成可核验子项，但**四类证据里仍有三处把「静态事实」当成了「运行时事实」**——① **B1b 只判了语句形态与 `NEW` 值，没判 A 会话的 `session_replication_role`**：`tgenabled='O'` 只说明该触发器属于「`origin` / `local` 时启用」这一类别，若 A 会话把它设成 `replica`，本函数**根本不执行**，而 A 的语句照样成功、标签照样 `UPDATE 1`、照样不抛 `23503`；② **B1f 只核了函数定义，没核「触发器实际绑的是哪个函数」**：`CREATE TRIGGER ... EXECUTE FUNCTION f()` 按 `search_path` 解析，同名函数或重载可让 `tgfoid` 指向另一支，而按名字查 `pg_get_functiondef` 也会查到那一支；③ **B1d 用「`RowShareLock` 或更强」的白名单**：PostgreSQL 的锁模式**不是一条全序**，`RowExclusiveLock` 与 `RowShareLock` **互不蕴含**（`UPDATE shot_revisions` 自身就取 `shot_revisions` 的 `RowExclusiveLock`，与 `constraint_packs` 毫无关系），把它当「更强」会让一个**与目标表无关的锁**冒充 `FOR SHARE` 的表级锁。**修法**：B1b 增「A 会话**运行时** `session_replication_role` ∈ {`origin`, `local`}」；B1f 增「`pg_trigger.tgfoid` 绑定身份 + 触发器定义四项（时机 / 事件 / `UPDATE OF` 列 / `WHEN`）」并把核对对象从「按名字查函数」改为「**按 `tgfoid` 查函数**」；B1d 把判据收敛为 `mode='RowShareLock' AND granted=true`，**删除全部替代白名单**；A-E 组由条目式扩为**五维采集规则表**（采集会话 / 采集时点 / 证据来源 / 预期结果 / 缺项处置）并扩到 **A-E1～A-E8**。

> **v2.3 的六项收口**见 §10（Owner 第 17 批，**只修 r13 新增证据规则自身的判据缺陷**，不重开 P0-1～P0-4、B1a～B1e 的推理方向、B-1～B-7 与 D1）：r13 把证据身份补齐了，但**新写的判据里有三处仍然把「显示格式 / 视图作用域 / 类型描述」当成了「对象身份」**，另有三处证据的**采集口径与闭合方式**没写死。① **`tgfoid::regprocedure::text` 的逐字比较不稳定**——`regprocedure` 是**对象标识符类型**，其文本输出由输出函数按**观察连接当时的 `search_path`** 决定可见性：函数在搜索路径内可见时输出省略 schema（`assert_shot_revision_constraint_binding()`），不可见时才输出限定名。**OID 正确、输出不同**是既定行为，不是边缘情况——这会把一个正确的绑定判成「无效」。**改为 OID 相等比较**（`tgfoid = 'project_planning.assert_shot_revision_constraint_binding()'::regprocedure::oid`），并另取一次 `pg_proc` 的 `(oid, nspname, proname, identity_arguments)` 作为**人类可读的身份留痕**，两者不得互相替代。② **`tgisinternal` 的语义解释错误**——v2.2 写「内部触发器不受 `session_replication_role` 影响」，与 PostgreSQL 语义相反：**触发器触发机制整体受 `session_replication_role` 约束**，外键本身就由触发器实现，切到 `replica` 会连外键检查一起关掉；内部生成的约束触发器**不因此获得豁免**。验收条件 `tgisinternal = false` 保留，但**理由改为「本设计核对的是指定的用户定义触发器」**——`true` 说明 `tgname` 撞上了一个系统生成对象（约束触发器 / 外键 / 分区），绑定身份根本不成立。③ **A-E5 的 `pg_locks` 查询缺数据库范围约束**——`pg_locks` 是**整个集群的全局视图**，而 `relation` 列存的是 `pg_class.oid`，**该 OID 只在所属数据库内才有意义**；A 与观察连接若不在同一数据库，另一个库里恰好同 OID 的关系锁会被当成本表的锁。这不是记录格式问题，**直接决定 B1d 的锁身份**。④ **`tgattr` 是 `int2vector`，存的是列号不是列名**——必须经 `pg_attribute.attnum` 确定性映射才能与 §4.2 的 `UPDATE OF` 五列比对，且**空 `tgattr` 表示「不限列」**（等价于对任意列 `UPDATE` 都触发），是一个会放行 B1b① 的形态，必须单独识别，不能被读成「缺项」。⑤ **A-E6 的客户端语句清单不能排除触发器内部的 GUC 改写**——客户端日志只记录**客户端发出了什么**，不记录**数据库内部执行了什么**；`set_config('session_replication_role', ...)` 由任一 `BEFORE ROW` 触发器或其调用链执行时，清单里不会有任何痕迹。**补三级证据**：权限层（A 会话非超级用户 ⇒ 该 GUC 属 `superuser` 上下文，除超级用户外不可改）+ 定义层（所有可能先执行的触发器函数及其调用链 `prosecdef=false` 且全文不含 `set_config` / `session_replication_role` / 动态 `EXECUTE`）+ 运行时层（A-E7 在语句**之前与之后各取一次**，两次同值）。**不可静态判定的部分（动态 SQL）显式列为残差，不得宣称已排除**。⑥ **B1d 与 A-E5 的锁记录数量口径冲突**——B1d 写「至少一条」、A-E5 写「恰有一条」，执行人员会按不同标准判定。**统一为「恰有一条」**（存在性 ∧ 唯一性），因为 `pg_locks` 对同一 `(pid, locktype, database, relation)` 的同一模式只会有一行；**唯一性不是形式要求，它正是「跨库误匹配」的探针**——若出现两条同模式记录，先怀疑 ③ 的数据库范围没限定。连带：**把「直接观测」与「引理推导」分成两级证据强度**（`auto_explain.log_nested_statements` 实际记到目标 `SELECT ... FOR SHARE` 属 E-1 级，B1e 的引理属 E-2 级），报告须写明本次是哪一级，**不得因「启用了 `auto_explain`」就自动升为 E-1**。

---

## 0. 七问速览

| 项 | Owner 要求 | 本包结论（一句话） | 章节 |
|---|---|---|---|
| B-3 | 目标列、迁移顺序、存量数据、回滚 | 新增可空列 `constraint_pack_entity_id` + 二列外键；拆 R-a / R-b 两个 revision；存量 Q0～Q4 非零即 `raise`；回滚按「先回码后降级」 | §1 |
| B-5 | 七字段的用途、事实对象、消费位置 | 七个消费点**全部是新增**；映射为 `ConstraintPackFacts`；`version` 只进审计，不进身份域 | §2 |
| B-1 | 派生版本引用的 API 契约与 `derive_spec()` 改造 | 生产路径不收 `constraint_snapshot_id`；`derive_spec()` 收事实对象；**Q-1=乙**：新增 `constraint_pack_entity_id`、`SPEC_SCHEMA_VERSION=2`、v1/v2 双构造器 | §3 |
| D4 | 独立设计 `shot_revisions` 只读授权 | 七列只读 + `ShotRevisionBindingFacts`；复用 `ShotSpecFacts` 三件套（列常量 / 事实对象 / 签名守卫测试）；与 B-5 分开计数 | §3.9 |
| D1 | 数据库方案、并发、反向测试 | 单函数双向触发器 + **项目可见性前置断言**；绑定侧 `FOR SHARE`、**改包侧零行锁**；**21 条**反向测试（含 2 条静态断言、2 条差分对照、1 条「撤触发器应能写入」）。**结论只排除本设计两条路径之间的那一个 ABBA** | §4 |
| D1/RLS | 受限角色、执行身份、行锁、并发实测 | **V0～V20 验证方案，全部未执行**；V11 是「零行锁形态」能否成立的判决点；V8 的判据是 **§4.8.4 的三个入口**——**路径 A 成功证据**（在 A 未提交期间等锁，走判定规则 1～7：前置可见性 → 观测有效性 → 4×4 探针终态 → P2c → P2a → P2b；**规则 4 只判「继续核验」，唯一产出「通过」的是规则 7**）、**路径 B 有效反证**（A 未提交期间完成 `UPDATE 1`，走 **B1～B5 自有证据**，不跑探针、不等 P2a/P2c，五项齐即判失败并终止；**其中 B1 拆为 B1a～B1f，必须先证明 A 本次真的进入了 BOUND 分支并在 `P` 上取了 `SHARE`——仅凭「语句成功 + `UPDATE 1` + 未抛 `23503` + catalog 含 `FOR SHARE`」不成立；v2.2 再补三项运行时证据：A 会话的 `session_replication_role` 须为 `origin` / `local`（`replica` 下触发器不执行）、触发器实际绑定的函数须由 `tgfoid` 证明（同名 ≠ 同一函数）、表级锁须精确为 `RowShareLock`（不得以「或更强」替代）；**v2.3 再收口六处：`tgfoid` 的函数身份改为 OID 相等比较（`regprocedure` 文本输出随观察连接的 `search_path` 变化、可省略 schema）、`tgisinternal` 的语义更正（触发器机制整体受 `session_replication_role` 约束，内部触发器不豁免）、A-E5 的 `pg_locks` 查询限定目标数据库 OID（该视图是集群级，`relation` OID 只在所属库内有意义）、`tgattr` 经 `pg_attribute.attnum` 确定性映射为列名且空值＝不限列、A-E6 补「排除触发器内部改写 GUC」的三级证据（权限层 + 定义层 + A-E7 前后双取）、B1d 与 A-E5 的锁记录口径统一为「恰有一条」；另把「直接观测」与「引理推导」分为 E-1 / E-2 两级证据强度**，见 §4.8.4）、**空窗**（仍在执行且无 `Lock`，判无效）。V19 的观测链 N1～N6 + **约束名核对**、V20 的**三阶段九步** + 复原判据 R1～R4（**R4 在只读事务结束之后由独立连接核**）见 §4.8.5；**V20「并发」列为「否」——负向实验期间只有一个业务执行会话（`SET ROLE` 切身份），R4 另用一条独立观察连接** | §4.8 |
| B-4 / B-7 | 登记有意设计、B-7 零改动 | 现状即目标，三处落点防重记；B-7 零代码改动，四条钉死测试 | §5、§6 |

**两个阻断项**：① §4.8 的 RLS / 执行身份验证未执行（V0～V20）；② 设计包整体**未验收**（v1.3 修 §4.3 结论作用域、§4.8-V8 观测方式、§4.6 的 S1～S4 统一口径、§4.9 的缓解更正；v1.4 修 L4 三前提、V19/V20 执行协议、O-14 定稿表述与一处计数；v1.5 修 L4 三分口径与两种遗漏的无效形态、V19 观测链 N1～N6 与阳性对照、V20 复原判据 R1～R4、§4.9 反向边界；**v1.6 修的是可执行性**——V20 矩阵并发列改「否」与两阶段八步、回滚后新事务复原，V8 的 P1a/P1b 分离与判定规则 1～5、P2a/P2b 分离，V19 约束名核对；**v1.7 修的是判据自洽性**——V8 通过条件改显式公式并新增 P2c 采样同步、规则 5 拆为 5～7（前提不成立一律「无效」）、V20 共同前提按对象性质分域、序列扩为九步且 R4 移到只读事务结束之后；**v1.8 修的是判据与执行协议之间的一致性**——P2c 统一为 `wait_event_type='Lock'` 单一信号、P2a 的竞争范围改为「登记之外」并固定采样早于探针、规则 4 改「继续核验」（唯一产出通过的是规则 7）、V20 矩阵区分业务会话 / 事务阶段 / R4 观察连接；**v1.9 修的是 O-43 的判定状态机**——规则 5 的有效反证路径判「失败」并终止、不再回流规则 6，第 3 步区分「B 仍在执行」与「B 已完成 `UPDATE 1`」两种终态，处置第 2 条同步收窄；**v2.0 修的是判定模型与取证协议的根因**——删除「全局五项前提」写法、改为**三条路径**（成功证据 / 探针终态失败 / `UPDATE 1` 有效反证），路径 B 改用 **B1～B5 独立证据**、不再把 L4 探针当前提，P2a / P2c 不再作失败门槛，探二 `55P03` 改判为**有效负向锁证据**并重建 4×4 矩阵，第 5 步新增「A 仍未提交」窗口确认；**v2.1 修的是 B1 的证据身份**——路径 B 的「A 持锁」不能由「语句成功 + 命令标签 + catalog」推出，触发器在 `NEW.constraint_pack_entity_id IS NULL` 时直接 `RETURN NEW`、且 `UPDATE OF` 五列不触碰则根本不触发，故 B1 拆为 **B1a～B1f** 并新增运行时必要条件（A 事务在 `constraint_packs` 上的 relation 级 `RowShareLock`）与 A 执行证据组；**v2.2 修的是「运行时事实 vs 静态事实」的混同**——B1b 增 A 会话 `session_replication_role` 的**实测值**（`tgenabled='O'` 只说明启用类别，不能证明本次会执行；`replica` 下本函数不触发）、B1f 增 `pg_trigger.tgfoid` 的**绑定身份**与触发器定义四项核对（触发器名 ≠ 函数身份；按名字查函数会漏掉同名 / 重载歧义）、B1d 把表级锁精确收敛为 **`RowShareLock`** 并删除「或更强」白名单（PG 锁模式不是全序，`RowExclusiveLock` 与 `RowShareLock` 互不蕴含），A-E 组扩为 **A-E1～A-E8** 并补五维采集规则；**v2.3 修的是「对象身份」与「视图作用域」的混同**——`tgfoid::regprocedure::text` 的逐字比较受观察连接 `search_path` 影响（OID 正确也会输出不同）、`tgisinternal=true` 被错误解释为「内部触发器不受 `session_replication_role` 影响」（语义相反，外键本身即触发器）、A-E5 的 `pg_locks` 查询未限定数据库而该视图是集群级（跨库同 `relation` OID 会误匹配）、`tgattr` 是列号而非列名、A-E6 的客户端清单不能排除触发器内部 `set_config`、B1d 与 A-E5 的锁记录数量口径冲突（「至少一条」vs「恰有一条」）。**实施授权：无。**

---

## 1. B-3：二列复合外键的实施设计

### 1.1 目标形态

```sql
-- 新增列（可空：NOT_APPLICABLE 时无绑定）
ALTER TABLE project_planning.shot_revisions
    ADD COLUMN constraint_pack_entity_id varchar(64);

-- 复合外键：同项目 + 引用存在（同租户由归属链传递导出，见裁决 §3B.1）
ALTER TABLE project_planning.shot_revisions
    ADD CONSTRAINT fk_shot_revisions_constraint_pack_project_entity
    FOREIGN KEY (project_id, constraint_pack_entity_id)
    REFERENCES project_planning.constraint_packs (project_id, entity_id)
    NOT VALID;

-- BOUND ⇒ 引用非空（MATCH SIMPLE 使外键跳过含 NULL 的行，必须单独一条）
ALTER TABLE project_planning.shot_revisions
    ADD CONSTRAINT ck_shot_revisions_bound_requires_pack_version
    CHECK (constraint_pack_applicability <> 'BOUND' OR constraint_pack_entity_id IS NOT NULL)
    NOT VALID;
```

| 要素 | 取值 | 依据 |
|---|---|---|
| 新列 | `constraint_pack_entity_id varchar(64) NULL` | 与 `entity_id` 同类（`String(64)`），见 `d7e8f9a0b1c2` 建表 |
| 外键列集 | `(project_id, constraint_pack_entity_id)` | 裁决 §3B.1 原式 |
| 外键目标 | `constraint_packs(project_id, entity_id)` | `uq_constraint_packs_entity_project`（`orm.py:488`、`d7e8f9a0b1c2:276`），当前**无任何外键引用它**（补证 §1.2-T3） |
| 同租户 | 不显式列 `tenant_id` | 两侧 `(project_id, tenant_id)` 归属外键 + `projects(entity_id, tenant_id)` 唯一 ⇒ 传递导出（裁决 §3B.1 理由 2、3） |
| 非空 CHECK | `BOUND ⇒ 非空` | 契约已有同形条件（`object_schemas.schema.json:9530-9541`），库层必须跟上 |
| 索引 | `(constraint_pack_entity_id) WHERE constraint_pack_entity_id IS NOT NULL` | 反向触发器按包查修订（§4.2）；部分索引避免为绝大多数 NULL 行付费 |

### 1.2 迁移拆分与顺序

**两个 revision，顺序固定。** 拆开的理由不是洁癖：B-3 是列与引用完整性，D1 是跨表语义完整性，两者的回滚边界、验证手段、失败后果都不同。合成一个 revision 会让「D1 触发器有问题」只能整包回滚，连带撤掉已经验证通过的列与外键。

| 序 | 语义名 | 内容 | `down_revision` |
|---|---|---|---|
| R-a | `p1_wp03_constraint_binding_version_ref` | 存量守卫 Q1/Q2 → 列 → CHECK → 外键 → `VALIDATE` → 索引 | `d2c3b4a5f6e7` |
| R-b | `p1_wp03_constraint_binding_shot_coverage` | 存量审计 Q3/Q4 → 两个函数 → 两个触发器 | R-a |

**revision id 不预设**：由 `alembic revision` 生成后回填，禁止手填（`pending/feat-ownership` 与 main 撞 id `d2e3f4a5b6c7` 正是手填的后果，见补证 §1.5）。

**R-a 语句顺序及理由**

1. **先跑 Q1/Q2 守卫**：两条查询不依赖新列，放在任何 DDL 之前——不满足前提时连锁都不取，直接失败（§1.3）；
2. `ADD COLUMN`：PG 11+ 无默认值时为元数据操作，不重写表；
3. `ADD CONSTRAINT ... CHECK ... NOT VALID` → `VALIDATE`；
4. `ADD CONSTRAINT ... FK ... NOT VALID` → `VALIDATE`；
5. `CREATE INDEX`：放在 `VALIDATE` 之后。

**更正 v1.0 的一处技术错误**：v1.0 称「分两步是为了让加约束与全表校验的锁持有时间分离」。**这在单个 revision 内不成立**——Alembic 默认每个 migration 一个事务，`ADD CONSTRAINT NOT VALID` 与 `VALIDATE` 同处一个事务，ACCESS EXCLUSIVE 锁从头持有到尾，两步并不缩短锁窗口。仓内先例 `c9d0e1f2a3b4:122-155` 也是同事务两步，它的真实价值不在锁，而在**失败定位**：`ADD` 永远成功，`VALIDATE` 若失败会指出真实违规行，而不是让整条 `ADD` 报一个含糊错误。

保留两步形态的三个理由（均为真实理由，不含已撤回的那条）：

1. 与仓内既有写法一致，审计时不必解释「为什么这里不同」；
2. 失败点可区分：语法错误在 `ADD`，数据违规在 `VALIDATE`；
3. 若将来该表增长到需要缩短锁窗口，正确的做法是**把 `VALIDATE` 拆到下一个 revision**（两个事务）或使用 `autocommit_block`，而不是在同一个 revision 内「分两步」——这一点写进迁移注释，避免下一个人误以为已经做了。

`shot_revisions` 当前行数量级不支持「锁窗口是主要矛盾」的判断，故本轮仍是单 revision。

**顺序铁律**：R-b 不得早于 R-a。D1 的绑定侧触发器要读 `constraint_pack_entity_id`，该列在 R-a 才存在。

**闭环清单（漏一处即 CI 红或运行期错）**

| 位置 | 改动 | 漏改后果 |
|---|---|---|
| `.github/workflows/ci.yml:259` | `EXPECTED_HEAD` 改为 R-b 的 revision id | CI 断言失败（全仓仅此一处硬编码 head，`grep -rn d2c3b4a5f6e7` 除 `docs/audits` 外只命中此处与迁移文件自身） |
| `services/project_planning/repository/orm.py`（`ShotRevisionModel`，`:297-352`） | 加列 + `ForeignKeyConstraint` + `CheckConstraint` | ORM 与库漂移；`alembic check` 报 diff |
| `contracts/schemas/object_schemas.schema.json`（`ShotRevision`） | `properties` 加 `constraint_pack_entity_id`（`string`，`maxLength: 64`）+ `allOf` 补一条 if/then | 契约不认该字段；条件约束缺失 |
| `contracts/runtime/schema_field_signatures.yaml`（`ShotRevision`，`:1671-1709`） | 加 `constraint_pack_entity_id: string\|null` | `scripts/contract_check.py` 报签名不一致 |
| 领域模型 `services/project_planning/domain/shot_revision.py`（若存在） | 字段 + `BOUND ⇒ 非空` 校验 | 领域层能构造出库层拒绝的对象 |

> 注：`contracts/openapi/openapi.draft.yaml` **不含**生成请求与修订确认的请求体定义（实测 grep `constraint_snapshot_id` 零命中），故本项不影响它。

### 1.3 存量数据检查（Q0 环境前提 + 四条只读 SQL，必须在有库环境先跑）

触发器与外键都**不追溯**既有行（`VALIDATE` 只校验一次，触发器只管新写）。因此存量必须在迁移里显式判定，否则「迁移成功」会被误读为「数据已合规」。

**Q0：迁移连接的可见性前提（先于一切）**

`constraint_packs` 与 `shot_revisions` 都开了 `FORCE ROW LEVEL SECURITY`（`d7e8f9a0b1c2:348-352`、`a13b0c1d2e3f:452-467`）。若迁移连接既不是超级用户、也不是 `BYPASSRLS`、又没有注入 `app.current_tenant_id`，下面四条查询会**一条都看不见**并返回 0——「检查通过」变成「什么都没检查」。

```sql
SELECT current_user,
       (SELECT rolsuper FROM pg_roles WHERE rolname = current_user)      AS is_super,
       (SELECT rolbypassrls FROM pg_roles WHERE rolname = current_user)  AS bypass_rls,
       current_setting('app.current_tenant_id', true)                    AS tenant_guc;
```

判定：`is_super OR bypass_rls OR tenant_guc 非空` 才可继续；否则迁移 `raise`，提示改用具备 RLS 豁免的迁移连接。**这条守卫本身是确保另外四条有意义的唯一手段。**

**Q1：`BOUND` 但无逻辑包 ID**（契约层已禁，理论应为 0）

```sql
SELECT count(*) AS bound_without_pack_id
  FROM project_planning.shot_revisions
 WHERE constraint_pack_applicability = 'BOUND'
   AND constraint_pack_id IS NULL;
```

**Q2：`BOUND` 但逻辑包没有 ACTIVE 版本行**（无法自动回填版本引用）

```sql
SELECT r.constraint_pack_id,
       count(*)                                    AS rows_total,
       count(*) FILTER (WHERE p.entity_id IS NULL) AS rows_without_active
  FROM project_planning.shot_revisions AS r
  LEFT JOIN project_planning.constraint_packs AS p
    ON p.constraint_pack_id = r.constraint_pack_id
   AND p.status = 'ACTIVE'
 WHERE r.constraint_pack_applicability = 'BOUND'
 GROUP BY r.constraint_pack_id
HAVING count(*) FILTER (WHERE p.entity_id IS NULL) > 0;
```

**Q3：绑定存在但包未覆盖该镜头**（D1 的存量违规）

```sql
SELECT r.entity_id, r.project_id, r.shot_id, r.constraint_pack_id
  FROM project_planning.shot_revisions AS r
  JOIN project_planning.constraint_packs AS p
    ON p.project_id = r.project_id
   AND p.constraint_pack_id = r.constraint_pack_id
   AND p.status = 'ACTIVE'
 WHERE r.constraint_pack_applicability = 'BOUND'
   AND NOT (r.shot_id = ANY (p.shot_ids));
```

> Q3 在 R-a 之前只能用 `constraint_pack_id`（版本引用列尚不存在）；R-b 内置的审计改用 `constraint_pack_entity_id`（§4.5）。

**Q4：逻辑包 ID 与版本行所属包不一致**（外键只保「同项目」，这一条补「同一逻辑包」的历史事实）

```sql
SELECT r.entity_id, r.constraint_pack_id, p.constraint_pack_id AS version_pack_id
  FROM project_planning.shot_revisions AS r
  JOIN project_planning.constraint_packs AS p
    ON p.project_id = r.project_id
   AND p.status = 'ACTIVE'
 WHERE r.constraint_pack_applicability = 'BOUND'
   AND r.constraint_pack_id IS NOT NULL
   AND p.constraint_pack_id <> r.constraint_pack_id;
```

Q4 不在 v1.0 中，本轮补入。理由：`fk_shot_revisions_constraint_pack_project_entity` 只保证「包存在且同项目」，不保证「版本行属于修订声明的那个逻辑包」。若不检查，存量里可能存在「绑 X 包、ACTIVE 的却是 Y 包」的行，而 D1 触发器的第五项校验（§4.2）只对新写生效——存量会静默保留。

**判定规则（五条都是 fail-closed）**

| 结果 | 处理 | 不允许的做法 |
|---|---|---|
| Q0 不满足 | 迁移 `raise`，要求换连接 | 不允许「先跑，看着像 0 就当通过」 |
| Q1 / Q2 非空 | R-a `raise`，人工补齐后再执行 | 不允许「按逻辑包猜一个版本」自动回填——猜错即伪造版本身份 |
| Q3 / Q4 非空 | R-b `raise` | 不允许「只对新写生效」，把旧违规静默留在库里充当 D1 的验证基础 |
| 全部为空 | 正常继续 | — |

### 1.4 迁移失败行为

| 失败点 | 数据库结果 | 应用侧结果 | 重试语义 |
|---|---|---|---|
| Q0 不满足 | 未执行任何 DDL | `RuntimeError`，信息含 `current_user` | 换连接重跑，幂等 |
| Q1 / Q2 非空 | 未执行任何 DDL（守卫在 DDL 之前） | 迁移中止，Alembic 版本未推进 | 修数据后重跑 |
| `ADD COLUMN` / `ADD CONSTRAINT` 语法错 | 事务回滚，`shot_revisions` 无新列 | `ProgrammingError` | 改迁移重跑 |
| `VALIDATE` 遇存量违规 | **整个 R-a 事务回滚**，列与约束都不留 | `IntegrityError`，报出真实违规行（同 `c9d0e1f2a3b4:154` 的写法） | 修数据后重跑 |
| R-b 的 Q3/Q4 非空 | 整个 R-b 事务回滚，函数与触发器都不留 | 迁移中止 | 修数据后重跑 |
| R-b 触发器创建成功但应用仍写坏数据 | 迁移不回滚（DDL 已提交） | 写入时报 `23503` | 属应用缺陷，非迁移缺陷 |

**「迁移成功」不等于「数据合规」的边界**：`VALIDATE` 与触发器都只管自己那一刻。R-a 通过只说明 CHECK/外键在 `VALIDATE` 时成立；R-b 通过只说明 Q3/Q4 在那一刻为空。此后新增的违规由触发器拦截，不改写历史。

**必须写进两份迁移 docstring 的一句**：`downgrade` 会丢弃 `constraint_pack_entity_id` 列内的全部值；本迁移不提供数据回填，因此降级前必须先确认这些值不再被需要。

### 1.5 回滚边界

| 层 | 语句 | 边界说明 |
|---|---|---|
| R-b downgrade | `DROP TRIGGER trg_shot_revisions_binding`、`DROP TRIGGER trg_constraint_packs_coverage`、`DROP FUNCTION assert_shot_revision_constraint_binding()`、`DROP FUNCTION assert_constraint_pack_shot_coverage()` | 先触发器后函数（函数被触发器依赖）。撤掉后 D1 不再生效——**此时不得开放新的 `BOUND` 绑定路径** |
| R-a downgrade | `DROP INDEX ix_shot_revisions_constraint_pack_entity` → `DROP CONSTRAINT fk_...` → `DROP CONSTRAINT ck_...` → `DROP COLUMN constraint_pack_entity_id` | 与外键/CHECK 一起撤列，不留「裸列」 |
| 两者的关系 | R-b 必须先降，R-a 才能降（Alembic 依赖链保证） | 单独降 R-a 会失败；这正好阻止「触发器还在、列没了」的中间态 |

**发布顺序是 expand/contract 的标准形态**：

1. 上线：`upgrade`（R-a → R-b）→ 部署新代码（读侧先只读、写侧后开绑定）；
2. 回滚：**先**回退应用（旧代码不写 `constraint_pack_entity_id`）→ **再** `downgrade`；
3. 反序会得到 `UndefinedColumn` 500，而不是「回滚成功」。

**回滚演练（授权后执行，四个断言）**

1. `downgrade -1` 两次后，`\d project_planning.shot_revisions` 不含该列、不含两个约束；
2. 立即 `upgrade head` 两次，幂等，head 回到 R-b；
3. 升降级循环后，对 Q1/Q2 复核仍为 0（证明迁移本身不改业务数据）；
4. 升降级循环后，对 Q3 复核为 0（证明触发器的存在与否不改变历史数据）。

### 1.6 写入侧：绑定时从哪拿到版本行

**现状**：`SHOT.REVISION.CONFIRM` 只把请求里的逻辑 `constraint_pack_id` 写进修订行，不校验包是否存在、状态、适用性、项目、租户（`shot_planning_routes.py:685`、`shot_draft_service.py:498`）。

**设计**：确认修订时用现有端口把逻辑包解析成唯一的 ACTIVE 版本行，写入 `constraint_pack_entity_id`：

| 步骤 | 动作 | 依赖 |
|---|---|---|
| 1 | 请求体仍只收 `constraint_pack_id`（逻辑包），**不新增版本参数** | 契约 `ShotRevision.constraint_pack_id` 语义不变（B-1 明令不得改义） |
| 2 | `get_active_by_pack(constraint_pack_id)` 取 ACTIVE 版本 | 端口已存在：`shot_planning_sqlalchemy_repos.py:677-685` |
| 3 | 无 ACTIVE 版本 → 拒绝（`STATE_TRANSITION_DENIED`），文案说明「包未生效，不能建立绑定」 | 裁决 §3A.1「绑定时必须 ACTIVE」 |
| 4 | 写入 `constraint_pack_entity_id` | R-a 之后才有该列 |

**唯一性的来源**：`uq_constraint_pack_single_active`（`orm.py:491-497`，部分唯一索引 `WHERE status='ACTIVE'`）保证同一逻辑包至多一个 ACTIVE 版本，所以「解析」不会出现两个候选。这一点决定了本设计不需要「选版本」策略，也不需要版本参数。

**并发窗口必须由库层关闭**：第 2 步读到 ACTIVE 与第 4 步提交之间，包可能被 `STALE` / `REVOKED`。应用层读一次不能作为准入依据——这正是 D1 的绑定侧触发器（§4.2）同时校验 `status` / `applicability` / 覆盖范围的原因。**应用层校验是早退优化，库层触发器是准入权威。**

---

## 2. B-5：七个授权字段的读取用途、事实对象与消费位置

### 2.0 口径声明（先读这一段，否则会误读全节）

**这七个字段的消费点目前一个都不存在。** 全仓实测：生产域与 Worker 对 `constraint_packs` 的引用数为 **0**（`packages/shared/db_grants.py:214` 那条是项目域对自有表的授权，不是生产域）。因此：

- 授权只解除「不可读」，**不产生任何已实现的消费**；
- 「七个授权字段」是**待新增消费所需的最小读取范围**，不是「现有生成代码已经在读的字段」；
- 只加授权不闭合约束绑定：绑定要成立还需要 §1 的列与外键、§4 的触发器、§3 的派生改造。**授权是必要条件，不是充分条件。**

### 2.1 逐字段映射

| # | 列 | `ConstraintPackFacts` 字段 | 读取用途 | 消费位置（现状 → 目标） |
|---|---|---|---|---|
| 1 | `entity_id` | `entity_id` | 版本行身份：`GenerationSpec` 冻结的引用目标 | 无 → `derive_spec()` 写入 `constraint_pack_entity_id`，进身份域（§3.6） |
| 2 | `constraint_pack_id` | `constraint_pack_id` | 逻辑包一致性：版本行的逻辑包必须等于修订绑定的逻辑包，防「绑 X 包、取 Y 包版本」 | 无 → `_derive_spec()` 比对 `ShotRevisionBindingFacts.constraint_pack_id`（§3.4 第 9 步） |
| 3 | `project_id` | `project_id` | 同项目准入（B-2 不变式第 2 项） | 无 → 与任务 `project_id` 比对；`derive_spec()` 再做一次自洽断言（§3.5） |
| 4 | `tenant_id` | `tenant_id` | 作用域与跨租户拒绝：会话作用域 + 显式谓词 | 无 → `set_session_scope()` 已在 `spec_resolver.py:83-87` 有先例；派生路径按同一手法取任务租户 |
| 5 | `status` | `status` | 绑定准入：必须 `ACTIVE`（裁决 §3A.1） | 无 → `_derive_spec()` 判定；库层由 §4.2 触发器兜底 |
| 6 | `applicability` | `applicability` | 绑定准入：必须 `APPLICABLE`（B-2 ③） | 无 → 同上 |
| 7 | `version` | `version` | 可读版本号：审计串与事件 payload，便于人读「哪个包的第几版」 | 无 → **只进 outbox/日志，不进身份域**（身份域由 §3.6 的键集合定义，加键即改结构） |

**不授的字段及理由**

| 列 | 结论 | 理由 |
|---|---|---|
| `shot_ids` | **不授** | D1 的覆盖校验由库层触发器承担（§4.2），生成域没有读它的理由。授出去等于为将来「应用层再判一次」留下入口，而那正是 D1 明确拒绝的形态 |
| `constraints` | **不授** | B-7=C 已定：不进入提示词/生成参数 ⇒ 无消费 |
| `locked_dimensions` | **不授** | 同上；且 B-7 约束 5 明令不得为此加授权 |
| 其余领域列（`scene_id` / `shot_group_ids` / `source_previz_revision` / `approved_by` / `approved_at`） | 不授 | 与已裁决校验无关 |
| 8 个信封列 | 不授 | 生成域无消费理由 |

核算：必需 7 + 不授 16 = 23（契约 22 字段 + 库列 `tenant_id`），与补证 §2.2 一致；**变化只在「延后 2」改为「不授」**（B-7=C 已裁）。

### 2.2 事实对象

```python
@dataclass(frozen=True)
class ConstraintPackFacts:
    """约束包版本行的最小事实（跨域列级只读的投影）。

    刻意不携带整行，也不携带 shot_ids / constraints / locked_dimensions：
    覆盖校验属库层（D1），约束正文与锁定维度按 B-7=C 不参与生成。
    传整行 ORM 会让生成域的判定依赖另一个域的列演进。
    """
    entity_id: str
    constraint_pack_id: str
    project_id: str
    tenant_id: str
    status: str
    applicability: str
    version: int
```

放在 `services/production_planning/domain/generation_spec.py`，与 `ShotSpecFacts` 并列——两个事实对象同属「派生所需的跨域最小事实」，放在同一处才能让「哪些外部事实进入派生」一眼可数。D4 引入的 `ShotRevisionBindingFacts` 也放这里（§3.9），三者构成完整的派生输入面。

### 2.3 读取端口

新增 `SqlAlchemyGenerationTaskRepository.get_constraint_pack_facts(*, project_id, constraint_pack_entity_id, tenant_id)`，形态与 `get_shot_spec_for_revision`（`sqlalchemy_repos.py:425-475`）同构：

- 显式列清单常量（先例 `SHOT_SPEC_SELECT_COLUMNS`，`sqlalchemy_repos.py:34-44`），**不 import 项目域 ORM**；
- 显式 `project_id` / `tenant_id` 谓词，不只依赖 RLS；
- 返回 `None` 表示「不存在或不属于本租户」，不区分两者（避免泄露他人包是否存在）。

### 2.4 授权语句（示意，本次不执行）

落在 `DOMAIN_GRANTS[PRODUCTION_PLANNING]`，与 `shot_specs` 条目（`db_grants.py:445-464`）并列：

```python
_grant(
    PROJECT_PLANNING,
    "constraint_packs",
    "SELECT",
    "跨域只读（B-5=A）：GENERATION.REQUEST 派生 GenerationSpec 时读取约束包版本行的"
    "身份与准入列，核对同项目/同租户/ACTIVE/APPLICABLE 及逻辑包一致；不写约束包。",
    source="cross_domain",
    columns=(
        "applicability",
        "constraint_pack_id",
        "entity_id",
        "project_id",
        "status",
        "tenant_id",
        "version",
    ),
),
```

### 2.5 三个必须一起讲清的边界

1. **七列不含 `shot_ids`，因此它闭合不了 D1。** 覆盖校验在库层，生成域读不到也不需要读到包的镜头集合。若有人试图用「多授一列再在应用层判」替代 D1，那是把裁决 §3C.2 明文拒绝的方案换个位置实现。
2. **B-1 还要读 `shot_revisions`，那是另一次授权（D4，§3.9）。** 本节只覆盖 `constraint_packs`；绑定关系在修订表上。**两张表分开计数**（裁决 §3D.1）。
3. **授权与测试是一体的。** `tests/integration/test_least_privilege_grants.py:207` 会把矩阵声明与实际列授权逐列比对，授权脚本不同步则测试红。这是好事：它防止「矩阵写了、库没给」的静默降级。

---

## 3. B-1：从 `ShotRevision` 派生版本引用（Q-1=乙）

### 3.1 现状（逐条带位置）

| 事实 | 位置 |
|---|---|
| 请求体把 `constraint_snapshot_id` 设为**必填** | `generation_routes.py:114`（`Field(..., min_length=1, max_length=128)`） |
| 服务层四个位置透传该字符串 | `generation_service.py:100`、`:197`、`:220`、`:249` |
| `derive_spec()` 的 `constraint_snapshot_id: str` 是**无默认值**关键字参数 | `generation_spec.py:475` |
| 该值直接进身份域 | `generation_spec.py:203-223`（`identity_payload`） |
| 规格侧长度上限 128、非空 | `generation_spec.py:291`（`__post_init__` 的统一非空循环） |
| 幂等判定逐字段比该值 | `generation_service.py:354`（`_same_request`） |
| 现有派生**不读包、不读修订绑定** | `generation_service.py:274-330` 全文；`sqlalchemy_repos.py:425-475` 只读 `shot_specs` |
| 内容版本已持久化，但**未进契约、未进 `to_dict()`** | `generation_specs.spec_schema_version`（`d2c3b4a5f6e7:45-62`）；`generation_spec.py:449-465`；O-15 |

### 3.2 目标链路

```
POST /generation-tasks
  └─ request_generation()
       ├─（内联路径）prompt_ref=inline:…  → 保持现状，不派生、不读包、不读修订绑定
       └─（生产路径）省略 prompt_ref
            ├─ get_shot_spec_for_revision()        ← 已有（B-5 既有七列外的 shot_specs 读面）
            ├─ get_shot_revision_binding()         ← 新增（D4，§3.9）
            │     └─ 必须 applicable=BOUND 且 constraint_pack_entity_id 非空
            ├─ get_constraint_pack_facts()         ← 新增（B-5 七列）
            │     └─ status=ACTIVE ∧ applicability=APPLICABLE ∧ 同项目/同租户 ∧ 逻辑包一致
            └─ derive_spec(shot_spec=…, binding=…, constraint_pack=ConstraintPackFacts)
                  └─ constraint_pack_entity_id := facts.entity_id（v2 身份域）
```

### 3.3 请求模型变更

| 路径 | `constraint_snapshot_id` 规则 | 理由 |
|---|---|---|
| 生产路径（`prompt_ref` 为空） | 必须为空；传了非空 → 拒绝（`constraint-snapshot-not-allowed`） | 静默忽略会让旧调用方以为自己指定了约束；与 `worker_id` / `result` 的处理同一纪律（`generation_routes.py:7-14` 的注释就是这个道理） |
| 内联路径（`prompt_ref=inline:…`） | 保留原有自报语义（v1 解释） | E2E 与本地联调没有 `ShotRevision` 绑定；收紧会打断 `tests/e2e/test_qc_governance_e2e.py:185` 等既有链路 |

**字段形态**：`constraint_snapshot_id: str = Field("", max_length=128)`（由必填改为可选）。**字段集合不变**，因此 `tests/unit/test_generation_request_contract.py:49` 的字段集合断言不会红；新增的是「生产路径传值必须被拒」的服务层用例。

**为什么不直接删字段**：删了会让内联路径无处携带标识，也会让 `extra="forbid"` 把「不带版本」误判成「旧客户端」。降级为「可选 + 路径相关规则」能把「谁在什么条件下能声明它」讲清楚，而不是靠删除制造沉默。

### 3.4 服务层改造序列（生产路径）

| 步 | 动作 | 失败码（detail 前缀） | 错误类别 |
|---|---|---|---|
| 1 | 读 `ShotRevision` 绑定（同项目/同租户/指定修订）——**D4 端口** | `spec-revision-missing` | `NOT_FOUND` |
| 2 | `constraint_pack_applicability` 必须是 `BOUND` | `spec-constraint-binding-absent` | `STATE_TRANSITION_DENIED` |
| 3 | `constraint_pack_entity_id` 非空（库层 CHECK 的读侧复核） | `spec-constraint-binding-absent` | `STATE_TRANSITION_DENIED` |
| 4 | 读包事实（B-5 七列） | `spec-constraint-pack-missing` | `NOT_FOUND` |
| 5 | `status = 'ACTIVE'` | `spec-constraint-pack-not-active` | `STATE_TRANSITION_DENIED` |
| 6 | `applicability = 'APPLICABLE'` | `spec-constraint-pack-not-applicable` | `STATE_TRANSITION_DENIED` |
| 7 | `facts.project_id == 任务 project_id` | `spec-constraint-pack-project-mismatch` | `VALIDATION_ERROR` |
| 8 | `facts.tenant_id == 任务 tenant_id` | `spec-constraint-pack-tenant-mismatch` | `VALIDATION_ERROR` |
| 9 | `facts.constraint_pack_id == binding.constraint_pack_id` | `spec-constraint-pack-id-mismatch` | `VALIDATION_ERROR` |
| 10 | 调 `derive_spec(binding=…, constraint_pack=facts, …)` | — | — |

第 7～9 步在库层已有等价约束（外键 + 触发器），这里再判一次不是重复劳动：**库层拒绝的是「写坏」，服务层拒绝的是「读到一个不该被用的行」**，两者面向的故障不同（前者防写入，后者防误用历史脏数据）。文案可区分才能定位。

> 第 1 步读到的 `shot_id` **只用于证据与事件 payload，不新增准入判定**。理由：任务行已带 `shot_id`，修订与镜头的归属由 `fk_shot_revisions_shot` 保证；在请求路径上再加一条「任务 shot_id 必须等于修订 shot_id」是新规则，不在 B-1 的裁决范围内。若将来需要，另立裁决。

**任务行与幂等**

| 位置 | 现状 | 目标 |
|---|---|---|
| `task.constraint_snapshot_id` | 取请求值（`generation_service.py:249`） | **v1 语义**：内联路径取请求值；**生产路径写空串**（v2 不以该列承载身份，见 §3.6） |
| `_same_request()` | 比请求值（`:354`） | 拆成两段：先比请求自有的字段（project/shot/revision/route/model/budget/prompt_ref），再按 `spec` 有无分流——有 `spec` 时比 `generation_spec_id` + `spec_schema_version` + `identity_payload()`；无 `spec`（内联）时比 `constraint_snapshot_id` |

**为什么任务行不加第二列**：`generation_tasks` 已经通过 `fk_generation_tasks_generation_spec` 指向唯一的规格，规格里已有版本化身份字段。再在任务上复制一份，会造出「两处都能被读、都可能漂移」的第二事实源。任务行的 `constraint_snapshot_id` 被明确定义为**回显，不是权威**；权威一律经 `generation_spec_id` 取。

### 3.5 `derive_spec()` 的签名与职责

```python
def derive_spec(
    *,
    shot_spec: Any,
    binding: ShotRevisionBindingFacts,      # ← D4：绑定事实（v2 唯一来源）
    constraint_pack: ConstraintPackFacts,   # ← B-5：包事实
    tenant_id: Any,
    created_by: str,
    project_id: str,
    production_route_ref: str,
    model_adapter_ref: str,
    provider: str,
    media_type: str,
    negative_prompt: str | None = None,
    generation_parameters: dict[str, Any] | None = None,
) -> GenerationSpec:
```

**职责切分（单一权威）**

| 检查 | 归属 | 理由 |
|---|---|---|
| `ACTIVE` / `APPLICABLE` / 同租户 / 同项目 / 逻辑包一致 | 服务层 `_derive_spec()` | 这是**准入策略**，随治理规则演进；放在纯函数里会让「策略」散落两处 |
| `constraint_pack.entity_id == binding.constraint_pack_entity_id` | `derive_spec()` 内断言 | 这是**输入自洽性**：两份事实指向不同版本行时，身份域不该继续算摘要 |
| `entity_id` 非空、`project_id == project_id` | `derive_spec()` 内断言 | 同上 |
| 写入 `constraint_pack_entity_id`、`constraint_snapshot_id=""` | `derive_spec()` | 身份域构造点唯一 |

**关键约束**：`derive_spec()` 保持**纯函数**（无 I/O）。它现在收 `ShotSpecFacts` 就是这样，改后继续如此——否则「同输入同输出」的证明前提（`generation_spec.py:1-52` 模块文档）会被打破。

### 3.6 Q-1 = 乙：身份域、版本升级与历史兼容

#### 3.6.1 两代身份字段

| 版本 | 身份字段 | 取值来源 | 另一字段的状态 |
|---|---|---|---|
| v1（历史） | `constraint_snapshot_id` | 调用方自报的不透明串，1..128 | `constraint_pack_entity_id` 为 `NULL` |
| v2（本轮起） | `constraint_pack_entity_id` | 只能来自已确认 `ShotRevision` 的绑定关系 | `constraint_snapshot_id` 为 `""` |

**为什么空串不是「第二种含义」**：v1 的领域校验禁止空串（`generation_spec.py:291` 的非空循环），因此 `""` 在 v1 语义下**不可能是合法值**。它在 v2 里只表达「本代不使用该列」，不存在「空串代表某个快照」的解释空间。这比让一列承载两种非空含义可机器区分得多。

#### 3.6.2 库层形态

`generation_specs` 增加一列 + 一条 CHECK（新 revision R-c，排在 R-b 之后；与 B-3 的 R-a/R-b 分开，因为它们的回滚边界不同）：

```sql
ALTER TABLE production_planning.generation_specs
    ADD COLUMN constraint_pack_entity_id varchar(64);

ALTER TABLE production_planning.generation_specs
    ADD CONSTRAINT ck_generation_specs_constraint_identity_by_version
    CHECK (
        (spec_schema_version = 1 AND constraint_pack_entity_id IS NULL)
        OR (spec_schema_version >= 2
            AND constraint_pack_entity_id IS NOT NULL
            AND constraint_snapshot_id = '')
    );
```

- 存量行 `spec_schema_version` 由 `server_default 1` 写入（`d2c3b4a5f6e7:52-56`），新列为 `NULL` ⇒ 满足 CHECK 的 v1 分支，**无需回填**；
- `>= 2` 而不是 `= 2`：v3 若沿用同一形态可平滑通过；若 v3 改形态，必须回来改这条 CHECK——这是一次显式的结构决策，不该由 CHECK 的宽松度代劳。

**`generation_tasks` 不加列**（理由见 §3.4 末）。其 `constraint_snapshot_id` 保持 `NOT NULL`，v2 写 `""`。

#### 3.6.3 身份域构造：两个版本各一个构造器

`identity_payload()` 今天是单函数（`generation_spec.py:196-224`）。改造为**按版本分派的两个构造器**，而不是在一个字典里塞条件分支：

```python
def _identity_payload_v1(...) -> dict[str, Any]:   # 与今天逐键一致（含 constraint_snapshot_id）
def _identity_payload_v2(...) -> dict[str, Any]:   # 同键集，去掉 constraint_snapshot_id，加入 constraint_pack_entity_id

_IDENTITY_BUILDERS: dict[int, Callable[..., dict[str, Any]]] = {1: _identity_payload_v1,
                                                               2: _identity_payload_v2}
```

- `GenerationSpec.identity_payload()` → `_IDENTITY_BUILDERS[self.spec_schema_version](...)`；
- `recompute_spec_sha256()` 已经传 `self.spec_schema_version` 进 `compute_spec_sha256`（`:406-412`），摘要前缀 `afs:generation-spec:v{version}` 会自动分代；
- **v1 构造器一旦定稿即冻结**：任何改动都会让历史规格的 `spec_sha256` 重算不符，Worker 立刻报 `spec-tampered`。这本身就是一道保护，但必须写成显式测试（§3.8-T2）。

#### 3.6.4 版本升级关系（`SPEC_SCHEMA_VERSION` 与 `DERIVATION_VERSION`）

| 常量 | 变更 | 规则 |
|---|---|---|
| `SPEC_SCHEMA_VERSION` | `1` → `2` | **仅在身份域键集合或键义变化时**递增。本轮正是此类变更（键集合换了） |
| `SUPPORTED_SPEC_SCHEMA_VERSIONS` | `{1}` → `{1, 2}` | 只声明「能读哪几代」，不声明「按哪一代解释」 |
| `DERIVATION_VERSION` | `afs-derive-v1` → `afs-derive-v2` | **派生过程**变化时递增。本轮同时变了：取值来源由请求改为库内绑定 → 两处一起升 |

**两常量不是绑死关系**，须写进模块文档：

- 只改派生过程、不改键集合 ⇒ 只升 `DERIVATION_VERSION`，`SPEC_SCHEMA_VERSION` 不动（此时同一结构有两代摘要，靠前缀里的 `derivation_version` 区分——它已在 `identity_payload` 内）；
- 改键集合 ⇒ 必升 `SPEC_SCHEMA_VERSION`，并同步两个构造器与 Worker 的形态校验；
- **不允许**「键义变了但两个版本号都不动」——那正是本轮要消除的形态。

#### 3.6.5 Worker 解析边界

`spec_resolver` 现在只做 `spec_schema_version in SUPPORTED`（`:96-102`）。乙之后必须再分派一次形态校验：

| 版本 | 形态断言（新增） | 违反时 |
|---|---|---|
| v1 | `constraint_pack_entity_id` 为空 | `spec-schema-shape-invalid`（fail-closed） |
| v2 | `constraint_pack_entity_id` 非空 **且** `constraint_snapshot_id == ""` | 同上 |

**不得静默把 v1 自报值解释成 v2 数据库引用**这条裁决，落成三条可验证的约束：

1. resolver **不查询** `constraint_packs`（B-4 已定执行期不复核，`.py` 中 `constraint_pack` 零命中是既有事实，须由测试钉住）；
2. v1 规格的 `constraint_snapshot_id` 只作为不透明串参与摘要重算，**不参与任何查找**；
3. 形态校验放在哈希重算**之前**：若一行 v1 规格被写入了 `constraint_pack_entity_id`，先报形态错误，而不是先算出一份「看着对」的摘要。

失败码（稳定、写进证据前缀）：

| code | 触发 |
|---|---|
| `spec-schema-version-unsupported` | 不在 `{1,2}`（既有码，语义不变） |
| `spec-schema-shape-invalid` | 版本与字段形态不匹配（新增） |

#### 3.6.6 契约必须补一个键（O-15）

`GenerationSpec` 的契约今天**不含** `spec_schema_version`（`additionalProperties: false`，`object_schemas` 的 properties 全集见 §3.1 备注），`to_dict()` 也不输出它。乙要求下游能区分两代规格，因此：

| 位置 | 改动 |
|---|---|
| `contracts/schemas/object_schemas.schema.json`（`GenerationSpec`） | 加 `spec_schema_version`（`integer`，`enum: [1,2]`）与 `constraint_pack_entity_id`（`string`，`maxLength: 64`，可空），两者都进 `required` |
| `contracts/runtime/schema_field_signatures.yaml` | 同步两行（`spec_schema_version: integer`、`constraint_pack_entity_id: string\|null`） |
| `GenerationSpec.to_dict()` | 输出 `spec_schema_version` 与 `constraint_pack_entity_id` |

**注意这是响应形状的一次新增**：`enum: [1,2]` 会在将来引入 v3 时要求改契约——这是刻意的，与库层 CHECK 的 `>= 2` 形成「库宽契约严」的组合（库允许未来形态，契约只承认已定义的代）。

> **Owner 已裁决（§3E.2）**：采用 `enum: [1,2]`，**不采用 `minimum: 1`**。理由照录——`minimum` 会让契约接受一个尚无身份语义定义的版本号，削弱版本门禁；未来出现 v3 时须先定义构造器、契约与 Worker 解析规则，再扩枚举。

**替代方案（不推荐）**：不暴露版本，靠「`constraint_snapshot_id` 是否为空」反推。它把版本判定降级为字段取值推断，一旦将来 v3 也允许空值就失效。乙的立法目的正是消除这种推断。

#### 3.6.7 幂等、历史读取与重试

| 路径 | 规则 |
|---|---|
| 幂等（生产路径） | 比 `generation_spec_id` + `spec_schema_version` + `identity_payload()`。三者一起才等价于「同一份派生输入」；只比 id 会在「同 id 不同内容」的篡改场景下误放行 |
| 幂等（内联路径） | 无比对对象（无规格），沿用逐字段比对，含 `constraint_snapshot_id` |
| 幂等（跨代） | v1 任务与 v2 请求**必然不同**：`generation_spec_id` 由摘要派生，摘要前缀不同 ⇒ id 不同。因此「升级后重放旧请求」会新建任务而不是复用 v1 任务，这是正确行为（输入语义已变） |
| 历史读取 | 一律按行内 `spec_schema_version` 解释；**不得**用当前常量去解释历史行 |
| 重试 | 重试复用已冻结规格，不重新派生 ⇒ v1 任务永远按 v1 规则执行，即使代码已升到 v2 |
| 审计脚本 | 若存在按 `constraint_snapshot_id` 做业务解释的脚本，须改为按版本分派；本次未全量核查（§8-6） |

### 3.7 失败码表（写进证据前缀，稳定不改）

| code | 触发 | 类别 |
|---|---|---|
| `spec-revision-missing` | 修订不存在或不属于本租户/项目 | `NOT_FOUND` |
| `spec-constraint-binding-absent` | 修订非 `BOUND` 或版本引用为空 | `STATE_TRANSITION_DENIED` |
| `spec-constraint-pack-missing` | 版本行不存在或跨租户不可见 | `NOT_FOUND` |
| `spec-constraint-pack-not-active` | 包状态非 `ACTIVE` | `STATE_TRANSITION_DENIED` |
| `spec-constraint-pack-not-applicable` | 包 `applicability` 非 `APPLICABLE` | `STATE_TRANSITION_DENIED` |
| `spec-constraint-pack-project-mismatch` | 包不属于任务项目 | `VALIDATION_ERROR` |
| `spec-constraint-pack-tenant-mismatch` | 包不属于任务租户 | `VALIDATION_ERROR` |
| `spec-constraint-pack-id-mismatch` | 版本行的逻辑包与修订绑定不一致 | `VALIDATION_ERROR` |
| `spec-binding-pack-mismatch` | 绑定事实与包事实指向不同版本行（`derive_spec` 内断言） | `VALIDATION_ERROR` |
| `constraint-snapshot-not-allowed` | 生产路径自报 `constraint_snapshot_id` | `VALIDATION_ERROR` |

既有的 `spec-missing` / `spec-shot-spec-unlocked` / `spec-shot-spec-mismatch` / `spec-schema-version-unsupported` / `spec-tampered` 不变；新增 `spec-schema-shape-invalid` 见 §3.6.5。

### 3.8 测试影响清单（实施时逐条核）

| 文件:行 | 现状 | 需要的改动 |
|---|---|---|
| `tests/unit/test_generation_request_contract.py:27`、`:49` | `_VALID_BODY` 含 `snap-1`，且断言字段集合 | 字段集合断言**不变**；新增「生产路径传值 → 422 / `constraint-snapshot-not-allowed`」用例 |
| `tests/unit/test_generation_spec.py:64` | 构造规格用 `snap-1` | 改传 `ConstraintPackFacts` + `ShotRevisionBindingFacts`；新增 v1 构造器冻结测试 |
| `tests/unit/test_generation_budget_gate.py:100`、`tests/unit/test_generation_inline_admission.py:56` | 请求体含 `snap-1` | 若为内联路径则保留；生产路径用例须移除该字段 |
| `tests/integration/test_generation_spec_pg.py:69`、`:101` | 直接 SQL 插入该列 | 插入时须同时给 `spec_schema_version` 与 `constraint_pack_entity_id`，否则新 CHECK 拒绝 |
| `tests/integration/test_generation_worker_concurrency_pg.py:130`、`tests/integration/test_asset_registration_*.py` | 直接 SQL 插入 `constraint_snapshot_id` | 同上；v1 形态插入需 `spec_schema_version=1` 且 `constraint_pack_entity_id IS NULL` |
| `tests/e2e/test_qc_governance_e2e.py:185` | 内联路径 | 不受影响（规则对生产路径生效） |
| **新增** `tests/integration/test_generation_spec_constraint_binding_pg.py` | — | 正向 1 + §3.7 的九类拒绝 |
| **新增** `tests/unit/test_generation_spec_identity_versions.py` | — | T1/T2/T3（下表） |

**三条版本守卫测试（必须存在，否则乙的边界只是文档）**

| 编号 | 断言 |
|---|---|
| T1 | 用同一组业务输入分别构造 v1（自报串）与 v2（版本行 `entity_id`）规格，两者 `spec_sha256` 不同，且**都不等于**对方按自己版本重算的结果 |
| T2 | 冻结一个 v1 规格的 `spec_sha256` 常量；任何对 `_identity_payload_v1` 的改动都会让该常量不符 ⇒ 历史解释不被悄悄改写 |
| T3 | v1 规格对象若被塞入 `constraint_pack_entity_id`，构造即失败；v2 规格若 `constraint_snapshot_id != ""`，构造即失败 |

### 3.9 D4：生成域读取 `shot_revisions` 的只读授权设计

**为什么单列一节**：B-5=A 授权的是 `constraint_packs` 七列；B-1 的另一半需要读**修订行的绑定关系**，那是另一张表。裁决 §3D.1 明确要求「不扩张 B-5」，因此本节独立成项、独立计数。

#### 3.9.1 读取字段与用途（七列）

| # | 列 | 事实对象字段 | 读取用途 | 消费位置 |
|---|---|---|---|---|
| 1 | `entity_id` | `entity_id` | 定位修订行；与任务/规格的 `shot_revision_id` 交叉核对 | `_derive_spec()` 第 1 步；`derive_spec()` 断言 |
| 2 | `project_id` | `project_id` | 隔离谓词 + 同项目准入 | 端口 WHERE；`_derive_spec()` 第 7 步同源比对 |
| 3 | `tenant_id` | `tenant_id` | 隔离谓词 + 跨租户拒绝 | 端口 WHERE；`set_session_scope()` |
| 4 | `shot_id` | `shot_id` | **证据字段（Owner 已裁决 §3E.1：只作证据，不承担准入判定）**：拒绝时的定位信息与 outbox payload | 失败 detail、`GENERATION_REQUESTED` 事件 |
| 5 | `constraint_pack_id` | `constraint_pack_id` | 逻辑包一致性：与包事实的 `constraint_pack_id` 比对 | `_derive_spec()` 第 9 步 |
| 6 | `constraint_pack_entity_id` | `constraint_pack_entity_id` | **v2 身份域的唯一取值来源** | `derive_spec()` → `GenerationSpec` |
| 7 | `constraint_pack_applicability` | `constraint_pack_applicability` | 绑定存在性：必须 `BOUND` | `_derive_spec()` 第 2 步 |

**不授的列**：`description` / `narrative_intent` / `character_refs` / `location_ref` / `prop_refs` / `risk` / `intent_ref` / `script_anchors` / `source_*` / `change_*` / `status` / `revision_no` / 信封列。生成域没有读修订正文的理由，列级授权让「以后加一列」不会自动可见。

> `status` / `revision_no` 刻意不授：若授了，很容易被顺手用来加一条「修订必须仍为 ACTIVE」的校验——那是新规则（旧修订被 `SUPERSEDED` 后，其已冻结规格仍应可读），须另立裁决。

#### 3.9.2 事实对象

```python
@dataclass(frozen=True)
class ShotRevisionBindingFacts:
    """已确认修订的约束绑定事实（跨域列级只读的投影）。

    只承载「这版修订绑了哪个逻辑包、指向哪个版本行、是否 BOUND」。
    不携带修订正文，也不携带 status/revision_no：前者与派生无关，
    后者会诱导出「修订必须仍为 ACTIVE」这条未经裁决的准入规则。
    """
    entity_id: str
    project_id: str
    tenant_id: str
    shot_id: str
    constraint_pack_id: str | None
    constraint_pack_entity_id: str | None
    constraint_pack_applicability: str
```

**是否复用 `ShotSpecFacts` 的模式**（Owner 要求评估）：**复用其形态，不复用其实例**。三件套逐一对应：

| 机制 | `ShotSpecFacts` 既有实现 | D4 的做法 |
|---|---|---|
| 显式列常量 | `SHOT_SPEC_SELECT_COLUMNS`（`sqlalchemy_repos.py:34-44`） | `SHOT_REVISION_BINDING_SELECT_COLUMNS`（同文件，紧邻） |
| 冻结事实对象 | `@dataclass(frozen=True)`（`generation_spec.py:228-245`） | 同上（§3.9.2） |
| 签名守卫测试 | `tests/unit/test_shot_spec_projection_signature.py`（「查询列 ⊆ 授权列」） | 新增同形测试，参数化为两张表 |

不复用**同一个** dataclass 的理由：字段完全不同，合并会造出一个「有一半字段永远为空」的联合体，正是本项目一贯拒绝的形态。

#### 3.9.3 读取端口

```python
async def get_shot_revision_binding(
    self, *, project_id: str, shot_revision_id: str, tenant_id: str
) -> ShotRevisionBindingFacts | None:
```

- 显式列清单，不 `SELECT *`、不 import 项目域 ORM；
- 三个谓词全给：`entity_id = :shot_revision_id AND project_id = :project_id AND tenant_id = :tenant_id`；
- 返回 `None` 表示「不存在或不属于本租户/项目」，不区分（避免泄露他人修订是否存在）；
- 与 `get_shot_spec_for_revision` 同一事务、同一 `set_session_scope`（租户 + 组织两个维度都要注，否则 `EXISTS(projects)` 恒假——`spec_resolver.py:79-87` 记录过这个症状）。

#### 3.9.4 隔离条件（三层，缺一不可）

| 层 | 条件 | 说明 |
|---|---|---|
| 会话作用域 | `set_session_scope(tenant_id=任务租户, organization_id=任务组织)` | `app.current_tenant_id` 与 `app.current_organization_id` 同时注入；`SET LOCAL` 随事务结束清除 |
| 显式谓词 | `project_id` + `tenant_id` 全给 | 不只依赖 RLS：RLS 对超级用户/迁移连接无效，显式谓词对所有连接恒成立 |
| 列级授权 | 仅 §3.9.1 的七列 | 由 `test_least_privilege_grants.py:207` 逐列比对 |

#### 3.9.5 授权语句（示意，本次不执行）

```python
_grant(
    PROJECT_PLANNING,
    "shot_revisions",
    "SELECT",
    "跨域只读（D4）：GENERATION.REQUEST 读取已确认修订的约束绑定关系"
    "（是否 BOUND、逻辑包、版本行引用），用于从 ShotRevision 派生 GenerationSpec；"
    "不读修订正文，不写修订。",
    source="cross_domain",
    columns=(
        "constraint_pack_applicability",
        "constraint_pack_entity_id",
        "constraint_pack_id",
        "entity_id",
        "project_id",
        "shot_id",
        "tenant_id",
    ),
),
```

#### 3.9.6 三条禁止

1. **不得以 B-5 名义顺带加入**——两张表两次授权，合并即失去可核对性（裁决 §3D.1）。
2. **不得把请求里的 `constraint_snapshot_id` 当权威**——生产路径该字段必须为空（§3.3），D4 读到的 `constraint_pack_entity_id` 是唯一来源。
3. **不得为省一次查询而复用 `shot_specs` 的读面**——`shot_specs` 没有绑定列，从它推不出「绑了哪个版本行」。

---

## 4. D1：镜头覆盖完整性约束

### 4.1 为什么不用外键或 CHECK

| 方案 | 可行性 | 否决理由 |
|---|---|---|
| 外键指向 `constraint_packs.shot_ids` | 不可行 | 外键目标必须是列/列集的唯一键；`shot_ids` 是 `text[]`，数组元素不是键 |
| `CHECK` 子查询 | 不可行 | PG 的 `CHECK` 不允许子查询，也不能跨表 |
| 把 `shot_ids` 规范化为 `constraint_pack_shots` 关联表，再用外键表达 | 可行但否决 | 会产生第二事实源（数组与关联表双写），必须再加同步触发器与反向一致性校验；复杂度不低于直接触发器，且违反「一份事实一处存储」 |
| 只在 `SHOT.REVISION.CONFIRM` 应用层检查 | 否决 | 裁决 §3C.2 明文拒绝：改包覆盖范围、并发修改都绕过该检查 |

**结论**：触发器是唯一能同时覆盖「新增绑定」与「修改包覆盖范围」的库层手段。

### 4.2 方案：一个绑定侧函数 + 一个改包侧函数

两个函数都在**同一个项目域内**（`shot_revisions` 与 `constraint_packs` 同属 `project_planning`），因此不涉及跨域授权；剩下唯一的可见性门槛是 RLS。

**绑定侧**（不变量第 4、5、6 项的实际落点）

```sql
CREATE OR REPLACE FUNCTION project_planning.assert_shot_revision_constraint_binding()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    pack_status        text;
    pack_applicability text;
    pack_shot_ids      text[];
    pack_logical_id    text;
BEGIN
    IF NEW.constraint_pack_entity_id IS NULL THEN
        RETURN NEW;                     -- NOT_APPLICABLE：非空性由 CHECK 单独保证
    END IF;

    -- 可见性前置：项目行必然存在（fk_*_project_tenant 保证），因此「看不见」
    -- 只可能是会话作用域缺失或 RLS 过滤。此时不能把结论误报成「包不属于项目」。
    IF NOT EXISTS (SELECT 1 FROM project_planning.projects AS pj
                    WHERE pj.entity_id = NEW.project_id) THEN
        RAISE EXCEPTION '当前会话作用域看不到项目 %，拒绝建立约束绑定', NEW.project_id
            USING ERRCODE = '23503',
                  CONSTRAINT = 'fk_shot_revisions_constraint_pack_session_scope';
    END IF;

    SELECT p.status, p.applicability, p.shot_ids, p.constraint_pack_id
      INTO pack_status, pack_applicability, pack_shot_ids, pack_logical_id
      FROM project_planning.constraint_packs AS p
     WHERE p.project_id = NEW.project_id
       AND p.entity_id  = NEW.constraint_pack_entity_id
       FOR SHARE;                       -- 锁定至事务结束，令改包侧 UPDATE 等待（§4.3.3 前提 A）
                                        -- 用 SHARE 而非 UPDATE：同包多镜头可并发确认；
                                        -- 不得用 KEY SHARE——shot_ids 不是键列，拦不住改包。
                                        -- 本函数必须保持 VOLATILE，否则快照退回语句快照，
                                        -- 改包侧会漏看已提交绑定（§4.3.3 前提 B）。

    IF NOT FOUND THEN
        RAISE EXCEPTION '约束包版本行 % 不属于项目 %',
              NEW.constraint_pack_entity_id, NEW.project_id
            USING ERRCODE = '23503',
                  CONSTRAINT = 'fk_shot_revisions_constraint_pack_project_entity';
    END IF;

    IF pack_status <> 'ACTIVE' THEN
        RAISE EXCEPTION '约束包 % 当前为 %，只有 ACTIVE 可建立绑定',
              NEW.constraint_pack_entity_id, pack_status
            USING ERRCODE = '23503',
                  CONSTRAINT = 'fk_shot_revisions_constraint_pack_active';
    END IF;

    IF pack_applicability <> 'APPLICABLE' THEN
        RAISE EXCEPTION '约束包 % 的 applicability 为 %，不可绑定',
              NEW.constraint_pack_entity_id, pack_applicability
            USING ERRCODE = '23503',
                  CONSTRAINT = 'fk_shot_revisions_constraint_pack_applicable';
    END IF;

    IF NOT (NEW.shot_id = ANY (pack_shot_ids)) THEN
        RAISE EXCEPTION '约束包 % 未覆盖镜头 %（shot_ids=%）',
              NEW.constraint_pack_entity_id, NEW.shot_id, pack_shot_ids
            USING ERRCODE = '23503',
                  CONSTRAINT = 'fk_shot_revisions_constraint_pack_shot';
    END IF;

    IF NEW.constraint_pack_id IS NOT NULL
       AND NEW.constraint_pack_id <> pack_logical_id THEN
        RAISE EXCEPTION '修订绑定的逻辑包 % 与版本行所属包 % 不一致',
              NEW.constraint_pack_id, pack_logical_id
            USING ERRCODE = '23503',
                  CONSTRAINT = 'fk_shot_revisions_constraint_pack_logical';
    END IF;

    RETURN NEW;
END
$$;

CREATE TRIGGER trg_shot_revisions_binding
BEFORE INSERT OR UPDATE OF project_id, shot_id, constraint_pack_id,
                            constraint_pack_entity_id, constraint_pack_applicability
ON project_planning.shot_revisions
FOR EACH ROW EXECUTE FUNCTION project_planning.assert_shot_revision_constraint_binding();
```

**改包侧**（防止「绑定之后把镜头从覆盖范围里删掉」）

```sql
CREATE OR REPLACE FUNCTION project_planning.assert_constraint_pack_shot_coverage()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    -- 同上：包的项目行必然存在，看不见即会话作用域缺失。
    IF NOT EXISTS (SELECT 1 FROM project_planning.projects AS pj
                    WHERE pj.entity_id = NEW.project_id) THEN
        RAISE EXCEPTION '当前会话作用域看不到项目 %，拒绝修改约束包覆盖范围', NEW.project_id
            USING ERRCODE = '23503',
                  CONSTRAINT = 'fk_constraint_packs_shot_coverage_session_scope';
    END IF;

    -- 纪律 D-1（不得违反）：下面的扫描必须保持「零行锁」。
    -- 若改成 SELECT ... FOR SHARE / FOR UPDATE / FOR KEY SHARE，就与绑定侧构成 ABBA——
    -- 绑定侧持有修订行后请求包行，本侧持有包行后请求修订行（§4.3.2 形态乙，含精确交错）。
    -- 「不加锁会不会漏读」的答案不在这里，而在 §4.3.3 前提 B：本函数是 VOLATILE，
    -- 且 T2 取得包行锁时所有绑定方必已提交（它们持 FOR SHARE 至提交）。
    IF EXISTS (
        SELECT 1
          FROM project_planning.shot_revisions AS r
         WHERE r.project_id = NEW.project_id
           AND r.constraint_pack_entity_id = NEW.entity_id
           AND NOT (r.shot_id = ANY (NEW.shot_ids))
    ) THEN
        RAISE EXCEPTION '缩短 shot_ids 会使已绑定修订失去镜头覆盖（包 %）', NEW.entity_id
            USING ERRCODE = '23503',
                  CONSTRAINT = 'fk_constraint_packs_shot_coverage';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER trg_constraint_packs_coverage
BEFORE UPDATE OF shot_ids, project_id, entity_id
ON project_planning.constraint_packs
FOR EACH ROW EXECUTE FUNCTION project_planning.assert_constraint_pack_shot_coverage();
```

**五条实现纪律**

1. **同一个 `23503`。** 仓内先例 `d7e8f9a0b1c2:203-215` 的注释写明理由：与真外键共用错误映射，「多一个分支就是多一处记得同步」。因此不在 `classify_write_error` 里加 pack 专用分支，靠 `CONSTRAINT` 名区分具体原因。
2. **绑定侧的 `FOR SHARE` 不是可选优化。** 它是 §4.3 并发正确性的唯一依据；去掉就等于回到「两个事务各自看见旧快照」。但**改包侧则必须零行锁**——两侧要求相反，这正是 §4.3.2 的全部内容：加锁能救绑定侧，却会杀死改包侧。
3. **`INSERT` 侧不建触发器。** 新建包不可能已有绑定（绑定要求包存在，外键先拦）。
4. **`UPDATE OF` 列清单要含 `shot_id` 与 `project_id`。** 改镜头归属或改项目归属同样会让覆盖关系失效。
5. **可见性前置断言不是防御性编程，是错误归因。** 没有它，绑定侧会把「看不见」误报成「不属于项目」，改包侧会把「看不见任何修订」当成「没有违规」——后者是 fail-open（§4.9）。断言用的是 FK 已保证存在的那一行，不额外引入权限需求。

**为什么这不等于 `SECURITY DEFINER`**：两种做法都能让「看不见」暴露出来，但方向相反。`SECURITY DEFINER` 让函数**绕过** RLS 去读到数据；前置断言让函数**承认**自己读不到并拒绝。前者扩大权限面，后者缩小结论面。裁决 §3D.5 禁止的是前者。

### 4.3 锁顺序、死锁与并发

> **本节在 v1.2 被整体重写。** v1.1 的 §4.3.2 标题是「为什么今天不产生死锁」，结论是「包行锁是唯一被两条路径共同获取的锁，因此不存在环形等待」。那段**不是证明，是描述**：它把「改包侧当前不加锁」这一写法当成结构保证，也没有证明无锁侧的判定仍然有效。按 Owner 第 6 批复审意见（裁决 §3E.3），该论证**撤回**，本节按「环的必要条件」重新推导，并把结论落成不可违反的纪律。
>
> **v1.3 只做一件事：给结论加范围。** 按 Owner 第 7 批（裁决 §3F.1），甲形态排除的是**「绑定侧 ↔ 改包侧」在「修订行锁 × 包行锁」这一对上**的 ABBA，**不是**「整个数据库写入系统不存在死锁」。读者若把本节当全系统无死锁的证明引用，就是超出本节的结论范围——§4.3.2 末段列清了不在范围内的五类锁来源。

#### 4.3.0 结论摘要

| 问题 | 本轮结论 |
|---|---|
| 绑定侧与改包侧是否天然反向持锁？ | **取决于改包侧是否对修订行加锁。** 加锁即成立 ABBA（4.3.2 给出精确交错）；不加锁则环不可能存在 |
| 上一版「无 ABBA」的结论是否成立？ | 结论本身在「改包侧零行锁」这个前提下仍成立，但**原来的论证作废**——它不能排除下一个人按直觉补锁 |
| 最直觉的两条修法是否可行？ | **都不可行**：给改包侧加锁 = ABBA；应用层先锁包行 = 引入第二条相反顺序 = ABBA |
| 本设计最终形态 | **改包侧零行锁 + 绑定侧 `FOR SHARE` 持至提交**（甲形态）。正确性由两条前提保证，两条都要实测（V7/V10/V11） |
| **本节结论的作用域** | **只排除「绑定侧 ↔ 改包侧」在「修订行锁 × 包行锁」这一对上的 ABBA。** 不宣称全库写入无死锁；至少五类其它锁来源不在范围内（4.3.2 末段）。V15 的 300 轮零 `40P01` 是**补充证据**，不是证明 |
| 死锁处理 | **不得**把 `40P01` 交给 PostgreSQL 检测后重试当正常机制。出现即视为设计缺陷，回到 4.3.2 重推 |

#### 4.3.1 两条路径的 SQL、触发器时机与取锁点

触发器时机已定：两个触发器都是 `BEFORE ... FOR EACH ROW`（与仓内唯一同类先例 `d7e8f9a0b1c2:233-235` 一致）。这决定了**触发函数必然在目标行锁已被持有之后才执行**——这一点是本节全部分析的起点：**触发器内取到的任何锁，都排在「本行锁」之后，不可能提前。**

**路径 A：绑定**

```sql
-- 应用侧（既有写入点，形状不变）
UPDATE project_planning.shot_revisions
   SET constraint_pack_id = $1,
       constraint_pack_entity_id = $2,
       constraint_pack_applicability = 'BOUND'
 WHERE entity_id = $3;
-- 或 INSERT 新修订（首次确认）
```

| 时点 | 取得的锁 | 说明 |
|---|---|---|
| 语句开始 | 表级 `ROW EXCLUSIVE` | DML 常规锁，与其它 DML 不冲突 |
| 触发器之前 | **被更新元组的行锁**（UPDATE 强度） | INSERT 路径无既有元组锁，只有新元组与唯一索引项 |
| 触发器之内 | 包行 **`FOR SHARE`**（`ShareLock`） | §4.2 的 `SELECT ... FOR SHARE`；这是本节唯一的跨表行锁 |
| 持锁时长 | **至事务结束** | `FOR SHARE` 是事务级，不是语句级——这是前提 A 的全部依据 |

**路径 B：改包**

```sql
UPDATE project_planning.constraint_packs SET shot_ids = $1 WHERE entity_id = $2;
```

| 时点 | 取得的锁 | 说明 |
|---|---|---|
| 语句开始 | 表级 `ROW EXCLUSIVE` | 同上 |
| 触发器之前 | **被更新元组的行锁**（UPDATE 强度） | 包行自身 |
| 触发器之内 | **无** | 对 `shot_revisions` 只做快照读：不加锁、不等待任何行锁 |
| 持锁时长 | 包行至事务结束 | 与路径 A 无交集，除非路径 A 正在等它 |

**关键不对称**：路径 A 会**请求**第二把行锁（包行）；路径 B **不请求**任何别的行锁。这不是风格差异，而是本节唯一消环的结构原因。

#### 4.3.2 判定方法：环的必要条件 + 五种形态逐一判定

**环的必要条件**：存在两条路径 P1、P2 与两把行锁 L1、L2，使 P1 持有 L1 后再请求 L2，同时 P2 持有 L2 后再请求 L1。由此得两条推论：

- **推论 A**：某条路径若在持锁后**不请求任何其他行锁**，它不可能是环上的节点。
- **推论 B**：两条路径请求行锁的**顺序相同**时不可能成环。

把全部候选形态代入：

| 形态 | 改包侧是否请求修订行锁 | 两路径取锁顺序 | 判定 |
|---|---|---|---|
| **甲**：改包侧零行锁（本设计） | 否 | A：修订→包；B：仅包 | **无环**（推论 A）。正确性依赖 4.3.3 的前提 |
| **乙**：改包侧扫描时 `FOR SHARE` 修订行 | 是 | A：修订→包；B：包→修订 | **环（ABBA）** |
| **丙**：应用层先 `SELECT pack FOR UPDATE` 再改修订 | 是（把顺序变成包→修订） | 裸 UPDATE 路径仍是修订→包 | **环（ABBA）**，且跨层更隐蔽 |
| **丁**：归一化为关联表 + 复合外键，由 RI 触发器代取锁 | 是（对子行 `FOR KEY SHARE`） | 绑定：修订→关联行；改包删关联行：关联行→修订 | **环**，只是把环搬进 PostgreSQL 的外键机制 |
| **戊**：`DEFERRABLE INITIALLY DEFERRED` 约束触发器 | 是（推迟到 COMMIT 才取） | 同乙 | **环**，且持锁更久、失去「哪条语句写坏」的定位 |

**结论作用域（Owner 第 7 批要求，引用本节结论时必须连这段一起引用）**

上表证明的是一件事：**在「绑定侧」与「改包侧」这两条路径之间，由「修订行锁」与「包行锁」构成的那一个 ABBA 不存在。** 这个范围以外的死锁，本节既未证明，也不宣称不存在。至少还有五类锁来源在范围之外：

| 锁来源 | 谁与谁竞争 | 是否本节范围 | 处置 |
|---|---|---|---|
| `ux_shot_active_revision`（同镜头唯一活动修订） | 两个「同镜头并发确认」事务争同一索引键 | **否** | §4.3.5-3 登记；O-19 记明 `FOR SHARE` 不再顺带串行化它 |
| `uq_constraint_pack_single_active`（同逻辑包唯一 `ACTIVE` 版本） | 两个「并发激活同包新版本」事务 | **否** | §4.3.5-3 登记；方向单一，不构成 ABBA，但需应用侧幂等键 |
| 外键 RI 触发器对父/子行的 `KEY SHARE` | 任何「写子行 / 删父行」的并发对 | **否** | 形态丁已说明它自成环——但那是**第三条路径**，不在本节的两路径模型里 |
| 其它写这两张表的路径（运维脚本、批量修复、未来新接口） | 与本节两条路径交叉 | **否** | D-4：任何新路径必须先回本节判定，不得默认继承结论 |
| 同一事务内的锁升级 | 自身与另一个升级者 | **否** | D-2 只禁止了绑定路径的那一种形态，不覆盖全部升级场景 |

因此正确的表述是「**甲形态排除了本设计两条路径之间的特定 ABBA**」，而不是「系统无死锁」。这个区别不是措辞洁癖：把后者写进 ADR，下一个人遇到唯一索引引起的 `40P01` 时会去翻本节、发现「已证明无死锁」，从而把排查方向搞错。

同理，**V15 的 300 轮零 `40P01` 只能作为补充证据**——它说明「没有观察到与本节结论相反的事实」，不说明「不可能发生」。随机压测不是形式化证明，而本节的结构性结论只依赖一条：改包侧在持锁后不请求任何其它行锁（D-1）。

**乙形态的精确交错（Owner 指出的形态，此处确认成立）**

```
T1（绑定）                                    T2（缩短 shot_ids）
BEGIN;
UPDATE shot_revisions SET constraint_pack_entity_id = P
 WHERE entity_id = R;
  └ 持有 R 的行锁
  └ 触发器：SELECT ... FROM constraint_packs
             WHERE entity_id = P FOR SHARE;
      └ 请求 P 的行锁 ─────────────────────► 被 T2 持有，T1 在此等待
                                              BEGIN;
                                              UPDATE constraint_packs SET shot_ids = ...
                                               WHERE entity_id = P;
                                                └ 持有 P 的行锁
                                                └ 触发器：扫描 shot_revisions
                                                   并要求对命中行加锁
                                                    └ 请求 R 的行锁
                                                        └ 被 T1 持有
                                              ◄── T2 在此等待
                          ── 环形等待，40P01 ──
```

**丙形态为什么更危险**：它看起来是「用一把明确的锁消除竞争」的标准做法，实际是把 `P → R` 顺序引到系统里，而触发器内天然是 `R → P`。两条顺序并存，环的成立只取决于两个事务是否恰好同时进入——比乙形态更难在评审中看出来，因为其中一半的锁在应用代码里。

**丁形态为什么也不行**：删除关联行时，RI 触发器要对引用它的子行取 `FOR KEY SHARE`；插入/更新子行时，RI 要对父行取 `FOR KEY SHARE`。父子互换等待是 PostgreSQL 外键的经典死锁形态。它没有消除环，只是让环出现在数据库内部——而且更难通过读代码发现。

**戊被否决的额外理由**（与 §4.4 一致）：本不变式在每条语句结束时即可判定，不需要延迟；延迟会让「哪条语句写坏」的信息丢失，而 D1 的价值一半在可定位。延迟**不改变取锁顺序**，只延长持锁时间，因此对 ABBA 没有任何帮助。

#### 4.3.3 甲形态成立的四条前提

**前提 A：绑定侧必须持包行锁至事务结束**

若绑定侧只做普通读，改包侧的 `UPDATE` 不必等它，缩短可以在「绑定读到覆盖」与「绑定提交」之间生效 → 绑定提交后即违规。所以锁是必需的，问题是取哪一种：

| 选项 | 能否阻塞改包侧的 `UPDATE` | 同包多镜头并发绑定 | 判定 |
|---|---|---|---|
| `FOR SHARE` | **能**（`UPDATE` 需 `FOR UPDATE` 强度） | **互不阻塞** | **采用** |
| `FOR UPDATE` | 能 | 串行排队 | 可用，但牺牲吞吐（O-19） |
| `FOR KEY SHARE` | **不能**——`shot_ids` 不是键列 | — | **无效，不得使用** |
| 普通 `SELECT` | 不能 | — | 无效 |

> v1.1 写的是 `FOR UPDATE`。改 `FOR SHARE` 是**行为变更**：一个约束包通常覆盖多个镜头，批量确认时 `FOR UPDATE` 会把它们排成一队。`FOR SHARE` 保持同样的阻塞效果而允许并发。代价见 O-19：它不再顺带消除「同一镜头并发确认」在 `ux_shot_active_revision` 上的既有等待。

**前提 B：改包侧的扫描必须看到所有已提交的绑定**

T2 拿到包行锁时，T1 必然已提交（因为 T1 持 `FOR SHARE` 至提交）。但如果 T2 的扫描用的是**语句开始时的快照**，它仍会漏看 T1 的绑定 → 静默放行。这一点的依据是：plpgsql 触发器函数默认 `VOLATILE`，而 PostgreSQL 对 `VOLATILE` 函数的语义是**每条语句取新快照**（`STABLE` / `IMMUTABLE` 才沿用调用语句的快照）。

**这依赖极易被破坏**：下一次「性能优化」把函数标成 `STABLE`，快照就退回语句快照，改包侧随即 fail-open，而功能测试全部通过。因此：

- 函数必须显式保持默认 `VOLATILE`，并在注释里写明**为什么不能标 `STABLE`**；
- V7 对 `pg_proc.provolatile` 加断言（`'v'`）；
- V11 用并发实验钉死「等待结束后能看到新提交的绑定」。

**前提 C：绑定路径不得在同一事务内再更新包行**

若绑定事务在持有 `FOR SHARE` 之后又去 `UPDATE` 同一个包行，就是锁升级（`SHARE → UPDATE`）。两个同时持 `SHARE` 的事务一起升级即互为环——这是教科书形态的死锁，且完全不经过本节讨论的触发器设计。今天绑定路径不写包，所以成立；必须写进函数注释作为禁令。

**前提 D：改包侧永不加锁**

即 O-16 的纪律。它无法在运行时自证，只能靠「注释 + 静态断言 + 并发压测 + 评审清单」四件套（4.3.6）。**必须承认这是本节最脆弱的一环**：一个把 `SELECT` 改成 `SELECT ... FOR SHARE` 的改动，看起来像是修补竞争，实际是引入 ABBA。

#### 4.3.4 并发交错全枚举

| 编号 | 交错 | 谁等谁 | 终态 | 判据 |
|---|---|---|---|---|
| **甲-1** | 缩短先且已提交，绑定后开始 | 无人等待 | 绑定重读包，发现不含本镜头 → `23503 ..._shot` | 不变式成立 |
| **甲-2** | 绑定持 `SHARE` 未提交，缩短发起 | 缩短等 `SHARE` | 绑定提交后缩短扫描（新快照）看到绑定 → `23503` | 前提 A + B |
| **甲-3** | 缩短持包行锁未提交，绑定发起 | 绑定等包行 | 缩短提交后绑定重读（`EvalPlanQual`）看到新 `shot_ids` → `23503` | READ COMMITTED 重读语义 |
| **甲-4** | 两绑定并发，同包不同镜头 | **无人等待** | 均成功 | `FOR SHARE` 之间不互斥（v1.1 的 `FOR UPDATE` 在此会串行） |
| **甲-5** | 两绑定并发，同包同镜头 | 可能争 `ux_shot_active_revision` | 由既有唯一索引决定，非本设计引入 | O-16 既有边 |
| **甲-6** | 同事务先改包后绑定 | 无 | 改包触发器扫描可见本事务写入；绑定侧重读同事务版本 → `23503` | 同事务自身可见 |
| **甲-7** | 同事务先绑定后改包 | 无 | 改包扫描能看到本事务新绑定 → `23503` | 同上 |
| **甲-8** | 包状态 `ACTIVE → STALE` 与绑定并发 | 状态更新等 `SHARE`，或绑定等状态更新 | 若 STALE 先提交，绑定重读后拒绝；若绑定先提交，状态变更照常 | **与 B-4 不冲突**：B-4 管的是「绑定之后」的状态变化，不在写路径上复核 |
| **甲-9** | `INSERT` 新修订（首次确认） | 只等包行 | 同甲-1/甲-3 | INSERT 路径无既有行锁 |
| **甲-10** | 300 轮随机交错压测 | — | **0 次 `40P01`** | V15 |

#### 4.3.5 死锁不作为机制（落实 Owner 裁决）

1. **不设「捕获 `40P01` 后重试」作为正常路径。** 出现即视为设计缺陷：停止测试，抓 `pg_locks` / `pg_stat_activity` 全量快照，回到 4.3.2 重推。
2. **不得用调整手段让测试变绿**：提高 `deadlock_timeout`、降低隔离级别、加应用层重试、`ON CONFLICT DO NOTHING`——四种做法都会把环藏起来而不是消掉。
3. **两类既有边不在本项断言范围，须单独登记**：
   - `ux_shot_active_revision`（同一镜头并发确认）——v1.1 的 `FOR UPDATE` 恰好顺带串行化了它，改 `FOR SHARE` 后不再串行（O-19）；
   - `uq_constraint_pack_single_active`（同一逻辑包并发激活）——方向单一，不构成 ABBA，但需要应用侧幂等键。
   两者都不是 D1 引入的，但**不能因为「反正有 PostgreSQL 检测」就不登记**。
4. **压测必须包含状态变更**：只测「绑定 vs 缩短」会漏掉「绑定 vs 状态更新」这条路径（甲-8）。
5. **V15 的定位写死为「补充证据」**（O-25）：随机交错能发现「与本节结论相反的事实」，不能证明「不存在」。任何报告里出现「压测通过 ⇒ 无死锁」即视为举证方式错误——真正的结构性保证只有 D-1 一条，压测只是它的旁证。V15 的价值在**回归**：若有人某天给改包侧补了行锁，300 轮里出现 `40P01` 的概率很高，比代码评审更容易发现。

#### 4.3.6 四条硬纪律与落实手段

| 纪律 | 违反后果 | 落实手段（缺一不可） |
|---|---|---|
| **D-1** 改包侧函数禁止对 `shot_revisions` 加任何行锁（`FOR UPDATE` / `FOR SHARE` / `FOR KEY SHARE`） | 立即构成 ABBA | ①函数注释首行 ②静态断言：`pg_get_functiondef` 中 `shot_revisions` 段不含锁子句 ③V15 并发压测 ④评审清单 |
| **D-2** 绑定路径禁止在同一事务内更新被锁的包行 | 锁升级 → 两个升级者互为环 | 函数注释 + 评审（无法静态断言，须在 ADR 中写明） |
| **D-3** 两个触发函数必须保持 `provolatile = 'v'` | 快照退回语句快照 → 改包侧 fail-open | 注释写明理由 + V7 catalog 断言 |
| **D-4** 任何新增的、会写这两张表的路径（含运维脚本）必须先回到 4.3.2 判定 | 绕过本节全部结论 | ADR + runbook；迁移内的存量检查不得用「先锁包再改修订」的写法 |

#### 4.3.7 若 Owner 要求改包侧也加锁：唯一可行形态与代价

要让改包侧对修订行加锁而不成环，两条路径必须**同序**，即都「先包后修订」。但触发器永远是「本行先、他行后」，所以绑定侧的包锁只能由**触发器之外的代码**取。这要求：

1. 绑定写入全部收进一个数据库函数（如 `project_planning.bind_constraint_pack(revision_entity_id, pack_entity_id)`），函数内**先** `SELECT ... FROM constraint_packs ... FOR UPDATE`、**再** `UPDATE shot_revisions`；
2. 撤销对该两列的裸 `UPDATE` 授权（列级授权重构：`REVOKE UPDATE (constraint_pack_id, constraint_pack_entity_id, constraint_pack_applicability)`，其余列保留），否则旁路写入仍可构成环；
3. 改包侧维持「包 → 修订」顺序，并对命中修订行加锁；
4. 所有既有写入点（`shot_draft_service` 的确认路径、运维脚本）改走该函数。

**代价清单**：列级授权重构触及 66 个版本建立起来的表级授权模型；应用确认路径需改写并重测；运维脚本必须同步改口，漏一处即留旁路；将来第三张表出现同类需求时这套成本会重复支付。

**结论：不在本次范围。** 若 Owner 认为「改包侧零行锁」的确定性不足，这条路线须单独立项，不得在本项实施中夹带。

#### 4.3.8 本节残余

| 残余 | 性质 | 处置 |
|---|---|---|
| D-1/D-4 只能靠测试与评审守 | 运行时无法自证 | 已列为 V15 与评审清单；承认其脆弱性，不假装已消除 |
| 前提 B 依赖 `VOLATILE` 语义 | 文档保证，可被一次「优化」破坏 | V7 + 注释 + ADR |
| `FOR SHARE` 不再串行化同镜头并发确认 | 既有边的暴露面变大（O-19） | ADR 登记选择；应用侧幂等键不变 |
| 运维脚本可能绕过全部约束 | 与本设计无关的既有问题 | runbook + D-4 |
| **唯一索引 / RI / 其它路径造成的死锁** | **不在本节结论范围内**（不是缺陷，是边界） | §4.3.2 末段逐类列出；ADR 引用本节时必须连范围一起引用，不得简化成「无死锁」 |
| **V15 只能作补充证据** | 随机压测不构成形式化证明 | O-25；其真正价值是回归（补锁后压测易暴露） |

### 4.4 事务边界：为什么不用 `DEFERRABLE` 约束触发器

- 本不变式在**每条语句结束时**即可判定，不存在「事务中间必然违规、结束才合法」的场景；
- 延迟到 `COMMIT` 会让错误丢失「哪条语句写坏的」定位信息，而 D1 的价值一半在「能说清是绑定错还是改包错」；
- 迁移内置的存量审计（§4.5）已经覆盖「历史遗留」这一类，不需要靠延迟校验去兜。

**必须承认的边界**：触发器只保证「写入时成立 + 之后不会被改包破坏」，**不保证** `shots` 行本身不被改动。这一点由既有结构承担——`shots` 的删除语义是 `CANCELLED`（无 `DELETE` 授权，`db_grants.py:177-182`），行不消失，`shot_id` 归属不漂移。所以不需要第三个触发器。

### 4.5 存量数据（触发器不追溯，必须显式审计）

`CREATE TRIGGER` 不校验既有行。若库里已存在「绑定存在但包不覆盖镜头」的修订，迁移会**成功**而数据仍然违规——这是最容易被误读为「已修好」的形态。

因此 R-b 的 `upgrade()` 必须先执行 §1.3-Q3/Q4（Q3 改用 `constraint_pack_entity_id` 版本）的等价查询，非零即 `raise`。审计查询与触发器谓词必须同式：**判据只有一份**，两处不一致就会出现「审计说 0、触发器说违规」。

### 4.6 反向测试矩阵（21 条）

#### 4.6.1 先统一一类预期：「目标行不可见」时到底发生什么

v1.2 在 D1-N7 / D1-N8 里写「无 GUC ⇒ `23503 ..._session_scope`」，同时在 V5 里允许 `UPDATE 0`。**这两个预期在同一策略结构下不能并存**（Owner 第 7 批指出，裁决 §3F.2）。而且矛盾不止一处：`shot_revisions` 与 `constraint_packs` 都是 `ENABLE` + `FORCE` RLS，**凡以「本表行」为目标的 `UPDATE`，在无作用域会话里都先被 `USING` 过滤掉；目标行不进扫描结果，`BEFORE` 触发器就不会执行。**

四种形状必须分开写，因为机制不同：

| 形状 | 目标 | RLS 在哪一步生效 | 触发器是否执行 | 确定性终态 |
|---|---|---|---|---|
| **S1** | `UPDATE` 既有行，该行被 `USING` 过滤 | 扫描阶段（行不进结果集） | **否** | `UPDATE 0`，**无异常** |
| **S2** | `INSERT` 新行，新行不满足 `WITH CHECK` | `BEFORE ROW` 触发器之后 | **是** | 断言可抛 `23503 ..._session_scope`；若断言未触发则 `42501`。**先后顺序是实测项 V19，不得先写成断言** |
| **S3** | `UPDATE` 目标行可见，但 `NEW` 值指向的行不可见（跨租户搬迁、改归属） | `WITH CHECK` 阶段 | **是** | `23503 ..._session_scope`，确定性 |
| **S4** | `UPDATE` 目标行**确实不存在**（与 RLS 无关） | 无 | 否 | `UPDATE 0`，**与 S1 现象完全相同** |

**三条硬要求**

1. **`UPDATE 0` 不等于「断言成功阻止了非法修改」。** 它意味着目标行从未进入语句的写集，触发器没有被调用。把它读成「约束生效」会让整类测试变成假阳性：测试通过，覆盖却没被检查过一次。
2. **S1 与 S4 必须用差分对照区分**，否则「0 行」既可解释为 RLS 过滤，也可解释为数据不存在。对照方式：先在**已注入作用域**的会话里 `SELECT 1 ... WHERE entity_id = $1` 确认行存在；再在**无作用域**会话里，对「已确认存在的行」与「确定不存在的行」执行同一条 `UPDATE`，两者都必须得到 `UPDATE 0`。若前者报错、后者 0 行，说明过滤另有来源，须停下查原因（即 D1-N7c / D1-N8c）。
3. **只有 S3 让 `..._session_scope` 断言可达。** S1 走的是「没有作用域」，S3 走的是「作用域有，`NEW` 指向范围外」。后者可真实构造（把修订的 `project_id` 改成另一租户的项目），前者永远到不了断言。**设计必须知道断言保护的是哪一种，否则会在错误的地方期待错误**（O-24）。

> **由此对 §4.9 的连带更正**：前置断言**不是**「改包侧 fail-open」的缓解。改包侧的 fail-open 是「扫描看不到已绑定修订」，而断言检查的是 `NEW.project_id` 指向的项目是否可见——在改包路径上 `NEW.project_id` 就是包自己的项目，在对称策略下几乎恒为真。v1.2 §4.9 把断言列为该行的缓解之一是错的，本轮已改。断言的真实价值是**错误归因**：把越界写入从后置的 `42501`（`WITH CHECK` 违规）提前成可定位的 `23503 ..._session_scope`。

#### 4.6.2 矩阵（21 条）

| 编号 | 场景 | 期望 |
|---|---|---|
| D1-N1 | 同项目 / `ACTIVE` / `APPLICABLE`，`shot_ids={A}`，绑定到 B 的修订 | `23503`，`CONSTRAINT=fk_shot_revisions_constraint_pack_shot` |
| D1-N2 | 已绑定 A 后，`UPDATE` 包 `shot_ids` 去掉 A | `23503`，`fk_constraint_packs_shot_coverage` |
| D1-N3 | 包已转 `STALE` 后再建立绑定 | `23503`，`..._active` |
| D1-N4 | 包 `applicability=NOT_APPLICABLE` 时绑定 | `23503`，`..._applicable` |
| D1-N5 | 修订 `constraint_pack_id` 与版本行逻辑包不一致 | `23503`，`..._logical` |
| D1-N6 | `applicability=BOUND` 但版本引用为空 | `23514`（CHECK `ck_shot_revisions_bound_requires_pack_version`） |
| D1-N7 | 无 GUC，`UPDATE` 既有修订建立绑定（**S1**） | `UPDATE 0`，**无异常**；**不得**期望任何 `23503` |
| D1-N7c | 同一无作用域会话，目标修订 `entity_id` 确定不存在（**S4**） | 同为 `UPDATE 0`。与 N7 终态相同即证明 N7 的 0 行来自 RLS 过滤，而非数据缺失 |
| D1-N8 | 无 GUC，`UPDATE` 包缩短 `shot_ids`（**S1**，与 V5 是同一行为的两种测试层表达） | `UPDATE 0`，**无异常**；**不是** `23503 ..._session_scope` |
| D1-N8c | 同上会话，包 `entity_id` 确定不存在（**S4**） | 同为 `UPDATE 0`（差分对照） |
| D1-N9 | GUC=租户 A，`UPDATE` **可见**修订把 `project_id` 改为租户 B 的项目（**S3**） | `23503`，`CONSTRAINT=fk_shot_revisions_constraint_pack_session_scope`——断言在 `WITH CHECK` 之前给出可归因错误 |
| D1-N10 | 无 GUC，`INSERT` 新修订并带版本引用（**S2**） | 终态为 `23503 ..._session_scope` 或 `42501` 之一，**必须记录是哪一种**；先后顺序由 V19 判定 |
| D1-P1 | `shot_ids={A,B}`，绑定 B | 允许 |
| D1-P2 | `NOT_APPLICABLE` + 版本引用 `NULL` | 允许 |
| D1-P3 | 同事务内新建包再绑定 | 允许 |
| D1-C1 | 两连接并发：绑定先提交，缩短后开始（= V10 的无等待版） | 缩短必须拒绝；终态 Q3 为 0 行 |
| D1-C2 | 两连接并发：缩短先锁包行并**进入等待**，绑定提交后才继续扫描（= V11） | 缩短必须拒绝。**若成功，则「改包侧零行锁」形态不成立**，须回 §4.3.7 |
| D1-C3 | 300 轮随机交错：绑定 / 缩短 / 状态变更 / 同镜头并发确认（= V15） | **0 次 `40P01`**；每轮终态 Q3 为 0 行。**仅作补充证据**（O-25） |
| D1-L1 | 静态断言：`pg_get_functiondef` 中改包侧函数对 `shot_revisions` 的引用不含锁子句（§4.3.6 D-1） | 不含 `FOR UPDATE` / `FOR SHARE` / `FOR KEY SHARE` |
| D1-L2 | 静态断言：两函数 `provolatile='v'`（§4.3.6 D-3） | 均为 `'v'`；出现 `'s'` 即失败 |
| D1-R1 | `downgrade` R-b 后重放 D1-N1 | **成功写入**——证明测试确实打在触发器上，而非别处的偶然拒绝 |

> D1-R1 是刻意加的：只测「该拒的拒了」无法排除「因为别的原因拒了」。撤掉触发器后能写进去，才证明拒绝来自 D1。
>
> **N7/N7c/N8/N8c 的定位已改变（v1.3）**：v1.1 说它们「把 §4.9 的 fail-open 风险变成可执行断言」，这句**不成立**——它们确认的只是一个较弱的性质：无作用域时写入**不落地**（0 行）。fail-open 的真正判据是「包可见但修订不可见」这一不对称情形，只能由 V11（真实并发）与 V20（策略不对称夹具）直接判定，V14 只是文本同形的代理。**把 `UPDATE 0` 当成「覆盖校验生效」就是 §3F.2 禁止的解释。**
>
> N7/N7c/N8/N8c/N10 必须用**非豁免角色 + 无 GUC** 构造，超级用户跑这几条会「通过」——那正是裁决 §3D.5 第 3 条禁止的伪证。

### 4.7 与 B-1 的关系：一套机制，不是两套

裁决 §3C.3 把「绑定时 `ACTIVE`」「包侧 `APPLICABLE`」「镜头覆盖」三项都放在库层触发器。本设计把它们合并进**同一个函数**（§4.2），原因：

- 三次 `SELECT` 合为一次，锁只取一次，三条判据看到的是同一行版本；
- 若拆成三个触发器，PG 按名称顺序触发，三者之间没有快照一致性保证，反而制造新的交错窗口；
- 错误码族统一，证据链上 `CONSTRAINT` 名即可定位拒绝原因。

**撤销/失效不受影响**：改包侧触发器只挂 `UPDATE OF shot_ids, project_id, entity_id`，`status` 变化（`ACTIVE → STALE/SUPERSEDED/REVOKED`）不触发任何校验——这是 B-4=B 的库层表达，须由测试钉住（§5.2）。

### 4.8 RLS 与执行身份：验证方案（阻断项，**V0～V20 全部未执行**）

**要证的六件事**（裁决 §3D.5、§3E.4）：

1. 触发器内 `SELECT` 在**真实业务角色**下能否看到目标行；
2. 两个函数是否以**调用者身份**执行（`prosecdef = false`）；
3. 绑定侧 `FOR SHARE` 在 `READ COMMITTED` 下的阻塞与**等待后重读**行为；
4. 改包侧在**可见性不对称**（包可见、修订不可见）时是否静默放行——注意这与「无会话作用域」不是同一件事：无作用域时目标行本身不可见，语句 `UPDATE 0`，什么也不写（§4.6.1-S1）；真正的 fail-open 需要不对称，见 V20；
5. 改包写路径对 `shot_revisions` 的 `SELECT` 依赖是否真实存在、现有授权是否满足；
6. 触发器函数保持 `VOLATILE`（§4.3.3 前提 B）与两表租户值一致性（§4.9）。

**环境事实（已核实，不含推断）**

| 事实 | 依据 |
|---|---|
| 两表策略由**同一个** `_row_visibility()` 生成：`tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid` **且** `EXISTS (SELECT 1 FROM projects p WHERE p.entity_id = <本表>.project_id AND p.tenant_id = <本表>.tenant_id)` | `d7e8f9a0b1c2:106-121`；`a13b0c1d2e3f:108-129`；`packages/shared/rls.py:49-55` |
| 两表策略均 `ENABLE` + `FORCE`，且迁移动机写明「真正的运行时防线是启动期 `verify_rls_enforcement`」 | `d7e8f9a0b1c2:348-352`；`a13b0c1d2e3f:456-464` |
| `project_planning_role` 对 `shot_revisions` **已持 `SELECT`**（本域自有条目），改包侧触发器不需要新增授权 | `packages/shared/db_grants.py:186-192` |
| 启动期探测**只抽 3 张表**（`projects` / `asset_versions` / `status_transitions`），**不含** `constraint_packs` 与 `shot_revisions` | `packages/shared/rls.py:196-206` |
| `SET LOCAL` 为事务级注入，事务结束自动清除 | `packages/shared/rls.py:5-10` |

> **由第四条直接得出的结论**：「服务能正常启动」**不蕴含**本项两表策略生效。V0 必须直接查 catalog，不得引用启动日志作为证据。这是 O-17，也是「看起来有验证其实没有」的典型形态。

#### 4.8.1 V0：环境前提（不通过则 V1～V20 全部无效）

| 断言 | 查询 | 期望 |
|---|---|---|
| 连接角色是业务角色 | `SELECT current_user` | `project_planning_role`（或该域实际业务角色），**不得是** `postgres` |
| 不是超级用户 | `SELECT rolsuper FROM pg_roles WHERE rolname = current_user` | `false` |
| 不带 `BYPASSRLS` | `SELECT rolbypassrls FROM pg_roles WHERE rolname = current_user` | `false` |
| 两表已启用并强制 RLS | `SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname IN ('constraint_packs','shot_revisions')` | 两行均 `true` / `true` |
| 两表各恰一条策略 | `SELECT tablename, policyname, cmd, qual, with_check FROM pg_policies WHERE tablename IN (...)` | 各 1 行；`cmd='ALL'`；`qual` 除表名外逐字相同 |
| 目标函数以调用者身份执行 | `SELECT proname, prosecdef, provolatile FROM pg_proc WHERE proname IN ('assert_shot_revision_constraint_binding','assert_constraint_pack_shot_coverage')` | `prosecdef=false`；**`provolatile='v'`** |

#### 4.8.2 验证矩阵（角色 / 策略 / 操作 / 预期 / SQLSTATE / 并发 / 状态）

| 编号 | 类别 | 角色与前置 | 操作 | 预期（正向 / 反向） | 期望 SQLSTATE 或观测 | 并发 | 状态 |
|---|---|---|---|---|---|---|---|
| V0 | 环境 | 业务角色；无 GUC 要求 | 4.8.1 的六组 catalog 查询 | 六行全部符合 | — | 无 | **未执行** |
| V1 | 可见性·正 | `project_planning_role`；GUC=租户 A | 绑定 A 项目内 `ACTIVE`/`APPLICABLE` 且覆盖本镜头的包 | **成功**写入 | 无异常 | 无 | **未执行** |
| V2 | 可见性·反（**S1**） | `project_planning_role`；**GUC 未设** | `UPDATE` 既有修订建立绑定 | **`UPDATE 0`，无异常**——目标行被 `USING` 过滤，触发器不执行 | 0 行；**不期望任何 SQLSTATE** | 无 | **未执行** |
| V2b | 可见性·反（**S1**） | 同上；**GUC 设为空串** | 同上 | 与 V2 同（`NULLIF` 归一为空 ⇒ 谓词为 NULL ⇒ 无行可见） | 0 行 | 无 | **未执行** |
| V2c | 差分对照（**S4**） | 同 V2 | 同上，但 `entity_id` 确定不存在 | 同为 `UPDATE 0`；与 V2 终态相同即证明 V2 的 0 行来自 RLS 过滤 | 0 行 | 无 | **未执行** |
| V2d | 断言可达面（**S3**） | GUC=租户 A | 把可见修订的 `project_id` 改为租户 B 的项目 | **拒绝**，且约束名为 `..._session_scope`（断言在 `WITH CHECK` 之前） | `23503` + `fk_shot_revisions_constraint_pack_session_scope` | 无 | **未执行** |
| V3 | 隔离·反（**S3 的另一支**） | GUC=租户 A；包属于租户 B | 绑定他租户的包（修订与项目都可见） | **拒绝**；落到「包行不可见 ⇒ `NOT FOUND`」分支，约束名 `..._project_entity`；文本除调用方已提供的 `entity_id` 外不得出现包的其它属性 | `23503` + `fk_shot_revisions_constraint_pack_project_entity` | 无 | **未执行** |
| V4 | 阻断·正 | GUC 正常；包已绑定镜头 A | `UPDATE constraint_packs SET shot_ids` 去掉 A | **拒绝** | `23503` + `fk_constraint_packs_shot_coverage` | 无 | **未执行** |
| V5 | 阻断·无作用域（**S1**，与 D1-N8 同一行为） | GUC 未设 | 同上 `UPDATE` | **`UPDATE 0`，无异常**。若观察到 `23503 ..._session_scope`，说明目标行可见（策略不对称）——**停下查 V14**，不得记为通过 | 0 行 | 无 | **未执行** |
| V6 | 执行身份 | 任意 | `pg_get_functiondef` 检查两个函数 | 无 `SECURITY DEFINER`；无 `SET search_path`；**函数体未被标 `STABLE`** | `prosecdef=false`、`provolatile='v'` | 无 | **未执行** |
| V7 | 语义前提 | 任意 | 断言 `provolatile='v'`（**独立于 V6 单列**，因为这是不变式前提而非风格） | 均为 `'v'`；若出现 `'s'` 则**前提 B 失效**，必须停下重设计 | `pg_proc.provolatile` | 无 | **未执行** |
| V8 | 行锁形态 | **五类登记连接**（A 持锁者 / B 等待者 / 第三连接观察 L1～L3 / 第四连接探一 / 第五连接探二）；A 执行绑定未提交；**除登记连接外无竞争者**（P2a，采样早于探针） | 按 **§4.8.4**：每条探针**先做前置可见性检查**，再跑 `NOWAIT` 探针二元组；L1/L2/L3 在探针之前采样。**路径由第 3 步的 B 终态决定：等待 ⇒ 路径 A（走探针）；A 未提交期间完成 `UPDATE 1` ⇒ 路径 B（走 B1～B5，不跑探针）；仍在执行且无 `Lock` ⇒ 空窗** | **路径 A**：A 持包行 `SHARE` 至事务结束；B 的 `UPDATE` 在该行上等待，且**采样前已确认 B 进入 `wait_event_type='Lock'`**（P2c，唯一信号；含轮询上限与首次观测时刻）；**前置检查两探针均恰 1 行且主键=P**；探一得 `55P03`（异常终态）、探二恰 1 行且主键=P。<br>**路径 B**：B1～B5 五项齐（A 持锁 / A 未提交 / 同一 `entity_id=P` / 时序成立 / 时序可复核），**其中 B1 须由 B1a～B1f 证明「A 本次真的进入了取锁分支」——A 的语句原文与绑定参数、`SET` 含 `UPDATE OF` 五列之一、`NEW.constraint_pack_entity_id = P`、**A 会话运行时的 `session_replication_role` ∈ {`origin`, `local`}**、A 会话内回读 `applicability='BOUND'`、A 事务在 `constraint_packs` 上的表级锁**精确为 `RowShareLock`**、**`pg_trigger.tgfoid` 指向 `project_planning.assert_shot_revision_constraint_binding()` 且触发器定义四项核对通过****，**不要求探针、不要求 P2a / P2c** | 按 §4.8.4 **判定规则 1～7（仅路径 A）** 与 **B1～B5（路径 B）**；**探二 `55P03` 是有效负向锁证据（⇒ 失败），不再由规则 3 归入无效**；**规则 4 只判「继续核验」，唯一产出「通过」的是规则 7**；**不以 `pg_locks` 出现元组锁记录为判据，不以探针「未报错」为判据**；**前置检查 0 行 / 探针 0 行或多行或主键≠P / 七项必录缺项 / A 窗口证据缺失 / A 执行证据组 A-E1～A-E8 缺项 / B1b 分支入口不成立（含 A 会话 `session_replication_role` 为 `replica`）/ B1d 的表级锁不是 `RowShareLock` / B1f 的 `tgfoid` 绑定身份或触发器定义四项不符 ⇒「无效」**，须修夹具后换新编号重跑；**这些是夹具或取证缺陷，不得记失败** | 是 | **未执行** |
| V9 | 交错·缩短先 | 两连接 + 屏障：B 先 `UPDATE` 包不提交 | A 执行绑定 | A 阻塞；B 提交后 A 报拒绝；终态 Q3=0 | `23503 ..._shot` | 是 | **未执行** |
| V10 | 交错·绑定先 | 两连接 + 屏障：A 绑定不提交（持 `SHARE`） | B `UPDATE` 包缩短 `shot_ids` | B 阻塞；A 提交后 B **必须拒绝** | `23503` + `fk_constraint_packs_shot_coverage` | 是 | **未执行** |
| V11 | **等待后快照刷新** | 与 V10 同构，但顺序刻意让 B 的 `UPDATE` **先发出并进入等待** | A 提交后 B 继续执行其扫描 | B **必须看到 A 的绑定并拒绝**。若 B 成功 → 快照陈旧 → **甲形态不成立**，回到 §4.3.7 | 拒绝为通过；成功为失败 | 是 | **未执行** |
| V12 | 隔离级别 | `REPEATABLE READ` 下重做 V9 | — | `40001`；应用按既有重试策略处理，不得吞成业务失败 | `40001` | 是 | **未执行** |
| V13 | 授权耦合 | 临时角色：有 `UPDATE constraint_packs`、**无** `SELECT shot_revisions` | 执行 V4 的缩短 | `42501`（**不是** `23503`，也不是静默通过） | `42501` | 无 | **未执行** |
| V14 | 策略同形守卫（T-RLS） | 任意 | 比较两表 `pg_policies.qual`，把表名替换为占位符后逐字比对 | **完全相等** | 相等 | 无 | **未执行** |
| V15 | 死锁压测 | 两至四连接 | 300 轮随机交错：绑定、缩短、状态变更、同镜头并发确认 | **0 次 `40P01`**；每轮终态 Q3=0 | 出现 `40P01` 即失败，抓 `pg_locks` 快照后回 §4.3.2 | 是 | **未执行** |
| V16 | 租户值一致性 | 任意（可用迁移角色造数） | 构造「修订与包同 `project_id` 但 `tenant_id` 不同」的行 | **拒绝**——两表都用 `(project_id, tenant_id) → projects` 复合外键，不可能存在这种行 | `23503`（归属外键） | 无 | **未执行** |
| V17 | 触发器绑定与定义核对 | 任意（**须在 V8 第 1 步之前跑完**） | ① **绑定身份用 OID，不用文本**：`SELECT t.tgfoid, (t.tgfoid = 'project_planning.assert_shot_revision_constraint_binding()'::regprocedure::oid) AS oid_match, p.oid, n.nspname, p.proname, pg_get_function_identity_arguments(p.oid) AS identity_args FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid JOIN pg_namespace n ON n.oid = p.pronamespace WHERE t.tgrelid = 'project_planning.shot_revisions'::regclass AND t.tgname = 'trg_shot_revisions_binding'`；② `SELECT tgname, tgenabled, tgtype, tgisinternal, tgconstraint, tgdeferrable, tgattr::text AS tgattr_raw, (tgqual IS NOT NULL) AS has_when, pg_get_triggerdef(oid) FROM pg_trigger WHERE ...`（人类可读核对）；③ **`tgattr` 经 `pg_attribute.attnum` 映射出列名**再与 §4.2 的 `UPDATE OF` 五列逐一比对（查询见 §4.8.4「查询三 3c」；**空 `tgattr` ＝「不限列」，判不符**）；④ `SELECT pg_get_functiondef(tgfoid) FROM pg_trigger WHERE ...`——**按 `tgfoid` 取定义，不按函数名取** | 两个触发器存在、`tgenabled='O'`、`tgisinternal = false`（**内部触发器不豁免 `session_replication_role`；`true` 说明撞上系统生成对象，绑定身份不成立**）；**`oid_match = true`**（`tgfoid` 与 `'project_planning.assert_shot_revision_constraint_binding()'::regprocedure::oid` **相等**，**不得以 `tgfoid::regprocedure::text` 的文本相等代替**——`regprocedure` 输出随 `search_path` 变化）；`tgtype` 解出 **BEFORE + ROW + INSERT + UPDATE（= 23），且不含 DELETE / TRUNCATE / INSTEAD**；`tgattr` **非空且经映射恰为五列** `project_id, shot_id, constraint_pack_id, constraint_pack_entity_id, constraint_pack_applicability`；`has_when = false`（**无额外 `WHEN`**）；`tgconstraint = 0`、`tgdeferrable = false`；列清单含 `shot_id` 与 `project_id` | catalog 断言 | 无 | **未执行** |
| V18 | 反向证明 | 迁移角色 | `downgrade` R-b 后重放 D1-N1 | **成功写入**——证明拒绝确实来自 D1，而非别处偶然拒绝 | 无异常 | 无 | **未执行** |
| V19 | 触发器与 `WITH CHECK` 先后（**S2 的实测判据**） | 非豁免角色；GUC 未设；目标表 `shot_revisions`；`BEFORE ROW` 绑定触发器启用；函数临时在**首部**加带唯一 id 的 `RAISE NOTICE`（事务内 `CREATE OR REPLACE`，结束 `ROLLBACK`）；**按 N1～N6 建立观测链** | `INSERT` 新修订并带版本引用（`client_min_messages=notice`）；**先跑 N5 阳性对照**证明捕获通路可用，再跑失败路径 | 记录四件事：阳性对照是否捕获、失败路径 NOTICE 是否出现、最终 SQLSTATE、`WITH CHECK` 是否被越过。`23503` ⇒ 断言先于 `WITH CHECK`；`42501` 且有 NOTICE ⇒ 触发器执行但未拒绝（夹具未覆盖目标形状）；`42501` 且无 NOTICE ⇒ **须先排除观测链丢失**，才能判「触发器未执行」 | `23503` 或 `42501`（**必须记录哪一个 + NOTICE 是否出现 + 阳性对照结果**）；阳性对照失败 ⇒ **V19 无效** | 无 | **未执行** |
| V20 | 策略不对称夹具（fail-open 直接判定，**负向控制**；**不得作为并发安全证据**） | **仅专用、可销毁的测试库**；不得连生产库、不得连共享开发库；**不进 CI**；迁移/策略管理角色（仅该库授权）+ 非豁免业务角色（`SET ROLE` 切换）；**单个业务执行会话**，全程同一租户 GUC=租户 A；**R4 另用一条独立观察连接**（只读，不执行业务） | **三阶段九步**（协议见 §4.8.5）：**阶段 0 准备**——①正常策略下建立**有效绑定**并 `COMMIT` 存证 → ②存基线快照；**阶段 1 夹具（单事务）**——③`BEGIN` + `ALTER POLICY` 把 `shot_revisions.qual` 改 `false` → ④`SET ROLE` 验证「包行可见 ∧ 已绑定修订行不可见」→ ⑤缩短 `shot_ids` → ⑥`ROLLBACK`；**阶段 2 复原核验**——⑦新只读事务内按 R1～R3 核验 → ⑧**结束该只读事务** → ⑨**独立观察连接**核 R4 | 缩短**成功** ⇒ O-14 的 fail-open 被实证（**预期观测，不是缺陷发现，不构成 D1 通过**）；缩短**被拒** ⇒ 还有第二道防线，须查清哪一道；④不成立 ⇒ **夹具没造出目标条件，本次作废**（不是「缩短被拒」）；R1～R4 任一不通过 ⇒ 夹具未复原，**本次结果作废** | 成功（夹具下的预期） | **否** —— **负向实验期间只有一个业务执行会话**，不是「整个过程只有一条连接」：阶段 0 提交数据夹具、阶段 1 单事务改策略并 `ROLLBACK`、阶段 2 新只读事务做复原核验，R4 用**独立观察连接**（只读，不执行业务、不持目标行锁，**不是并发业务参与者**，故不改变本列结论）。`ALTER POLICY` 取 `ACCESS EXCLUSIVE` 会串行化该表，**并发时序一律归 V11**；**不得据此改回两连接并发执行** | **未执行**（受控环境，不入 CI） |

#### 4.8.3 三种可能的结论与对策

| 观测 | 结论 | 对策 |
|---|---|---|
| V1 通过，V2/V4/V5/V10/V11 符合预期 | 调用者身份 + 前置断言 + 零行锁前提全部成立 | 按本设计实施，**不加** `SECURITY DEFINER` |
| V1 **失败**（正常作用域下仍看不见包） | 两表策略不同形，或组织维度未注入 | 修策略/注入点，**不是**加 `SECURITY DEFINER` |
| **V11 失败**（等待结束后仍看不到新提交的绑定） | 快照陈旧 ⇒ 改包侧判定无效 ⇒ 甲形态不成立 | **停止实施**，回到 §4.3.7 的替代路线（唯一可行形态），并重新报批 |
| V5 呈现 `UPDATE 0` | **这是预期**（S1：目标行被 `USING` 过滤，触发器不执行），不是「断言部分生效」 | 登记为**硬性**运维约束：任何 `shot_ids` 修正必须在注入作用域的会话中执行，且**必须校验影响行数**——此时没有任何异常兜底，0 行与成功在调用方看来同样「无错误」 |
| V13 呈现 `42501` | 「改包写路径需要 `shot_revisions` 的 `SELECT`」被证实 | 现有授权已满足（O-18）；写进授权矩阵注释，**不新增授权** |

**结论先行不成立**：上表第一行是本设计的期望，但 V0～V20 一条都没跑过，因此**本包没有任何一处写「实测通过」**。V11 尤其关键：它是「改包侧零行锁」能否成立的唯一判决点，而不是一条补充测试。

**另有两处不构成「通过」的结果**：V18（撤掉触发器后能写入）证明的是「拒绝来自 D1」，不是 D1 有效；V20（缩短成功）证明的是「fail-open 可以复现」，不是 D1 失效或有效。两者都是**判据的校准**，不是结论。

#### 4.8.4 V8 的观测协议：为什么不能用 `pg_locks` 判

**先纠正一处事实性错误**（v1.2 §4.8.2-V8 写的「`pg_locks` 出现对包行的 `ShareLock`」）。PostgreSQL 的行级锁**不保存在共享内存的锁表**里，而是写在元组头的 `xmax` 与 infomask 锁位中。因此：

| 说法 | 是否正确 | 说明 |
|---|---|---|
| 行锁会在 `pg_locks` 里以「对某行的 `ShareLock`」出现 | **错** | 不存在这种记录形态。`pg_locks` 里 `relation` 级记录是**表锁**；`tuple` 级记录只在等待方能定位到具体元组时可能出现 |
| 等待方能定位到元组时，`pg_locks` 可能有一条 `locktype='tuple'` 的**未授予**记录 | 对，但**不稳定** | 出现与否随版本与时机变化，**缺失不得判失败** |
| 等待行锁的事务对**持锁方的事务 ID** 持一条 `ShareLock`、`granted=false` | 对，且**稳定** | 这是「行锁等待」在锁表里的可观察投影 |
| 持锁方对**自己的事务 ID** 持 `ExclusiveLock` | 对，且稳定 | 与上一条合起来即构成可核对的等待关系 |

**判据分四层：前三层证明「谁在等谁」，第四层才证明「锁的模式是 `SHARE`」**

| 层 | 观测 | 通过条件 |
|---|---|---|
| L1 等待存在 | `pg_stat_activity` 中 B 的 `state` / `wait_event_type` / `wait_event` | `wait_event_type='Lock'`，且 B 正在执行那条 `UPDATE`。**`wait_event` 取值只记录、不硬断言**（随版本可能是 `transactionid` 或其它） |
| L2 等待对象 | `pg_blocking_pids(B.pid)` | 返回 A 的 pid。这一项直接回答「谁在挡它」，不依赖锁表细节 |
| L3 xid 关系 | `pg_locks` 中两条同 `transactionid` 的记录：B 侧 `mode='ShareLock'`、`granted=false`；A 侧 `mode='ExclusiveLock'`、`granted=true` | 两条同时存在 |
| L4 模式强度 | **第四、第五连接**（同租户 GUC）的探针二元组见下——**第三连接只做 L1～L3 的只读观察，不跑探针** | 两条同时满足 |

> **L3 的适用边界**：V8 的场景里只有 A 一个持锁者，元组头的 `xmax` 直接存 A 的 xid，等待因此落在 `transactionid` 上，L3 可用。若同一行同时有多个 `SHARE` 持有者（例如批量确认多个镜头落在同一个包上），`xmax` 可能变成 multixact，等待不再以 `transactionid` 记账——此时 **L3 不适用，改以 P2a 的替代证据（除登记连接外无竞争者 + `pg_blocking_pids` 只指向 A）+ L2 + L4 判定**，并把「L3 为何不适用」的判定依据记进报告。**不要因为 L3 查不到就判 V8 失败，也不得据此判 P2 不成立**（见前提表中的 **P2b**）——那是把实现细节当成判据。

**L4 为什么必须是二元组**：单条探针只能证明「有某种行锁」，证明不了「是 `SHARE`」。

| 探针（第四、第五连接，均带 `NOWAIT`） | 与 `SHARE` 的关系 | 期望 | 排除的形态 |
|---|---|---|---|
| `SELECT ... WHERE entity_id = P FOR NO KEY UPDATE NOWAIT` | 冲突 | **`55P03`**（`lock_not_available`） | 持锁强度低于 `NO KEY UPDATE`（即 `KEY SHARE` / 无锁） |
| `SELECT ... WHERE entity_id = P FOR SHARE NOWAIT` | 相容 | **成功** | 持锁强度高于 `SHARE`（即 `NO KEY UPDATE` / `UPDATE`） |

两条合起来把模式**夹在 `SHARE` 上**——这正是设计依赖的那一档：足以挡住改包侧的 `UPDATE`（它需要 `NO KEY UPDATE` 强度），又不让两个绑定事务互相阻塞。

**判定模型：三条路径，每条有自己的证据条件（v2.0 根因重写）**

L4 要验证的是**指定目标行上的锁兼容性**，不是「SQL 是否正常返回」。但 v1.9 之前用「一组全局前提 + 一张通用三分表」描述 V8，有两个结构性缺陷，都是逻辑问题、不是文字问题：

1. **路径 B 的前提在执行顺序里不可取得。** 路径 B 要求在「A 未提交、B 完成 `UPDATE 1`」时终止（执行顺序第 3 步），而 P1a / P1b 来自第四、第五连接的探针（第 5 步）。要求路径 B 满足 P1a / P1b，等于要求它在终止之后继续执行——**这条路径不可执行**。
2. **失败路径被成功路径的前提压住。** P2a / P2c 描述的是「B 在等、且等的是 A」，而路径 B 的本质是「B 没有等就完成了」。把两者写成失败的前提，会把**已经发生的有效反证判成无效**。

因此 V8 的判定不是「一张表」，而是**三个入口，各自独立**。入口由执行顺序第 3 步的观测决定，**互不回流**：

| 入口 | 触发观测（第 3 步） | 证据基础 | 可选终态 |
|---|---|---|---|
| **路径 A（成功证据）** | B 进入 `wait_event_type='Lock'`、`state='active'`、`query` 为目标 `UPDATE` | L4 探针二元组 + P1a / P1b / P2a / P2c / P2b | 通过 / 失败（探针终态型）/ 无效 |
| **路径 B（有效反证）** | B **在 A 未提交、仍持锁期间**完成 `UPDATE 1` | **B1～B5 五项自有证据；不使用 L4 探针** | 失败 / 无效 |
| **空窗（不是反证）** | B 仍在执行，轮询上限内从未出现 `Lock` | 无——本次没有产生观测 | 无效 |

> **三条路径不得合并成一句「未见到 `Lock` 一律无效」**，也不得把路径 B 判成「前提不成立」。路径 B 与路径 A 测的不是同一件事：路径 A 测**锁的强度**，路径 B 测**锁是否真的起了作用**。

**路径 B 的五项自有证据（B1～B5；**其中 B1 拆为 B1a～B1f 六项子证据**，见下「B1 的证据身份链」）**

路径 B 回答的问题是「A 持锁且未提交时，B 是否仍然完成了目标 `UPDATE`」，不是「A 持的是不是 `SHARE`」。它必须由 **A 与 B 自己的执行证据** 证明，不得借用第 4、5 步的探针：

| 项 | 必须证明的事 | 可采证据 | 不成立时 |
|---|---|---|---|
| **B1 A 持锁** | A 的绑定语句已在目标包行 `P` 上取得 `SHARE`，并持有至事务结束 | **拆为 B1a～B1f 六项，见下「B1 的证据身份链」——原「语句成功 + 命令标签 + 未抛 `23503` + catalog 含 `FOR SHARE`」四项不足以证明本项**（v2.1 修 P0-4） | **无效**（记 B1） |
| **B2 A 未提交** | B 完成 `UPDATE 1` 的那一刻，A 的事务仍未结束 | ① B 的完成时刻；② 同一时刻的 `pg_stat_activity` 采样中 A 的 `xact_start` 非空、`backend_xid = X_A`、`state IN ('active','idle in transaction')`；③ A 的 `COMMIT` 时刻**晚于** B 的完成时刻（**该时刻在第 6 步取得——路径 B 虽不做采样与探针，但 A 仍须提交以给出时间上界**）。**三个时刻一律取同一实例的 `clock_timestamp()`** | **无效**（记 B2） |
| **B3 目标同一行** | B 操作的是同一个 `entity_id = P` | ① B 的语句原文逐字落纸（含常量 `P`），目标表 `constraint_packs`；② B 在同一事务内先跑**普通** `SELECT entity_id WHERE entity_id = P`（不带 `NOWAIT`；MVCC 读不阻塞），返回**恰 1 行且主键 = P**；③ B 的命令标签为 `UPDATE 1`；④ `entity_id` 是该表主键 ⇒ 1 行必然就是 `P` | **无效**（记 B3） |
| **B4 时序成立** | B 的完成落在 A 的未提交窗口内 | B 的语句开始 / 完成时刻均晚于 A 的 `xact_start`、早于 A 的 `COMMIT` 时刻 | **无效**（记 B4） |
| **B5 时序可复核** | 全过程可按时间重放 | 第 1～3 步的事件日志（各会话 pid / xid / 语句 / 时刻）、第 3 步的轮询记录、A 的 `COMMIT` 时刻 | **无效**（记 B5） |

**B1 的证据身份链（B1a～B1f；v2.1 修 P0-4）**

> **为什么 B1 不能停在那四项。** v2.0 的 B1 用「A 的语句成功 + 命令标签 `UPDATE 1` + 未抛 `23503` + catalog 含 `FOR SHARE`」证明「A 已在 `P` 上取得 `SHARE`」。这条推理漏掉了「本次到底走没走进 `SELECT ... FOR SHARE`」这一环，而 §4.2 的函数有两条**在取锁之前**就绕开的口子：
>
> 1. **提前返回**：函数首句是 `IF NEW.constraint_pack_entity_id IS NULL THEN RETURN NEW;`——修订行为 `NOT_APPLICABLE`（`constraint_pack_entity_id` 为空）时，`SELECT ... FOR SHARE` **根本不执行**；A 的语句照样成功、命令标签照样是 `UPDATE 1`、照样不抛 `23503`。
> 2. **根本不触发**：触发器声明为 `BEFORE INSERT OR UPDATE OF project_id, shot_id, constraint_pack_id, constraint_pack_entity_id, constraint_pack_applicability`——A 的 `SET` 列表若不含这五列中的任何一列，`UPDATE` 即使改到了目标修订行也**不会触发**本函数，同样不产生任何 `SHARE`。
>
> 两种情形的后果相同：**`P` 上没有 `SHARE` 锁，B 完成 `UPDATE 1` 是正常现象**。把它记成「D1 未生效」不是假阳性也不是假阴性，而是**把夹具错误记成了被测行为的失败**——结论方向错、责任也错（改夹具的事被记成改设计的事）。因此「本次进入取锁分支」必须是**独立取证的子项**，不能由「语句成功」代替。

| 项 | 必须证明 | 可采证据（含取证方式） | 不成立 / 缺项时 |
|---|---|---|---|
| **B1a 语句与参数身份** | A 实际发出的语句原文、绑定参数值、以及该事务内的完整语句清单 | ① 客户端日志：A 发出的 SQL 全文（字面量或占位符 + 实际参数值）；② 服务端 `pg_stat_activity.query` 快照（A 语句运行期间由第三连接采，`state='active'`），与 ① 逐字比对；③ A 的 `pg_backend_pid()`、`backend_xid`、`xact_start`；④ **A 事务内的全部语句清单**，用于证明**不含其他对 `constraint_packs` 的加锁语句**（B1d / B1e 的前提 P4）；⑤ 命令标签（`UPDATE 1` / `INSERT 0 1`） | **无效**（记 B1a） |
| **B1b 分支入口条件**（含**运行时 GUC**，v2.2 补） | 本次触发器**被触发**，且执行瞬间 `NEW.constraint_pack_entity_id` **非空且等于 `P`**；**并且 A 会话在本次执行时确实处于会让该触发器执行的复制角色** | ① 语句形态判定：`INSERT` ⇒ 触发器必然触发（`UPDATE OF` 限制不适用）；`UPDATE` ⇒ **`SET` 列表必须含 §4.2 `UPDATE OF` 五列之一**——「列出现在 `SET` 里」即触发，**不要求值发生变化**；② `NEW.constraint_pack_entity_id` 的取值来自 B1a 的 `SET` 表达式 / 绑定参数，须逐字等于 `P`；③ 据此排除提前返回：`entity_id` 非空 ⇒ 函数首句的 `IF ... IS NULL` 不成立；④ **A 会话运行时的 `session_replication_role` 实测值 ∈ {`origin`, `local`}**——在 **A 自己的会话内**、**同一事务内**、`UPDATE` **语句之前**取 `SHOW session_replication_role`（等价 `current_setting('session_replication_role')`）。**不得以数据库 / 角色的默认配置代替**（那只是「继承来的缺省」），**也不得以 `pg_trigger.tgenabled='O'` 代替**（它只描述启用类别，不描述会话状态；`O` 在 `replica` 下**不触发**） | ③ 与 ④ 任一不成立 ⇒ **无效**（记 B1b）。**这一格不成立时，B 的成功不构成任何反证**，不得判失败。④ 实测为 `replica` 属**会话配置 / 夹具缺陷**（A 的语句会成功但不触发本函数），记无效，纠正会话配置后换新编号重跑 |
| **B1c 修订侧字段值** | 目标修订行在 A 的事务内呈现 `constraint_pack_entity_id = P` **且** `constraint_pack_applicability = 'BOUND'` | **由 A 自己的会话**在语句返回后紧接一次回读：`SELECT entity_id, shot_id, constraint_pack_entity_id, constraint_pack_applicability FROM project_planning.shot_revisions WHERE ...`，并记录返回值。**不得由第三连接读**——MVCC 下未提交行的新值对其他会话不可见，读到旧值会把 B1c 记反（记为「没绑定」而实际已绑定） | 缺项 或 `entity_id ≠ P` ⇒ **无效**（记 B1c）。`applicability ≠ 'BOUND'` ⇒ **无效（夹具错误）**：该行仍进入了取锁分支（`entity_id` 非空），但不是一次合法绑定，V8 的前提不成立 |
| **B1d 运行时必要条件**（表级锁**精确为** `RowShareLock`，v2.2 收窄） | A 的事务在 `constraint_packs` 上持有 **表级 `ROW SHARE`（`RowShareLock`）**，且 `granted = true`，且该锁不可能来自本事务内其他语句 | 第 1 步 A 语句返回后、**B 启动之前**，由观察连接读 `pg_locks`，**且必须限定到目标数据库**（v2.3 补）：`SELECT l.mode, l.granted FROM pg_locks l WHERE l.pid = <A.pid> AND l.locktype = 'relation' AND l.database = <目标库 OID> AND l.relation = <目标库内解析的 constraint_packs 的 OID>`——`database` 与 `relation` 的取定规则、以及完整查询见下「**锁与绑定的三条可复核查询**」。**判据两条同时成立：① 在限定后的结果集中，`mode = 'RowShareLock'` 且 `granted = true` 的记录恰有一条（存在性 ∧ 唯一性；v2.3 由 v2.2 的「至少一条」收为「恰有一条」，与 A-E5 统一口径）；② 结果集的所有记录都来自 `database = 目标库 OID`（由查询条件本身保证）。** 「恰有一条」不是形式要求——`pg_locks` 对同一 `(pid, locktype, database, relation)` 的同一模式只可能有一行，**出现两条只可能来自「数据库未限定」或「混入了其它 pid / relation」**，因此它是跨库误匹配的现成探针。 `SELECT ... FOR SHARE` 在 PostgreSQL 中**固定取目标表的 `ROW SHARE` 表级锁**（`FOR UPDATE` 同为 `RowShareLock`），既不升级、也不替换成别的模式，故本项既是**必要条件**、**模式也唯一**（B1a④ 保证它不是别的语句留下的）。**不接受任何替代模式**（v2.1 的「或更强」白名单已删除）：**PG 的表级锁是冲突矩阵，不是强弱阶梯**——`RowExclusiveLock` 与 `RowShareLock` **相容且互不蕴含**，`ShareLock`（非并发 `CREATE INDEX`）、`ShareRowExclusiveLock`、`ExclusiveLock`、`AccessExclusiveLock` 各有独立来源，都不是 `FOR SHARE` 的证据。若只见这些模式，结论是「**没有观测到 `FOR SHARE` 的表级锁**」，按 B1d 不成立处理。**若未来要接受任何替代模式，须由 Owner 单独裁决并提供独立、可验证的证明**——本设计不预设任何替代 | **缺失或模式不符 ⇒ B1 不成立 ⇒ 无效**——必要条件被证伪，比任何推理都硬。**存在也不单独构成充分证据**：它只说明「本事务执行过对 `constraint_packs` 的 `FOR SHARE` / `FOR UPDATE` 级语句」，**不说明是哪一行**，行身份仍须由 B1b / B1e 闭合。**观察到 `granted = false` 的 `RowShareLock` ⇒ 采集时点错**（A 语句尚未返回，与「A 已成功」矛盾），记**无效**而非失败。**仍不得以 `locktype='tuple'` 记录作判据**（本章开头「三项不作为判据」不变，缺失不判失败） |
| **B1e 引理**（把输入证据接成「已持锁」） | 由 B1a / B1b / B1f 的前提推出「`P` 上已取得 `ShareLock` 并持至事务结束」 | **前提**：P1 = B1b 成立——**含「A 会话运行时的 `session_replication_role` ∈ {`origin`, `local`}」这一项（v2.2 补）**；P2 = A 语句成功且命令标签 1 行（B1a）；P3 = **触发器按 `tgfoid` 绑定到的那个函数**与 §4.2 定义一致、且触发器定义四项核对通过（B1f；v2.2 把「按名字查函数」改为「按 `tgfoid` 查」并补触发器定义核对）；P4 = A 事务内无其他对 `constraint_packs` 的加锁语句（B1a④）。**结论**：该次执行经过 `SELECT ... FOR SHARE`，在 `constraint_packs` 中 `entity_id = P` 的行上取得 `ShareLock`，并持至 A 事务结束。**推理**：函数体内 `IF NEW.constraint_pack_entity_id IS NULL THEN RETURN NEW` 之后的每一条语句，要么是取锁的 `SELECT ... FOR SHARE`，要么是 `RAISE EXCEPTION`；`entity_id` 非空 ⇒ 未走提前返回，语句成功 ⇒ 未走任何 `RAISE`（`RAISE` 的唯一绕行条件是 `NOT FOUND`，那条路必抛 `fk_..._project_entity`）；故「非空 + 成功」只能对应「`SELECT` 找到了行并加了锁」。`entity_id` 是 `constraint_packs` 主键 ⇒ 锁住的就是 `P`，且只有 `P` | **无效**（记 B1e）。四个前提任一缺项，引理不成立 |
| **B1f 绑定身份 + 定义一致 ≠ 分支证据**（v2.2 扩、v2.3 改身份判据） | ① 触发器**实际绑定的函数**就是 §4.2 那个函数（不是同名、不是重载、不是另一 schema 的同名函数）；② 触发器定义四项（时机、事件、`UPDATE OF` 列、有无额外 `WHEN`）与 §4.2 一致；③ **按 ① 绑定的那个函数**取到的定义与 §4.2 一致。**三项合起来只证明「定义仍是那一版」，仍不证明「本次走了哪条分支」** | ① **`pg_trigger.tgfoid` 的绑定身份**：取 `tgrelid = 'project_planning.shot_revisions'::regclass AND tgname = 'trg_shot_revisions_binding'` 的 `tgfoid`，须**OID 相等**于 `'project_planning.assert_shot_revision_constraint_binding()'::regprocedure::oid`（**不比文本**，查询见下「查询三 3a」）。**不得用 `tgfoid::regprocedure::text` 逐字比较**——`regprocedure` 是**对象标识符类型**，其文本输出由输出函数按**观察连接当时的 `search_path`** 决定：函数在搜索路径内可见时**省略 schema**，不可见时才输出限定名。**OID 正确、输出不同**是 PostgreSQL 的既定行为，不是边缘情况，逐字比较会把一个正确的绑定判成「无效」。**不得以「库里存在同名函数」代替**——`CREATE TRIGGER ... EXECUTE FUNCTION f()` 按 `search_path` 解析，同名 / 重载可指向另一支；`tgfoid` 是**函数对象 OID**，直接回答「绑的是哪一个」。② **触发器定义四项**（V17）：`tgtype` 解出 **BEFORE + ROW + INSERT + UPDATE（= 23）**（不含 `DELETE` / `TRUNCATE` / `INSTEAD`）；`tgattr` 经 **`pg_attribute.attnum` 映射**出的列名**恰为五列** `project_id, shot_id, constraint_pack_id, constraint_pack_entity_id, constraint_pack_applicability`（**`tgattr` 存的是列号，不是列名**，映射方法见下「查询三 3c」；**空 `tgattr` ＝「不限列」**，那是会放行 B1b① 的形态，须单独识别）；`tgqual IS NULL`（**无额外 `WHEN`**——有 `WHEN` 会让「列进 `SET` 即触发」被二次收窄）；`tgisinternal = false`（**v2.3 更正理由**：`true` 表示该触发器由系统内部生成——约束触发器 / 外键 / 分区等——**不是 `CREATE TRIGGER` 建的**，说明此处撞上的是另一个对象、绑定身份不成立。**不得写成「内部触发器不受 `session_replication_role` 影响」**：PostgreSQL 的触发器触发机制**整体**受该 GUC 约束，外键本身就由触发器实现，切到 `replica` 会连外键检查一起关掉，**内部生成的约束触发器不因此获得豁免**）；辅以 `pg_get_triggerdef(oid)` 做人类可读核对。③ **函数定义**：`pg_get_functiondef(tgfoid)`（**按 `tgfoid` 取，不按名字取**）含 `FOR SHARE` 且 `WHERE entity_id = NEW.constraint_pack_entity_id`；V6 / V7 的 `prosecdef=false`、`provolatile='v'` | ①②③ 任一不符或缺项 ⇒ **无效**（记 B1f）。**把三者合成一条记 ⇒ 记录不合格**，按本节细则第 3 条「缺项」处理。**分支仍由 B1b / B1d / B1e 承担，本项不推断分支**。**OID 比较不成立时先查两件事**：右侧字面量是否因函数签名（参数列表）不符而解析失败（会直接报 `42883`，这本身是「函数不存在 / 签名不符」的有效信号）；以及是否误用了文本比较 |

> **四个「身份 ≠ 显示」的坑（v2.2 立前三、v2.3 补第四）。**
>
> **① `tgenabled='O'` 不等于「本次会执行」。** `tgenabled` 描述的是**启用类别**：`O` = 在 `origin` / `local` 下触发、`D` = 禁用、`R` = 只在 `replica` 下触发、`A` = 总是。它**不描述会话状态**。A 的连接若设了 `session_replication_role = 'replica'`（来源可能是 `ALTER DATABASE ... SET`、`ALTER ROLE ... SET`、连接池 startup 参数，或事务内 `SET LOCAL`），`tgenabled='O'` 的触发器**不执行**，而 A 的语句照样成功、标签照样 `UPDATE 1`、照样不抛 `23503`。**唯一可采的证据是 A 会话运行时的实测值**，且必须**在 A 的同一事务内、语句之前**取——在事务外取无法排除事务内被 `SET LOCAL` 改过；这一点由 **A-E6 的语句清单**交叉验证（清单中不应出现 `SET session_replication_role` / `SET LOCAL session_replication_role`）。
>
> **② 触发器名不等于函数身份。** `tgfoid` 是唯一权威。三种情形只有它能区分：同名**重载**（参数列表不同）、**另一 schema** 的同名函数（`CREATE TRIGGER ... EXECUTE FUNCTION` 按 `search_path` 解析，结果可能与预期不同）、`CREATE OR REPLACE FUNCTION` 换了函数体但 **OID 不变**。**因此定义快照必须写成 `pg_get_functiondef(tgfoid)`，不能写成 `pg_get_functiondef('名字'::regproc)`**——后者只按名字解析，遇到重载会报错或选错支。
>
> **③ 锁模式不是全序。** 见下表。

| 表级锁模式 | 主要由谁取得 | 与 `RowShareLock` 的关系 |
|---|---|---|
| `AccessShareLock` | 普通 `SELECT` | 相容；**不含 `FOR SHARE` 语义** |
| **`RowShareLock`** | **`SELECT ... FOR SHARE` / `FOR UPDATE`** | **本项唯一可接受值** |
| `RowExclusiveLock` | `INSERT` / `UPDATE` / `DELETE` | **相容**（可同时持有）⇒ 存在**不能推出** `RowShareLock` 存在 |
| `ShareUpdateExclusiveLock` | `VACUUM` / `CREATE INDEX CONCURRENTLY` / `ANALYZE` | 冲突 ⇒ 若持有它，则**不可能同时**持有 `RowShareLock` |
| `ShareLock` | 非并发 `CREATE INDEX` | 冲突 ⇒ 同上 |
| `ShareRowExclusiveLock` | 显式 `LOCK TABLE ... SHARE ROW EXCLUSIVE` | 冲突 ⇒ 同上 |
| `ExclusiveLock` | 显式 `LOCK TABLE ... EXCLUSIVE` | 冲突 ⇒ 同上 |
| `AccessExclusiveLock` | `ALTER TABLE` / `DROP TABLE` / 显式 | 冲突 ⇒ 同上 |

> **读法（这是 v2.1 白名单错在哪）。** ① `RowExclusiveLock` 与 `RowShareLock` **相容**，所以「有 `RowExclusiveLock`」**推不出**「有 `RowShareLock`」——而且 `UPDATE shot_revisions` 自身就取 `shot_revisions` 的 `RowExclusiveLock`，若 `pg_locks` 查询漏了 `relation` 过滤，就会把**另一张表**的写锁当成 `constraint_packs` 的锁，凭空「补上」一格。② `ShareLock` 及以上与 `RowShareLock` **冲突**，所以「观察到 `ShareLock` 而没观察到 `RowShareLock`」**恰好证明没有执行过 `FOR SHARE`**（同一事务不可能对同一表同时持有冲突的两种模式）。**把这一格记成「有更强的，所以接受」，等于把一条确定的反证读成了正证**——方向正好相反。这就是必须精确限定 `RowShareLock`、不许留「或更强」的原因。

> **④ 视图的作用域不等于对象的作用域（v2.3 补）。** `pg_locks` 是**集群级**视图，一行记录可以来自任何一个数据库；而它的 `relation` 列存的是 `pg_class.oid`，**该 OID 只在所属数据库内才有意义**——同一个数字在另一个库里完全可能是另一张表。同理，`'project_planning.constraint_packs'::regclass` 是**在当前连接所在库里解析**的，换个库就是另一个 OID（或直接报 `42P01`）。因此「用 `pg_locks` 看某张表有没有被锁」这件事，**必须同时钉住 `database` 与 `relation` 两个值，并确认被测会话与观察会话在同一库**。只钉住 `relation` 而不钉 `database`，等于在一个可能的跨库同名 OID 上做判断，而这种错误**在单库测试环境里永远不会暴露**——它只在共享实例、多库并存时才出现，恰恰是取证环境最可能踩到的地方。B1d / A-E5 / A-E8 三处都依赖这一点。

**锁与绑定的三条可复核查询（v2.3 新增；B1d / B1f / A-E8 共用）**

以下三条都不在函数体内、不改变被测对象，只读 catalog 与锁表。**三条均未在目标 PG 版本实测**（本轮零连接、零取证），输出格式须在演练时打印一次并记入报告（§8 第 20 条）。

**查询一：数据库身份（B1d / A-E5 / A-E8 的前置，必须两侧各记一次）**

```sql
SELECT current_database()                                    AS db_name,
       (SELECT d.oid FROM pg_database d
        WHERE d.datname = current_database())                 AS db_oid;
```

A 的连接与观察连接**各跑一次，`db_oid` 必须相同**。不同库 ⇒ A-E5 / A-E8 作废（**记录不合格**），不是「无锁」。

**查询二：A 在目标包表上的表级锁（B1d / A-E5）**

```sql
-- :a_pid  = A 的 pg_backend_pid()
-- :db_oid = 查询一得到的 db_oid
WITH rel AS (
  SELECT c.oid, n.nspname, c.relname
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE c.oid = 'project_planning.constraint_packs'::regclass   -- 在目标库内解析
)
SELECT r.nspname, r.relname,
       l.database, l.relation, l.mode, l.granted, l.pid
FROM pg_locks l
JOIN rel r ON r.oid = l.relation
WHERE l.pid      = :a_pid
  AND l.locktype = 'relation'
  AND l.database = :db_oid
ORDER BY l.mode;
```

**判据**：结果集中 `mode = 'RowShareLock' AND granted = true` 的记录**恰有一条**（存在性 ∧ 唯一性）；且 `r.nspname = 'project_planning' AND r.relname = 'constraint_packs'`（回查确认解析到的不是同名异表）。**见 `granted = false` ⇒ 采集时点错**（A 语句尚未返回），记**无效**；**同模式出现两条 ⇒ 先查 `database` 是否未限定**，记**无效（采集范围错）**。

**查询三：绑定身份 + 触发器定义 + `tgattr` → 列名（B1f / A-E8）**

```sql
-- 3a 绑定身份：OID 相等，不比文本
SELECT t.tgfoid,
       (t.tgfoid = 'project_planning.assert_shot_revision_constraint_binding()'
                    ::regprocedure::oid)                       AS oid_match,
       p.oid, n.nspname, p.proname,
       pg_get_function_identity_arguments(p.oid)               AS identity_args
FROM pg_trigger t
JOIN pg_proc      p ON p.oid = t.tgfoid
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE t.tgrelid = 'project_planning.shot_revisions'::regclass
  AND t.tgname  = 'trg_shot_revisions_binding';

-- 3b 触发器定义四项（tgattr 按原文打印，供 3c 映射）
SELECT tgname, tgenabled, tgtype, tgisinternal,
       (tgqual IS NOT NULL)  AS has_when,
       tgconstraint, tgdeferrable,
       tgattr::text          AS tgattr_raw,
       pg_get_triggerdef(oid) AS trigger_def
FROM pg_trigger
WHERE tgrelid = 'project_planning.shot_revisions'::regclass
  AND tgname  = 'trg_shot_revisions_binding';

-- 3c tgattr(int2vector，存列号) -> 列名；空值 = 不限列
WITH t AS (
  SELECT tgrelid, tgattr::text AS raw
  FROM pg_trigger
  WHERE tgrelid = 'project_planning.shot_revisions'::regclass
    AND tgname  = 'trg_shot_revisions_binding'
)
SELECT (t.raw = '')                      AS tgattr_is_empty,  -- true => 不限列 => 判不符
       k.ord, k.attnum, a.attname
FROM t
LEFT JOIN LATERAL unnest(
       CASE WHEN t.raw = '' THEN ARRAY[]::int2[]
            ELSE string_to_array(t.raw, ' ')::int2[] END
     ) WITH ORDINALITY AS k(attnum, ord) ON true
LEFT JOIN pg_attribute a
       ON a.attrelid = t.tgrelid AND a.attnum = k.attnum
ORDER BY k.ord;

-- 3d 定义快照：必须按 tgfoid 取，不按函数名取
SELECT pg_get_functiondef(tgfoid) FROM pg_trigger
WHERE tgrelid = 'project_planning.shot_revisions'::regclass
  AND tgname  = 'trg_shot_revisions_binding';
```

**3c 的三条读法**：① `tgattr_is_empty = true` ⇒ **「不限列」形态**，与 §4.2 的五列 `UPDATE OF` 不符 ⇒ B1f 不成立（**不得**因为 join 出 0 行就记成「缺项」——那是把「最宽的一种触发条件」读成「没有条件」）；② 非空时 `attname` 集合**恰为五列**，与 §4.2 逐名比对（**集合比较，顺序无关**，但 `k.ord` 须原样记录以便复核）；③ `attnum` join 不上 `pg_attribute` ⇒ 触发器引用了一个已不存在的列，属定义已变更，同样不成立。**`tgattr` 里永远是列号**：直接把它当列名读，会在五列上全部判错，而错误方向是「看起来不一致」——执行人员容易误判成「设计写错了」。

> **有没有「直接看到分支」的办法？** 有，但都要动观测面：**①`auto_explain`**（专用测试库设 `auto_explain.log_min_duration = 0`、`auto_explain.log_nested_statements = on`）会把函数体内**实际执行的嵌套语句**写进日志——若日志中出现 `SELECT ... FOR SHARE` 及其 `WHERE`，则「进入分支」由**直接观测**证明，B1e 的引理降为复核，不再承担主证；启用或关闭该设置必须记录，且不得影响被测语句的语义（它只增日志）。**②`pg_stat_user_functions`** 的 `calls` 增量可证明「函数被调用」，但**不能区分提前返回与走完全程**，只作旁证。**③在函数体内加 `RAISE NOTICE` 属禁止做法**——那会把被测对象本身改掉，取证不得改变被测对象（与 §4.8.5 的 V19 协议同一条纪律）。**本设计以 B1a～B1e 为主证，`auto_explain` 为可选直接证据，二者都要在报告中写明是否启用。**

> **E-1 / E-2：两种证据强度，不得混为一谈（v2.3 新增）。** 上面三条手段里，只有 `auto_explain` 属于**直接观测**：它在日志里给出**实际执行的那条嵌套语句**，「本次进入了 `SELECT ... FOR SHARE`」这件事是**被看到**的。B1e 的引理是**推导**：由「`entity_id` 非空 + 语句成功 + 无 `RAISE`」接出「必然执行了取锁那一句」。两者都能支撑 B1，但**强度不同，结论的写法也必须不同**：
>
> | 级别 | 举证方式 | 「进入分支」由什么证明 | 残差承担 |
> |---|---|---|---|
> | **E-1 直接观测** | `auto_explain.log_nested_statements = on`，且日志中**实际出现**目标 `SELECT ... FOR SHARE`（含 `WHERE entity_id = NEW.constraint_pack_entity_id`，参数 / 条件可辨） | **看到**。B1e 降为一致性复核，不再承担主证 | ①②③④⑤ 仍须守（持至事务结束 / 无其它加锁语句 / 无前置短路 / GUC 未被改写），但「走没走这一句」不再是推论 |
> | **E-2 引理推导** | 仅由 B1b + B1d + B1f 接成 B1e | **推出**。`entity_id` 非空 + 成功 + 未 `RAISE` ⇒ 必经取锁句 | 五项全部承担；任一被推翻，路径 B 的结论作废 |
>
> **两条硬规则**：① **不得因「启用了 `auto_explain`」就自动记为 E-1**——级别由「日志里到底有没有那一行」决定，报告须附该行原文；② **E-1 下「应出现而未出现」是有效反证**：在确认 `auto_explain` 已生效的前提下（用一条必然执行的嵌套语句做**阳性对照**），日志中没有目标 `SELECT ... FOR SHARE`，恰好证明**本次没进入取锁分支**（例如 B1b④ 的 `replica` 情形）——这是直接观测相对引理的**额外收益**，但只在阳性对照成立时才算数。**E-2 没有这种反证能力**：引理只能证「成立」，不能证「未进入」；这也是「不得把 E-2 写成 E-1」的实质原因。

> **B1 为什么不能用探针代替**：探针在第 5 步执行，而路径 B 在第 3 步就终止——**用尚未取得的证据当前提，就是不可执行**。B1 的举证方向相反：不问「锁是什么模式」，只问「A 的这一次执行是否走过了取锁那一句」。**这一点不能由 catalog 单独证明**（catalog 只回答「定义是什么」），也不能由命令标签单独证明（标签只回答「改了几行」）——必须由「输入 + 分支入口 + 运行时必要条件 + 成功」四类证据接成引理（B1b / B1d / B1e），并以 B1f 把两类命题分开记。

> **路径 B 不要求 P2a / P2c / P2b。** P2c 是「B 是否在等」，而路径 B 的本质是「B 没有等就完成了」；要求它成立等于要求路径 B 自相矛盾。**`pg_blocking_pids(B.pid)` 在 B 结束后返回空数组是正常现象**：既不能据此判无效，也不能反过来把空数组当成失败依据——它不是路径 B 的任何一项证据。

> **路径 B 的残差（必须写进报告，不得隐藏）**：B1 依赖**五项**设计前提——① 触发器**按 `tgfoid` 绑定到的那个函数**及其定义、以及触发器定义四项（时机 / 事件 / `UPDATE OF` 列 / 无 `WHEN`）均与实测时一致（V17 + `pg_get_functiondef(tgfoid)` 快照守；v2.2 把「按名字查」改为「按 `tgfoid` 查」）；② `FOR SHARE` 持至事务结束（PG 语义守）；③ **A 的事务内不含其他对 `constraint_packs` 的加锁语句**（B1a④ 证明，否则 B1d 的 `RowShareLock` 可能来自无关语句）；④ **`shot_revisions` 上不存在会在本函数之前短路或改写 `NEW` 的其他 `BEFORE ROW` 触发器**（须按 `tgtype` 位掩码**枚举该表全部 `BEFORE ROW` 触发器、按执行次序逐个核函数体**，见下「残差④⑤ 的闭合方式」；仅凭「catalog 里看过一眼」不算排除，否则 `entity_id` 可能在进入本函数时已不是 `P`）；⑤ **A 的事务内未改写 `session_replication_role`，且任何在本函数之前执行的触发器 / 函数也未曾改写它**（v2.2 只靠 A-E6 的客户端语句清单——**那只能证明「客户端发出了什么」，不能证明「数据库内部执行了什么」**；v2.3 改为**三级证据**，见下）。任一被推翻，路径 B 的结论全部作废。这条残差不是「可以怀疑」，是「必须写明」，否则「A 持锁」这一格会退化成假设。**v2.1 把残差从两项扩到四项，v2.2 再扩到五项：这是 P0-4 与 r13 的连带后果——原来只需守「定义」与「持有语义」，现在还要守「这条语句没被别人抢先」「这行没人先改过 `NEW`」「这个会话没被换成 `replica`」。**

**残差④⑤ 的闭合方式（v2.3 新增：从「靠清单」改为「靠机制」）**

> **先说清为什么不能靠 A-E6。** 客户端语句清单记录的是**客户端发出了什么**；触发器、函数体、被调用函数在**数据库内部**执行了什么，清单里一个字都不会有。`set_config('session_replication_role','replica', true)` 发生在函数体内时，客户端看到的就是一条成功的 `UPDATE`。**把「日志里没有 `SET session_replication_role`」当成「事务内没被改过」，是把观测面当成了执行面**——这正是 v2.2 的残差⑤ 没闭合的地方。因此残差⑤ 需要三条互相独立的证据，缺任一条即按**残差未闭合**处理。

**E5-① 权限层（最强，且与函数体无关）**：`session_replication_role` 是 **`superuser` 上下文的 GUC**，只有超级用户（或在 PG 15+ 上被显式 `GRANT SET ON PARAMETER` 的角色）能改它。A 会话按 §4.8.1 V0 必须是 `rolsuper = false`、`rolbypassrls = false` 的业务角色 ⇒ **A 的会话内，任何 `prosecdef = false` 的函数都改不动它**。取证动作（与 A-E7 同一次取证一并记录）：

```sql
-- 在 A 会话执行
SELECT current_user,
       (SELECT rolsuper     FROM pg_roles WHERE rolname = current_user) AS is_super,
       (SELECT rolbypassrls FROM pg_roles WHERE rolname = current_user) AS bypass_rls;

-- PG 15+ 追加：确认未对该角色授予参数级 SET
SELECT parname, paracl FROM pg_parameter_acl
WHERE parname = 'session_replication_role';
```

`is_super = false` 且 `bypass_rls = false` 且 `paracl` 中**不含** A 的角色 ⇒ 本层成立。**PG 15 以下没有 `pg_parameter_acl`**，此时「非超级用户即不可改」直接成立，报告须写明目标版本。

**E5-② 定义层（枚举 + 闭包）**：先枚举该表上所有 `BEFORE ROW` 触发器，再逐个检查函数体。

```sql
-- 残差④ 的枚举：shot_revisions 上全部用户定义的 BEFORE ROW 触发器
-- tgtype 位：1=ROW 2=BEFORE 4=INSERT 8=DELETE 16=UPDATE 32=TRUNCATE
SELECT t.tgname, t.tgfoid, t.tgtype,
       (t.tgtype & 1)  <> 0 AS is_row,
       (t.tgtype & 2)  <> 0 AS is_before,
       (t.tgtype & 4)  <> 0 AS on_insert,
       (t.tgtype & 16) <> 0 AS on_update,
       pg_get_triggerdef(t.oid) AS trigger_def
FROM pg_trigger t
WHERE t.tgrelid = 'project_planning.shot_revisions'::regclass
  AND t.tgisinternal = false
ORDER BY t.tgname;          -- PG 对同表同事件按 tgname 字母序执行
```

**判据**：结果与 §4.2 的两个触发器**逐一对应**（绑定侧 / 改包侧各一个），**没有第三个 `BEFORE ROW` 触发器**。若有，须逐个取其 `pg_get_functiondef(tgfoid)` 并检查是否（a）可能 `RETURN NULL` 短路、（b）可能改写 `NEW`、（c）可能改写 GUC；三者任一存在 ⇒ 残差④ / ⑤ 按未闭合处理，路径 B 的结论须加注说明。**`ORDER BY tgname` 不是装饰**：「本函数之前」这个次序正是由它定义的，报告须与枚举结果一起记录。

**E5-② 的检查项**：对枚举出的每个函数以及 §4.2 的两个函数，`pg_get_functiondef(tgfoid)` 须满足 **`prosecdef = false`**（与 V6 同一判据），且全文**不含** `set_config`、`session_replication_role`、`SET LOCAL`、`ALTER ROLE`、`ALTER DATABASE`、`ALTER SYSTEM`，以及**动态 `EXECUTE`**（`EXECUTE` 语句 / `format(` 拼接）。**闭包只做到「被静态调用的函数」这一层**：PL/pgSQL 里 `PERFORM` / `SELECT f()` 是可见的，可逐层展开；**动态 SQL 展开不了**——那一部分只能由 E5-③ 与 E5-① 兜住。

**E5-③ 运行时层（A-E7 前后双取）**：v2.2 只在语句前取一次，那只证明「进入事务时是什么」，不证明「执行那一刻是什么」。改为**两次**——`UPDATE` 之前一次、语句返回之后（`COMMIT` 之前）再一次。**两次相同 ⇒ 该事务内数值没有变化**；**两次不同 ⇒ 事务内确有语句改写过 GUC，直接判无效**（不必再找是谁改的）。注意它**不能**发现「改过又改回」，那一层由 E5-① 排（非超级用户不具备改写能力）。**三条证据强度不同（权限层 > 定义层 > 运行时层），报告须分别落纸，不得合成一句「已排除」。**

> **残差⑤ 的残余（必须写进报告，与残差本身同一条纪律）**：① 若某个 `BEFORE ROW` 触发器函数使用**动态 SQL**（`EXECUTE format(...)`）且拼接串含 `set_config`，静态检查看不出来——此时残差⑤ **不得声称已排除**，只能写「依赖权限层 + 运行时双取，静态层不可判定」；② E5-① 依赖目标 PG 版本（`pg_parameter_acl` 自 PG 15 起才有），版本不同则证据项不同，须写明版本；③ 「改过又改回」在前后双取里不可见，只能靠 E5-① 排除。**这三条不是「可以怀疑」，是「必须写明」。**

**三种终态按路径定义**

| 终态 | 路径 A | 路径 B | 空窗 | 可否据此更新锁兼容性结论 |
|---|---|---|---|---|
| **通过** | 规则 1～7 全部走通 | 不可能（路径 B 不在规则表内） | — | 是 |
| **失败** | 规则 4 的「探针终态型」两格：两条探针均 1 行（强度 ≤ `KEY SHARE`）或均 `55P03`（强度 ≥ `NO KEY UPDATE`） | **B1～B5 全部成立**，且 B 在 A 未提交期间完成 `UPDATE 1` | — | 是（判「被测行为不符合预期」） |
| **无效** | 规则 1 / 2 / 3 不成立；规则 4 的矛盾格；规则 5 / 6 / 7 不成立 | B1～B5 任一不成立；**含 B1b 分支入口不成立（A 没进入取锁分支）与 B1d 必要条件缺失（A 的 `RowShareLock` 不存在）**；含 A 已先提交——那时 B 未被阻塞属正常现象 | 是 | 否。既不得记通过，也不得记失败 |

> **「前提未成立」与「结论相反」仍是两件事，但「前提」现在按路径定义。** 路径 A 的前提未成立 ⇒ 无效；路径 B 的证据五项未齐 ⇒ 无效，**但五项齐了就是失败，不再回头要求 P2a / P2c**。v1.9 把路径 B 挂在规则 5 之后，使这份反证永远等不到那个「空数组不成立」的条件——这是本版修掉的核心缺陷。

**为什么必须把「无效」单列**：把零行记为失败，会把「测试前提不成立」混进「被测行为不符合预期」，两者后续处置完全不同（一个改夹具、一个改设计）；把它记为通过则直接制造假阳性。**「无效」是「本次没有产生观测」，不是「观测到了相反结果」。** 这不是放宽测试——是要求每条结论都指向一次真实发生的锁检查。

**五项前提：仅适用于路径 A（v2.0 收窄适用范围）**

> **这五项不是「所有路径的入场券」，是路径 A 的入场券。** v1.9 写成「任一不满足 ⇒ L4 无效」，把路径 B 也套了进去——而路径 B 停在探针之前，五项里有三项它根本取不到。**判据的适用范围写错，比判据本身写错更难发现**：它会让一条本可走通的路径永远判无效。

**证据项 × 路径：适用性表（替代 v1.9 的「全局前提」写法）**

| 证据项 | 路径 A（成功证据） | 探针终态型失败（路径 A 内） | 路径 B（`UPDATE 1` 反证） |
|---|---|---|---|
| **P1a 前置可见性** | 必须（两条探针各做一次） | 必须（前置检查先于探针） | **不适用** → 由 **B3** 的目标身份证据替代 |
| **P1b 探针终态** | 必须（探一 `55P03` + 探二 1 行且主键=P） | 按探针各自终态判（见 4×4 矩阵） | **不适用** → 不执行任何 L4 探针 |
| **P2a 归因** | 必须（只指回 A；登记外无竞争者；用第 4 步采样） | **不是失败前提**；采样值仍须同页记录 | **不要求** |
| **P2c 采样前同步** | 必须（`wait_event_type='Lock'`，唯一信号） | **不是失败前提**；记已有采样 | **不要求**（路径 B 的前提恰是「没有等到 `Lock` 也完成了 `UPDATE 1`」） |
| **P2b L3 记录** | L3 适用时必须 | **不是失败前提** | **不要求**（B 已结束时 xid 记录必然消失） |
| **A 的分支证据**（B1a～B1f，v2.1 新增；v2.2 补 B1b 的 GUC、B1f 的绑定身份、B1d 的精确锁模式；v2.3 把 B1f 的身份判据改为 **OID 相等**、A-E5 加**数据库域**与**唯一性**、A-E7 改**前后双取**） | **不要求**——B 处于等待本身就是「行上有冲突锁」的观测，锁归不归 A 由 P2a 解决 | **不要求** | **必须**。这是路径 B 的独有入场券：路径 B 没有「等待」这个观测，只能靠 A 的执行证据证明它**本来应该**持锁；缺 B1b / B1d / B1f 即判**无效**，不判失败 |
| **完整时序** | 必须（第 1～6 步） | 必须有探针执行记录 | 必须（B1～B5） |

> **「不适用」与「不成立」必须写成两种记录。** 路径 B 的 P2a 不是「归因失败」，是「这项证据对这条路径没有意义」；报告写「P2a：不适用（路径 B）」，不写「P2a：不成立」——后者会被下一轮读成「本次无效」。

> **前提与判据的分界（路径 A）**：下列五项描述的都是「这次实验有没有资格得出结论」，不是「结论是什么」。**任一项不成立时，锁兼容性结论格一律保持「未取得」**（见处置第 1 步），不得写「已证实」，也不得写「未取到 `SHARE`」。

**P1 必须拆成「前置检查」与「探针终态」两件事记录（Owner 第 10 批裁决）**

v1.5 写的是「两条探针都必须记录**实际返回行数**与**返回行主键**」。这对**探一无法执行**：探一的预期终态是 `55P03`，那是**异常**，语句不返回结果集，行数与主键都无从取得。把「命中」的举证责任压在探一的结果集上，等于要求一个不存在的东西——执行人员要么伪造一个行数，要么把「拿不到结果」记成「观测不完整」，两种写法都会污染结论。

正确的分工是：**前置可见性检查负责证明「目标行对本角色可见」，探针各自负责证明「这一行上的锁是什么」**。

| 观测 | 探一 `FOR NO KEY UPDATE NOWAIT` | 探二 `FOR SHARE NOWAIT` |
|---|---|---|
| **前置检查**（同连接、同 GUC、不带 `NOWAIT` 的 `SELECT entity_id WHERE entity_id = P`） | **必须恰好 1 行且 `entity_id = P`** | **必须恰好 1 行且 `entity_id = P`** |
| **探针终态** | **`55P03`**（异常终态；**不取结果集**，不要求、也不得编造行数与主键） | **成功，恰好 1 行且 `entity_id = P`** |
| **判「无效」的依据** | 前置检查 0 行 / 多行 / 主键 ≠ P；或探针**没有**报 `55P03` 却正常返回了结果集（那是锁结论，见判定规则） | 返回 0 行 / 多行 / 主键 ≠ P |
| **有效性解释** | 前置检查证明「行对本角色可见」，`55P03` 证明「该行上有与 `NO KEY UPDATE` 冲突的锁」；**两者合起来**才构成「命中且冲突」 | 探针自身同时证明「行可见」与「锁相容」 |

> **不要从 `55P03` 里去找行数。** 反过来也不要因为探一拿不到结果集就判「观测不完整」——它的观测就是那个异常码本身。**两条探针的「命中」是两种不同的举证方式**，不得套用同一句话。

| 前提 | 要求 | 不满足时的错误形态 |
|---|---|---|
| **P1a 前置可见性** | 两条探针**各自**跑一次前置检查（同一常量 `P`、同一 GUC、同一会话），均须**恰好 1 行且 `entity_id = P`** | 探针本身是 `SELECT`，同样受 RLS 谓词约束。目标行被过滤时，`FOR SHARE NOWAIT` 会**成功返回 0 行**——与「行可见且锁相容」在语句层面无法区分；`FOR NO KEY UPDATE NOWAIT` 也会以 0 行「正常结束」——与「锁相容」同样无法区分。**零行不能读成锁相容，也不能读成冲突**（与 §4.6.1-S1 同族的假阳性） |
| **P1b 探针终态命中**（v2.0 把「成功」改为「**有效终态**」） | 探一必须得到 `55P03`（**异常即证据**）；探二必须落在**有效终态**：「**恰好 1 行且主键 = P**」**或**「**`55P03`**」（后者是与 `SHARE` 冲突的有效负向证据，按 4×4 矩阵判**失败**） | 探一正常返回结果集 ⇒ 它没被阻塞（这是锁结论，走判定规则第 4 级，不是「无效」）；探二返回 0 行 / 多行 / 主键≠P ⇒ 没命中目标行 ⇒ **无效**；**探二 `55P03` 不属无效**（v1.9 在此处把它吞成无效，与三分表冲突） |
| **P2a 单一持锁者**（**仅路径 A**；第 12 批收窄表述，v2.0 限定适用范围） | ① **除已登记的连接外，无其他会话持有或竞争目标包行的相关锁。** 登记的连接只有五类：**A**（持锁者）、**B**（改包侧等待者）、**第三连接**（只读观察者，跑 L1/L2/L3）、**第四连接**（探一 `FOR NO KEY UPDATE NOWAIT`）、**第五连接**（探二 `FOR SHARE NOWAIT`）。② `pg_blocking_pids(B.pid)` **只返回 A 的 pid**。③ 如需更强证据，可查该表上的 `RowExclusiveLock` 持有者仅 A 的会话——**在第 4 步采样时读，不在探针执行后读**。④ **P2a 与 L3 的采样必须在第四、第五连接执行之前完成**（执行顺序第 4 步先于第 5 步）；探针会在目标行上取 `SHARE` 锁，其后重读 `pg_blocking_pids` 可能变成多值，**不得用探针之后的读数覆盖第 4 步的采样** | 若 `pg_blocking_pids(B.pid)` **指向登记连接之外的 pid**（记为 C）、返回多值、或返回空数组，`55P03` 可能来自别人的锁，**不能归因于 A 的 `SHARE`**——此时 L4 不是「证明错」，而是「**没有产生可归因的观测**」⇒ **判无效**，不当失败。**受控的第四、第五连接不构成「第三连接」违规**：它们是设计规定的探针，且只在采样完成之后出现；把它们判成竞争者，等于把判据本身判成违规（O-42） |
| **P2c 采样前同步**（**仅路径 A**；第 11 批新增，第 12 批统一信号，v2.0 限定适用范围） | **等待是否成立只由 `pg_stat_activity` 判定**：第三连接开始采样之前，必须确认 B 的 pid 满足 `wait_event_type = 'Lock'`，且其 `query` 正是目标 `UPDATE constraint_packs …`、`state = 'active'`（**尚未结束**）。判定前允许有界轮询（每 100 ms 一次、上限 5 s），并把**首次观测到 `Lock` 等待的时刻**、轮询次数与上限记入报告。**`pg_blocking_pids(B.pid)` 不参与本项判定**——它只回答「谁在挡」（P2a），不回答「有没有在等」 | 三种未同步形态：① 轮询上限内**从未**出现 `wait_event_type='Lock'` ⇒ **无效**：这一刻采样到的是「还没开始等」，不是「没等」。**即使此时 `pg_blocking_pids(B.pid)` 已返回非空数组，也仍判无效**——两个信号不一致时以 `wait_event_type` 为准，并把不一致本身落纸（§8 第 20 条）。② B 已结束但**没有**返回 `UPDATE 1`（报错）⇒ 见 V10，不属本判据。③ B 已结束**且**返回 `UPDATE 1`，**且 A 当时仍未提交** ⇒ **不是无效，是路径 B**：按 B1～B5 判，五项齐 ⇒ **失败**、缺项 ⇒ **无效**；**P2c 不适用于路径 B**（它的前提恰是「没有等到 `Lock` 也完成了 `UPDATE 1`」）。若 A 已先提交，则 B 未被阻塞属正常现象，不构成反证，按 B2 / B4 记「无效」 |
| **P2b L3 记录检查**（**仅在 L3 适用时**） | 当元组头 `xmax` 直接存 A 的 xid（单持锁者、非 multixact）时：`pg_locks` 中该 `transactionid` 上 `mode='ExclusiveLock'` 且 `granted=true` 的记录**只有 A 一条** | **L3 不适用时本项无需满足，也不得据此判 P2 失败**（详见下方 L3 适用边界）。报告须写明「L3 不适用」的判定依据，并改用 P2a 的替代证据证明单一持锁者。**L3 适用、但 `granted=true` 的持锁者不是 A ⇒ P2b 不成立 ⇒ 无效**（归因失败，不是锁行为失败） |
| **P3 只证明探测时刻**（**仅路径 A**；路径 B 不探测锁模式，见 B1～B5） | 结论限定为「探针执行那一刻，目标行上存在与 `NO KEY UPDATE` 冲突、与 `SHARE` 相容的锁」 | 它不证明触发器在正确时机执行（那是 V17 的 catalog + V19 的顺序）、不证明等待结束后能看到新提交的绑定（V11）、不证明拒绝会发生（V10）。**L4 是 V8 的关键证据，不是 D1 的通过条件**；**路径 B 不对锁强度下任何结论**，它只证明「A 持锁时 B 仍能完成 `UPDATE 1`」 |

> **为什么把「测试库独占该包行」改写成「除登记连接外无竞争者」（第 12 批）。** 原表述与执行顺序第 5 步直接冲突：第四、第五连接本来就是为探测该行而开，`FOR SHARE NOWAIT` 成功时还会在该行上取得 `SHARE` 锁。**「独占」若按字面执行，设计规定的探针本身就成了违规者**——执行人员只剩两条路：不跑探针（丢掉 L4 的另一半证据），或跑了却记违规（把有效观测判成无效）。两条都错。要约束的是「**非预期**竞争者」，不是「任何第二条连接」；因此把五类连接**逐一登记**，判据只对「登记之外」的会话生效。

> **为什么 P2c 只能有一个信号（第 12 批）。** `wait_event_type='Lock'` 回答「它现在在不在等」，`pg_blocking_pids()` 回答「谁在挡它」。两者不是同一件事的两个测法，而是两个不同的问题。v1.7 用「或」把 `pg_blocking_pids` 非空也当作等待成立，会留下一个没有归属的格子：**没看到 `Lock`、但 `pg_blocking_pids` 非空**——按「或」算成立，可采样时 B 可能只是刚进入等待队列尚未置位，也可能返回的是上一次等待的残留。**「或」把「等待已确认」偷换成了「等待可能存在」。** 统一为：P2c 只看 `wait_event_type='Lock'`；`pg_blocking_pids` 只在 P2a 里用，且**两个信号不一致时判无效并落纸**，不用「或」把它掩盖过去。

**P1 的执行细则（含「同一目标行」的判定）**

1. **前置可见性检查先行，且每条探针各做一次**：探针连接在跑 `NOWAIT` 之前，先跑一次**不带 `NOWAIT` 的普通 `SELECT entity_id`**，确认该行对本角色可见并记下行数。这一步就是 §4.6.1 中 S1/S4 差分对照的同一种防假阳性手法。**若前置检查就返回 0 行，直接判 L4 无效，不必再跑探针**——先修可见性（角色 / GUC / 策略），否则探针的 0 行没有解释力。
2. **「同一目标行」由三个条件共同确认，不靠人工判断**：① 前置检查与两条探针的 `WHERE` **逐字相同**（同一个常量 `P`）；② 前置检查返回**恰 1 行且主键 = P**；③ 探二返回**恰 1 行且主键 = P**。**探一不参与这项确认**——它只有 `55P03`，没有结果集可比。
3. **必录七项，按探针分别记、不共用一行**：
   - 共用：`current_user` / `session_user`、`current_setting('app.current_tenant_id')`（含是否为空）、探针自身的事务与 `pg_backend_pid()`、执行时刻 `clock_timestamp()`；
   - 探一：SQLSTATE（应为 `55P03`）、**不记行数**——异常语句没有结果集；
   - 探二：返回行数与返回主键；
   - 共用：L1/L2/L3 得到的持锁 pid 与 xid（L3 不适用时记「不适用 + 依据」）。
   **缺任一项，本次 L4 判「无效」，不判失败。**
   **另须单列（不计入七项）：A 的窗口证据**——第 5 步前置确认时的 A `xact_start` / `backend_xid` / 未提交标记；缺失时按规则 2 判「无效」。
5. **A 的执行证据组（A-E1～A-E8，v2.1 新增、v2.2 扩；路径 B 的 B1 依赖它，路径 A 也须记录）**：与七项并列、**单独成表，不得并入探针记录**。每项必须写全**五维采集规则**——**采集会话 / 采集时点 / 证据来源 / 预期结果 / 缺项处置**。只写「已记录」而不写采集会话与时点，按**缺项**处理：同一项在不同会话或不同时点取到，含义可能相反（A-E4 由第三连接取会读到旧值，A-E5 在语句返回前取会看到 `granted=false`）。

| 项 | 采集会话 | 采集时点 | 证据来源 | 预期结果 | 缺项 / 不符时 |
|---|---|---|---|---|---|
| **A-E1 语句与参数**（B1a） | A（发出语句者）+ 观察连接（服务端快照） | 第 1 步，A 的 `UPDATE` 执行期间 | 客户端日志的 SQL 全文与绑定参数；`pg_stat_activity.query`（`state='active'`）；`pg_backend_pid()` / `backend_xid` / `xact_start` | 两处 SQL **逐字一致**，参数值可辨；pid / xid / `xact_start` 与 A 自报一致 | 缺 ⇒ **无效**（B1a） |
| **A-E2 触发判定**（B1b①） | A | 第 1 步，语句发出**前** | A 的语句原文（`INSERT`，或 `UPDATE` 的 `SET` 列表） | `INSERT`；或 `UPDATE` 的 `SET` **含 §4.2 `UPDATE OF` 五列之一** | 不符 ⇒ **无效**（B1b，触发器未触发） |
| **A-E3 新值身份**（B1b②） | A | 第 1 步，语句发出**前** | `SET` 表达式 / 绑定参数 | `NEW.constraint_pack_entity_id` **逐字等于 `P`** | 不符 ⇒ **无效**（B1b，走提前返回） |
| **A-E4 A 会话内回读**（B1c） | **必须就是 A** | 第 1 步，`UPDATE` **返回之后**、`COMMIT` **之前** | `SELECT` 该修订行的四列（`entity_id` / `shot_id` / `constraint_pack_entity_id` / `constraint_pack_applicability`） | `constraint_pack_entity_id = P` 且 `constraint_pack_applicability = 'BOUND'` | 由第三连接读到 ⇒ 该项**作废**（MVCC 旧值）；缺 ⇒ **无效** |
| **A-E5 表级锁模式**（B1d，**v2.3 补数据库域与唯一性**） | **观察连接（非 A 会话）**；**须与 A 同库** | 第 1 步，**A 语句返回后、B 启动前** | **查询一**（两侧 `db_oid` 相同）+ **查询二**：`pg_locks` 取 `locktype='relation' AND database=<目标库 OID> AND relation=<目标库内解析的 constraint_packs OID> AND pid=A.pid` | **恰有一条 `mode='RowShareLock' AND granted=true`**（存在性 ∧ 唯一性，与 B1d 同一口径）；`nspname/relname` 回查为 `project_planning.constraint_packs`；其它模式**一律不接受** | 缺失 / 模式不符 ⇒ **无效**；见 `granted=false` ⇒ 时点错，**无效**；**A 与观察连接不同库 ⇒ 该项作废（记录不合格），不得记「无锁」**；**同模式出现两条 ⇒ 先查 `database` 是否未限定，记「无效（采集范围错）」** |
| **A-E6 事务语句清单**（B1a④、残差③；**不是残差⑤ 的完整证据**） | A | 第 1 步，`COMMIT` **之前** | A 会话执行过的全部语句（优先客户端日志；`pg_stat_statements` 无会话粒度，不适用） | 清单内**无**其他对 `constraint_packs` 的加锁语句 | 缺 ⇒ **无效**（B1d / B1e 的前提 P4 无法排除）。**v2.3 明确边界：客户端清单只证明「客户端发出了什么」，不证明「数据库内部执行了什么」**——`set_config` 由任一 `BEFORE ROW` 触发器或其调用链执行时，清单里没有任何痕迹。残差⑤ 须由「权限层 + 定义层 + A-E7 前后双取」三级证据闭合，见正文「残差④⑤ 的闭合方式」 |
| **A-E7 运行时复制角色**（B1b④，**v2.2 新增、v2.3 改为双取**） | **必须就是 A** | 第 1 步，**同一事务内取两次**：`UPDATE` **之前**一次，语句**返回之后、`COMMIT` 之前**再一次 | `SHOW session_replication_role`，或 `current_setting('session_replication_role')` | 两次均 ∈ {`origin`, `local`}，**且两次相同** | 缺任一次 ⇒ **无效**；任一为 `replica` ⇒ **无效**（触发器不执行，属会话配置 / 夹具缺陷）；**两次不同 ⇒ 无效**（事务内有语句改写过 GUC，见残差⑤）；在事务外取 ⇒ **记录不合格** |
| **A-E8 绑定身份与触发器定义**（B1f，**v2.2 新增、v2.3 改 OID 与列名映射**） | 观察连接（catalog 只读，**不连 A 会话**；**须与 A 同库**，同 A-E5） | 第 1 步**之前**（前置核对；不符则不启动第 2 步） | **查询三**：`pg_trigger` 的 `tgfoid` / `tgtype` / `tgattr` / `tgqual` / `tgisinternal` / `tgconstraint` / `tgdeferrable` / `pg_get_triggerdef(oid)`；`pg_proc` 的 `oid` / `nspname` / `proname` / `pg_get_function_identity_arguments` / `prosecdef` / `provolatile`；`pg_get_functiondef(tgfoid)`；**`tgattr` → 列名须经 `pg_attribute.attnum` 关联** | `tgfoid` **OID 等于** `'project_planning.assert_shot_revision_constraint_binding()'::regprocedure::oid`（**不比文本**）；`tgtype = 23`；`tgattr` **非空且映射出的列名恰为五列**；`tgqual IS NULL`；`tgisinternal = false`；`tgconstraint = 0`、`tgdeferrable = false`；定义含 `FOR SHARE` 与 `WHERE entity_id = NEW.constraint_pack_entity_id` | 任一不符 / 缺 ⇒ **无效**（B1f）；**`tgattr` 为空 ⇒ 无效**（「不限列」形态会放行 B1b①，与 §4.2 的五列 `UPDATE OF` 不符，**不得记成「缺项」**）；**观察连接与 A 不同库 ⇒ 记录不合格** |

   **缺任一项 ⇒ 路径 B 取不到 B1，记「无效」，不得记失败**；路径 A 下 A-E1 / A-E5 仍须记录——它们同时是 P2a 归因的旁证。**v2.2 特别规定：A-E7 只能在 A 会话取（会话级 GUC，其他会话读到的永远是自己的值），A-E5 只能由观察连接取（避免「A 既是被测方又是观测方」的自证），二者的采集会话不得互换或借用。**
4. **记录缺席同样要落纸**：凡「本该有而没有」的观测（L3 因 multixact 缺失、`pg_blocking_pids()` 返回空数组），必须写明原因并归入 §4.8.4 的适用边界，**不得静默跳过**。静默跳过是唯一无法在事后复核的错误。

**判定规则（路径 A 专用；优先级从上到下，命中即停）**

v1.5 的九行枚举表按「组合」列，而组合空间是 **4×4 = 16**，枚举必然漏项，**改为有序规则后 16 种组合全部有确定归属**。v2.0 再修一处：**v1.9 的规则 3 把「探二必须成功」写成统一前提，与三分表「两条探针都 `55P03` ⇒ 失败」直接冲突**——同一组结果被判出两个终态。根因是把「命中」「有效」「含义」三件事压成一个判据（见下「探针结果的三种性质」）。**规则 3 现在只判「观测是否有效」，不判「成功还是失败」；`55P03` 是有效终态。**

> **本表只用于路径 A。** 路径 B 与空窗在执行顺序第 3 步就得出终态，**不经过规则 1～7**。v1.9 把路径 B 塞进规则 5，等于要求它在终止之后执行第 5 步的探针——**那条分支永远走不到**，本版把它移出规则表，改成独立入口。

> **规则表里只有规则 7 产出「通过」。** 规则 4 判的是「探针终态符合预期、**可以继续核验前提**」；它到此为止还有两项前提没核（P2a / P2b；P2c 在规则 5 核），因此**不得在规则 4 写「通过」**——那是把「探针这一半对上了」提前记成「整条判据通过」。**L4「通过」只能由规则 1～7 全部走通后产生。**（O-41）

| 序 | 判据 | 结论 |
|---|---|---|
| **1** | 任一探针的**前置可见性检查**不是「恰好 1 行且 `entity_id = P`」 | **无效**（① 目标行身份不成立）。**停止**，不向下读 |
| **2** | 必录七项缺项（细则第 3 条），或**第 5 步前置的 A 窗口证据缺失** | **无效**（观测链不完整）。**停止** |
| **3** | 任一探针落在「其它」类：0 行 / 多行 / 主键 ≠ P / `40P01`、`40001` 等非锁冲突码 | **无效**（② 观测无效）。**停止**。**探二 `55P03` 不在此列**——它是有效负向锁证据，交规则 4 读含义 |
| **4** | 按 4×4 矩阵读两条探针的**有效终态**（此时二者均属 `55P03` 或「1 行且主键=P」） | 探一 `55P03` + 探二 1 行 ⇒ **继续核验**（**不得写「通过」**）<br>探一 1 行 + 探二 1 行 ⇒ **失败**（强度 ≤ `KEY SHARE`）<br>探一 `55P03` + 探二 `55P03` ⇒ **失败**（强度 ≥ `NO KEY UPDATE`）<br>探一 1 行 + 探二 `55P03` ⇒ **无效**（两条探针观测互相矛盾，见矩阵注）<br>**两个「失败」格不等 P2a / P2b**，但第 4 步采样值仍须同页记录，与结论并列落纸 |
| **5** | **仅路径 A**：核 **P2c 采样同步**（只看 `pg_stat_activity.wait_event_type='Lock'`，且 `state='active'`、`query` 为目标 `UPDATE`） | 成立 ⇒ 继续规则 6<br>不成立（B 仍在执行、上限内从未出现 `Lock`）⇒ **无效**：那是空窗。**`pg_blocking_pids` 非空也不改判**<br>B 已结束但报错 ⇒ 不属本判据，见 V10 |
| **6** | **仅路径 A**：核 **P2a 归因**（用第 4 步的采样，不用探针之后的快照） | `pg_blocking_pids(B.pid)` **只返回 A** ⇒ 继续规则 7<br>指向 C / 返回多值 / 返回空数组 / **存在登记之外的竞争者** ⇒ **无效**（P2a 不成立）。**不得判失败**——归因失败不是行为失败。**第四、第五连接是登记过的受控探针，不算竞争者** |
| **7** | **仅路径 A**：核 **P2b**（**仅在 L3 适用时**；L3 不适用则跳过本行，记「不适用 + 依据」） | `granted=true` 的 `ExclusiveLock` 只有 A ⇒ **通过**<br>持锁者不是 A ⇒ **无效**（P2b 不成立，归因失败）<br>L3 不适用 ⇒ **通过**，须如实记录缺失原因（O-21 的适用边界） |

> **为什么规则 3 不再要求「探二必须成功」**：`FOR SHARE NOWAIT` 报 `55P03` 说明该行上有与 `SHARE` 冲突的锁（强度 ≥ `NO KEY UPDATE`）——这是**关于锁的有效观测**，只是结论与预期相反。若规则 3 先把它归入「无效」，「两条都 `55P03`」就永远到不了「失败」，而三分表恰恰把这种情况写成失败。**②「观测是否有效」与 ③「有效结果是什么意思」必须分成两级判。**

> **为什么「1 行 + `55P03`」判无效**：`FOR NO KEY UPDATE` 比 `FOR SHARE` 强；强的那个进得去、弱的那个进不去，在同一个观测窗口内不可能同时成立。这只能是两次探针之间行或锁发生了变化——**属夹具问题，不属被测行为**。

> **为什么规则 5 的「无效」与规则 6 都判「无效」而不是「失败」**：`pg_blocking_pids` 指向 C，说明这把锁**不归 A**；B 仍在执行、等不到锁，说明**等待还没发生**。两种情形都让「A 的 `SHARE` 是否与 `NO KEY UPDATE` 相容」这个问题**没有被回答**——不是答错。（O-36）**但「B 在 A 持锁期间完成 `UPDATE 1`」是另一回事**：那不是「等待还没发生」，而是「已经发生的执行证明它不需要等」——属有效反证，由路径 B 的 B1～B5 判「失败」。（O-43，v2.0 改为独立入口）

> **规则 3 排在锁结论之前**：探针返回 0 行说明它**没打到目标行**，此时无论另一条探针是什么结果，都缺少「同一行上锁」这半边证据。**「一半命中」不是「一半通过」，是零观测。**

**探针结果的三种性质：先分「命中 / 有效 / 含义」，再落终态（v2.0 新增）**

v1.9 的规则 3 与三分表之所以对同一组结果给出两个终态，根因是把三件不同的事压成了一个判据。三件事必须分三级问：

| 性质 | 问的是什么 | 由什么举证 | 读错会怎样 |
|---|---|---|---|
| **① 目标行身份** | 这一行是不是 `P` | 前置检查（两条探针各一次）+ 探二的返回主键 | 把 0 行读成「锁相容 / 冲突」⇒ 假阳性 |
| **② 观测是否有效** | 这条探针是否产生了可以解读的结果 | 终态属于「`55P03`」或「恰 1 行且主键=P」；其余（0 行 / 多行 / 主键≠P / `40P01` / `40001`）⇒ **无效** | 把别的错误码读成锁结论 |
| **③ 有效结果的含义** | 锁强度是低于、等于还是高于 `SHARE` | **两条探针合并**读（单条只能证明「有某种锁」） | 把「强度过高」和「强度不足」混成一格 |

**`55P03` 属于②的「有效」终态，不是无效。** 探二 `FOR SHARE NOWAIT` 报 `55P03`，说明该行上有**与 `SHARE` 冲突**的锁（强度 ≥ `NO KEY UPDATE`）——这是关于锁的有效负向观测，必须进入③读含义，不得由②提前归入无效。**这正是 v1.9 三分表与规则 3 打架的那一格。**

对探一，「有效」= `55P03`（不取结果集）；对探二，「有效」= `55P03` **或**「恰 1 行且主键 = P」。**两者不再共用同一句「必须成功」。**

**重建的 4×4 组合矩阵（自查用，不是判据；判据是上表规则）**

两条探针的终态各压成四类，**每格都先过②再读③**：

- 探一：`55P03` / 1 行且主键=P / 0 行 / 其它（多行、主键≠P、`40P01`、`40001` 等）
- 探二：1 行且主键=P / `55P03` / 0 行 / 其它（同上）

| 探一 ↓ ＼ 探二 → | 1 行且主键=P | `55P03` | 0 行 | 其它 |
|---|---|---|---|---|
| **`55P03`** | **继续核验**（路径 A；规则 5～7；不得在此写「通过」） | **失败**（③：强度 ≥ `NO KEY UPDATE`——两条都与 `SHARE` 冲突，`SHARE` 这一档不存在） | **无效**（②） | **无效**（②） |
| **1 行且主键=P** | **失败**（③：强度 ≤ `KEY SHARE`——探一没被挡住，说明没有 ≥ `SHARE` 的锁） | **无效**（②/③ 矛盾：强者能进、弱者进不去，两次探针不在同一观测窗口） | **无效**（②） | **无效**（②） |
| **0 行** | **无效**（①：与前置检查矛盾，行在检查与探针之间被改动） | **无效**（①） | **无效**（①） | **无效**（①） |
| **其它** | **无效**（②：非锁冲突码，不构成锁结论） | **无效**（②） | **无效**（②） | **无效**（②） |

> - 左上角写的是「**继续核验**」，不是「通过」：探针终态符合预期只说明 P1b 成立，P2a / P2b（及规则 5 的 P2c）仍未核。**本表只覆盖探针终态，不覆盖前提**——前提不成立时，即使落在左上角也是「无效」。
> - **「1 行 + `55P03`」判无效而不是失败**：单看任一条都能解释，合起来不可能同时成立（`FOR NO KEY UPDATE` 强于 `FOR SHARE`）。这只能是夹具在不同窗口取了两次样。
> - **「`55P03` + `55P03`」判失败而不是无效**：两条都产生了有效观测，且都指向「强度高于 `SHARE`」。那不是「没有观测」，是「观测到了相反结果」。
> - **探二 `55P03` 不再被规则 3 吞成无效**：本表与规则 3～4 一致；v1.9 的 16 格表把这一列整体归到「无效」，是本次修掉的冲突点。
> - 上表只是给执行人员事后自查「我这格该落哪」，**判定一律以规则表为准**；两者若冲突，以规则表为准并修订此表。

**判为「无效」之后的处置（三步，缺一步即视为未重跑）**

1. **不得更新锁兼容性结论**：V8 的结论格保持「未取得」，既不写「`SHARE` 已证实」，也不写「绑定侧未取到 `SHARE`」。§4.3 的形态判定不因一次无效记录而改动。
2. **按路径排查，不按「统一前提」排查**：
   - **路径 A 的无效**：P1a → 规则 3 / 4 的探针终态 → P2c（采样同步，只看 `wait_event_type`）→ P2a（归因，用第 4 步的采样）→ 观测链。
   - **路径 B 的无效**：**B1a → B1b → B1c → B1d → B1e → B1f** 逐项查，再查 B2 → B3 → B4 → B5。**B2 / B4 通常是时钟或采样时机问题**（三个时刻没取同一实例的 `clock_timestamp()`）。**B1 族按七种典型形态分流（v2.2 由四种扩为六种、v2.3 增第七种）**：①**B1a 缺项**——A 的语句原文或绑定参数没落纸，先补记录再重跑；②**B1b 不成立（语句侧）**——A 的 `SET` 列表不含 `UPDATE OF` 五列（触发器没触发），或 `constraint_pack_entity_id` 为 `NULL` / 不等于 `P`（走了提前返回）；③**B1b 不成立（会话侧，v2.2 新增）**——A 会话的 `session_replication_role` 为 `replica`，触发器按启用类别被跳过；此时 A 的语句成功、标签正常、不抛 `23503`，**在语句层面与「A 持锁」无法区分**，只有 A-E7 能把它们分开；④**B1c 不成立**——修订行其实是 `NOT_APPLICABLE`（夹具没造成绑定），或回读由第三连接执行而读到旧值（取证方式错，不是数据错）；⑤**B1d 缺失或模式不符（v2.2 收紧）**——A 的事务在 `constraint_packs` 上没有 `RowShareLock`：要么触发器没执行，要么前面还有别的触发器短路了 `NEW`（查残差④），要么**记录到的是别的表的 `RowExclusiveLock`**（`pg_locks` 查询漏了 `relation` 过滤）；**若见 `ShareLock` 及以上而无 `RowShareLock`，那是确定没执行 `FOR SHARE`，不是「有更强的锁」**；⑥**B1f 不符（v2.2 新增）**——`tgfoid` 指向了同名 / 重载 / 另一 schema 的函数，或触发器定义多了一个 `WHEN`、少了某一列，或 `tgisinternal=true`；此时「函数体里有 `FOR SHARE`」与「本次执行的是它」已经脱钩；⑦**采集范围错（v2.3 新增）**——A 与观察连接不在同一数据库，或 `pg_locks` 查询未限定 `database`，读到的是另一个库里同 OID 的关系锁（表现为「有 `RowShareLock` 但不是这张表」，或**同一模式出现两条记录**）；此时 **A-E5 / A-E8 作废**，记**无效**，**既不是「无锁」也不是「设计失效」**。**这七种都不是「锁没起作用」，必须记「无效」并按夹具 / 会话配置修，不得记失败。**
   - **「失败」不经过本段**：探针终态型失败由规则 4 直接产生（不等 P2a / P2b）；有效反证型失败由 B1～B5 直接产生（不等 P2a / P2c）。**要求归因只会把有效反证吞成无效**（O-43）。
   - **「B 仍在执行、确实没有 `Lock` 等待」先怀疑轮询上限，再怀疑采样时机，最后才怀疑设计**——顺序反了就会把空窗当成反证；**也不得因为 `pg_blocking_pids` 非空就跳过「是否真的在等」这一问**。
3. **重跑必须换用新的记录编号**（如 `V8a-1 / V8b-1`），**并在编号后标明本次走的是哪条路径**（`a` = 路径 A 成功证据、`b` = 路径 B 有效反证），旧记录保留不删。「上次无效、本次通过」和「一次通过」在证据强度上不同，报告里要能看出区别；**两条路径的证据种类不同，也不能只按编号先后比较**。

**明确不作为判据的三项**

1. `pg_locks` 是否出现 `locktype='tuple'` 记录——**不稳定**，缺失不判失败；
2. `pg_locks` 是否出现「对包行的 `relation` 级 `ShareLock`」——**行锁不会产生这种记录**；若观察到，反而是表级锁竞争，须另查；
3. 等待时长、超时后的报错文本——与锁模式无关。

**执行顺序（含采样前的等待同步，Owner 第 11 批新增）**

| 序 | 动作 | 必须确认 / 留下的事实 |
|---|---|---|
| 0 | **前置核对（v2.2 新增、v2.3 补数据库域与 OID，不连 A 会话）**：由观察连接跑 **查询一（数据库身份）+ V17 + A-E8** | ① **观察连接与 A 的 `db_oid` 必须相同**（查询一，两侧各记一次）；② `tgfoid` **OID 等于** `'project_planning.assert_shot_revision_constraint_binding()'::regprocedure::oid`（**不比文本**——`regprocedure` 的文本输出随 `search_path` 变化）；③ `tgtype` 解出 23（BEFORE+ROW+INSERT+UPDATE）；④ `tgattr` **非空且经 `pg_attribute.attnum` 映射恰为五列**（空值＝「不限列」⇒ 不符）；⑤ `tgqual IS NULL`、`tgenabled='O'`、`tgconstraint=0`、`tgdeferrable=false`；⑥ `tgisinternal=false`（**内部触发器不豁免 `session_replication_role`**，`true` 说明撞上系统生成对象）；⑦ `pg_get_functiondef(tgfoid)` 快照。**任一不符即停，不启动第 1 步**——B1f 不成立时后面所有 A 的证据都无效，跑了也是白跑 |
| 1 | A：`BEGIN` → **先取一次 `SHOW session_replication_role`（A-E7 前取；同一事务内、语句之前），语句返回后再取一次（A-E7 后取）** → `UPDATE shot_revisions`（触发器取 `FOR SHARE`）→ **A 在自己的会话内回读该行**（A-E4）→ **不提交**；A 语句返回后、**B 启动之前**，观察连接先跑**查询一（`db_oid` 与 A 比对）**，再跑**查询二**读 `pg_locks`（A-E5） | A 的 pid、事务 id（`backend_xid`）、`xact_start`、**持锁时刻**；**A 的执行证据组 A-E1～A-E8（v2.1 新增、v2.2 扩；路径 B 的 B1 全靠它）**——语句原文与绑定参数（A-E1）、`SET` 列表是否含 `UPDATE OF` 五列（A-E2）、`NEW.constraint_pack_entity_id` 与 `P` 的逐字比对（A-E3）、A 会话内回读的四列值（A-E4）、`pg_locks` 中 A 在 `constraint_packs` 上的 `locktype='relation'` 模式（A-E5；**限定 `database`＝目标库 OID，且 `relation` 在目标库内解析并回查 `nspname/relname`；`mode='RowShareLock' AND granted=true` 的记录须恰有一条——其它模式一律不接受；无记录 ⇒ B1d 不成立 ⇒ 路径 B 判无效；A 与观察连接不同库 ⇒ A-E5 作废**）、A 事务的语句清单（A-E6）、**`session_replication_role` 实测值（A-E7 前取 / 后取各一次，须两次相同且为 `origin` / `local`——两次不同 ⇒ 事务内被改写过 ⇒ 无效）**、**V17 的绑定身份与定义核对结果（A-E8）**；以及**命令标签（必须是 `UPDATE 1` / `INSERT 0 1`，`UPDATE 0` 说明一行都没改）**。**命令标签只说明「改了 1 行」，不说明「走了取锁分支」——后者由 A-E2 / A-E3 / A-E5 / A-E7 / A-E8 共同证明（v2.1 修 P0-4，v2.2 补运行时与绑定身份）** |
| 2 | B：`BEGIN` → **先跑普通 `SELECT entity_id WHERE entity_id = P`**（不带 `NOWAIT`）→ `UPDATE constraint_packs`（目标语句）→ **不提交** | B 的 pid、**语句原文逐字（含常量 `P`）**、语句开始时刻（`clock_timestamp()`）、**前置 `SELECT` 的行数与主键（路径 B 的 B3 依赖它）** |
| 3 | **入口分岔（路径判定）**：轮询 `pg_stat_activity`（每 100 ms、上限 5 s），**同时记录 B 的终态**。**本步只读 `pg_stat_activity`，不读 `pg_blocking_pids`** | **首次观测到 `Lock` 等待的时刻**、轮询次数、上限，以及 **B 的终态（仍在等 / 已完成 `UPDATE 1` / 报错）**。<br>① B 出现 `Lock` 等待 ⇒ **路径 A**，进入第 4 步；<br>② B **在 A 未提交期间完成 `UPDATE 1`** ⇒ **路径 B**，按 **B1～B5** 判（五项齐 ⇒ 失败；缺项 ⇒ 无效），**立即终止判定链，不进第 4、5 步**（不做采样与探针）；**第 6 步仍须执行**——A 必须提交，否则 B2 / B4 缺少时间上界，路径 B 的证据链本身不完整；**本步只做终态归属，B1a～B1f 的证据必须已在第 1 步取得——第 3 步之后不得补记 A-E4 / A-E6，缺项一律按 B1 记「无效」**；<br>③ B **仍在执行**且上限内从未出现 `Lock` ⇒ **空窗**，判「无效」，停在此步——**即使此刻 `pg_blocking_pids(B.pid)` 非空也不改判**。<br>**不得把②与③合并成「未出现 `Lock` 一律无效」**；**也不得把②判成「前提不成立」** |
| 4 | 第三连接依次跑 L1 / L2 / L3（**P2a 与 L3 的采样到此结束**；`pg_blocking_pids` 在本步只作 P2a 归因，不作 P2c 成立条件） | 各自的原始查询结果；L3 不适用则记依据。**此后不得重读并覆盖本步结果**——第 5 步的探针会取 `SHARE` 锁，重读可能变多值 |
| 5 | **前置确认 A 仍未提交**（`xact_start` 非空、`backend_xid` 不变）；确认通过后，第四、第五连接分别跑探一（`FOR NO KEY UPDATE NOWAIT`）与探二（`FOR SHARE NOWAIT`），各自**再做一次前置检查** | 七项必录（细则第 3 条）+ **A 的窗口证据**。**A 若已提交 ⇒ 本次作废（无效）**：采样与探针不在同一观测窗口，「1 行 + `55P03`」这类矛盾格就是从这里来的。**本步必须排在第 4 步之后**：探针自身会在目标行上取 `SHARE` 锁，先跑探针会让 P2a 的归因读数失真 |
| 6 | A：`COMMIT`（B 继续，应报 `23503`）；B 与探针全部结束 | V10 的判据另记（见下）；**路径 B 时本步只用于记录 A 的 `COMMIT` 时刻（B2 / B4 的第二个时间边界）** |

> **第 3 步必须同时记录 B 的终态，不能只记「有没有等到 `Lock`」。** 「采样时没看到 `Lock` 等待」有三种解释，其中两种结论相反：**B 仍在执行、采样太早**（⇒ 空窗，无效）；**B 已在 A 未提交期间完成 `UPDATE 1`、锁没起作用**（⇒ 路径 B，失败）；**B 报错退出**（⇒ 归 V10）。只轮询 `wait_event_type` 而不记录 B 的终态，前两种的原始观测确实长得一样；**加上终态与 A 未提交的证据后，它们就不再是同一种观测**。轮询上限、首次观测时刻、B 的终态三者必须同时落纸（第 13 批 O-43；第 14 批把「路径 B 的证据基础」从探针改为自有五项）。

> **第 4 步必须早于第 5 步，且采样只取一次（第 12 批）。** 第四、第五连接是**受控探针**，不是「第三连接违规」；但它们确实会在目标行上取 `SHARE` 锁（探二成功时）。若先跑探针再采样，`pg_blocking_pids(B.pid)` 可能同时列出 A 与探二，P2a 的「只返回 A」就会被判成不成立——**那是判据自己制造出来的无效**。因此顺序固定为：**确认在等（第 3 步）→ 采样 L1/L2/L3（第 4 步）→ 确认 A 仍未提交 → 跑探针（第 5 步）**，并且**采样值一经记录不得用后续读数覆盖**。

> **第 5 步的「前置确认 A 仍未提交」是 v2.0 新增，不是重复检查。** 没有它，「探一 1 行 + 探二 1 行 ⇒ 失败（强度 ≤ `KEY SHARE`）」会把「A 其实已经提交、锁已释放」误判成「绑定侧根本没取到 `SHARE`」——一个要改设计，一个只是时序跑掉了。**A 已提交时记「无效（窗口失效）」，不记失败。**

**V8 与 V10 可以合并成一次执行，但判据必须分开记**：V8 判「锁的模式」，V10 判「等待结束后的拒绝」。合并记录会让「等了但没拒」这种半通过状态看不出来。

#### 4.8.5 V19 / V20 的执行协议（两项都要改测试库状态，不是只读观察）

V0～V17 是「读 catalog + 执行业务语句」，不改结构；V18 要 `downgrade` 一个 revision，属结构变更但可 `upgrade` 重放。**V19 要临时替换触发器函数、V20 要临时改策略——它们改的是被验证对象本身**，所以协议比判据更要紧。

**共同的五项前提**

| 项 | 要求 | 违反后果 |
|---|---|---|
| 环境 | 专用、可销毁的测试库；**不得连生产库，不得连共享开发库**（在他人正在使用的库上改策略会污染别人的结论） | 结论不可复现，且可能影响他人 |
| 角色 | 迁移 / 策略管理角色，且**仅在该库**有权限；业务侧观察用非豁免角色（`NOSUPERUSER` + 无 `BYPASSRLS`） | 用超级用户跑等于自我作证（§3D.5 第 3 条禁止） |
| 事务 | **按对象性质分域，不搞一条通吃**：<br>**结构侧**——V19 的函数体替换与实验操作、V20 的策略修改与负向实验，各自在**单个显式事务**内完成，结束一律 `ROLLBACK`，**不得 `COMMIT`**。<br>**数据侧**——V20 阶段 0 第 1 步「先建立有效绑定」**必须 `COMMIT`**，**不受本行约束**：它是**已提交的测试数据夹具**，不是临时结构修改。其保留与清理依赖下一行「专用可销毁库」，**不得为迁就本行而取消预先提交** | 结构侧违反 ⇒ 夹具变成永久改动；数据侧违反（即「为了统一回滚而把绑定也回滚掉」）⇒ 绑定不存在，缩短改的是空集合，V20 重新退化成 r5 的假阳性 |
| 快照 | 变更前与回滚后各存一份 `pg_policies`（`polname, polcmd, polroles, polqual, polwithcheck`）与 `pg_get_functiondef` 快照。**策略部分按 R1 比较**（`pg_get_expr` 规范化文本逐字节，**不直比 `polqual` 的 node tree 文本**）；函数体部分按 `pg_get_functiondef` 原文逐字比对 | 无法证明已复原 |
| 不入 CI | 这两项是受控环境里的负向验证，不是常规自动化测试；CI 只跑 V14 这类只读断言 | 任何人一次提交即可改策略，风险外溢 |

**V19 的观测链可靠性（Owner 第 9 批追加；缺任一项，V19 判「未取得」，不判通过也不判失败）**

`RAISE NOTICE` 是唯一能把「触发器执行了」与「触发器没执行」分开的信号，因此**观测链本身也是被测对象**——「没有捕获到 NOTICE」不能直接等同于「触发器没有执行」。以下六项固定为执行协议的一部分：

| 项 | 要求 | 不满足的后果 |
|---|---|---|
| **N1 客户端阈值** | 探针连接显式 `SET client_min_messages = notice`（或更宽），并在记录里写出实际取值 | 服务端发了、客户端吞了，与「没执行」在记录上完全同形 |
| **N2 捕获确实发生** | 所用驱动 / 测试框架必须真的收集服务端 NOTICE 并落到执行日志（各驱动的收集方式不同，**按实际驱动填写并留一行代码位置，不猜**） | 「没捕获到」被误读成「没发出」 |
| **N3 唯一标识** | NOTICE 文本必须带唯一 id（形如 `RAISE NOTICE 'D1-V19-PROBE %', '<uuid>'`），报告按该 id 检索 | 无法把某条 NOTICE 归属到某次执行 |
| **N4 三元绑定** | 每条 NOTICE 记录必须能关联到：`pg_backend_pid()`、本次事务（`txid_current()` 或事务开始时刻）、该唯一 id | 多次运行交错时记录无法区分 |
| **N5 阳性对照** | 替换函数体后，**先跑一次「必然触发该 NOTICE 且必然成功」的路径**，确认捕获通路可用；再跑失败路径 | 缺阳性对照时，「无 NOTICE + `42501`」始终有二义 |
| **N6 复原核验** | 测试结束回滚替换，并核验 `pg_get_functiondef()` 与替换前快照**逐字相等** | 等于永久修改了被验证对象 |

**N5 为什么不能省**：没有阳性对照，「无 NOTICE」永远无法排除「观测链丢失」。这正是 Owner 指出的情形——`client_min_messages` 被设置、但驱动没有收集，或 NOTICE 被日志配置吞掉，结果仍是「无 NOTICE + `42501`」，与「触发器未执行」**观测上不可分辨**。

**NOTICE 的插入位置**：必须放在函数体**进入后的第一条语句**，不能放在断言之前。否则「触发器执行了、但提前 `RETURN NEW`」也会漏掉 NOTICE，把「执行了但没走到断言」误判成「没执行」。

**V19 的三终态判读（含阳性对照与约束名两列）**

| 阳性对照（N5） | 失败路径 NOTICE | 终态 SQLSTATE | 约束名（`23503` 时必填） | 判读 |
|---|---|---|---|---|
| 捕获到 | 捕获到 | `23503` | **必须是 `fk_shot_revisions_constraint_pack_session_scope`**，否则见下方「约束名核对」 | 触发器执行且先于 `WITH CHECK` 拒绝 ⇒ **S2 顺序成立** |
| 捕获到 | **未捕获** | `42501` | —（非约束错误） | 触发器未执行（或执行了但未进入函数首部）⇒ **顺序未定**，须先查函数体替换是否生效 |
| 捕获到 | 捕获到 | `42501` | — | 触发器执行但未拒绝（`NEW` 未越界）⇒ **本用例没覆盖目标形状**，须改夹具，不得记为「顺序不成立」 |
| **未捕获** | 任意 | 任意 | — | **V19 无效**：观测链不可用。先修捕获通路，**不得由 SQLSTATE 反推触发器行为** |

**`23503` 不等于「就是那条断言」（Owner 第 10 批追加）**

`23503` 是 `foreign_key_violation` 的**通用码**。同一张 `shot_revisions` 上至少还有 `fk_shot_revisions_constraint_pack_project_entity`，另有指向 `projects` / `shots` 的归属外键。**只记 SQLSTATE、不记约束名，等于没区分是哪一道拒绝的**——而 V19 要证的恰恰是「断言触发的拒绝先于 `WITH CHECK` 的 `42501`」，认错约束等于认错机制。

取值方式：`GET STACKED DIAGNOSTICS v_constraint = CONSTRAINT_NAME`（PL/pgSQL 内），或客户端的 `diag.constraint_name` / `error.constraint`。**取不到就写「未取到」并判 V19「未取得」，不得按上下文猜一个填上。**

**V19 必录五项（缺任一项判「未取得」，不判通过也不判失败）**

| # | 项 | 说明 |
|---|---|---|
| 1 | SQLSTATE | `23503` / `42501` / 其它，原样记录 |
| 2 | **`constraint_name`** | `23503` 时**必填**；与预期不符 ⇒ 该次执行不能用于判 S2 顺序，须查是否触发了别处的约束 |
| 3 | NOTICE 唯一标识（N3） | 与本次执行的 `pg_backend_pid()` + 事务绑定（N4） |
| 4 | 实际执行的完整 `INSERT` 语句文本 | 含全部列值，事后可复现；**不得只记「插入一条修订」** |
| 5 | 执行角色与 GUC | `current_user` / `session_user`、`current_setting('app.current_tenant_id')` 实际取值（含是否为空） |

**V19 的两处陷阱**

1. **「触发器是否执行」不能从 SQLSTATE 反推。** 触发器执行了、但 `NEW` 恰好满足断言时它不抛错，流程照样走到 `WITH CHECK` 并得到 `42501`——与「触发器根本没执行」的终态**完全相同**。因此必须按 N1～N6 建立可验证的 NOTICE 观测链（`RAISE NOTICE` 为主，`log_min_messages=debug1` 抓服务端日志为辅，两者都要落到同一份执行记录里）。NOTICE 是即时送往客户端的，事务随后失败也不影响这条记录——**但前提是 N2 的捕获通路确实可用，且 N5 的阳性对照已经跑过**。
2. **一次运行不能推广到所有 RLS 形态，也不能推广到其他函数体版本。** V19 只回答「`INSERT` + 无 GUC」这一种形状、且只对**本次替换的那一版函数体**有效。`INSERT` + 有 GUC 但 `NEW` 越界、`UPDATE` 的 S3 路径、`COPY`、`INSERT ... SELECT`、`ON CONFLICT DO UPDATE` 都可能改变顺序或根本不进触发器，**各自要单独实测，不得由 V19 外推**。同理，函数体若在实施时被重写（哪怕只是调整语句顺序），V19 的结论即失效，须重跑。

**V20 的两处陷阱**

1. **V20 不是并发测试，矩阵的「并发」列已标「否」。** `ALTER POLICY` 是 DDL，对表取 `ACCESS EXCLUSIVE` 级锁，夹具期间对 `shot_revisions` 的访问被串行化。**这不是「测法瑕疵」，是「把并发这件事本身消掉了」**——所以 V20 只能证明「策略不对称时是否 fail-open」，任何「没出问题」的观察都不能反推并发下没问题。时序一律归 V11（V11 不改策略、不开 DDL）。**按两连接设计会直接与这条冲突**：第二连接的业务语句会被 DDL 锁挡住，测到的是锁等待而非 RLS 行为。**该锁级别未在目标 PG 版本上实测，属 §8 未取证项（第 15 条）。** 唯一允许的第二条连接是 **R4 的独立观察连接**：它只读 `pg_stat_activity`、不执行业务语句、不持目标行锁，因而不是「并发业务参与者」。
2. **「事务会回滚」不是复原的唯一保证。** 测试进程崩溃时连接断开会自动回滚；但连接池里的长连接可能存活、事务悬挂。**复原判据是「回滚后快照逐项相等 + V14 重跑通过」，不是「我写了 `ROLLBACK`」。**

**V20 的执行序列（三阶段九步；第 10 批要求显式化，第 11 批补第 8 步，第 12 批写清阶段与会话的对应）**

v1.5 的序列有一个**顺序错误**：它把「绑定」写在 `ALTER POLICY` **之后**。那样绑定本身会因 RLS 过滤变成 `UPDATE 0`（§4.6.1-S1），触发器根本不执行——后面「缩短成功」证明不了任何事，它只证明「本来就没有绑定」。**必须先有合法绑定，再制造不对称。**

v1.5 也把「执行 `ROLLBACK`」与「复原核验完成」压在同一个步骤里，同样不成立：`ROLLBACK` 之后原事务已结束，其快照内的读取不再反映回滚后的库状态。

| 阶段 | 步 | 操作 | 必须留下的事实 |
|---|---|---|---|
| **0 准备** | 1 | **正常策略下**以非豁免业务角色 + 租户 A GUC 建立一条**有效绑定**（修订 → 约束包），确认 `UPDATE 1` 并提交 | 存在**已提交**的绑定；记下 `shot_revisions.entity_id` 与包 `entity_id` |
| | 2 | 存修改前快照：`pg_policies` 四列 + `pg_class` 两个 RLS 开关 + `pg_get_functiondef` | 基线指纹 |
| **1 夹具（单事务）** | 3 | `BEGIN`；`ALTER POLICY` 把 `shot_revisions.qual` 改 `false`（**包策略不动**） | 事务开始时刻、`pg_backend_pid()` |
| | 4 | **同一会话内 `SET ROLE` 到非豁免业务角色**（同一租户 A GUC），验证两件事：<br>① `SELECT 1 FROM constraint_packs WHERE entity_id = <包>` → **1 行（可见）**<br>② `SELECT 1 FROM shot_revisions WHERE entity_id = <已绑定修订>` → **0 行（不可见）** | **不对称条件成立的直接证据**。①② 任一不符 ⇒ **停，本次作废**——夹具没造出目标条件，不是「缩短被拒」 |
| | 5 | 执行缩短：`UPDATE constraint_packs SET shot_ids = shot_ids - '<镜头>'` | 终态：成功（`rows=1`）或拒绝（`23503` + **约束名**） |
| | 6 | `ROLLBACK`；并确认该会话**已无** `idle in transaction`（`pg_stat_activity`） | 夹具事务已终止的证据 |
| **2 复原核验（新事务）** | 7 | **新开一个只读事务**：重读 `pg_policies` 四列、两个 RLS 开关、`pg_get_functiondef`，按 **R1 / R2** 逐项比对；同一事务内重跑 **V14**（R3） | 快照比对结果（逐项，不是「看起来一样」）+ V14 结果 |
| | 8 | **结束该只读事务**（只读事务，`COMMIT` / `ROLLBACK` 皆可，不产生任何改动），并记录结束时刻 | 只读事务已结束的证据（结束时刻 + 该连接 `state`） |
| | 9 | **换一条独立的观察连接**（不复用执行连接、不复用第 7 步的连接）核 **R4**：`pg_stat_activity` 中夹具会话 `state = 'idle'` 且 `xact_start IS NULL`；确认该连接不会进入连接池被后续测试复用 | R4 结论。**第 8 步未完成前，第 9 步无论看到什么都不能作为 R4 的证据** |

> **第 6 步与第 7 步不能合并。** `ROLLBACK` 之后原事务已结束，在已结束的事务里读到的只能是回滚前那一刻的视图——拿它比对等于自己和自己比。**「执行了 `ROLLBACK`」是动作，「复原核验完成」是结论，两者之间必须隔着一个新事务。**

> **第 8 步不能省（Owner 第 11 批指出）。** v1.6 把「新开只读事务做 R1～R4」压在第 7、8 步里，而 **R4 要回答的恰恰是「那个事务还在不在」**——一个尚未结束的事务不能同时充当「已经结束」的证据。这不是措辞问题：只要第 8 步缺失，R4 就只能靠`state`恰好在采样瞬间为 `idle` 来「碰对」，而**采样本身会让它短暂 `idle`**（事务间隙），于是**自证成立**。**顺序固定为：只读事务内做完 R1/R2/R3 → 结束它 → 换独立连接读 R4。**

> **为什么用 `SET ROLE` 而不是开第二连接。** `ALTER POLICY` 已对该表取 `ACCESS EXCLUSIVE`，第二连接的业务语句会被这把锁挡住——于是「测到的」是锁等待，而不是 RLS 行为。单会话内切换 `SET ROLE` 既能以业务身份执行，又不引入第二个等待者。**若 `SET ROLE` 无法满足权限要求（例如业务角色缺 `shot_revisions` 的 `SELECT`），必须先解决测试执行身份设计，不得退回两连接并发执行**——那是把 V20 悄悄改回它不能承担的那种实验。

> **「单会话」的准确含义（第 12 批）。** 矩阵里的「单会话」，指的是**负向实验期间只有一个业务执行会话**，不是「整个过程只允许一条连接、一个事务」。实际形态是**一个业务会话跨越三个事务阶段 + 一条只用于核 R4 的观察连接**：阶段 0 用业务会话建立并**提交**绑定（数据夹具）；阶段 1 在同一会话内单事务完成策略修改与负向实验并 `ROLLBACK`（结构侧回滚）；阶段 2 新开只读事务做 R1/R2/R3；R4 在该只读事务**结束之后**，由**独立观察连接**读 `pg_stat_activity`。**观察连接不是并发业务参与者**——它不执行业务语句、不持目标行锁、不进连接池被后续测试复用，因此不改变「并发：否」的结论。**反过来也不成立**：这条豁免只给 R4 的观察连接，**不得据此把负向实验改回两连接并发执行**——业务语句的第二连接仍然会被 `ACCESS EXCLUSIVE` 挡住（O-42）。

> **第 4 步是本轮的实质新增。** 没有它，「缩短成功」有两种完全不同的解释：①策略不对称导致 fail-open（O-14 被实证）；②绑定压根没建成、缩短改的是空集合。两者的外部表现都是「语句成功」，**只有第 4 步的两条可见性断言能把它们分开**。

**V20 的复原判据（四项全过才算复原；R1/R2/R3 在第 7 步的只读事务内核，R4 在第 8 步结束该事务之后、由独立连接核）**

| 项 | 核验内容 | 不通过的处置 |
|---|---|---|
| **R1 策略快照** | 回滚前后各存一份 `pg_policies`：`polname, polcmd, polroles, polqual, polwithcheck`。比较用 **`pg_get_expr(polqual, polrelid)` 与 `pg_get_expr(polwithcheck, polrelid)` 的规范化文本逐字节相等**——`polqual` 本身是 `pg_node_tree`，直接比 node tree 文本会因内部表示差异产生假不等 | 视为未复原，禁止继续下一项测试 |
| **R2 RLS 开关** | 回滚后 `pg_class.relrowsecurity` / `relforcerowsecurity` 与该表其余属性未变（夹具只该动策略，不该动开关） | 同上 |
| **R3 V14 重跑** | 两表 `qual` 去表名后逐字相等（策略同形守卫） | 同上 |
| **R4 连接状态** | **必须在第 8 步结束只读事务之后**、由**独立观察连接**核验（第 9 步）：夹具会话 `pg_stat_activity.state = 'idle'` **且 `xact_start IS NULL`**（不是「恰好不在事务中」，是「没有未结束的事务」）；连接池中的同一连接不得被后续测试复用。**在第 7 步的事务内部读到的 `idle` 不算 R4 证据**——事务间瞬态 `idle` 会让 R4 自证成立 | 先清理（终止悬挂会话 / 丢弃该连接），再继续 |

**V20 的结论边界（Owner 第 9 批明确裁决，照录）**：认可 V20 的**测试定位**（直接制造单侧不可见条件、验证是否静默放行）与**隔离要求**；**不认可**把 V20 的结果解释为「绑定侧与改包侧并发竞争 / 锁顺序 / 时序安全」的证据。理由不是「测法不对」，而是 `ALTER POLICY` 对目标关系取 `ACCESS EXCLUSIVE`，夹具期间该表访问被串行化——**它把并发这件事本身消掉了**，因此任何「没出现问题」的观察都不能反推并发下没问题。时序归 V11。

**两项都不构成 D1 的通过条件。** V19 只定 D1-N10 的预期形状；V20 只把 O-14 的失败模式固定下来——它得到「缩短成功」时，证明的是**当前形态确实可能静默放行**，而不是系统通过。D1 能否实施，仍由「V1 通过 ∧ V4/V5/V10/V11 符合预期 ∧ **V8 判「通过」**」共同决定。**注意 V8 的「通过」只有一条来源**：路径 A 的五项前提齐备（P1a / P1b / P2a / P2c / P2b）且规则 1～7 全部走通；**路径 B 永远不产出「通过」**——它只产出「失败（有效反证）」或「无效」，因为它的证据基础是「A 持锁却挡不住 B」，与「锁强度符合预期」是两件事。

---

### 4.9 未闭合的 RLS 风险（**已定位、可检测，不等于已消除**）

| 风险 | 方向 | 当前缓解 | 残余 |
|---|---|---|---|
| 绑定侧看不到包 | fail-closed | 前置断言把错误从「不属于项目」纠正为「作用域缺失」 | 仍会拒绝合法写入——若 V1 失败即为阻断。**注意**：无作用域时这条路径根本不到断言（S1，`UPDATE 0`），断言可达的只有 S3（O-24） |
| 改包侧看不到修订集合 | **fail-open** | **无运行时缓解。** 仅有两项检测手段：V11（真实并发）+ V20（策略不对称夹具），V14 是文本同形的代理 | **v1.2 在这里写「前置断言 + 守卫测试 + 结构保证」是错的**（O-23）：断言检查的是 `NEW.project_id` 指向的项目是否可见，与修订集合可见性无关，在对称策略下恒为真。该风险**只能被检测，不能被消除** |
| 迁移/运维连接的 RLS 过滤 | 静默 0 行 | Q0 守卫（§1.3） | 运维脚本不在 Q0 覆盖范围内，须写进 runbook。**且无异常兜底**（S1），故 runbook 必须要求校验影响行数 |
| 触发器依赖调用方对 `shot_revisions` 的 `SELECT` | `42501` | 由 V13 显式验证 | 新增一条角色耦合，须写进授权矩阵注释（不新增授权） |
| 函数被「优化」成 `STABLE` | **fail-open**（最难发现） | V7 断言 + 注释写明理由 | 无运行时兜底；一次性能优化即可击穿 |
| 改包侧被补上行锁 | **ABBA** | §4.3.6 四件套 | 运行时无法自证；只能靠评审与压测 |

**O-14 的准确表述（v1.4 定稿，取代此前各版的措辞）**

当前「改包侧零行锁」方案**没有运行时 fail-open 缓解**。围绕它只有三类东西，性质各不相同：

| 类别 | 具体 | 能做什么 | 不能做什么 |
|---|---|---|---|
| 结构来源（降低发生条件） | 两表策略由同一 `_row_visibility()` 生成 + 两表都挂 `(project_id, tenant_id) → projects` 复合外键（O-20） | 使「单侧不可见」**必须人为改动**才能出现 | 改完以后，**没有任何机制会报错** |
| 守卫（防改动） | V14：两表 `qual` 把表名替换为占位符后逐字相等 | 防「只改一张表」 | **文本代理**，不验证真实角色下的行可见性 |
| 检测（发现后果） | V11（真实并发下等待后是否拒绝）、V20（策略不对称夹具下是否静默放行） | 前者是判决点，后者是直接复现 | **只能检测，不能消除**；不跑就什么都不知道 |

**不得在任何文档（含 ADR）里把这一风险写成「已缓解」。** 准确写法是「已定位、发生条件受结构约束、可被两项实验检测」。这样写的目的不是让这一行看起来更差，而是让下一次审计不必重新发现它，也让「守卫测试通过」不会被当成「风险消失」。

**这一条是文档约束，不是对结构效果的否定（Owner 第 9 批追加）**

禁止写「已缓解」，**不等于**说这些结构没有任何风险降低效果。两个方向的误读都必须避免，故三层效力分开陈述、不得合并、也不得反向扩大：

| 层 | 它确实做到的（应如实写） | 它做不到的（不得暗示） | 禁止的写法 |
|---|---|---|---|
| 结构来源 | 把「单侧不可见」从**可能自然发生**压到**必须人为改动才出现**（同源 `_row_visibility()` + 两条复合归属外键） | 改完以后没有任何机制会报错 | 「结构上不可能发生」「已由外键保证」 |
| 守卫（V14） | 防「只改一张表」这一类改动，范围明确 | 只做文本代理，不验证真实角色下的行可见性；不覆盖「两张表一起改」 | 「V14 通过 ⇒ 可见性对称已证明」 |
| 检测（V11 / V20） | 能发现后果：前者是判决点，后者是直接复现 | 只能检测，不能消除；不跑就什么都不知道 | 「检测已覆盖 ⇒ 风险可控」 |

**两种误读的方向相反、危害相同**：向左写成「已缓解」，下一轮审计会以为风险消失而不再追问；向右写成「这些结构没有实际作用」，会让后续维护者认为同源策略与复合外键可以随手拆掉——那恰好是把「结构来源」这一层拆掉，把风险推回「可能自然发生」。**本节要求的准确表述是：发生条件被结构性收窄，失效后无自动告警，只能靠检测发现。**

**对称性本轮从「推论」升格为「结构后果」**（O-20）：两表策略由同一 `_row_visibility()` 生成，且两表都挂 `(project_id, tenant_id) → projects(entity_id, tenant_id)` 复合外键 ⇒ 同项目两行的 `tenant_id` 必须都等于项目行的 `tenant_id` ⇒ 谓词的两个合取项在两表上**必然同真同假**。这比 v1.1 的理由（「策略文本同形」）强一层：即便有人改了策略文本，只要改法仍只依赖这两项，对称性也不会退化；真正能打破对称的是**引入第三项判据**（例如给其中一张表加组织维度列）。

**策略同形守卫测试（T-RLS，= V14）**：断言两表 `qual` 在把表名替换为占位符后完全相等。这条测试防的是「有人只改一张表的策略」——那是把上表第二行从「结构后果」推回「静默失效」的唯一路径。**它是代理指标，不是可见性验证**（裁决 §3F.3 照录）：`qual` 文本相同不等于两行在真实角色下同时可见，真正的行为判定只有 V1（两表都可见）与 V20（单侧不可见时是否 fail-open）。

**前置断言的正确定位（O-23 / O-24）**：它解决的是**错误归因**，不是 fail-open。它可用的范围也只有「`NEW` 指向范围外的行」这一类越界写入（S3）；对「看不见既有行」这类问题它无能为力，因为触发器根本不会被调用。

---

## 5. B-4：Worker 执行期不复核包状态——登记为有意设计

### 5.1 事实（不是推断）

`spec_resolver.py:121-147` 的第 5 步只复核三件事：`ShotSpec` 仍 `LOCKED`、仍是规格绑定的那一份、双哈希未变。全模块不 import、不查询 `constraint_packs`（实测零命中）。

因此 B-4=B **与现状零冲突**：它不是「改掉某个行为」，而是把现有的缺失确认为目标语义。

### 5.2 三处落点（缺一处，下次审计就会重记为「缺失」）

| 落点 | 内容 |
|---|---|
| ADR | 在 ADR-R47 的修订条款里写明：已冻结规格的执行不因包状态变化而中断；包撤销不是历史规格的追溯失效机制 |
| 代码注释 | `spec_resolver.py` 模块文档新增一段：「此处刻意不复核约束包状态（B-4=B）。包撤销影响后续绑定与新规格派生；执行期阻断属新的安全决策。」 |
| 测试 | 新增 `test_frozen_spec_executes_after_pack_revoke`（集成）：派生规格 → 包转 `REVOKED` → resolver 仍返回 `ResolvedGenerationInput`，且失败码集合不含任何 `constraint-pack-*` |

可选的第四处（静态护栏）：在 `tests/unit` 断言 resolver 源码不出现标识符 `constraint_pack`。它能防止「有人顺手加一条检查」把有意设计改回无意的阻断。代价是对注释文本敏感，须写在测试 docstring 里说明「故意脆弱」。

**本包新增第五处（与 D1 联动）**：断言 `trg_constraint_packs_coverage` 的 `UPDATE OF` 列清单不含 `status`。B-4 的自由度一半在 Worker，一半在这个触发器的列清单上——只登记前者，改包侧一次「顺手加个 `status`」就会把撤销变成阻断。

### 5.3 明确不做

- 不给任务表加「包状态快照」列（那会把撤销语义变成任务生命周期的一部分）；
- 不在 `finish` / 资产登记 / QC 入队处补查包状态；
- 不把「紧急阻断已冻结任务」当作本项延伸——裁决 §3B.3 已声明那是新的安全与合规决策。

---

## 6. B-7：`locked_dimensions` 仅保留审计用途

### 6.1 结论

**现状即目标，零代码改动。** B-7=C 的两层裁决在当前实现中已经成立：

| 裁决约束 | 当前实现 | 是否已满足 |
|---|---|---|
| 1. 不进入 `render_prompt()` | 模板只消费 `camera_path` / `subject_paths` / `shot_size_changes` / `aspect_ratio`（`generation_template.py:24-29`） | 是 |
| 2. 不进入 `generation_parameters`、不扩 `PARAMETER_KEYS` | `PARAMETER_KEYS = {"guidance_scale","seed","steps"}`（`generation_spec.py:92`） | 是 |
| 3. 不改 `prompt_text` / `spec_sha256` / `template_version` | 两代身份域构造器（§3.6.3）均不含该键；`TEMPLATE_VERSION = "afs-shot-spec-v1"` 不变 | 是（v2 必须继续保持） |
| 4. 保留事实属性，不删字段、不停保存 | `ShotSpecFacts.locked_dimensions` 仍在（`:242`），`shot_specs` 列仍在（`orm.py:437`） | 是 |
| 5. 不为它加 `constraint_packs` 跨域授权 | B-5 七列不含该列（§2.1） | 是（实施时保持） |

**注意区分两件事**：`shot_specs` 的跨域授权**已经**包含 `locked_dimensions`（`db_grants.py:445-464`），那是 ShotSpec 侧既有读面，不因 B-7=C 变更；B-7 约束 5 禁止的是给 `constraint_packs` 增列。混淆这两者会误删一个与本题无关的授权。

**v2 带来的新约束**：§3.6.3 把身份域拆成两个构造器后，`_identity_payload_v2` 同样不得包含 `locked_dimensions`——B-7 的约束 3 从「一个函数」变成「两个函数」都要守。

### 6.2 为什么它是「零改动但高风险」

`ShotSpecFacts` 携带 `locked_dimensions` 却被 `derive_spec()` 全程忽略（`:488-545` 无引用）。这个「读了不用」的状态是安全的，但很脆弱：任何一次「顺手把它拼进提示词」的改动，都会在**没有人注意的情况下**改变 `prompt_text`，进而改变 `spec_sha256`，使「同输入同输出」不再成立。

### 6.3 四条钉死测试（v1/v2 各跑一遍）

| 编号 | 断言 | 防的是什么 |
|---|---|---|
| T1 | 两个仅 `locked_dimensions` 不同的 `ShotSpecFacts`，`render_prompt()` 输出逐字节相同 | 有人把它拼进模板 |
| T2 | `identity_payload()` 的键集合（v1 与 v2 各自）不含 `locked_dimensions` | 有人把它加进身份域 |
| T3 | `PARAMETER_KEYS == {"guidance_scale","seed","steps"}` | 有人扩参数白名单 |
| T4 | `template_digest()` 与冻结值一致 | 有人改模板文字却不升版本 |

### 6.4 留痕位置

`ShotSpecFacts` 的 docstring 增一句：「`locked_dimensions` 仅作审计事实，不参与派生（B-7=C：语义层两个不同概念，接入层不参与生成）。」——把裁决写在字段旁边，比写在 ADR 里更可能被读到。

---

## 7. 实施顺序与阻断

| 序 | 步骤 | 依赖 | 当前阻断 |
|---|---|---|---|
| 0 | Owner 实施授权 | — | **全部阻断** |
| 0a | Owner 对 **v2.3** 的复审（P0-1～P0-4 与已修部分不重开；本轮核 **r13 新增的证据身份链自身是否还有「把显示格式 / 视图作用域 / 类型描述当成对象身份」的判据**） | 0 | **阻断 2、9**（形态与预期未定则触发器写法与测试断言都未定）。**复核口径八项（五项沿用第 14 批、第 15 批增第六项、第 16 批增第七项、第 17 批增第八项）：① 每条失败路径是否能在实际执行顺序中走通；② 每条路径要求的证据是否在其终止之前能够取得；③ 同一组探针结果是否只能产生一个终态；④ 无效条件是否可能覆盖已经成立的失败证据；⑤ 设计包 / 裁决记录 / 速览 / 合订本是否完全一致；⑥ **每条「某方持锁」的结论是否都指向一次可核验的执行——即「语句成功 / 命令标签 / catalog」中没有一项被单独当作「已持锁」的证据**；⑦ **每条「某函数被执行」的结论是否都指向运行时事实——catalog 的启用类别（`tgenabled`）、函数名、以及「或更强」的锁模式白名单，是否有一项被当成了会话状态或绑定身份的替身**；⑧ **每条「某对象就是这个对象」的结论是否按对象标识判定——是否用 `regprocedure` / `regclass` 这类对象标识符类型的**文本输出**代替 OID 比较（文本随观察连接的 `search_path` 变化）、是否用集群级视图（`pg_locks`）的 `relation` OID 代替「本库的这张表」、是否把 `tgattr` 这种列号向量当列名读；以及「客户端可见的语句清单」是否被当成了「数据库内部执行记录」**。** 另须过**路径可达性检查**：路径 A 与路径 B 的终止点、取证点、判定入口三者在执行顺序表里必须同址——任一路径的终止早于其证据取得点，即为不可执行。**v1.4～v1.9、v2.0～v2.2 的 0a 结论均为「暂不验收」，本轮是 v2.3 的 0a** |
| 0b | D1 的 RLS / 执行身份 / 快照 / 死锁验证（§4.8 V0～V20） | 有库环境 | **阻断 2、4、5、7、8**；V11 或 V20 任一项呈现与预期相反的结果，即回 §4.3.7 / §4.9 重设计 |
| 1 | R-a：存量 Q0/Q1/Q2 → 列 + CHECK + 外键 + 索引 | 0 | — |
| 2 | R-b：存量 Q3/Q4 → 两个函数 + 两个触发器 | 0b、1 | — |
| 3 | R-c：`generation_specs` 身份列 + 版本 CHECK | 1、2 | 链尾，`down_revision` = R-b（单 head 线性链） |
| 4 | 写入侧：确认修订时解析 ACTIVE 版本 | 1 | — |
| 5 | D4 读面：`ShotRevisionBindingFacts` + 端口 + 七列授权 | 0 | — |
| 6 | B-5 读面：`ConstraintPackFacts` + 端口 + 七列授权 | 0 | — |
| 7 | `derive_spec()` 与请求模型改造（v2 身份域） | 3、5、6 | — |
| 8 | 契约同步（§1.2、§3.6.6） | 1、3、7 | — |
| 9 | 测试补全（§3.8 / §4.6 / §5.2 / §6.3 / T-RLS） | 1-8 | — |
| 10 | B-4 / B-7 登记（ADR + 注释 + 测试） | 0 | 可并行 |

**三条顺序铁律**

1. **R-b 必须与「开放新的 `BOUND` 绑定路径」同版本或更早。** 不得先放绑定、后补覆盖校验（裁决 §3C.2 末段）。
2. **RLS 验证必须先于 R-b 合入。** 若触发器在真实角色下不可用，R-b 的全部并发结论作废；先合入再验证等于让主线背一个未证结论。同理，**V11（等待后快照刷新）必须先于 R-b**：它决定「改包侧零行锁」是不是成立，不成立则触发器要按 §4.3.7 重写，届时合入的是错形态。
3. **授权矩阵与实际授权必须同批次。** `test_least_privilege_grants.py:207` 会逐列比对，分批上线会出现「矩阵有、库无」的红灯期。

---

## 8. 未取证项（不得以本包替代）

1. **§1.3 的五条 SQL 未执行。** 无库环境；Q0～Q4 的真实结果未知。
2. **§4.2 的 PL/pgSQL 未在 PG 上编译验证。** 语法、`FOR SHARE` 与 RLS 的交互、`RAISE ... USING CONSTRAINT` 的错误映射均未实测。
3. **§4.8 的 V0～V20 全部未执行。** 这是两个阻断项之一，也是本包结论里最脆弱的一环。其中 V11（等待后快照刷新）与 V20（策略不对称夹具）是**判决项**，不是补充测试。
4. **§4.3 的锁顺序结论是推导，不是实测。** 形态判定（乙/丙/丁/戊均成环、甲不成环）来自环的必要条件，属结构性结论，不依赖实测；但「甲形态仍然有效」依赖 `VOLATILE` 快照与等待后重读两条**行为**，只能由 V10/V11/D1-C2 证明。**本包不声称已证明，只声称已把它变成可判定的命题。**
5. **§4.3 的结论只覆盖两条路径之间的一对行锁。** 唯一索引、RI 触发器、其它写路径、同事务锁升级都不在本节范围内（§4.3.2 末段）。**这是边界，不是遗漏**；引用本节结论时不得简化为「无死锁」。
6. **V15 的 300 轮零 `40P01` 只是补充证据**，不构成形式化证明（O-25）。
7. **`FOR SHARE` 相对 `FOR UPDATE` 的吞吐收益未实测。** 它来自锁模式语义（`SHARE` 之间不互斥），但实际影响取决于批量确认的并发度，未做基准。
8. **§4.6.1 的 S2 先后顺序未实测**（`BEFORE ROW` 触发器与 `WITH CHECK` 谁先）——这是 V19 的全部内容；在它跑出来之前，D1-N10 的预期只能是「两者之一，须记录」。
9. **未跑 `alembic upgrade head` / `downgrade`。** §1.5 的回滚演练只有步骤，没有结果。
10. **未跑任何测试。** §3.8 的测试影响清单来自静态阅读。
11. **v1 存量规格的分布未知。** 有多少行仍是 v1、其中多少 `constraint_snapshot_id` 会被下游当作业务标识解释，未逐一确认。若存在审计脚本，须按版本分派（§3.6.7）。
12. **`shot_revisions` 的真实行数量级未确认。** §1.2 关于「锁窗口不是主要矛盾」的判断依赖这一点。
13. **`generation_tasks.constraint_snapshot_id` 的外部读取方未全量核查。** 本包假定它只是回显；若某个报表按它聚合，v2 行写入空串会让该报表少一维。**Owner 第 7 批已把这套双字段结构的下游一致性列为必须一致的四处（创建 / 重试 / 历史读取 / 审计脚本），验收时不得声称已闭环**（§3F.6）。
14. **L4 的前提未实测。** 探针在真实角色下的命中率（P1a 前置检查）、前置检查与探针之间目标行是否被并发改动、以及 `FOR NO KEY UPDATE NOWAIT` 在目标 PG 版本上的报错码是否恰为 `55P03`（而非 `40001` / `40P01` 等，后者按判定规则 4 判「无效」而非「通过」），都是**设计推断**。若前置检查在正常作用域下返回 0 行（探针查不到本应可见的行），V8 须退回以 L2 + L3 为主判据，并按 §4.8.4 重写。
15. **`ALTER POLICY` 的实际锁级别未实测。** §4.8.5 的「`ACCESS EXCLUSIVE` ⇒ 夹具期间表被串行化 ⇒ 不能测时序」这一结论来自 PG 文档与源码阅读，**未在目标 PG 版本上用 `pg_locks` 观察过**。若实测只是 `ShareRowExclusive` 之类，V20 的结论边界不变（仍不作并发证据），但 §4.8.5 的措辞须改。
16. **V19 的 NOTICE 捕获通路未确认（N2）。** 本项目实际使用的驱动 / 测试框架是否暴露服务端 NOTICE、以何种 API 暴露、能否按 `pg_backend_pid()` 归属，**未逐一核实**。这是 N1～N6 里唯一可能直接推翻整个观测链的一项；**跑 V19 之前必须先确认它**，否则阳性对照（N5）也会一起失效。
17. **`pg_get_expr()` 输出的稳定性未实测（R1）。** R1 用 `pg_get_expr(polqual, polrelid)` 的规范化文本逐字节比较，前提是该输出在同一 PG 版本、同一策略定义下可复现。若实测不稳定（例如 OID 顺序影响），R1 须改为逐个 node 字段比较，或退回 `pg_dump --schema-only` 的段落比对。
18. **`SET ROLE` 下 RLS 的求值行为未实测（V20 第 4 步的前提）。** §4.8.5 的 V20 改用「单会话 + `SET ROLE` 到非豁免业务角色」取代第二连接。前提是：`SET ROLE` 之后策略谓词按**新角色**求值、`FORCE ROW LEVEL SECURITY` 对新角色仍然生效、且 `current_user` 与 `session_user` 的差异不影响 `_row_visibility()` 的判定。这三条**均为文档推断**，未在目标 PG 版本上验证。若实测显示 `SET ROLE` 后策略仍按会话原始角色求值，V20 必须改为「专用业务角色直接连接 + 该连接不开 DDL」，**并重新设计谁能执行 `ALTER POLICY`**——不能既用管理连接开 DDL、又指望同一连接以业务身份读到不对称的行。
19. **`GET STACKED DIAGNOSTICS ... CONSTRAINT_NAME` 在 `BEFORE ROW` 触发器内是否取得到（V19 第 2 项必录）。** 触发器抛 `23503` 时，约束名由 `ERRCODE` + `CONSTRAINT` 选项决定，但本项目断言是否显式设置 `CONSTRAINT` 选项、以及客户端驱动是否把 `constraint_name` 透出，均未核实。取不到时按 V19 必录五项判「未取得」，**不得由约束名之外的信息猜测是哪一道拒绝**。

20. **采样前的等待可观测性、轮询上限、两个信号的同向性均未实测（P2c / P2a）。** V8 的第 3 步要求「确认 B 已进入 `wait_event_type='Lock'`」，这依赖四件未验证的事：① 目标 PG 版本上，等行锁时 `pg_stat_activity.wait_event_type` 是否稳定为 `Lock`（不同版本 / 等待目标可能落到 `LWLock` 或 `IO` 段）；② 轮询间隔 100 ms 是否会**错过**极短的等待（锁等待通常持续到 A 提交，不会错过；但若 B 的语句因其他原因短暂等待后继续，可能只被扫到一次）；③ 轮询上限 5 s 是否足以覆盖 B 的语句解析与执行前开销；④ **`wait_event_type='Lock'` 与 `pg_blocking_pids()` 非空在真实快照里是否总是同时出现**——第 12 批把 P2c 统一为**只看 `wait_event_type`**，正是为了不必依赖这个同向性；但两者若出现不一致（前者未置位而后者已非空，或反之），执行记录必须**原样保留两个值**并按 P2c 判无效，**不得用「另一个信号支持」把它们调和成成立**。四项均未实测；**「轮询期内从未见到 `Lock` 等待」必须先看 B 的终态**：B **仍在执行** ⇒ 判「无效」（空窗；上限不足属夹具问题，不属被测行为问题）；B **已在 A 未提交期间完成 `UPDATE 1`** ⇒ 转**路径 B**，按 B1～B5 判（五项齐 ⇒ 失败、缺项 ⇒ 无效），**不得因「没见到 `Lock`」把这条有效反证吞成无效**（O-43）；B **报错退出** ⇒ 归 V10。**路径 B 的 B1～B5 五项同样未实测**：v2.1 已把 B1 拆为 B1a～B1f，承认「A 持锁」**不能只由「语句命令标签 + catalog + 函数定义快照」间接取得**（P0-4）。**新拆分出的三项取证动作本身也未实测**：① **A 会话内回读**能否稳定读到本事务未提交的新值（需确认 A 的连接未被 `SET TRANSACTION READ ONLY` 等限制、且回读语句不加 `FOR` 锁）；② **`pg_locks` 中 `constraint_packs` 的表级 `RowShareLock` 是否必然出现且可稳定读到**（它应在 A 语句返回后即存在并持续到事务结束，但「A 事务内先跑过其他 `FOR SHARE` 语句」会让它失去行身份的解释力，故必须同时落 A-E6 的语句清单）；③ **`auto_explain` 的 `log_nested_statements`** 是否在目标 PG 版本上真能记录 plpgsql 函数体内的嵌套 `SELECT ... FOR SHARE`（若不能，B1e 的引理就是唯一主证，报告中须写明「未启用直接观测」）。跑 V8 时若 A 的语句标签不是 `UPDATE 1` / `INSERT 0 1`、或 A-E2 显示 `SET` 未含 `UPDATE OF` 五列、或 A-E5 无表级锁记录，**B1 直接不成立，结论是「无效」而不是「失败」**。 **v2.2 另有三项取证动作未实测**：④ **A 会话的 `session_replication_role` 是否可稳定读**——`SHOW` 与 `current_setting('session_replication_role')` 应等价，但若连接被连接池以 startup `options` 预设，须确认读到的就是本次执行生效的值；且「`replica` 下触发器被跳过」这一行为应在目标 PG 版本上用**阳性对照**确认（同一语句在 `replica` 下应当「成功但无锁、标签仍为 `UPDATE 1`」）；⑤ **~~`tgfoid::regprocedure` 的输出格式值得固定成字符串~~（v2.3 撤回该取证项）**——v2.2 要求「实际打印一次再固定比对字符串」，**这个做法本身不成立**：`regprocedure` 的文本输出按**观察连接当时的 `search_path`** 决定是否省略 schema，**同一 OID 在不同会话里可以打印成两种字符串**，打印过一次并不能把它固定住。**v2.3 已把该判据改为 OID 相等**（`tgfoid = '…'::regprocedure::oid`），不再依赖显示格式；留下的未取证项是**右侧字面量能否在目标库内解析**（函数签名不符会直接报 `42883`），须演练时确认一次；⑥ **`tgattr::int2[]` 与 `tgqual` 在 `pg_trigger` 中的可读性**——`tgattr` 是 `int2vector`，需经 `::int2[]` 转数组再与 `pg_attribute` 关联才能比对列名；`tgqual` 仅在存在 `WHEN` 时非空且内容为 `pg_node_tree`，本设计**只判 `IS NULL`、不解析其内容**。**这三项都属于「判据本身可能需按目标版本微调」的类型，跑 V8 前必须先做一次演练，把实际输出格式记进报告。**

---

## 9. 授权后开工清单（按文件汇总）

| 文件 | 改动 | 来源 |
|---|---|---|
| `data/migrations/versions/<R-a>.py` | 新迁移：Q0/Q1/Q2 守卫 / 列 / CHECK / 外键 / 索引 | §1.1-1.3 |
| `data/migrations/versions/<R-b>.py` | 新迁移：Q3/Q4 审计 / 两个函数 / 两个触发器 | §4.2、§4.5 |
| `data/migrations/versions/<R-c>.py` | 新迁移：`generation_specs.constraint_pack_entity_id` + 版本 CHECK | §3.6.2 |
| `.github/workflows/ci.yml:259` | `EXPECTED_HEAD` 更新为 R-c | §1.2 |
| `services/project_planning/repository/orm.py` | `ShotRevisionModel` 加列与约束；`GenerationSpecModel` 加列与 CHECK | §1.2、§3.6.2 |
| `services/project_planning/service/shot_draft_service.py:498` | 写入前解析 ACTIVE 版本 | §1.6 |
| `services/production_planning/domain/generation_spec.py` | `ConstraintPackFacts`、`ShotRevisionBindingFacts`、v1/v2 构造器、`SPEC_SCHEMA_VERSION=2`、`DERIVATION_VERSION`、`to_dict`、`derive_spec()` 签名、`ShotSpecFacts` 注释 | §2.2、§3.5、§3.6、§6.4 |
| `services/production_planning/service/generation_service.py` | 读绑定与包事实、十步准入、任务行与幂等取值 | §3.4 |
| `services/production_planning/api/generation_routes.py:114` | 请求字段降级为可选 + 路径规则 | §3.3 |
| `services/production_planning/repository/sqlalchemy_repos.py` | `get_constraint_pack_facts()`、`get_shot_revision_binding()`、`SHOT_REVISION_BINDING_SELECT_COLUMNS` | §2.3、§3.9.3 |
| `workers/generation/spec_resolver.py` | 版本分派 + 形态校验；B-4 注释 | §3.6.5、§5.2 |
| `packages/shared/db_grants.py`（生产域块） | `constraint_packs` 七列（B-5）；`shot_revisions` 七列（D4）；注释说明「改包写路径要求 `shot_revisions` SELECT」 | §2.4、§3.9.5、§4.8-V11 |
| `contracts/schemas/object_schemas.schema.json` | `ShotRevision` 字段 + if/then；`GenerationSpec` 加 `spec_schema_version` 与 `constraint_pack_entity_id` | §1.2、§3.6.6 |
| `contracts/runtime/schema_field_signatures.yaml` | 上述三处签名 | §1.2、§3.6.6 |
| `tests/**` | §3.8 / §4.6 / §5.2 / §6.3 / T-RLS 五组 | 各节 |

---

## 10. 修订记录

| 版本 | 日期 | 变更 |
|---|---|---|
| v1.0 | 2026-12-05 | 首版。按 Owner 六项要求逐项设计：B-3 迁移拆分与回滚、B-5 七列映射、B-1 契约与派生改造、D1 双向触发器与并发分析、B-4 有意设计登记、B-7 零改动确认。登记三个阻断项（D4 授权缺口、Q-1 身份域方案、O-12 组覆盖口径）与六项未取证 |
| v1.1 | 2026-12-05 | 按第 5 批裁决重写。**三处自我更正**：①§1.2 撤回「`NOT VALID` + `VALIDATE` 分两步可分离锁持有时间」——单 revision 内不成立，改为如实说明其价值在失败定位；②§3.9 的 D4 由「前置阻断的三行提要」升级为完整设计（七列用途 / 事实对象 / 端口 / 隔离三层 / 授权语句 / 三条禁止）；③§4.2 两个触发器增加「项目可见性前置断言」，并明确它不是 `SECURITY DEFINER` 的替代品而是相反方向。**按 Q-1=乙重写** §3.6（两代字段、库层 CHECK、双构造器、版本升级关系、Worker 形态校验、契约补 `spec_schema_version`、幂等/历史/重试）与 §3.4/§3.5/§3.7/§3.8。**D1 扩充** §4.3 锁顺序与死锁（含「修订行 → 包行」规则、C1～C7）、§4.8 RLS 验证方案（V0～V12 + 三种结论与对策）、§4.9 未闭合风险（fail-open 的缓解与残余）。**B-3 扩充** §1.3 增加 Q0（连接可见性）与 Q4（逻辑包一致性）、§1.4 迁移失败行为表、§1.5 回滚边界与四断言演练。**B-4** 增加第五处落点（触发器列清单不含 `status`）。**B-7** 增加「v2 两个构造器都要守」。未连接数据库、未执行迁移、未跑测试、未改任何文件（本文件除外） |
| v1.2 | 2026-12-05 | 按第 6 批裁决与 D1 锁顺序复审重写。**两处自我更正**：①**§4.3 整体作废重写**——v1.1 的「不存在环形等待」是描述而非证明（把「改包侧当前不加锁」当成结构保证，且未论证无锁侧判定的有效性），本轮按「环的必要条件」重新推导：逐条列出两条路径的 SQL、触发器时机与取锁点，确认**改包侧一旦对修订行加锁即成立 ABBA**（附精确交错），并判定「应用层预锁包行」与「归一化 + 复合外键」两种替代法同样成环；唯一无环形态是「改包侧零行锁 + 绑定侧持包行锁至提交」，其有效性依赖 `VOLATILE` 快照与等待后重读两条行为，须 V7/V10/V11 实测。新增四条硬纪律（D-1 禁止改包侧加锁、D-2 禁止锁升级、D-3 必须 `VOLATILE`、D-4 新路径须先判定）与唯一替代路线及其代价；②**§4.2 绑定侧锁由 `FOR UPDATE` 改 `FOR SHARE`**——阻塞效果相同但同包多镜头可并发确认，代价是不再顺带串行化同镜头并发确认（O-19）。**§4.8/§4.9 重写**：验证矩阵扩至 V0～V18，新增 V7（`provolatile`）、V11（等待后快照刷新，判决点）、V16（两表租户值一致性）、V17（触发器 catalog）、V18（反向证明），每项给出角色、策略、操作、预期 SQLSTATE、并发与状态；§4.9 把 O-14 的对称性从「策略文本同形」升格为「复合外键 + 同一谓词生成」的结构后果，并新增两条残余（`STABLE` 优化、补行锁）。**§4.6** 测试矩阵由 13 条扩至 17 条（D1-C2 快照、D1-C3 零 `40P01`、D1-L1/L2 静态断言）。**§3.9 / §3.6.6** 标注 Owner 已裁决的 `shot_id` 只作证据与契约 `enum: [1,2]`。**§7/§8** 增加 0a 复审关卡，未取证项由 3 条扩至 5 条（新增「锁顺序是推导不是实测」「`FOR SHARE` 吞吐收益未实测」）。未连接数据库、未执行迁移、未跑测试、未改任何代码/契约/授权矩阵/Worker（本文件除外） |
| v1.3 | 2026-12-05 | 按第 7 批裁决（§3F）做**五项小范围修订**，不重写全包。**四处技术更正**：①**§4.3 结论限定作用域**——新增 §4.3.0 一行与 §4.3.2「结论作用域」段，逐类列出**不在范围内**的五种锁来源（同镜头唯一索引 / 同包唯一 ACTIVE / RI 的 `KEY SHARE` / 其它写路径 / 同事务锁升级），并写死「V15 只是补充证据」；②**§4.8.4 新增 V8 观测协议**——承认 v1.2「`pg_locks` 出现对包行的 `ShareLock`」是事实性错误（行锁在元组头，不进锁表），改为四层判据：`pg_stat_activity` 等待 + `pg_blocking_pids` + `transactionid` 层关系 + 第三连接 `NOWAIT` 探针二元组（`FOR NO KEY UPDATE` 必须 `55P03`、`FOR SHARE` 必须成功），并列出**三项明确不作为判据**的观测；③**§4.6.1 新增「目标行不可见」测试族**——把「无作用域」按 S1（`UPDATE 0`）/ S2（`INSERT` + `WITH CHECK`）/ S3（目标可见、`NEW` 越界）/ S4（行确实不存在）四形状分开，指出 `UPDATE 0` **不得**被解释成「断言成功阻止了非法修改」，S1 与 S4 必须靠差分对照区分；④**§4.9 撤回一处错误举证**——「前置断言」不是改包侧 fail-open 的缓解（它检查的是包所属项目可见性，与修订集合可见性无关），改为「无运行时缓解，只有 V11/V20 检测」。**连带修订**：D1-N7/N8 改为 S1 预期并新增 N7c/N8c（差分对照）/N9（S3）/N10（S2），矩阵 17 → **21 条**；V2/V2b/V5 改为 S1 预期，新增 V2c（S4 对照）/V2d（S3）/V3（改落到 `..._project_entity` 并写明约束名）/V19（触发器与 `WITH CHECK` 先后）/V20（策略不对称夹具，直接判定 fail-open），矩阵 V0～V18 → **V0～V20**；§4.8.3 的 V5 行从「可接受」改为「这是预期 + 硬性运维约束」；§4.3.5 增第 5 条与 §4.3.8 增两行残余；§7 的 0a/0b 与 §8 重写（未取证项 5 → 13 条，并修掉 v1.2 的 4/5 重复编号）。未连接数据库、未执行迁移、未跑测试、未改任何代码/契约/授权矩阵/Worker（本文件除外） |
| v1.4 | 2026-12-05 | 按第 8 批裁决（§3G）只做三项修订，不重写全包。①**§4.8.4 给 L4 补三个前提**——P1 命中（两条探针都要记录返回行数与主键，`FOR SHARE NOWAIT` 必须恰好 1 行且 `entity_id=P`，`FOR NO KEY UPDATE NOWAIT` **返回 0 行同样判无效**；写明「零行不能读成锁相容」，并给出前置可见性检查的执行细则与必录六项）、P2 单一持锁者（`pg_blocking_pids` 只指回 A、xid 层只有 A 一个 `granted` 持锁者、V8 期间测试库独占该包行）、P3 只证明探测时刻（不替代 V17/V19/V11/V10，**L4 是 V8 的关键证据而非 D1 的通过条件**）；新增**四层判定表**，把「0 行」单列为「L4 无效」而非失败。②**新增 §4.8.5「V19 / V20 执行协议」**——两项都要改测试库状态，故先定五项共同前提（专用可销毁测试库 / 仅该库授权的迁移或策略角色 + 非豁免观察角色 / 单事务 `ROLLBACK` / 前后 `pg_policies` 与 `pg_get_functiondef` 快照逐字比对 / 不入 CI）；V19 两处陷阱（**「触发器是否执行」不能由 SQLSTATE 反推**，须 `RAISE NOTICE`；一次运行不可外推到 `COPY`、`INSERT ... SELECT`、`ON CONFLICT` 等形态），V20 两处陷阱（`ALTER POLICY` 取 `ACCESS EXCLUSIVE` ⇒ **不能用于测并发时序**，时序归 V11；「写了 `ROLLBACK`」不是复原判据，快照比对 + V14 重跑才是）；并写死**两项都不构成 D1 通过条件**。③**§4.9 把 O-14 定稿**——标题由「设计已缓解」改为「已定位、可检测」，正文用三类（结构来源 / 守卫 / 检测）逐一写明「能做什么、不能做什么」，并禁止在任何文档（含 ADR）里写成「已缓解」。**连带修订**：V8 行补 P2 与「探针命中」预期、V19 行改为 S2 的实测判据并补 NOTICE 与三种终态、V20 行补隔离库/角色/快照/回滚/不入 CI 五项边界；速览表把「20 条反向测试」更正为 **21 条**（计数错误）；§7 的 0a 关卡改写；§8 未取证项 13 → **14 条**（新增 L4 三前提与 `ALTER POLICY` 锁级别未实测）。未连接数据库、未执行迁移、未跑测试、未改任何代码/契约/授权矩阵/Worker（本文件除外） |
| v1.5 | 2026-12-05 | 按第 9 批裁决（§3H）做四项修订，不重写全包。①**§4.8.4 把 L4 的三分口径写死**——新增「通过 / 失败 / 无效」定义表，明确「无效」是「本次没有产生观测」而非「观测到相反结果」，且**不得据此更新锁兼容性结论**；把「命中错误行」与「七项必录缺项」补为两种无效形态（判定表 5 行 → **9 行**，新增探一命中错行、探二命中错行、记录缺项三行）；P1 细则由一段扩为四条（前置检查 0 行直接判无效、两条探针 `WHERE` 必须逐字相同、必录七项、记录缺席也要落纸）；新增「判为无效后的处置三步」（不更新结论 / 先查夹具再查设计 / 换新编号重跑且旧记录不删）。②**§4.8.5 为 V19 补观测链可靠性 N1～N6**——客户端阈值、捕获确实发生、唯一标识、`pid`+事务+id 三元绑定、**阳性对照**、复原核验；新增三终态判读表并写死「无 NOTICE + `42501` 须先排除观测链丢失」；NOTICE 插入位置固定为函数首部；外推边界补「也不能推广到其他函数体版本」。③**§4.8.5 为 V20 补复原判据 R1～R4**——策略 `pg_get_expr` 规范化文本逐字节相等 / RLS 开关未变 / V14 重跑通过 / 无悬挂事务，四项全过才算复原；新增「结论边界」段，照录 Owner 裁决「认可定位，不认可作为并发安全证据」，并写明理由（`ACCESS EXCLUSIVE` 把并发这件事本身消掉了）。④**§4.9 补反向边界**——「禁止写成已缓解」是**文档约束**，不得扩解为「这些结构没有任何风险降低效果」；新增三层效力对照表（确实做到的 / 做不到的 / 禁止的写法）与「两种误读方向相反、危害相同」段。**连带修订**：V8 / V19 / V20 三行按新判据改写；§0 速览 D1/RLS 行与阻断项段；§8 未取证项 **14 条保留（第 14 条改写为「仅 L4 三前提」）+ 新增 15～17 条**（`ALTER POLICY` 实际锁级别、驱动 NOTICE 捕获通路、`pg_get_expr` 输出稳定性），合计 17 条。未连接数据库、未执行迁移、未跑测试、未改任何代码/契约/授权矩阵/Worker（本文件除外） |
| v1.6 | 2026-12-05 | 按第 10 批裁决（§3I）做**五项可执行性修订**，不重写全包，不改动任何既有裁决结论。①**V20 矩阵「并发」列由「是（两连接）」改为「否」**——原写法与 §4.8.5「`ALTER POLICY` 取 `ACCESS EXCLUSIVE` 会串行化该表」自相矛盾；改为单会话 + `SET ROLE` 切换业务身份，并写明「按两连接设计，第二连接会被 DDL 锁挡住，测到的是锁等待而非 RLS 行为」。②**V20 序列重写为两阶段八步**——v1.5 把「绑定」放在 `ALTER POLICY` **之后**，那样绑定本身会因 RLS 过滤变成 `UPDATE 0`（S1），后续「缩短成功」只能证明「本来就没有绑定」；改为**阶段 1 先建有效绑定并提交存证**、**阶段 2 单事务内改策略 → 验证不对称 → 缩短 → 回滚**。新增**第 4 步的可见性双断言**（同一非豁免角色 + 同一 GUC 下：包行可见 ∧ 已绑定修订行不可见），任一无不成立即**本次作废**（不得记成「缩短被拒」）。③**复原核验的事务边界显式化**——`ROLLBACK` 后必须**新开只读事务**再读快照并重跑 V14，写死「『执行了 ROLLBACK』是动作，『复原核验完成』是结论，两者之间必须隔着一个新事务」。④**§4.8.4 把 P1 拆为 P1a/P1b**——v1.5 要求两条探针都「记录返回行数与主键」，对探一**无法执行**（`55P03` 是异常，不返回结果集）；改为前置可见性检查举证「行可见」、探针终态举证「锁是什么」，并写死「不要从 `55P03` 里去找行数」。⑤**判定表改为判定规则 1～5**——组合空间为 4×4=16，v1.5 的九行表漏了「探一 `55P03` + 探二 0 行」与「探一 1 行 + 探二 0 行」；有序列则覆盖全部 16 种，另附自查矩阵并声明「两者冲突以规则为准」。⑥**P2 拆为 P2a/P2b**——L3 因 multixact 不适用时，不再要求「不存在的 xid 记录」，改由测试库独占 + `pg_blocking_pids` 证明单一持锁者。**连带修订**：V19 三终态表加「约束名」列，新增「必录五项」与「`23503` 不等于就是那条断言」段（同表另有 `..._project_entity` 等外键，只记 SQLSTATE 无法区分是哪一道拒绝）；V8 矩阵行改引判定规则 1～5；§0 速览 D1/RLS 行与阻断项段；§8 未取证项 17 → **19 条**（新增 `SET ROLE` 下 RLS 求值行为、`GET STACKED DIAGNOSTICS ... CONSTRAINT_NAME` 在 `BEFORE ROW` 触发器内的可达性）。未连接数据库、未执行迁移、未跑测试、未改任何代码/契约/授权矩阵/Worker（本文件除外） |
| v1.7 | 2026-12-05 | 按第 11 批裁决（§3J）做**五项判据自洽性修订**，不重写全包、不推翻 v1.6 已修好的部分（两阶段、预先绑定、并发列、P1a/P1b、V19 观测链均保留）。①**§4.8.4 三分表的「通过」改为显式公式**——v1.6 写「L1/L2/L3 齐备」，与同节「L3 不适用时本项无需满足」及规则 5「L3 缺失仍判通过」三处互斥；改为 `L4通过 = P1a ∧ P1b ∧ P2a ∧ P2c ∧ (L3适用 ⇒ L3成立)`，并补一句「前提与判据的分界」：五项全成立之前，锁兼容性结论格一律保持「未取得」。②**新增前提 P2c「采样前同步」**——第三连接采样前必须确认 B 已进入 `wait_event_type='Lock'`（有界轮询 + 首次观测时刻落纸）；三种未同步形态分开处置：仍在解析 ⇒ **无效**；已结束但报错 ⇒ 归 V10；已结束且 `UPDATE 1` ⇒ **失败**（有效反证）。「执行顺序」由一段散文改为 6 行表，第 3 步即本项。③**判定规则 5 拆为 5～7**——v1.6 的规则 5 把「无 `Lock` 等待 / `pg_blocking_pids` 不指回 A」写成「**失败**：锁虽冲突，但不是 A 造成的」，自身不自洽（既不是 A 造成的，就不能用它否定 A）；拆为：规则 5 采样同步（未进入等待 ⇒ 无效）、规则 6 归因 P2a（指向 C / 多值 / 空数组 / 测试库不独占 ⇒ **无效**）、规则 7 L3 记录 P2b（L3 适用但持锁者不是 A ⇒ **无效**）。顺带补上 v1.6 规则 4 的空白格：**探一返回结果集但主键 ≠ P ⇒ 无效**（原先只写了「主键 = P ⇒ 失败」，错行无归属）。④**§4.8.5 共同前提的「事务」行按对象性质分域**——v1.6 写「所有变更在单个显式事务内完成…不得 `COMMIT`」，与 V20 阶段 0 第 1 步「建立有效绑定并提交」直接冲突；改为：**结构侧**（V19 函数体替换、V20 策略修改与负向实验）单事务 + `ROLLBACK`，**数据侧**（阶段 0 已提交的绑定）**必须 `COMMIT` 且不受该行约束**，其清理依赖「专用可销毁库」。写明「不得为迁就通则而取消预先提交」——否则重新引入 r5 的假阳性。⑤**V20 序列扩为九步**——第 7 步在只读事务内做完 R1/R2/R3，**新增第 8 步「结束该只读事务」**，**第 9 步换独立观察连接核 R4**；R4 判据加 `xact_start IS NULL`，并写死「在第 7 步事务内部读到的 `idle` 不算 R4 证据」——事务间瞬态 `idle` 会让 R4 自证成立。**连带修订**：§4.8.2 的 V8 / V20 两行（判据引用改 1～7、V20 改九步并补 R4 事务边界）；§0 速览 D1/RLS 行与两阻断项段；§7 的 0a 关卡改指 v1.7；§8 未取证项 19 → **20 条**（新增 `wait_event_type` 可观测性与轮询上限未实测）。未连接数据库、未执行迁移、未跑测试、未改任何代码/契约/授权矩阵/Worker（本文件除外） |
| v1.8 | 2026-12-05 | 按第 12 批裁决（§3K）做**四处一致性修订**，不重写全包、不推翻 v1.7 已修好的部分（显式公式、P2c 存在性、规则 5～7 的三分归属、V20 分域与九步均保留）。①**P2c 统一为单一信号**——v1.7 写「`wait_event_type='Lock'`（或 `pg_blocking_pids` 非空）」，与判定规则 5「以是否进入 `Lock` 等待判定」、执行顺序第 3 步「等待 `Lock` 出现」、§8 第 20 条「从未见到 `Lock` 一律无效」四处口径不一，并留下一个未定义格：**没看到 `Lock` 但 `pg_blocking_pids` 非空**。改为：**P2c 只看 `pg_stat_activity.wait_event_type='Lock'`**，并要求 B 正在执行目标 `UPDATE`、`state='active'`（尚未结束）；`pg_blocking_pids` 只负责 P2a 归因，**不再作为 P2c 的替代成立条件**；该未定义格明确判**无效**，两个信号不一致时以 `wait_event_type` 为准并原样落纸。②**P2a 的「无第三连接」收窄为「登记之外无竞争者」**——v1.7 写「测试库独占该包行，无第三连接触碰同一包」，与执行顺序第 5 步（第四、第五连接执行 `NOWAIT` 探针，探二成功时还会取 `SHARE` 锁）直接冲突。改为逐一登记**五类连接**（A 持锁者 / B 等待者 / 第三连接观察 L1～L3 / 第四连接探一 / 第五连接探二），判据只对登记之外的会话生效；并写死**P2a 与 L3 的采样必须早于探针执行**（第 4 步先于第 5 步），采样值不得被探针之后的读数覆盖——探针会取 `SHARE` 锁，事后重读 `pg_blocking_pids` 可能变多值，会把判据自己制造的空窗记成「归因失败」。③**规则 4 的「通过」改为「继续核验」**——v1.7 规则 4 写「探一 `55P03` ⇒ 前提全成立时**通过**（转规则 5）」，与显式公式 `P1a ∧ P1b ∧ P2a ∧ P2c ∧ (L3适用 ⇒ L3成立)` 矛盾：P2c / P2a / P2b 尚未核，合取式还没有值。改为「**探针终态符合预期，继续核验前提**」，并写死「**规则表里只有规则 7 产出「通过」**」；16 格自查表的左上角同步改为「继续核验」，并注明该表只覆盖探针终态、不覆盖前提。④**V20 矩阵区分业务会话与事务阶段**——v1.7 的「**单会话、单事务，无第二连接**」与 §4.8.5 的三阶段协议（阶段 0 提交、阶段 1 单事务回滚、阶段 2 新只读事务、R4 独立连接）不是同一件事。改为：「**负向实验期间只有一个业务执行会话**」+ 阶段 0 数据夹具独立提交 + 阶段 1 单事务结构修改并回滚 + 阶段 2 新只读事务做 R1/R2/R3 + R4 由**独立观察连接**（只读、不执行业务、不持目标行锁，非并发业务参与者）核；矩阵操作列同步改为**三阶段九步**并与 §4.8.5 编号一致。**连带修订**：§4.8.4 新增两段「为什么这么改」的说明（P2a 的竞争者范围、P2c 的单信号）；L3 适用边界的替代证据表述、三分表「无效」行、处置第 2 步、§4.8.2 的 V8/V20 两行、§0 速览 D1/RLS 行与阻断项段、§7 的 0a 关卡、§8 第 20 条（增「两信号同向性未实测」并写明不一致时判无效）；§4.8.5 的两处陷阱与新增「『单会话』的准确含义」段。未连接数据库、未执行迁移、未跑测试、未改任何代码/契约/授权矩阵/Worker（本文件除外） |
| v1.9 | 2026-12-05 | 按第 13 批裁决（§3L）**只闭合 O-43**，不重做已通过的四项修订。**问题**：v1.8 的三分表已把「失败」改为「以 P1a / P1b 成立为前提、不等 P2c / P2a」，但判定状态机未同步——①规则 5 的「B 已结束且 `UPDATE 1` ⇒ 失败」仍写「继续规则 6」，而 B 结束时 `pg_blocking_pids(B.pid)` 必为空，规则 6 随即判「无效」，同一份记录被判两种终态；②执行顺序第 3 步写「轮询上限内未出现 `Lock` 一律判无效、不得进入第 4 步」，使上述失败分支在执行协议中不可达；③处置第 2 条仍写「四项都确认成立之后才升级为被测失败」，与三分表新定义直接冲突。**修法**：明确两条路径——**路径 A（成功证据路径）**B 进入 `wait_event_type='Lock'` 且 `state='active'`，完成第 4 步采样与第 5 步探针，规则 1～7 全部走通才判「通过」；**路径 B（有效反证路径）**P1a / P1b 成立、A 未提交且仍持锁、B 在此期间完成 `UPDATE 1` 且起止时刻 / A 未提交证据 / 完整时序已落纸，判「失败」并**立即终止**，不要求 `pg_blocking_pids` 仍指向 A、不进规则 6 / 7；B 仍在执行而轮询上限内未见 `Lock` ⇒ 判「无效」。落点：三分表「失败」行、P2c 第③形态、规则表前分段说明、规则 5、规则 6 的适用域、执行顺序第 3 步及其说明段、处置第 2 条、§8 第 20 条、§0 速览 D1/RLS 行与阻断项段、§7 的 0a 关卡。未连接数据库、未执行迁移、未跑测试、未改任何代码/契约/授权矩阵/Worker（本文件除外） |
| v2.0 | 2026-12-05 | 按第 14 批 Owner 补正（§3M）做**判定模型与取证协议的根因重写**，不是 O-43 的文字补丁；不重开 B-1～B-7、D1 方向、O-14。**三处根因**：**P0-1** 路径 B 的前提在执行顺序中不可取得——v1.9 要求路径 B 满足 P1a / P1b（第 5 步探针取得），而路径 B 在第 3 步就终止，**该路径不可执行**；**P0-2** P2a / P2c 仍被写成失败路径的隐性前提，与「路径 B 恰是没有等待」直接冲突；**P0-3** 三分表「两条探针都 `55P03` ⇒ 失败」与规则 3「探二不是成功即无效」对同一组结果给出**两个终态**。**修法**：①删除全局五项前提，改为**三入口模型**（路径 A 成功证据 / 路径 B 有效反证 / 空窗），三者由第 3 步的 B 终态决定且互不回流；②**路径 B 建立 B1～B5 自有证据**（A 持锁 / A 未提交 / 同一 `entity_id=P` / 时序成立 / 时序可复核），**不再引用任何 L4 探针**，也不要求 P2a / P2c / P2b，并写死「`pg_blocking_pids` 空数组既不是无效证据、也不是失败依据」与其间接推断链的残差；③新增**证据项 × 路径适用性表**，把「不适用」与「不成立」分成两种记录；④新增**探针结果的三种性质**（命中 / 有效 / 含义）三级判定，**`55P03` 定为有效负向锁证据**；⑤**重建 4×4 矩阵**（探二状态改为「1 行 / `55P03` / 0 行 / 其它」）：`55P03+55P03` ⇒ **失败**、`1行+55P03` ⇒ **无效**（窗口不一致）、`1行+1行` ⇒ 失败；⑥规则 3 改为「只判观测是否有效」，规则 4 按矩阵读含义，规则 5～7 标明**仅路径 A**；⑦**执行顺序第 5 步新增「A 仍未提交」窗口确认**，A 已提交 ⇒ 本次作废；⑧处置三步改为**按路径排查**，重跑编号须标明 `a` / `b`。**连带修订**：§4.8.2 的 V8 行、§8 第 20 条（增路径 B 的 B1～B5 未实测）、§0 七问速览 D1/RLS 行与阻断项段、§7 的 0a 关卡（v2.0 复审口径五项 + 路径可达性检查）、本修订记录。**未改动**：§4.3 锁顺序、§4.6 的 S1～S4、§4.8.5 的 V19 观测链与 V20 三阶段九步、§4.9 的 O-14 定稿表述、B-3/B-5/B-1/D4/B-4/B-7 全部设计正文。未连接数据库、未执行迁移、未跑测试、未改任何代码/契约/授权矩阵/Worker（本文件除外） |
| v2.1 | 2026-12-05 | 按第 15 批 Owner 裁决（§3N）**只闭合 P0-4**，不重开 P0-1～P0-3、B-1～B-7、D1 方向、O-14。**本轮阻断项**：路径 B 的 B1 把「A 的语句成功 + 命令标签 `UPDATE 1` + 未抛 `23503` + catalog 含 `FOR SHARE`」当作「A 已在包行 `P` 上取得 `SHARE`」的证据，但 §4.2 的绑定侧函数在 `NEW.constraint_pack_entity_id IS NULL` 时**直接 `RETURN NEW`**（`NOT_APPLICABLE` 修订根本不进入 `SELECT ... FOR SHARE`），触发器又只在 `INSERT` 或 `SET` 触及其 `UPDATE OF` 五列时才触发——两种情形下 A 的语句都可以成功、标签都是 `UPDATE 1`、都不抛 `23503`，而 `P` 上**没有锁**，此时 B 完成 `UPDATE 1` 是正常现象，不是反证。**修法**：① **B1 拆为 B1a～B1f**（语句与参数身份 / 分支入口条件 / 修订侧字段值 / 运行时必要条件 / 引理 / 定义一致与分支证据分离），把「本次进入取锁分支」列为**独立可核验子项**；② **新增运行时必要条件 B1d**——A 事务须在 `constraint_packs` 上有表级 `RowShareLock`（`SELECT ... FOR SHARE` 必然取它），**缺失即 B1 不成立**，存在也不单独构成充分证据；③ **B1c 强制由 A 自己的会话回读**未提交行（第三连接受 MVCC 所限只能读到旧值，会把 B1c 记反）；④ **B1f 写死「catalog 定义一致」不推断「本次走了哪条分支」**，报告须分列两行；⑤ **分支判定以 `constraint_pack_entity_id IS NOT NULL AND = P` 为准，不以 `applicability='BOUND'` 为准**（§4.2 行 55 的 CHECK 是单向的：`BOUND ⇒ 非空`，反过来不成立），`BOUND` 单列为 B1c 的夹具要求；⑥ **新增 A 执行证据组 A-E1～A-E6** 并纳入证据模板（与探针七项并列、单独成表）；⑦ **执行顺序第 1 步**扩为「A 语句 → A 会话内回读 → 观察连接读 `pg_locks` 表级锁 → 不提交」，并写死命令标签「只说明改了几行，不说明走没走取锁分支」；⑧ **第 3 步只做终态归属**，A-E1～A-E6 须在第 1 步取得，第 3 步之后不得补记；⑨ **处置三步的路径 B 排查改为 B1a→B1f 六步分流**（补记录 / `SET` 未触列 / 走提前返回 / 夹具有误 / 无表级锁 / 记录方式错），四种均为**无效不是失败**；⑩ **残差由两项扩为四项**（定义一致 / 事务级持有语义 / A 事务无其他加锁语句 / 无其他 `BEFORE ROW` 触发器短路或改写 `NEW`）；⑪ **可选直接证据**：`auto_explain` 的 `log_nested_statements` 可记录函数体内实际执行的嵌套语句，启用则不依赖引理；但**不得在函数体内加 `RAISE NOTICE`**——取证不得改变被测对象（与 §4.8.5 的 V19 协议同一纪律）。**连带修订**：§4.8.2 的 V8 行、§0 七问速览 D1/RLS 行与阻断项段、§7 的 0a 关卡（v2.1 复审口径六项）、§8 第 20 条（增 B1 三项取证动作未实测）、本修订记录。**未改动**：§4.2 的触发器与函数正文、§4.3 锁顺序、§4.6 的 S1～S4、§4.8.5 的 V19/V20 执行协议、§4.9 的 O-14 定稿、P0-1～P0-3 的全部 v2.0 修法。未连接数据库、未执行迁移、未跑测试、未改任何代码/契约/授权矩阵/Worker（本文件除外） |
| v2.2 | 2026-12-05 | 按第 16 批 Owner 裁决（§3O）**只补齐「A 会话本次确实执行了指定触发函数并取得目标包行锁」这条证据链**，不重开 P0-1～P0-4、B1a / B1c 的既有结论、B1e 的推理方向、B-1～B-7 与 D1。**本轮阻断项（三处「静态事实冒充运行时事实」）**：① **B1b 没有取 A 会话运行时的 `session_replication_role`**——`pg_trigger.tgenabled='O'` 只说明启用类别（`O` = 在 `origin` / `local` 下触发），**不能证明 A 会话本次会执行它**；`replica` 下本函数不触发，而 A 的语句照样成功、标签照样 `UPDATE 1`、照样不抛 `23503`；引用数据库 / 角色的默认配置同样不行（默认只是「继承来的缺省」，会话内可被 `SET LOCAL` 改写）。② **B1f 用触发器名代替函数身份**——v2.1 只核了「库里存在同名函数且定义一致」；`CREATE TRIGGER ... EXECUTE FUNCTION f()` 按 `search_path` 解析，同名重载、另一 schema 的同名函数都会让实际绑定偏离预期，且触发器定义本身（时机 / 事件 / `UPDATE OF` 列 / 有无 `WHEN`）也未核。③ **B1d 把锁模式当成强弱阶梯**——v2.1 的白名单「`RowShareLock` 或更强（含 `RowExclusiveLock`、`ShareLock` 等六种）」错误：PG 表级锁是**冲突矩阵**而非全序，`RowExclusiveLock` 与 `RowShareLock` **相容且互不蕴含**（`UPDATE shot_revisions` 自身就取 `shot_revisions` 的 `RowExclusiveLock`，若 `pg_locks` 查询漏 `relation` 过滤会凭空「补上」一格）；而 `ShareLock` 及以上与 `RowShareLock` **冲突**，「见 `ShareLock` 而无 `RowShareLock`」其实**确定没执行 `FOR SHARE`**，把它当「更强所以接受」等于**把反证读成正证**。**修法**：① **B1b 增第 ④ 项**——A 会话**运行时** `session_replication_role` ∈ {`origin`, `local`}，须在 **A 的同一事务内、语句之前**用 `SHOW` 取得，并与 A-E6 的语句清单交叉验证「事务内未改写」；② **B1f 改为「绑定身份 + 定义一致」三维**——`tgfoid::regprocedure` 逐字等于 `project_planning.assert_shot_revision_constraint_binding()`、触发器定义四项（`tgtype=23` 即 BEFORE+ROW+INSERT+UPDATE 且无 DELETE / TRUNCATE / INSTEAD；`tgattr` 恰五列；`tgqual IS NULL`；`tgisinternal=false`）、以及**按 `tgfoid` 取**的 `pg_get_functiondef(tgfoid)` 含 `FOR SHARE` 与 `WHERE entity_id = NEW.constraint_pack_entity_id`；**定义快照一律写 `pg_get_functiondef(tgfoid)`，不得写按名字解析的形式**；③ **B1d 判据收敛为 `mode='RowShareLock' AND granted=true`**，**删除全部替代白名单**，任何替代模式须 Owner 单独裁决并提供独立证明；见 `granted=false` 判「采集时点错」记无效；④ **V17 由「触发器生效」扩为「触发器绑定与定义核对」**（新增 `tgfoid` / `tgattr` / `tgqual` / `tgisinternal` / `tgconstraint` / `tgdeferrable` / `pg_get_triggerdef`），并规定**须在 V8 第 1 步之前跑完**；⑤ **A-E 证据组由条目式扩为五维采集规则表**（采集会话 / 采集时点 / 证据来源 / 预期结果 / 缺项处置），并扩到 **A-E1～A-E8**（新增 A-E7 运行时复制角色、A-E8 绑定身份与触发器定义），且规定 **A-E7 只能由 A 会话取、A-E5 只能由观察连接取，两者不得互换或借用**；⑥ **执行顺序新增第 0 步「前置核对」**（观察连接跑 V17 + A-E8，不符即停，不启动第 1 步），第 1 步扩为「`BEGIN` → `SHOW session_replication_role` → `UPDATE` → A 会话回读 → 观察连接读 `pg_locks` → 不提交」；⑦ **处置三步的路径 B 分流由四种扩为六种**（新增「会话侧 `replica`」「`tgfoid` 绑定或触发器定义不符」，并把 B1d 扩为「缺失 / 模式不符 / 漏 `relation` 过滤」）；⑧ **残差由四项扩为五项**（增「A 事务内未改写 `session_replication_role`」）。**连带修订**：§4.8.2 的 V8 行与 V17 行、§0 七问速览 D1/RLS 行与阻断项段、§4.8.4 的证据项 × 路径适用性表、§7 的 0a 关卡（v2.2 复审口径七项）、§8 第 20 条（增三项未实测 ④⑤⑥）、本修订记录。**未改动**：§4.2 的触发器与函数正文、§4.3 锁顺序、§4.6 的 S1～S4、§4.8.5 的 V19/V20 执行协议、§4.9 的 O-14 定稿、P0-1～P0-4 的全部既有修法、B1a / B1c 的判据、B1e 的推理方向。未连接数据库、未执行迁移、未跑测试、未改任何代码 / 契约 / 授权矩阵 / Worker（本文件除外）。 |
| v2.3 | 2026-12-05 | 按第 17 批 Owner 裁决（§3P）**只修 r13 新增证据规则自身的判据缺陷**，不重开 P0-1～P0-4、B1a～B1e 的推理方向、B-1～B-7 与 D1。**六项**：① **`tgfoid::regprocedure::text` 的逐字比较不稳定**——`regprocedure` 是对象标识符类型，其文本输出由输出函数按**观察连接当时的 `search_path`** 决定：函数可见时省略 schema，不可见时才输出限定名；**OID 正确、输出不同**是既定行为，逐字比较会把正确的绑定判成「无效」。改为 **OID 相等比较**（`tgfoid = '…'::regprocedure::oid`），并另取 `pg_proc` 的 `(oid, nspname, proname, identity_arguments)` 作人类可读留痕，**两者不得互相替代**。② **`tgisinternal` 的语义解释错误**——v2.2 写「内部触发器不受 `session_replication_role` 影响」，与 PG 语义相反：触发器触发机制**整体**受该 GUC 约束，外键本身即由触发器实现，切 `replica` 会连外键检查一起关掉，内部约束触发器**不豁免**；验收条件 `tgisinternal=false` 保留，**理由改为「本设计核对的是指定的用户定义触发器」**（`true` 说明撞上系统生成对象，绑定身份不成立）。③ **A-E5 的 `pg_locks` 查询缺数据库范围**——`pg_locks` 是集群级视图、`relation` 列存 `pg_class.oid`（**只在所属库内有意义**），A 与观察连接不同库时，另一库中同 OID 的关系锁会被当成本表的锁，**直接决定 B1d 的锁身份**；补「A 与观察连接必须同库 + 记录库名与库 OID + 查询限定 `pg_locks.database` + `relation` 在目标库内解析并回查 `nspname/relname`」。④ **`tgattr` 是 `int2vector`，存列号不是列名**——须经 `pg_attribute.attnum` 确定性映射，并单列「**空 `tgattr` ＝不限列**」这一放行形态（join 出 0 行**不得**读成缺项）。⑤ **A-E6 的客户端清单不能排除触发器内部改写 GUC**——客户端日志只记「发出了什么」，不记「数据库内部执行了什么」；补**三级证据**（权限层：A 非超级用户 ⇒ `session_replication_role` 属 `superuser` 上下文，除超级用户外不可改；定义层：可能先执行的触发器函数及其静态调用链 `prosecdef=false` 且不含 `set_config` / `session_replication_role` / 动态 `EXECUTE`；运行时层：**A-E7 改语句前后双取**，两次同值），并新增「残差④⑤ 的闭合方式」小节与枚举查询；**动态 SQL 不可静态判定，显式列为残差**。⑥ **B1d 与 A-E5 的数量口径冲突**（「至少一条」vs「恰有一条」）——统一为**恰有一条**（存在性 ∧ 唯一性），并写明「唯一性正是跨库误匹配的探针」。**连带修订**：B1d / B1f 行与 A-E5 / A-E6 / A-E7 / A-E8 四行、新增「四个「身份 ≠ 显示」的坑」之④（视图作用域 ≠ 对象作用域）、新增「**锁与绑定的三条可复核查询**」（查询一数据库身份 / 查询二表级锁 / 查询三绑定身份与 `tgattr` 映射，**均标注未在目标版本实测**）、残差④⑤ 改写、`auto_explain` 与引理按 **E-1 / E-2 两级证据强度**分开并补「E-1 有反证能力、E-2 没有」、处置分流六种 → **七种**（增「采集范围错」）、证据项 × 路径表、执行顺序第 0 步与第 1 步、§4.8.2 的 V17 行、§8 第 20 条 ⑤ **撤回「打印一次再固定字符串」**、§0 七问速览与阻断项段、本修订记录。**未改动**：§4.2 的触发器与函数正文、§4.3 锁顺序、§4.6 的 S1～S4、§4.8.5 的 V19/V20 执行协议、§4.9 的 O-14 定稿、P0-1～P0-4 与 B1a～B1e 的既有修法。未连接数据库、未执行迁移、未跑测试、未改任何代码 / 契约 / 授权矩阵 / Worker（本文件除外）。 |
