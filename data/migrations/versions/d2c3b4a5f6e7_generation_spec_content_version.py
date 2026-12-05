"""R47 P0-1：为 generation_specs 增加内容结构版本列

为什么不是复用 ``schema_version``
--------------------------------
``generation_specs.schema_version`` 是**信封**版本（C.3.1，全局 205，所有聚合根
共用）。它说明「信封列怎么解释」，不说明「这份规格的业务字段怎么解释」。把内容
结构版本压进同一个字段，会让同一个列在不同聚合根上承载两种含义；历史上 Worker
正是拿 205 去比内容版本 1，于是**数据库里读出来的每一份规格都被判为版本不支持**。

本迁移新增独立列 ``spec_schema_version``，与领域层的
``GenerationSpec.spec_schema_version`` 一一对应。

为什么用 server_default 而不是「先加可空列再回填再收紧」
----------------------------------------------------
存量行没有这个字段，但它们全部由 v1 规则产出（此前只有 v1），因此 ``1`` 是
**事实上的正确值**，不是占位默认。``server_default='1'`` + ``NOT NULL`` 一次
完成，避免了「加列—回填—改非空」三步之间的中间态（那三步之间任何一次写入都
可能落一行 NULL，之后再收紧还要处理这批脏数据）。

存量摘要为什么不会因此失效
--------------------------
摘要域前缀是 ``afs:generation-spec:v{version}``。v1 展开后与历史常量
``afs:generation-spec:v1`` 逐字节相同，所以存量行的 ``spec_sha256`` 按新代码
重算仍然一致——这一点由 ``verify_content_hashes()`` 在 Worker 执行前复核。

Revision ID: d2c3b4a5f6e7
Revises: a9b0c1d2e3f4
Create Date: 2026-12-05
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d2c3b4a5f6e7"
down_revision: str | Sequence[str] | None = "a9b0c1d2e3f4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SCHEMA = "production_planning"
_SPECS = "generation_specs"
_CHECK = "ck_generation_specs_spec_schema_version_positive"


def upgrade() -> None:
    op.add_column(
        _SPECS,
        sa.Column(
            "spec_schema_version",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        schema=_SCHEMA,
    )
    op.create_check_constraint(
        _CHECK,
        _SPECS,
        "spec_schema_version >= 1",
        schema=_SCHEMA,
    )


def downgrade() -> None:
    op.drop_constraint(_CHECK, _SPECS, schema=_SCHEMA, type_="check")
    op.drop_column(_SPECS, "spec_schema_version", schema=_SCHEMA)
