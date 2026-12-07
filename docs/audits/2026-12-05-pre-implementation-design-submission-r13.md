# r13 提交单：运行时证据与绑定身份补强（设计包 v2.2 / 裁决记录 v2.5）

> **性质**：对 Owner 第 16 批裁决（§3O）的**定向修订提交**，不是新设计包，不是新裁决，**不是验收申请**。
> **范围**：只补齐一条证据链——**「A 会话本次确实执行了指定触发函数，并且取得了目标 ConstraintPack 行锁」**。不重开 P0-1～P0-3、B1a / B1c 的判据、B1e 的推理方向、B-1～B-7、D1、O-14。
> **授权**：本轮 **V0～V20 取证授权为零、D1 实施授权为零、新 `BOUND` 路径不开放**。未连接数据库、未执行迁移、未运行任何测试、未改任何代码 / 契约 / 迁移 / 授权矩阵 / Worker / 数据库结构 / 运行配置。
> **基线**：PR #88 分支 `docs/p1-wp03-consolidated-handoff`，父提交 `ddea99f`（r12）。

---

## 0. 本轮只做一件事

Owner 第 16 批给的目标是单一命题，不是新一轮架构复审：

> **证明 A 会话本次确实执行了指定触发函数，并且取得了目标 ConstraintPack 行锁。**

v2.1 已把「进入取锁分支」拆成 B1a～B1f，但那六项里有**三处把「静态事实」当成了「运行时事实」**。r13 只修这三处，以及它们牵动的证据采集规则。

---

## 1. 三处缺口

### 1.1 `tgenabled='O'` 不等于「本次会执行」

`pg_trigger.tgenabled` 有四个取值，描述的是**启用类别**，不是会话状态：

| 取值 | 含义 | 在 `origin` / `local` 下 | 在 `replica` 下 |
|---|---|---|---|
| `O` | origin（默认） | **触发** | **不触发** |
| `D` | disabled | 不触发 | 不触发 |
| `R` | replica | 不触发 | 触发 |
| `A` | always | 触发 | 触发 |

本设计的触发器是 `'O'`。若 A 的连接设了 `session_replication_role = 'replica'`——来源可能是 `ALTER DATABASE ... SET`、`ALTER ROLE ... SET`、连接池的 startup `options`，或同一事务内的 `SET LOCAL`——**本函数根本不执行**，`SELECT ... FOR SHARE` 也就不会发生。

此时 A 的语句依然：成功、命令标签 `UPDATE 1`、不抛 `23503`。**在语句层面与「A 持锁」完全无法区分。**

v2.1 的 B1b 只判了「语句形态」与「`NEW` 值」，没有这一项。**引用数据库 / 角色的默认配置也不够**：那只是「继承来的缺省」，事务内可被 `SET LOCAL` 覆盖。

**采集时点同样关键**：必须在 **A 的同一事务内、`UPDATE` 语句之前**读，事务外读到的值无法代表语句执行时的值；该风险由 **A-E6 的语句清单**交叉验证（清单中不应出现 `SET [LOCAL] session_replication_role`）。

### 1.2 触发器名不等于函数身份

v2.1 的 B1f 核的是「库里存在同名函数且 `pg_get_functiondef` 一致」。这回答不了「触发器实际绑的是哪一个」：

```sql
CREATE TRIGGER trg_shot_revisions_binding
BEFORE INSERT OR UPDATE OF ...
ON project_planning.shot_revisions
FOR EACH ROW EXECUTE FUNCTION project_planning.assert_shot_revision_constraint_binding();
```

`EXECUTE FUNCTION` 的解析发生在 `CREATE TRIGGER` 时刻，按当时的 `search_path` 解析成**一个函数 OID**，写进 `pg_trigger.tgfoid`。三种情形只有 `tgfoid` 能区分：

| 情形 | 现象 | 只有 `tgfoid` 能分辨的原因 |
|---|---|---|
| 同名**重载**（参数列表不同） | 按名字查会报「不唯一」或选错 | `tgfoid` 是对象 OID |
| **另一 schema** 的同名函数 | `search_path` 顺序决定绑到谁 | 同上；`regprocedure` 会输出全限定签名 |
| `CREATE OR REPLACE` 换掉函数体 | OID 不变、名字不变 | 此时确实绑对了，但**必须证明是「这个 OID」而不是「这个名字」** |

**因此定义快照必须写成 `pg_get_functiondef(tgfoid)`，不能写成按名字解析的形式。**

同时，v2.1 只核了函数定义，没核**触发器定义本身**的四项：时机、事件、`UPDATE OF` 列、有无额外 `WHEN`。其中 `WHEN` 尤其致命——有 `WHEN` 时「列进 `SET` 即触发」这一前提被二次收窄，B1b 的语句形态判定会失效。

### 1.3 锁模式不是强弱阶梯

v2.1 的 B1d 写的是「`RowShareLock` **或更强**」，并列了六种模式的白名单。这是把 PostgreSQL 的表级锁**冲突矩阵**误读成了**偏序**。

| 表级锁模式 | 主要来源 | 与 `RowShareLock` 的关系 |
|---|---|---|
| `AccessShareLock` | 普通 `SELECT` | 相容；不含 `FOR SHARE` 语义 |
| **`RowShareLock`** | **`SELECT ... FOR SHARE` / `FOR UPDATE`** | **唯一可接受值** |
| `RowExclusiveLock` | `INSERT` / `UPDATE` / `DELETE` | **相容**（可同时持有）⇒ 存在**推不出** `RowShareLock` |
| `ShareUpdateExclusiveLock` | `VACUUM` / `CREATE INDEX CONCURRENTLY` / `ANALYZE` | **冲突** ⇒ 持有它就不可能有 `RowShareLock` |
| `ShareLock` | 非并发 `CREATE INDEX` | **冲突** ⇒ 同上 |
| `ShareRowExclusiveLock` | 显式 `LOCK TABLE ... SHARE ROW EXCLUSIVE` | **冲突** ⇒ 同上 |
| `ExclusiveLock` | 显式 `LOCK TABLE ... EXCLUSIVE` | **冲突** ⇒ 同上 |
| `AccessExclusiveLock` | `ALTER TABLE` / `DROP TABLE` / 显式 | **冲突** ⇒ 同上 |

两个方向的错：

- **`RowExclusiveLock` 那一格最危险**：它与 `RowShareLock` **相容**，所以「有 `RowExclusiveLock`」推不出「有 `RowShareLock`」。而 `UPDATE shot_revisions` 自身就取 `shot_revisions` 的 `RowExclusiveLock`——若 `pg_locks` 查询**漏了 `relation` 过滤**，另一张表的写锁会被当成 `constraint_packs` 的锁，凭空「补上」一格。
- **`ShareLock` 及以上那一格方向反了**：它们与 `RowShareLock` **冲突**，同一事务不可能对同一表同时持有。所以「见 `ShareLock` 而无 `RowShareLock`」**恰好证明没有执行 `FOR SHARE`**。把它当「更强所以接受」，等于**把一条确定的反证读成了正证**。

---

## 2. 修法

### 2.1 B1b 增第 ④ 项（运行时 GUC）

| 项 | 内容 |
|---|---|
| 必须证明 | A 会话**运行时** `session_replication_role` ∈ {`origin`, `local`} |
| 采集会话 | **必须就是 A**（会话级 GUC，其他会话读到的永远是自己那一份） |
| 采集时点 | **A 的同一事务内、`UPDATE` 语句之前** |
| 证据来源 | `SHOW session_replication_role`，或 `current_setting('session_replication_role')` |
| 预期结果 | `origin` 或 `local` |
| 缺项处置 | 缺 ⇒ **无效**；为 `replica` ⇒ **无效**（触发器不执行，属会话配置 / 夹具缺陷）；在事务外取 ⇒ **记录不合格** |

### 2.2 B1f 改为「绑定身份 + 定义一致」三维

| 维度 | 核对内容 | 判据 |
|---|---|---|
| ① **绑定身份** | `pg_trigger.tgfoid::regprocedure::text` | 逐字等于 `project_planning.assert_shot_revision_constraint_binding()` |
| ② **触发器定义四项** | `tgtype` / `tgattr::int2[]` / `tgqual` / `tgisinternal` | `tgtype = 23`（BEFORE + ROW + INSERT + UPDATE，无 DELETE / TRUNCATE / INSTEAD）；`tgattr` 解出**恰五列** `project_id, shot_id, constraint_pack_id, constraint_pack_entity_id, constraint_pack_applicability`；`tgqual IS NULL`（无额外 `WHEN`）；`tgisinternal = false`（内部触发器不受 `session_replication_role` 影响，若为 true 则 B1b④ 的论证失效）；辅以 `pg_get_triggerdef(oid)` |
| ③ **函数定义** | `pg_get_functiondef(tgfoid)`（**按 `tgfoid` 取**） | 含 `FOR SHARE` 且 `WHERE entity_id = NEW.constraint_pack_entity_id`；V6 / V7 的 `prosecdef = false`、`provolatile = 'v'` |

`tgtype` 的位定义：`ROW=1`、`BEFORE=2`、`INSERT=4`、`DELETE=8`、`UPDATE=16`、`TRUNCATE=32`、`INSTEAD=64`。BEFORE ROW INSERT OR UPDATE ⇒ `2+1+4+16 = 23`。

**三项合起来仍只证明「定义仍是那一版」，不证明「本次走了哪条分支」**——分支仍由 B1b / B1d / B1e 承担。这与 v2.1 的纪律一致，只是把「定义」的核查面扩到了绑定身份与触发器本身。

### 2.3 B1d 收敛为精确 `RowShareLock`

第 1 步 A 语句返回后、**B 启动之前**，观察连接读：

```sql
SELECT mode, granted
  FROM pg_locks
 WHERE pid = <A.pid>
   AND locktype = 'relation'
   AND relation = 'project_planning.constraint_packs'::regclass;
```

**判据只有一条：至少一条记录满足 `mode = 'RowShareLock'` 且 `granted = true`。**

- **不接受任何替代模式**（六种模式的白名单已删除）；
- **若未来要接受任何替代模式，须由 Owner 单独裁决并提供独立、可验证的证明**——本设计不预设；
- 见 `granted = false` 的 `RowShareLock` ⇒ **采集时点错**（A 语句尚未返回，与「A 已成功」矛盾），记**无效**而非失败；
- `locktype='tuple'` 仍不作判据。

### 2.4 A-E 证据组改为五维采集规则表，扩到 A-E1～A-E8

v2.1 的 A-E1～A-E6 是条目式描述，缺「谁采、何时采、从哪采、期望什么、缺了怎么处置」。同一项在不同会话或不同时点取到，含义可能相反（A-E4 由第三连接取会读到旧值；A-E5 在语句返回前取会看到 `granted=false`）。故改为表，每项必须写全五维。

新增两项：

| 项 | 内容 |
|---|---|
| **A-E7 运行时复制角色**（B1b④） | 采集会话 = **A**；时点 = 同事务内、`UPDATE` 前；来源 = `SHOW session_replication_role`；预期 = `origin` / `local` |
| **A-E8 绑定身份与触发器定义**（B1f） | 采集会话 = 观察连接（catalog 只读，**不连 A**）；时点 = 第 1 步**之前**；来源 = `pg_trigger` / `pg_proc` / `pg_get_triggerdef` / `pg_get_functiondef(tgfoid)` |

**硬规定**：A-E7 只能在 A 会话取、A-E5 只能由观察连接取（避免「A 既是被测方又是观测方」的自证），二者**不得互换或借用**。

### 2.5 执行顺序新增第 0 步

| 步骤 | 动作 |
|---|---|
| **0（新）** | **前置核对**（v2.2 新增，不连 A 会话）：观察连接跑 V17 + A-E8。`tgfoid` / `tgtype` / `tgattr` / `tgqual` / `tgenabled` / `tgisinternal` / `pg_get_functiondef(tgfoid)` 快照。**任一不符即停，不启动第 1 步** |
| 1（改） | A：`BEGIN` → **`SHOW session_replication_role`（A-E7）** → `UPDATE shot_revisions` → **A 会话内回读**（A-E4）→ **不提交**；A 语句返回后、B 启动前，观察连接读 `pg_locks`（A-E5） |

第 0 步的意义：B1f 不成立时，后面所有 A 的证据都无效，跑了也是白跑。

---

## 3. 正文落点（设计包 v2.2）

| # | 落点 | 改动 |
|---|---|---|
| 1 | 版本头 | v2.1 → **v2.2**；上游裁决改 v2.5；新增 v2.2 修订说明段 |
| 2 | §4.8.4 **B1b 行** | 标题加「含运行时 GUC」；新增第 ④ 项（`session_replication_role`，含采集会话 / 时点 / 禁止替代） |
| 3 | §4.8.4 **B1d 行** | 标题改「表级锁**精确为** `RowShareLock`」；删除六种模式白名单；新增冲突矩阵论证与 `granted=false` 处置 |
| 4 | §4.8.4 **B1f 行** | 标题改「绑定身份 + 定义一致 ≠ 分支证据」；扩为三维（`tgfoid` / 触发器定义四项 / 按 `tgfoid` 取的定义） |
| 5 | §4.8.4 **B1e 行** | 前提 P1 并入 GUC 项、P3 改为「按 `tgfoid` 绑定的函数 + 触发器定义四项」；推理方向不变 |
| 6 | §4.8.4 **新增两个说明块** | 「三个『静态 ≠ 运行时』的坑」；「锁模式矩阵」八行表 + 读法 |
| 7 | §4.8.4 残差 | 四项 → **五项**（增「A 事务内未改写 `session_replication_role`」） |
| 8 | §4.8.4 **P1 执行细则第 5 条** | A-E 组改为**五维采集规则表**，扩到 **A-E1～A-E8**；新增「采集会话不得互换」规定 |
| 9 | §4.8.4 处置三步 | 路径 B 分流由**四种扩为六种**（增「会话侧 `replica`」「`tgfoid` 绑定或触发器定义不符」，B1d 扩为「缺失 / 模式不符 / 漏 `relation` 过滤」） |
| 10 | §4.8.4 执行顺序 | **新增第 0 步前置核对**；第 1 步加 `SHOW session_replication_role`，必录项扩到 A-E1～A-E8 |
| 11 | §4.8.4 证据项 × 路径适用性表 | 「A 的分支证据」行补 v2.2 三项；无效条件补 B1f |
| 12 | §4.8.2 **V8 行** | 路径 B 预期补运行时 GUC / `tgfoid` / 精确锁模式；无效条件扩为 A-E1～A-E8 缺项、`replica`、非 `RowShareLock`、B1f 不符 |
| 13 | §4.8.2 **V17 行** | 由「触发器生效」扩为「**触发器绑定与定义核对**」：新增 `tgfoid` / `tgattr` / `tgqual` / `tgisinternal` / `tgconstraint` / `tgdeferrable` / `pg_get_triggerdef`；规定**须在 V8 第 1 步之前跑完** |
| 14 | §0 七问速览 D1/RLS 行、阻断项段 | 路径 B 描述补 v2.2 三项运行时证据 |
| 15 | §7 的 0a 关卡 | 改为 v2.2 复审；复核口径六项 → **七项**（增「每条『某函数被执行』结论是否指向运行时事实」） |
| 16 | §8 第 20 条 | 增三项未实测 ④⑤⑥（`session_replication_role` 可读性 / `tgfoid::regprocedure` 输出格式 / `tgattr` 与 `tgqual` 可读性） |
| 17 | §10 修订记录 | 新增 **v2.2** 行 |

### 3.1 未改动（明确边界）

§4.2 的触发器与函数正文、§4.3 锁顺序、§4.6 的 S1～S4、§4.8.5 的 V19 / V20 执行协议、§4.9 的 O-14 定稿、判定规则 1～7、4×4 矩阵、路径 A 的全部前提（P1a / P1b / P2a / P2c / P2b）、P0-1～P0-4 的全部既有修法、**B1a / B1c 的判据**、**B1e 的推理方向**。

---

## 4. 跨文件同步

| 文件 | 改动 |
|---|---|
| `docs/audits/2026-12-05-p1-wp03-pre-implementation-design-pack.md` | v2.1 → **v2.2**；§3 所列 17 处落点 |
| `docs/audits/2026-12-05-owner-rulings.md` | v2.4 → **v2.5**；新增 **§3O（第 16 批）**；§2 总表两行改判；§4 头部 O-43 注补「第 16 批亦不新增编号」；§6 增第 16 批状态 + 授权条款改 v2.2 与第 16 批五申；§7 增 v2.5 行 |
| `docs/P1-WP-03-DESIGN-PACK-AND-RULINGS.md` | 按两源件**逐字重拼**；TL;DR 增「第六处」；版本行与目录改 v2.5 / v2.2 / §3A～§3O；§0.2 / §0.5(1) / §0.8（增 3 条禁止事项）同步；附录 A 三源件指纹更新 |
| `docs/P1-WP-03-QUICK-REF.md` | 头部批次 / 版本 / 全文指纹更新；抽取段**整段按边界重建**；「细节去哪找」改 16 批 / §3A～§3O，并修正「观察项」索引 §5 → **§4** |
| `docs/audits/packages/2026-12-05-pre-implementation-design-r13.zip` | 新建：四件正文 + 包内 `SHA256SUMS.txt`（LF） |
| `docs/audits/packages/SHA256SUMS.txt` | 新增 r13 行；注释由「四版」改「五版」 |

**治理纪律**：§3A～§3N 历史裁决**一字未改**（`git diff` 的改动行不落在该区间）；**O-43 编号不新增、不改名 O-44**，观察项总数仍 **43 条**——本轮三处补强由 §3O 直接指令、Owner 明确由其负责验收，故不设新观察项。

---

## 5. 交付与核验

本轮已在提交前实际执行下列校验，**命令与结果见回复正文**；本提交单里的哈希自述**不代替**对 ZIP 原件的独立计算。

```bash
# 1) 外层：五版 ZIP 的哈希自校验
cd docs/audits/packages && sha256sum -c SHA256SUMS.txt

# 2) 解包后包内校验
python -c "import zipfile;zipfile.ZipFile('2026-12-05-pre-implementation-design-r13.zip').extractall('<tmp>')"
cd <tmp> && sha256sum -c SHA256SUMS.txt

# 3) 行尾约定：四件正文 CRLF、清单 LF
python -c "b=open('2026-12-05-owner-rulings.md','rb').read();print(b.count(b'\r\n'), b.count(b'\n'))"

# 4) 远端交付核验（推送后）
git fetch origin && git rev-parse HEAD
git rev-parse origin/docs/p1-wp03-consolidated-handoff
git ls-remote origin refs/heads/docs/p1-wp03-consolidated-handoff
```

---

## 6. 文件与指纹

| 文件 | 字节 | 行 | SHA-256 |
|---|---|---|---|
| 设计包 **v2.2** | 256,993 | 1,814 | `43d8ed6be6671cb8df59e2a47bc2973995f9f8a0f5335be663f4c44652bf254c` |
| 裁决记录 **v2.5** | 202,119 | 1,598 | `5c9a0a0d80d07b5db6e574201138ca69f290ce9654b12918744d6f4188c70745` |
| 补证 **v1.0**（未改动） | 18,083 | 250 | `8906b4510089cc8e30548225735985a1f5ca3b5c5469c3a99afe99945b0483b1` |
| 本提交单 r13 | — | — | 见包内 `SHA256SUMS.txt`（自指无意义，不在此表自述） |
| 合订本（未入包） | 510,804 | 4,010 | `1e51b42e63298089318d1fec9d887c2ae72bcaf07714a5ad8941453fd0e5593e` |
| 速览（未入包） | 34,671 | 370 | `8c698d29097faff5378cc9ded06a88446c867c264c1bea86d8a5005bd34f1ecb` |

**包内五件**：裁决记录 v2.5、设计包 v2.2、补证 v1.0、本提交单 r13、`SHA256SUMS.txt`（LF）。四件正文均 CRLF。

---

## 7. 代码与迁移改动

**零。** 本轮只改文档：

- 未改 `services/`、`contracts/`、`worker`、迁移脚本、授权矩阵、测试；
- 未改数据库结构、未改运行配置（含 `postgresql.conf` / `ALTER DATABASE|ROLE ... SET`）；
- 未连接任何数据库实例，未执行 V0～V20 的任何一项。

`git diff` 的文件清单应只包含 §4 表中六项（其中 ZIP 与清单为二进制 / 文本清单）。

---

## 8. 当前状态

| 项 | 状态 |
|---|---|
| 设计包 v2.2 | **未验收**（等 Owner 复审） |
| P0-1～P0-3 | 第 15 批已判**修订通过**，本轮未改动 |
| P0-4 | r12 已修，待 Owner 验收 |
| **r13 三处补强** | **文档层面已落地，待 Owner 验收** |
| V0～V20（21 项） | **全部未执行** |
| 取证授权 | **零** |
| D1 实施授权 | **零** |
| 新 `BOUND` 路径 | **不得开放** |
| 代码 / 迁移 / 数据库结构 / 运行配置 | **零改动** |

**r13 不构成任何验收结论**；它只说明这条证据链在文档层面被补齐。**文档闭合 ≠ 证据成立**——B1b④、B1f①②、B1d 的取证动作一条都没在 PG 上跑过，§8 第 20 条已登记三项，且这三项都属于「判据本身可能需要按目标版本微调」的类型（`tgfoid::regprocedure` 的输出格式、`tgattr` 的数组转换、`session_replication_role` 的可读性）。
