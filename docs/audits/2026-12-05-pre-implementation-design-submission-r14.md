# r14 提交单：证据身份判据收口（设计包 v2.3 / 裁决记录 v2.6）

> **性质**：对 Owner 第 17 批裁决（§3P）的**定向修订提交**，不是新设计包，不是新裁决，**不是验收申请**。
> **范围**：只修 r13 新增证据规则**自身的判据缺陷**——把「显示格式 / 视图作用域 / 类型描述」当成了「对象身份」的六处，以及三处采集口径没写死的地方。不重开 P0-1～P0-4、B1a～B1e 的推理方向、B-1～B-7、D1、O-14。
> **授权**：本轮 **V0～V20 取证授权为零、D1 实施授权为零、新 `BOUND` 路径不开放**。未连接数据库、未执行迁移、未运行任何测试、未改任何代码 / 契约 / 迁移 / 授权矩阵 / Worker / 数据库结构 / 运行配置。
> **基线**：PR #88 分支 `docs/p1-wp03-consolidated-handoff`，父提交 `06c58a9`（r13）。

---

## 0. 本轮的定性：不是设计缺环，是判据写错了身份

Owner 第 17 批的判断是「**这两处不是要求重新讨论 B-1～B-7 或 D1，而是 r13 新增证据规则自身还存在的问题**」。这句话定了本轮的边界：**设计方向不动，只把 r13 新写的判据改对**。

r13 的贡献是把证据身份补齐（`tgfoid` / `tgattr` / `tgqual` / `tgisinternal` / A-E7 / A-E8）。问题出在**补上的这些判据本身**：它们有三处把「**看起来是什么**」当成了「**究竟是什么**」——

| 判据 | 它实际测的是 | 它应该测的是 |
|---|---|---|
| `tgfoid::regprocedure::text` 逐字相等 | **文本显示格式**（受观察连接 `search_path` 影响） | 函数对象 OID |
| `relation = 'project_planning.constraint_packs'::regclass` | **当前库里那个 OID** 在**集群级视图**里的任何匹配 | 目标数据库内、目标表的锁 |
| `tgattr::int2[]` 与五个列名比对 | **列号向量**（与列名并不同域） | 经 `pg_attribute.attnum` 映射出的列名 |

另有三处是**采集口径与闭合方式没写死**：A-E6 的客户端清单被当成「数据库内部执行记录」、B1d 与 A-E5 的锁记录数量口径一个「至少」一个「恰有」、`auto_explain` 的直接观测与引理推导未分强度。r14 逐条修掉。

---

## 1. 六处判据缺陷

### 1.1 `regprocedure` 的文本输出不是稳定身份

`regprocedure` 是**对象标识符类型**（`oid` 家族），其文本输出由输出函数按**观察连接当时的 `search_path`** 决定可见性：

- 函数在搜索路径内可见 → 输出**省略 schema**：`assert_shot_revision_constraint_binding()`
- 不可见 → 输出**限定名**：`project_planning.assert_shot_revision_constraint_binding()`

也就是说，**同一个 OID 在两个会话里可以打印成两个不同的字符串**。r13 用「逐字等于限定名」做判据，会把一个**正确的绑定**判成「无效」——而且这种失败**看起来像设计出了问题**，实际只是观察连接的搜索路径不同。

r13 的 §8 第 20 条还写着「须在目标版本上实际打印一次再固定比对字符串」——**这个做法本身不成立**：打印过一次只是固定了**那一次那个会话**的输出，换一个 `search_path` 就变。

**改法**：`tgfoid = 'project_planning.assert_shot_revision_constraint_binding()'::regprocedure::oid`。右侧字面量是**schema 限定**的，解析与 `search_path` 无关；比较的是 OID，不经过任何输出函数。同时保留 `pg_get_functiondef(tgfoid)` 作定义快照，另取 `pg_proc` 的 `(oid, nspname, proname, pg_get_function_identity_arguments)` 作**人类可读的身份留痕**——两者各司其职，**不得互相替代**。

> 附带收益：右侧字面量若因**函数签名（参数列表）不符**而解析失败，会直接报 `42883`。这本身就是一个「函数不存在 / 签名不符」的**有效失败信号**，比文本比较的「静默不相等」信息量大。

### 1.2 `tgisinternal` 被解释反了

r13 写的是「`tgisinternal = true` 表示内部触发器**不受** `session_replication_role` 影响，若为 true 则 B1b④ 的 GUC 论证失效」。

**PostgreSQL 的实际语义相反**：触发器触发机制**整体**受 `session_replication_role` 约束。外键本身就由触发器实现——切到 `replica` 会**连外键检查一起关掉**。内部生成的约束触发器**不因此获得豁免**。

`tgisinternal` 的真正含义是「这个触发器由系统内部生成（约束触发器 / 外键 / 分区等），**不是 `CREATE TRIGGER` 建的**」。

**改法**：验收条件 `tgisinternal = false` **保留**（本设计核对的是**指定的用户定义触发器**），但**理由改为**：`true` 说明此处撞上的是**另一个对象**，`tgname` / `tgrelid` 的匹配只是名字撞上了，**绑定身份根本不成立**。正文中「内部触发器不受复制角色影响」这句话删除，不留存档。

### 1.3 `pg_locks` 是集群级视图，`relation` OID 只在所属库内有效

r13 的查询只钉住了 `relation`：

```sql
SELECT mode, granted FROM pg_locks
 WHERE pid = <A.pid> AND locktype = 'relation'
   AND relation = 'project_planning.constraint_packs'::regclass;
```

两个作用域错配叠在一起：

| 对象 | 作用域 | 错配后果 |
|---|---|---|
| `pg_locks` | **整个集群** | A 在**别的库**里对「恰好同 OID 的另一张表」取的锁，会被这条查询捞出来 |
| `'…constraint_packs'::regclass` | **当前连接所在库** | 换个库解析就是另一个 OID（或直接 `42P01`） |

后果不是「记录格式不严谨」，而是**B1d 的锁身份被换掉了**——一个与目标表无关的 `RowShareLock` 会让 B1d 成立，而真正该看的表可能根本没被锁。

**改法（查询一 + 查询二）**：

1. **两侧各记一次 `current_database()` 与其 OID**，必须相同；
2. 查询**限定 `pg_locks.database = 目标库 OID`**；
3. `relation` 在目标库内解析后，**回查 `pg_namespace.nspname` / `pg_class.relname`** 确认不是同名异表。

**不同库 ⇒ A-E5 / A-E8 作废（记录不合格），不得记「无锁」。**

### 1.4 `tgattr` 是列号向量，且空值表示「不限列」

`tgattr` 的类型是 **`int2vector`**，存的是 `pg_attribute.attnum`（**列号**），不是列名。直接当列名比对，会在五列上**全部判错**，而错误方向是「看起来不一致」——执行人员很容易误判成「设计写错了」。

更要紧的是**空值**：`tgattr` 为空表示触发器**不限列**（任意列 `UPDATE` 都触发），这是**最宽的触发条件**，恰好会放行 B1b① 的语句形态判定。而空数组 join 出 0 行——**读成「缺项」就把最宽的形态当成了没有条件**。

**改法（查询三 3c）**：`tgattr::text` → `string_to_array(t.raw, ' ')::int2[]` → `unnest(...) WITH ORDINALITY` → `LEFT JOIN pg_attribute ON attrelid = tgrelid AND attnum = k.attnum`，并单列 `tgattr_is_empty` 布尔判据。集合比较、顺序无关，但 `ord` 须原样记录以便复核。

### 1.5 客户端语句清单不是数据库内部执行记录

r13 的残差⑤ 靠 A-E6「A 会话执行过的全部语句」排除「事务内改写过 `session_replication_role`」。

**这条证据只覆盖客户端**：清单记录的是**客户端发出了什么**。而 `set_config('session_replication_role','replica', true)` 由某个 `BEFORE ROW` 触发器或其调用链在**数据库内部**执行时，客户端看到的只有一条成功的 `UPDATE`——**清单里一个字都没有**。

**改法：三级证据（E5-① / E5-② / E5-③）**

| 层 | 依据 | 取证 |
|---|---|---|
| **E5-① 权限层**（最强，与函数体无关） | `session_replication_role` 是 **`superuser` 上下文**的 GUC；V0 已要求 A 是 `rolsuper = false`、`rolbypassrls = false` 的业务角色 ⇒ 任何 `prosecdef = false` 的函数都**改不动它** | A 会话查 `pg_roles`；PG 15+ 再查 `pg_parameter_acl` 确认未对该角色授予参数级 `SET` |
| **E5-② 定义层** | 枚举 `shot_revisions` 上全部用户定义 `BEFORE ROW` 触发器（`tgtype` 位掩码 + `ORDER BY tgname`，后者就是执行次序），再对每个函数及其**静态调用链**取 `pg_get_functiondef`，要求 `prosecdef = false` 且全文不含 `set_config` / `session_replication_role` / `SET LOCAL` / `ALTER ROLE` / `ALTER DATABASE` / `ALTER SYSTEM` / 动态 `EXECUTE` | catalog 只读查询（查询已写进正文） |
| **E5-③ 运行时层** | **A-E7 改为语句前后各取一次**：两次相同 ⇒ 事务内数值没变；两次不同 ⇒ 直接判无效 | `SHOW session_replication_role` ×2 |

**三级强度不同，报告须分别落纸，不得合成一句「已排除」。** 动态 SQL（`EXECUTE format(...)`）**静态不可判定**，必须显式列为残余——**不得声称已排除**。

### 1.6 锁记录数量口径冲突

B1d 写「至少一条」、A-E5 写「恰有一条」，执行人员会按不同标准判定同一份记录。

**统一为「恰有一条」**（存在性 ∧ 唯一性）。理由不是「严谨一点」，而是**唯一性本身就是跨库误匹配的探针**：`pg_locks` 对同一 `(pid, locktype, database, relation)` 的同一模式**只可能有一行**——出现两条，**只可能**来自「`database` 未限定」或「混入了其它 pid / relation」。也就是说，这条口径同时是 1.3 那个缺陷的报警器。

---

## 2. 两处强度分级与一处口径

### 2.1 `auto_explain` 的直接观测 ≠ 引理推导（E-1 / E-2）

| 级别 | 举证方式 | 「进入分支」由什么证明 | 残差承担 |
|---|---|---|---|
| **E-1 直接观测** | 日志中**实际出现**目标 `SELECT ... FOR SHARE`（含 `WHERE entity_id = NEW.constraint_pack_entity_id`） | **看到**。B1e 降为一致性复核 | ①②③④⑤ 仍须守，但「走没走这一句」不再是推论 |
| **E-2 引理推导** | 仅由 B1b + B1d + B1f 接成 B1e | **推出**。`entity_id` 非空 + 成功 + 未 `RAISE` ⇒ 必经取锁句 | 五项全部承担 |

两条硬规则：① **不得因「启用了 `auto_explain`」就自动记为 E-1**——级别由「日志里到底有没有那一行」决定，报告须附该行原文；② **E-1 下「应出现而未出现」是有效反证**（在阳性对照成立的前提下），**E-2 没有这种反证能力**——引理只能证「成立」，不能证「未进入」。

### 2.2 「不适用」与「不成立」的口径不变

路径 A 的 P1a / P1b / P2a / P2c / P2b 对路径 B 仍是「**不适用**」，不是「不成立」。r14 未触碰该口径。

---

## 3. 正文落点（设计包 v2.3）

| # | 落点 | 改动 |
|---|---|---|
| 1 | 版本头 | v2.2 → **v2.3**；上游裁决 v2.5 → **v2.6**；新增 v2.3 修订说明段（六项） |
| 2 | §4.8.4 **B1f 行** | 标题加「v2.3 改身份判据」；① 改 **OID 相等比较**并说明 `regprocedure` 文本受 `search_path` 影响；② `tgattr` 改经 `pg_attribute.attnum` 映射、单列「空值＝不限列」；`tgisinternal` 理由更正（**触发器机制整体受 GUC 约束、外键本身即触发器、内部约束触发器不豁免**）；判据格补「OID 比较不成立时先查右侧解析 `42883` 与是否误用文本比较」 |
| 3 | §4.8.4 **B1d 行** | 查询限定 `database = 目标库 OID` 且 `relation` 在目标库内解析；判据由「至少一条」改 **「恰有一条」**；补「唯一性是跨库误匹配的探针」 |
| 4 | §4.8.4 **标题与结构** | 「三个『静态 ≠ 运行时』的坑」→ **「四个『身份 ≠ 显示』的坑」**；新增 ④「视图的作用域不等于对象的作用域」 |
| 5 | §4.8.4 **新增「锁与绑定的三条可复核查询」** | 查询一（数据库身份）/ 查询二（表级锁，含 `nspname`/`relname` 回查）/ 查询三（3a OID 身份、3b 触发器定义、3c `tgattr` → 列名、3d 定义快照）；**三条均标注未在目标版本实测** |
| 6 | §4.8.4 **残差段** | ④⑤ 重写（④ 加「按执行次序逐个核函数体」，⑤ 加「其他触发器 / 函数也未曾改写它」）；新增**「残差④⑤ 的闭合方式」**小节（E5-① / ② / ③ 三级证据 + 枚举查询 + 残余三条） |
| 7 | §4.8.4 **`auto_explain` 段** | 新增 **E-1 / E-2 证据强度表**与两条硬规则 |
| 8 | §4.8.4 **A-E5 行** | 采集会话加「须与 A 同库」；来源改查询一 + 查询二；预期「恰有一条」+ 回查；缺项处置补「不同库 ⇒ 作废」「同模式两条 ⇒ 采集范围错」 |
| 9 | §4.8.4 **A-E6 行** | 标为「**不是残差⑤ 的完整证据**」；缺项处置写明「客户端清单只证明发出了什么」并指向新的闭合方式小节 |
| 10 | §4.8.4 **A-E7 行** | 采集时点改 **双取**（语句前 + 语句返回后）；预期两次相同且 ∈ {`origin`, `local`}；**两次不同 ⇒ 无效** |
| 11 | §4.8.4 **A-E8 行** | 来源补查询三与 `pg_attribute` 关联；预期 `tgfoid` **OID 相等**、`tgattr` 非空且映射恰五列；缺项处置补「`tgattr` 为空 ⇒ 无效」 |
| 12 | §4.8.4 **处置三步** | 路径 B 分流 **六种 → 七种**（增 ⑦「采集范围错」） |
| 13 | §4.8.4 **证据项 × 路径表** | 「A 的分支证据」行补 v2.3 三项 |
| 14 | §4.8.4 **执行顺序** | 第 0 步加查询一（`db_oid` 比对）与 OID / `tgattr` 判据；第 1 步加查询一 + 查询二、A-E7 前后双取 |
| 15 | §4.8.2 **V17 行** | ① 改 **OID 相等**（`oid_match`）并加 `pg_proc` / `pg_namespace` 身份留痕；② `tgattr` 按原文打印供 3c 映射；③ 改「经 `pg_attribute.attnum` 映射」；预期补「`tgisinternal=false` 的理由」「`oid_match = true`」「`tgattr` 非空」 |
| 16 | §0 七问速览 D1/RLS 行、阻断项段 | 补 v2.3 六处收口 |
| 17 | §7 的 0a 关卡 | 改为 **v2.3** 复审；复核口径 **七项 → 八项**（增「每条『某对象就是这个对象』的结论是否按对象标识判定」） |
| 18 | §8 第 20 条 ⑤ | **撤回**「打印一次再固定字符串」这一取证项（做法本身不成立），改为「右侧字面量能否解析」 |
| 19 | §10 修订记录 | 新增 **v2.3** 行 |

### 3.1 未改动（明确边界）

§4.2 的触发器与函数正文、§4.3 锁顺序、§4.6 的 S1～S4、§4.8.5 的 V19 / V20 执行协议、§4.9 的 O-14 定稿、判定规则 1～7、4×4 矩阵、路径 A 的全部前提、**P0-1～P0-4 的全部既有修法**、**B1a / B1b / B1c / B1e 的判据与推理方向**（B1b 的 GUC 项、B1c 的回读要求、B1e 的引理结构一字未改，B1d 只改数量口径与采集范围）、B-1～B-7、D1。

---

## 4. 跨文件同步

| 文件 | 改动 |
|---|---|
| `docs/audits/2026-12-05-p1-wp03-pre-implementation-design-pack.md` | v2.2 → **v2.3**；§3 所列 19 处落点 |
| `docs/audits/2026-12-05-owner-rulings.md` | v2.5 → **v2.6**；新增 **§3P（第 17 批）**；§2 总表两行改判；§4 头部 O-43 注补「第 17 批同样不新增编号」；§6 增第 17 批状态 + 授权条款改 v2.3 与第 17 批六申；§7 增 v2.6 行 |
| `docs/P1-WP-03-DESIGN-PACK-AND-RULINGS.md` | 按两源件**逐字重拼**；TL;DR 增「第七处」；版本行与目录改 v2.6 / v2.3 / §3A～§3P；§0.5(1) 补 v2.3 六处；§0.8 增 3 条禁止事项；附录 A 三源件指纹更新 |
| `docs/P1-WP-03-QUICK-REF.md` | 头部批次 / 版本 / 全文指纹更新；抽取段按合订本**差异块回填**（不手工改）；「细节去哪找」改 17 批 / §3A～§3P |
| `docs/audits/packages/2026-12-05-pre-implementation-design-r14.zip` | 新建：四件正文 + 包内 `SHA256SUMS.txt`（LF） |
| `docs/audits/packages/SHA256SUMS.txt` | 新增 r14 行；注释由「五版」改「六版」 |

**治理纪律**：§3A～§3O 历史裁决**一字未改**（已用行级 diff 核验：53,997 字符完全相同）；**O-43 编号不新增、不改名 O-44**，观察项总数仍 **43 条**——本轮六处修正由 §3P 直接指令、Owner 明确由其负责验收，故不设新观察项。

---

## 5. 交付与核验

本轮已在提交前实际执行下列校验，**命令与结果见回复正文**；本提交单里的哈希自述**不代替**对 ZIP 原件的独立计算。

```bash
# 1) 外层：六版 ZIP 的哈希自校验
cd docs/audits/packages && sha256sum -c SHA256SUMS.txt

# 2) 解包后包内校验
python -c "import zipfile;zipfile.ZipFile('2026-12-05-pre-implementation-design-r14.zip').extractall('<tmp>')"
cd <tmp> && sha256sum -c SHA256SUMS.txt

# 3) 行尾约定：四件正文 CRLF、清单 LF
python -c "b=open('2026-12-05-owner-rulings.md','rb').read();print(b.count(b'\r\n'), b.count(b'\n'))"

# 4) 合订本与源件的逐字一致性
python -c "d=open('docs/P1-WP-03-DESIGN-PACK-AND-RULINGS.md','rb').read().decode();\
print([d.count(open(p,'rb').read().decode()) for p in ['docs/audits/2026-12-05-owner-rulings.md','docs/audits/2026-12-05-p1-wp03-pre-implementation-design-pack.md']])"

# 5) 远端交付核验（推送后）
git ls-remote origin refs/heads/docs/p1-wp03-consolidated-handoff
git rev-parse HEAD
```

---

## 6. 文件与指纹

| 文件 | 字节 | 行 | SHA-256 |
|---|---|---|---|
| 设计包 **v2.3** | 286,558 | 1,959 | `247fffb8f6132dda530794d339a40c0d22ea6bc8e859faeb63c8d00a072396d7` |
| 裁决记录 **v2.6** | 220,604 | 1,721 | `e8867f3dc3b5f11b6ecf489346720a74b805771c7b1ea07874f84d086f558ece` |
| 补证 **v1.0**（未改动） | 18,083 | 250 | `8906b4510089cc8e30548225735985a1f5ca3b5c5469c3a99afe99945b0483b1` |
| 本提交单 r14 | — | — | 见包内 `SHA256SUMS.txt`（自指无意义，不在此表自述） |
| 合订本（未入包） | 562,168 | 4,281 | `847b040577dc05c338bd33dfa8e35755a342047ff3aa4f01bf6b07bc8876c6ee` |
| 速览（未入包） | 38,520 | 375 | `c53fc605cf9e8f20a4db875e6fdf73dde3a580dc021758d5a3fba72d399fd7b0` |

**包内五件**：裁决记录 v2.6、设计包 v2.3、补证 v1.0、本提交单 r14、`SHA256SUMS.txt`（LF）。四件正文均 CRLF。

---

## 7. 代码与迁移改动

**零。** 本轮只改文档：

- 未改 `services/`、`contracts/`、`worker`、迁移脚本、授权矩阵、测试；
- 未改数据库结构、未改运行配置（含 `postgresql.conf` / `ALTER DATABASE|ROLE ... SET`）；
- 未连接任何数据库实例，未执行 V0～V20 的任何一项。

---

## 8. 当前状态

| 项 | 状态 |
|---|---|
| 设计包 v2.3 | **未验收**（等 Owner 复审） |
| P0-1～P0-4 | 第 15／16 批已判修订通过（P0-4 由 r12 修复），本轮未改动 |
| B1a、B1c | 第 17 批判**保持通过**，未改动 |
| B1b、B1d、B1e、B1f | 第 17 批判「方向认可、证据链需收口」；本轮按 §3P.3 / §3P.4 逐条收口 |
| **r14 六处判据修正** | **文档层面已落地，待 Owner 验收** |
| V0～V20（21 项） | **全部未执行** |
| 取证授权 | **零** |
| D1 实施授权 | **零** |
| 新 `BOUND` 路径 | **不得开放** |
| 代码 / 迁移 / 数据库结构 / 运行配置 | **零改动** |

**r14 不构成任何验收结论**；它只说明 r13 新写的判据在文档层面被改成了**按对象标识判定**。**判据写对 ≠ 证据成立**——三条可复核查询、A-E7 双取、`tgattr` 映射、`pg_parameter_acl` 版本差异，一条都没在 PG 上跑过；§8 第 20 条已登记这些项属于「判据本身可能需按目标版本微调」的类型。
