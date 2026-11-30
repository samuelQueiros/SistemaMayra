"""Arquivos gerados pelo sistema: listagem e download (página "Registro de atividades"). O registro em si é
feito em `services/arquivos_gerados.py`, a partir das rotas que salvam e baixam documentos."""

import gzip
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import exists
from sqlalchemy.orm import Session

from app.api import reports
from app.api.deps import get_current_psychologist
from app.api.documents import MIME_DOCX, nome_de_arquivo_seguro, resposta_de_arquivo
from app.core.database import get_db
from app.models.generated_document import GeneratedDocument
from app.models.patient import Patient
from app.models.psychologist import Psychologist
from app.models.report import Report
from app.models.report_template import ReportTemplate
from app.schemas.generated_document import ArquivoGeradoOut
from app.services.arquivos_gerados import versao_do_gerador
from app.services.laudo_documento import DocumentoInvalidoError, html_para_docx, html_para_pdf
from app.services.pdf_do_laudo import RULE_TYPES_COM_HTML_PRONTO
from app.services.storage import get_generated_storage

router = APIRouter(tags=["generated-documents"])

_MIMES = {"pdf": "application/pdf", "docx": MIME_DOCX}


@router.get("/api/generated-documents", response_model=list[ArquivoGeradoOut])
def list_generated_documents(
    patient_id: UUID | None = None,
    db: Session = Depends(get_db),
    current: Psychologist = Depends(get_current_psychologist),
) -> list[ArquivoGeradoOut]:
    """Arquivos gerados da psicóloga, mais recentes primeiro, com filtro opcional por paciente. Inclui os
    laudos antigos que têm documento salvo e nenhum registro ("versão atual salva"). Não lê conteúdo."""
    limite = reports.LIMITE_DE_LOGS
    consulta = (
        db.query(GeneratedDocument, Patient.name)
        .outerjoin(Patient, GeneratedDocument.patient_id == Patient.id)
        .filter(GeneratedDocument.owner_id == current.id)
    )
    if patient_id is not None:
        consulta = consulta.filter(GeneratedDocument.patient_id == patient_id)
    itens = [
        ArquivoGeradoOut(
            id=registro.id,
            created_at=registro.created_at,
            patient_id=registro.patient_id,
            patient_name=nome,
            report_id=registro.report_id,
            event=registro.event,
            format=registro.format,
            hypotheses=registro.hypotheses_json,
            generator_version=registro.generator_version,
            pdf_original=registro.format == "pdf",
            docx_original=registro.format == "docx",
        )
        for registro, nome in consulta.order_by(GeneratedDocument.created_at.desc()).limit(limite).all()
    ]
    itens += _laudos_sem_registro(db, current, patient_id, limite)
    itens.sort(key=lambda item: item.created_at, reverse=True)
    return itens[:limite]


def _laudos_sem_registro(
    db: Session, current: Psychologist, patient_id: UUID | None, limite: int
) -> list[ArquivoGeradoOut]:
    modelos = [
        modelo_id
        for modelo_id, esquema in db.query(ReportTemplate.id, ReportTemplate.schema_json).filter(
            ReportTemplate.owner_id == current.id
        )
        if (esquema or {}).get("rule_type") in RULE_TYPES_COM_HTML_PRONTO
    ]
    # Só o começo do documento (versão do gerador): sem o HTML inteiro nem as respostas.
    consulta = (
        db.query(Report.id, Report.created_at, Report.inicio_do_documento, Patient.id, Patient.name)
        .join(Patient, Report.patient_id == Patient.id)
        .filter(
            Patient.owner_id == current.id,
            Report.template_id.in_(modelos),
            Report.generated_text.is_not(None),
            Report.generated_text != "",
            ~exists().where(GeneratedDocument.report_id == Report.id),
        )
    )
    if patient_id is not None:
        consulta = consulta.filter(Patient.id == patient_id)
    return [
        ArquivoGeradoOut(
            id=laudo_id,
            created_at=criado_em,
            patient_id=paciente_id,
            patient_name=nome,
            report_id=laudo_id,
            event="versao_atual",
            format=None,
            hypotheses=None,
            generator_version=versao_do_gerador(inicio),
            pdf_original=False,
            docx_original=False,
        )
        for laudo_id, criado_em, inicio, paciente_id, nome in consulta.order_by(Report.created_at.desc())
        .limit(limite)
        .all()
    ]


def _arquivo_nao_encontrado() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="O arquivo deste registro não foi encontrado no armazenamento. Avise o suporte técnico.",
    )


@router.get("/api/generated-documents/{record_id}/{formato}")
def download_generated_document(
    record_id: UUID,
    formato: Literal["pdf", "docx"],
    db: Session = Depends(get_db),
    current: Psychologist = Depends(get_current_psychologist),
) -> Response:
    """No formato guardado, devolve o arquivo original, byte a byte. No outro (ou num registro de documento
    salvo), converte agora a partir do HTML guardado; o cabeçalho `X-Arquivo-Origem` e o nome dizem qual foi."""
    registro = db.get(GeneratedDocument, record_id)
    if registro is None or registro.owner_id != current.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registro não encontrado")
    original = registro.format == formato
    chave = registro.file_path if original else registro.source_path
    storage = get_generated_storage()
    if not storage.exists(chave):
        raise _arquivo_nao_encontrado()
    conteudo = storage.read(chave)
    if not original:
        html = gzip.decompress(conteudo).decode("utf-8")
        try:
            conteudo = html_para_pdf(html) if formato == "pdf" else html_para_docx(html)
        except DocumentoInvalidoError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Este registro está num formato antigo e não pode ser convertido em Word. Baixe o PDF.",
            ) from exc
    paciente = db.get(Patient, registro.patient_id) if registro.patient_id else None
    sufixo = "" if original else "_reconvertido"
    nome = f"laudo_{paciente.name if paciente else 'sem_paciente'}_{registro.created_at:%Y-%m-%d}{sufixo}"
    resposta = resposta_de_arquivo(conteudo, _MIMES[formato], nome_de_arquivo_seguro(nome, formato))
    resposta.headers["X-Arquivo-Origem"] = "original" if original else "reconvertido"
    return resposta
