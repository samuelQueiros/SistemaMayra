"""Tabela `generated_documents`: os arquivos que o sistema gerou (o documento salvo e os PDFs e Words entregues),
como prova do que ele produziu. O conteúdo fica no storage "gerados"; aqui só os dados do registro."""

import uuid

from sqlalchemy import ForeignKey, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import CreatedAtMixin, UUIDPrimaryKeyMixin


class GeneratedDocument(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Um arquivo gerado. Nunca é sobrescrito; só some com a exclusão definitiva do paciente."""

    __tablename__ = "generated_documents"
    __table_args__ = (Index("ix_generated_documents_owner_id_created_at", "owner_id", "created_at"),)

    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("psychologists.id"))
    patient_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("patients.id"), index=True, default=None)
    report_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("reports.id"), index=True, default=None)
    # gerado | baixado | versao_anterior
    event: Mapped[str] = mapped_column(String(30))
    # html | pdf | docx
    format: Mapped[str] = mapped_column(String(10))
    # Chaves lógicas no storage "gerados": o arquivo do registro e o HTML de origem comprimido (no registro
    # de formato html são a mesma). Mais de um registro pode apontar para o mesmo HTML.
    file_path: Mapped[str] = mapped_column(String(500))
    source_path: Mapped[str] = mapped_column(String(500))
    source_hash: Mapped[str] = mapped_column(String(64))
    generator_version: Mapped[str | None] = mapped_column(String(40), default=None)
    # Rótulos das hipóteses marcadas no momento do registro; nulo = não registradas.
    hypotheses_json: Mapped[list | None] = mapped_column(JSON(none_as_null=True), default=None)
