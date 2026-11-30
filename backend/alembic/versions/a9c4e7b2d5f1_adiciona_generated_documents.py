"""adiciona o registro dos arquivos gerados (generated_documents)

Revision ID: a9c4e7b2d5f1
Revises: f2b8d4e6a1c7
Create Date: 2026-11-30 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a9c4e7b2d5f1'
down_revision: Union[str, None] = 'f2b8d4e6a1c7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "generated_documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=True),
        sa.Column("report_id", sa.Uuid(), nullable=True),
        sa.Column("event", sa.String(length=30), nullable=False),
        sa.Column("format", sa.String(length=10), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("source_path", sa.String(length=500), nullable=False),
        sa.Column("source_hash", sa.String(length=64), nullable=False),
        sa.Column("generator_version", sa.String(length=40), nullable=True),
        sa.Column("hypotheses_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["psychologists.id"]),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
        sa.ForeignKeyConstraint(["report_id"], ["reports.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_generated_documents_owner_id_created_at", "generated_documents", ["owner_id", "created_at"])
    op.create_index("ix_generated_documents_patient_id", "generated_documents", ["patient_id"])
    op.create_index("ix_generated_documents_report_id", "generated_documents", ["report_id"])


def downgrade() -> None:
    # Só a tabela: os arquivos do storage "gerados" ficam onde estão.
    op.drop_index("ix_generated_documents_report_id", table_name="generated_documents")
    op.drop_index("ix_generated_documents_patient_id", table_name="generated_documents")
    op.drop_index("ix_generated_documents_owner_id_created_at", table_name="generated_documents")
    op.drop_table("generated_documents")
