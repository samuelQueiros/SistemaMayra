"""Formato da listagem dos arquivos gerados (página "Registro de atividades")."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class ArquivoGeradoOut(BaseModel):
    """Um item da lista. `event` = `versao_atual` é um laudo antigo com documento salvo e ainda sem registro:
    `id` é o do laudo e o download é pelos endpoints do laudo."""

    id: UUID
    created_at: datetime
    patient_id: UUID | None
    patient_name: str | None
    report_id: UUID | None
    event: str  # gerado | baixado | versao_anterior | versao_atual
    format: str | None  # html | pdf | docx
    hypotheses: list[str] | None
    generator_version: str | None
    # True: o download nesse formato devolve o arquivo entregue; False: é convertido na hora.
    pdf_original: bool
    docx_original: bool
