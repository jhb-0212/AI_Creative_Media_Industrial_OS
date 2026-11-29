"""跨域预算准入端口（中立层，ADR-R49 §3）。

生产域不得直接 import 预算域的仓储/ORM（R2 服务间直连）。但生成请求又必须
在受理前证明 `budget_ref` 指向一笔真实的预算预留 —— 这是「预算是不是硬门禁」
的分界线：只在文档里写「应校验」等于没有校验。

因此端口声明在中立层，实现放在预算域（数据属主侧），装配放在 ``apps/api``
组合根。端口只有一件事：给定项目/镜头/引用/租户，判定这笔预算是否已批准并
留有 RESERVE 流水；不满足即抛错，调用方不负责猜测原因。
"""

from __future__ import annotations

from typing import Protocol


class GenerationBudgetGuard(Protocol):
    async def assert_reserved(
        self,
        *,
        project_id: str,
        shot_id: str,
        budget_ref: str,
        tenant_id: object,
    ) -> str:
        """校验生成请求的预算引用，返回被引用的 RESERVE 流水实体 id。

        约定：
        - `budget_ref` 必须是 ``shot-budget:<request_id>``；
        - 预算申请必须 APPROVED，且 project/shot 与生成请求一致；
        - 必须存在一条指向该申请的 RESERVE 流水；
        - 任一不满足 → 返回结构化 ``DomainError``，由 API 统一映射 HTTP。
        """
        ...


__all__ = ["GenerationBudgetGuard"]
