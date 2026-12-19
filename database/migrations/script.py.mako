"""<DOLLAR>{message}.

Revision ID: <DOLLAR>{up_revision}
Revises: <DOLLAR>{down_revision | comma,n}
Create Date: <DOLLAR>{create_date}
"""

from alembic import op
import sqlalchemy as sa
<DOLLAR>{imports if imports else ""}

revision = <DOLLAR>{repr(up_revision)}
down_revision = <DOLLAR>{repr(down_revision)}
branch_labels = <DOLLAR>{repr(branch_labels)}
depends_on = <DOLLAR>{repr(depends_on)}


def upgrade() -> None:
    <DOLLAR>{upgrades if upgrades else "pass"}


def downgrade() -> None:
    <DOLLAR>{downgrades if downgrades else "pass"}
