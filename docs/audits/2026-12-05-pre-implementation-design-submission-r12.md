# r12 提交单：P0-4 闭合——B1 的证据身份链（设计包 v2.1 / 裁决记录 v2.4）

> **性质**：对 Owner 第 15 批裁决（§3N）的**定向修复提交**，不是新设计包，不是新裁决，**不是验收申请**。
> **范围**：**只处理 P0-4**。不重开 P0-1～P0-3（第 15 批已判「修订通过」）、不重开 B-1～B-7、不重开 D1 方向、不重开 O-14。
> **授权**：本轮 **V0～V20 取证授权为零、D1 实施授权为零、新 `BOUND` 路径不开放**。未连接数据库、未执行迁移、未运行任何测试、未改任何代码 / 契约 / 迁移 / 授权矩阵 / Worker。
> **基线**：PR #88 分支 `docs/p1-wp03-consolidated-handoff`，父提交 `cfa06b9`（r11 为 `239a354`）。

---

## 0. 本轮只做一件事

Owner 第 15 批把 r11 的 P0-1～P0-3 判为通过，但新发现一处阻断：

> **B1 不能仅凭 A 语句成功证明持有目标包行的 `SHARE` 锁。**

r12 只闭合这一条证据链。**没有重写判定模型，没有改判定规则 1～7，没有动探针协议，没有动 V19 / V20。**

---

## 1. 缺口精确定位

### 1.1 §4.2 的绑定侧函数有两个「取锁之前」的出口

```sql
BEGIN
    IF NEW.constraint_pack_entity_id IS NULL THEN
        RETURN NEW;                     -- ① 提前返回：NOT_APPLICABLE 修订，不进入 FOR SHARE
    END IF;

    IF NOT EXISTS (SELECT 1 FROM project_planning.projects AS pj
                    WHERE pj.entity_id = NEW.project_id) THEN
        RAISE EXCEPTION ... '23503';    -- 失败，不会「成功」
    END IF;

    SELECT p.status, ..., p.constraint_pack_id
      INTO ...
      FROM project_planning.constraint_packs AS p
     WHERE p.project_id = NEW.project_id
       AND p.entity_id  = NEW.constraint_pack_entity_id
       FOR SHARE;                       -- ← 真正的取锁点
```

触发器声明：

```sql
CREATE TRIGGER trg_shot_revisions_binding
BEFORE INSERT OR UPDATE OF project_id, shot_id, constraint_pack_id,
                            constraint_pack_entity_id, constraint_pack_applicability
ON project_planning.shot_revisions
FOR EACH ROW EXECUTE FUNCTION ...assert_shot_revision_constraint_binding();
```

于是有两条**绕开取锁点**的路径：

| # | 绕开方式 | 触发条件 | A 的语句结果 |
|---|---|---|---|
| ① | **提前返回** | `NEW.constraint_pack_entity_id IS NULL`（`NOT_APPLICABLE` 修订） | 成功，命令标签 `UPDATE 1`，不抛 `23503` |
| ② | **根本不触发** | `UPDATE` 的 `SET` 列表**不含** `UPDATE OF` 五列中的任何一列 | 成功，命令标签 `UPDATE 1`（改到了行但触发器没跑） |

### 1.2 v2.0 的 B1 证据为何不足以排除这两条

v2.0 的 B1 采四类证据：A 的语句成功 / 命令标签 `UPDATE 1` 或 `INSERT 0 1` / 未抛 `23503` / catalog 含 `FOR SHARE`。

**这四项在表 1.1 的两种情形下全部成立**，而那时 `P` 上**没有任何 `SHARE` 锁**。后果不是「判早了」，而是**结论方向错**：

- 真实情况：A 没取锁 ⇒ B 完成 `UPDATE 1` 是**正常现象** ⇒ 本应记 **无效（夹具未造成绑定，或触发器没触发）**；
- v2.0 的读法：A 取了锁而 B 仍成功 ⇒ 记 **失败（D1 未起效）**。

**把夹具缺陷记成设计缺陷，责任与处置都指错方向。** 这就是 P0-4。

### 1.3 一个必须写清的细节：`BOUND` 不是分支判据

§4.2 的 CHECK 是**单向的**：

```sql
CHECK (constraint_pack_applicability <> 'BOUND' OR constraint_pack_entity_id IS NOT NULL)
```

即 `BOUND ⇒ 非空`，**反过来不成立**：`applicability = 'NOT_APPLICABLE'` 且 `entity_id` 非空的行是允许存在的，而触发器**仍会进入取锁分支**（它只看 `entity_id`）。

因此：

- **分支判据** = `NEW.constraint_pack_entity_id IS NOT NULL AND = P`；
- **`applicability = 'BOUND'`** 是**夹具要求**（一次合法绑定），单列为 B1c 的一部分，**不得**用它代替分支判据，也不得把「`entity_id` 非空」反推成「`BOUND`」。

Owner 的五项证据里同时要求了「修订数据 `BOUND`」与「版本引用 `entity_id = P`」；本提交按上述区分落地，并在 B1c 里把两者分开记。

---

## 2. 修法：B1 拆为 B1a～B1f

### 2.1 六项子证据

| 项 | 必须证明 | 取证方式 | 不成立 / 缺项 |
|---|---|---|---|
| **B1a 语句与参数身份** | A 发出的 SQL 原文、绑定参数、事务语句清单 | 客户端日志 + `pg_stat_activity.query` 快照逐字比对；`pg_backend_pid()` / `backend_xid` / `xact_start`；事务内全部语句（证明无其他对 `constraint_packs` 的加锁语句）；命令标签 | 无效（B1a） |
| **B1b 分支入口条件** | 触发器被触发，且 `NEW.constraint_pack_entity_id` 非空且等于 `P` | `INSERT` ⇒ 必触发；`UPDATE` ⇒ `SET` 含 `UPDATE OF` 五列之一（**列出现在 `SET` 即触发，不要求值变化**）；`entity_id` 取值来自 B1a 的 `SET` 表达式/参数 | 无效（B1b）——**此时 B 的成功不构成任何反证** |
| **B1c 修订侧字段值** | 该行在 A 事务内为 `entity_id = P` 且 `applicability = 'BOUND'` | **A 自己的会话**回读（未提交行对其他会话不可见）；必须注明读取会话就是 A | 缺项 / `≠P` ⇒ 无效；`applicability ≠ 'BOUND'` ⇒ 无效（夹具错误） |
| **B1d 运行时必要条件** | A 事务在 `constraint_packs` 上有表级 `RowShareLock`（或更强） | 第 1 步 A 语句返回后、B 启动前，读 `pg_locks`（`locktype='relation'`、`relation='project_planning.constraint_packs'::regclass`、`granted=true`） | **缺失 ⇒ B1 不成立 ⇒ 无效**；存在也不单独充分 |
| **B1e 引理** | 由 P1～P4 推出「`P` 上已取 `ShareLock` 并持至事务结束」 | 见 §2.2 | 无效（B1e） |
| **B1f 定义一致 ≠ 分支证据** | 两个命题分列两行记录 | catalog（`prosecdef` / `provolatile` / `tgenabled`）+ `pg_get_functiondef` 只证「定义一致」 | 合成一条记 ⇒ 记录不合格 |

### 2.2 引理（B1e）的前提与推理

**前提**：P1 = B1b 成立；P2 = A 语句成功且命令标签 1 行（B1a）；P3 = 库中函数与 §4.2 定义一致（B1f）；P4 = A 事务内无其他对 `constraint_packs` 的加锁语句（B1a ④）。

**结论**：该次执行经过 `SELECT ... FOR SHARE`，在 `constraint_packs` 中 `entity_id = P` 的行上取得 `ShareLock`，并持至 A 事务结束。

**推理**：函数体内 `IF NEW.constraint_pack_entity_id IS NULL THEN RETURN NEW` 之后的每一条语句，**要么是取锁的 `SELECT ... FOR SHARE`，要么是 `RAISE EXCEPTION`**。`entity_id` 非空 ⇒ 未走提前返回；语句成功 ⇒ 未走任何 `RAISE`（`RAISE` 的唯一绕行条件是 `NOT FOUND`，而那条路必抛 `fk_..._project_entity`）。所以「非空 + 成功」只能对应「`SELECT` 找到了行并加了锁」。`entity_id` 是 `constraint_packs` 主键 ⇒ 锁住的就是 `P`，且只有 `P`。

### 2.3 为什么 B1d 是硬要求而不是旁证

`SELECT ... FOR SHARE` 在 PostgreSQL 上**必然取表级 `ROW SHARE`**。所以「A 的事务持有 `constraint_packs` 的表级 `RowShareLock`」是「A 取了行锁」的**必要条件**：

- **缺失 ⇒ B1 直接不成立**。这比任何推理都硬，且不依赖 A 的输入记录是否完整；
- **存在 ⇒ 不充分**。它只说明「本事务执行过对 `constraint_packs` 的 `FOR SHARE` / `FOR UPDATE` 级语句」，不说明是哪一行；行身份仍须由 B1b / B1e 闭合。这正是要求 B1a 记录 A 事务语句清单（P4）的原因。

`locktype='tuple'` 记录**仍不作判据**（PG 上不稳定，缺失不判失败）——§4.8.4 开头「三项不作为判据」未改动。

### 2.4 可选直接证据，与一条禁止做法

- **`auto_explain`**（专用测试库设 `log_min_duration = 0`、`log_nested_statements = on`）会把函数体内**实际执行的嵌套语句**写进日志。若日志中出现 `SELECT ... FOR SHARE` 及其 `WHERE`，则「进入分支」由**直接观测**证明，B1e 的引理降为复核。启用/关闭必须记录，且只增日志、不改语义。
- **`pg_stat_user_functions`** 的 `calls` 增量只能证明「函数被调用」，**不能区分提前返回与走完全程**，只作旁证。
- **禁止**在函数体内加 `RAISE NOTICE` 来做这件事——那会改掉被测对象本身。取证不得改变被测对象（与 §4.8.5 的 V19 协议同一纪律）。

---

## 3. 正文落点（设计包 v2.1）

| # | 落点 | 改动 |
|---|---|---|
| 1 | §4.8.4「路径 B 的五项自有证据」表 | B1 行改为指向新节；表头注明 B1 拆为六项子证据 |
| 2 | §4.8.4 **新增「B1 的证据身份链（B1a～B1f）」** | 新增「为什么 B1 不能停在那四项」（两个绕开口子）、B1a～B1f 表、`auto_explain` 选项、禁止 `RAISE NOTICE` |
| 3 | §4.8.4「B1 为什么不能用探针代替」 | 改写：不能只由 catalog 证、也不能只由命令标签证，须由输入 + 分支入口 + 必要条件 + 成功接成引理 |
| 4 | §4.8.4「路径 B 的残差」 | 两项 → **四项**（增「A 事务无其他加锁语句」「无其他 `BEFORE ROW` 触发器短路或改写 `NEW`」） |
| 5 | §4.8.4「证据项 × 路径适用性」表 | 新增一行「**A 的分支证据**（B1a～B1f）」：路径 A / 探针终态型失败不要求，路径 B **必须** |
| 6 | §4.8.4 三种终态表 | 路径 B 的「无效」列补 B1b 分支入口不成立、B1d 必要条件缺失 |
| 7 | §4.8.4 P1 执行细则 | **新增第 5 条「A 的执行证据组 A-E1～A-E6」**（与探针七项并列、单独成表） |
| 8 | §4.8.4 处置三步 | 路径 B 排查改为 **B1a→B1f 六步分流**，四种典型形态均记无效 |
| 9 | §4.8.4 执行顺序 | 第 1 步扩为「A 语句 → A 会话内回读 → 观测连接读 `pg_locks` 表级锁 → 不提交」；第 3 步注明 A-E 不得补记 |
| 10 | §4.8.2 V8 行 | 路径 B 预期与无效条件同步；新增 A-E 缺项 / B1b / B1d 三类无效 |
| 11 | §0 七问速览 D1/RLS 行、阻断项段 | 路径 B 描述补「B1 须先证明进入 BOUND 分支」 |
| 12 | §7 的 0a 关卡 | 改为 v2.1 复审；复核口径五项 → **六项**（增「每条『某方持锁』结论须指向一次可核验的执行」） |
| 13 | §8 第 20 条 | 增 B1 三项新取证动作未实测（A 会话内回读、`RowShareLock` 可观测性、`auto_explain` 嵌套语句日志） |
| 14 | §10 修订记录 | 新增 v2.1 行 |

### 3.1 未改动（明确边界）

§4.2 的触发器与函数正文、§4.3 锁顺序、§4.6 的 S1～S4、§4.8.5 的 V19 / V20 执行协议、§4.9 的 O-14 定稿、判定规则 1～7、4×4 矩阵、路径 A 的全部前提（P1a / P1b / P2a / P2c / P2b）、P0-1～P0-3 的 v2.0 修法。

---

## 4. 跨文件同步

| 文件 | 改动 |
|---|---|
| `docs/audits/2026-12-05-p1-wp03-pre-implementation-design-pack.md` | v2.0 → **v2.1**；§1 / §3 所列全部落点 |
| `docs/audits/2026-12-05-owner-rulings.md` | v2.3 → **v2.4**；新增 **§3N（第 15 批）**；§2 总表两行改判；§4 头部 O-43 注补「第 15 批同样不新增观察编号」；§6 增第 15 批状态 + 授权条款改 v2.1 与第 15 批四申；§7 增 v2.4 行 |
| `docs/P1-WP-03-DESIGN-PACK-AND-RULINGS.md` | 按两源件**逐字重拼**；TL;DR 增「第五处」；目录与两处部分引言改版本号与批次范围；§0.2 / §0.5(1) / §0.8 同步；附录 A 三源件指纹更新 |
| `docs/P1-WP-03-QUICK-REF.md` | 头部批次 / 版本 / 全文指纹更新；抽取段**整段按边界重建**（消除 r11 遗留的「如何使用本文件」「目录」副本漂移） |
| `docs/audits/packages/2026-12-05-pre-implementation-design-r12.zip` | 新建：四件正文 + 包内 `SHA256SUMS.txt`（LF） |
| `docs/audits/packages/SHA256SUMS.txt` | 新增 r12 行；注释由「三版」改「四版」 |

**治理纪律**：§3A～§3M 历史裁决**一字未改**；**O-43 编号不新增、不改名 O-44**，观察项总数仍 **43 条**（P0-4 由 §3N 直接裁决、Owner 明确由其本人负责验收修复，故不设为新观察项）。

---

## 5. 交付与核验

本轮已在提交前实际执行下列校验，**命令与结果见回复正文**；本提交单里的哈希自述**不代替**对 ZIP 原件的独立计算。

```bash
# 1) 外层：三版 + 四版 ZIP 的哈希自校验
cd docs/audits/packages && sha256sum -c SHA256SUMS.txt

# 2) 解包后包内校验
python -c "import zipfile;zipfile.ZipFile('2026-12-05-pre-implementation-design-r12.zip').extractall('<tmp>')"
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
| 设计包 **v2.1** | 234,461 | 1,783 | `568e1a5ecdf2bed85d84cd5a09ccf86175c1fe00e89fe816e3c728e6ad692625` |
| 裁决记录 **v2.4** | 189,828 | 1,532 | `c6fdb76ae999b55474ebad0e2c0c980ac6ea2adac16f044587924c3a68ebd3c0` |
| 补证 **v1.0**（未改动） | 18,083 | 250 | `8906b4510089cc8e30548225735985a1f5ca3b5c5469c3a99afe99945b0483b1` |
| 本提交单 r12 | — | — | 见包内 `SHA256SUMS.txt`（自指无意义，不在此表自述） |
| 合订本（未入包） | 471,508 | 3,906 | `b847d3fa483a68353e6334e662adc22aa20b0de8ec8da52cef2860be24879883` |
| 速览（未入包） | 29,937 | 359 | `95b75972e71392dac41ed3e8aac40e3ee0a472679914c4a6d415f3009eed2168` |

**包内五件**：裁决记录 v2.4、设计包 v2.1、补证 v1.0、本提交单 r12、`SHA256SUMS.txt`（LF）。四件正文均 CRLF。

---

## 7. 当前状态

| 项 | 状态 |
|---|---|
| 设计包 v2.1 | **未验收**（等 Owner 复审） |
| P0-1 / P0-2 / P0-3 | 第 15 批已判**修订通过**，本轮未改动 |
| **P0-4** | **本轮已修，待 Owner 验收**（Owner 已声明由其本人负责验收） |
| V0～V20（21 项） | **全部未执行** |
| 取证授权 | **零** |
| D1 实施授权 | **零** |
| 新 `BOUND` 路径 | **不得开放** |
| 代码 / 迁移 / 契约 / 授权矩阵 / Worker | **零改动** |

**r12 不构成任何验收结论**；它只说明 P0-4 这一条证据链在文档层面被闭合。文档闭合 ≠ 证据成立 —— B1a～B1d 的取证动作本身仍未在 PG 上跑过（§8 第 20 条已登记三项）。
