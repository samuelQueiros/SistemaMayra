"""Exportação do laudo em PDF e Word a partir do HTML que o formulário monta no navegador.
A conversão em si está em `services/laudo_documento.py`. O que é entregue fica registrado
(`services/arquivos_gerados.py`)."""

import re
import unicodedata
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_psychologist
from app.api.patients import get_patient_or_404
from app.core.database import get_db
from app.models.patient import Patient
from app.models.psychologist import Psychologist
from app.models.report import Report
from app.services.arquivos_gerados import registrar_arquivo
from app.services.laudo_documento import DocumentoInvalidoError, html_para_docx, html_para_pdf

router = APIRouter(tags=["documents"])

MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# O HTML do laudo carrega fotos e gráficos em base64: pode passar de alguns
# MB, mas não precisa de mais que isso.
_TAMANHO_MAXIMO_HTML = 40_000_000


class DocumentExportRequest(BaseModel):
    """HTML completo do laudo (com imagens em base64), nome sugerido para o arquivo e, quando já existem, o
    laudo e o paciente a que ele pertence (para o registro dos arquivos gerados)."""

    html: str = Field(min_length=1, max_length=_TAMANHO_MAXIMO_HTML)
    file_name: str | None = Field(default=None, max_length=200)
    report_id: UUID | None = None
    patient_id: UUID | None = None


def nome_de_arquivo_seguro(nome: str | None, extensao: str) -> str:
    """Nome de arquivo só com letras, números, `_` e `-`: sem acento, sem barra e sem extensão repetida."""
    base = unicodedata.normalize("NFKD", nome or "laudo").encode("ascii", "ignore").decode("ascii")
    base = re.sub(r"[^A-Za-z0-9_-]+", "_", base).strip("_") or "laudo"
    base = re.sub(r"\.(pdf|docx)$", "", base, flags=re.IGNORECASE)
    return f"{base}.{extensao}"


def resposta_de_arquivo(conteudo: bytes, media_type: str, nome_arquivo: str) -> Response:
    """Resposta de download (`Content-Disposition: attachment`) para PDF ou Word."""
    return Response(
        content=conteudo,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{nome_arquivo}"'},
    )


def _vinculo(data: DocumentExportRequest, db: Session, current: Psychologist) -> dict:
    """Confere que o laudo e o paciente informados são da psicóloga logada (senão 404). Com laudo, vale o
    paciente dele."""
    patient_id = data.patient_id
    if patient_id is not None:
        get_patient_or_404(patient_id, db, current)
    if data.report_id is not None:
        patient_id = (
            db.query(Report.patient_id)
            .join(Patient, Report.patient_id == Patient.id)
            .filter(Report.id == data.report_id, Patient.owner_id == current.id)
            .scalar()
        )
        if patient_id is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Protocolo não encontrado. Ele pode ter sido excluído ou pertencer a outra conta.",
            )
    return {"owner_id": current.id, "patient_id": patient_id, "report_id": data.report_id}


@router.post("/api/documents/pdf")
def export_pdf(
    data: DocumentExportRequest,
    db: Session = Depends(get_db),
    current: Psychologist = Depends(get_current_psychologist),
) -> Response:
    """Converte em PDF o laudo montado pelo formulário (mesmo HTML que é
    salvo no laudo e usado pelo Histórico)."""
    vinculo = _vinculo(data, db, current)
    try:
        pdf = html_para_pdf(data.html)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    registrar_arquivo(db, **vinculo, html=data.html, formato="pdf", evento="baixado", conteudo=pdf)
    return resposta_de_arquivo(pdf, "application/pdf", nome_de_arquivo_seguro(data.file_name, "pdf"))


@router.post("/api/documents/docx")
def export_docx(
    data: DocumentExportRequest,
    db: Session = Depends(get_db),
    current: Psychologist = Depends(get_current_psychologist),
) -> Response:
    """Converte em Word (.docx) editável o laudo montado pelo formulário."""
    vinculo = _vinculo(data, db, current)
    try:
        docx = html_para_docx(data.html)
    except DocumentoInvalidoError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    registrar_arquivo(db, **vinculo, html=data.html, formato="docx", evento="baixado", conteudo=docx)
    return resposta_de_arquivo(docx, MIME_DOCX, nome_de_arquivo_seguro(data.file_name, "docx"))
