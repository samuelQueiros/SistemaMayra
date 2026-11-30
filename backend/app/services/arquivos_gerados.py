"""Registro dos arquivos que o sistema gerou (tabela `generated_documents`, storage "gerados").

Registrar nunca atrapalha o que a psicóloga está fazendo: usa uma sessão própria do banco, e qualquer falha
(disco cheio, S3 fora do ar...) só vira uma linha no log da aplicação, sem dados de paciente."""

import gzip
import hashlib
import logging
import re
import uuid
from uuid import UUID

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.hipoteses import hipoteses_marcadas
from app.models.generated_document import GeneratedDocument
from app.models.report import Report
from app.models.report_template import ReportTemplate
from app.services.storage import get_generated_storage

logger = logging.getLogger(__name__)

_META_DA_VERSAO = re.compile(r'<meta name="versao-gerador" content="([^"]{1,40})"')


def versao_do_gerador(inicio_do_html: str | None) -> str | None:
    """Versão gravada na meta do documento (fica no começo do `<head>`)."""
    achado = _META_DA_VERSAO.search((inicio_do_html or "")[:2000])
    return achado.group(1) if achado else None


def registrar_arquivo(
    db: Session,
    *,
    owner_id: UUID,
    html: str,
    formato: str,
    evento: str,
    patient_id: UUID | None = None,
    report_id: UUID | None = None,
    conteudo: bytes | None = None,
) -> None:
    """Guarda o HTML de origem e, para PDF e Word, os bytes entregues. O mesmo laudo, formato e HTML de
    origem gera um registro só (os bytes de um PDF ou Word podem mudar a cada conversão)."""
    try:
        with Session(bind=db.get_bind()) as sessao:
            _registrar(sessao, owner_id, html, formato, evento, patient_id, report_id, conteudo)
    except Exception as exc:  # noqa: BLE001 - registrar nunca impede salvar nem baixar
        # Só o tipo do erro: a mensagem completa pode trazer dados do laudo (parâmetros do SQL, caminhos).
        logger.error("Falha ao registrar arquivo gerado (%s, %s): %s", evento, formato, type(exc).__name__)


def registrar_versao_anterior(db: Session, *, owner_id: UUID, report_id: UUID, novo_html: str | None = None) -> None:
    """Antes de sobrescrever o documento do laudo, guarda o que está salvo (se ainda não estiver)."""
    try:
        with Session(bind=db.get_bind()) as sessao:
            patient_id, anterior = (
                sessao.query(Report.patient_id, Report.generated_text).filter(Report.id == report_id).one()
            )
            if anterior and anterior != novo_html:
                _registrar(sessao, owner_id, anterior, "html", "versao_anterior", patient_id, report_id, None)
    except Exception as exc:  # noqa: BLE001
        logger.error("Falha ao registrar a versão anterior de um documento: %s", type(exc).__name__)


def _registrar(sessao, owner_id, html, formato, evento, patient_id, report_id, conteudo) -> None:
    origem = html.encode("utf-8")
    resumo = hashlib.sha256(origem).hexdigest()
    # `== None` no SQLAlchemy vira IS NULL.
    iguais = (
        sessao.query(GeneratedDocument.format, GeneratedDocument.hypotheses_json)
        .filter(
            GeneratedDocument.owner_id == owner_id,
            GeneratedDocument.report_id == report_id,
            GeneratedDocument.patient_id == patient_id,
            GeneratedDocument.source_hash == resumo,
        )
        .all()
    )
    if any(existente.format == formato for existente in iguais):
        return

    if iguais:
        # Mesmo documento: valem as hipóteses de quando ele foi registrado, não as respostas de agora.
        hipoteses = next((e.hypotheses_json for e in iguais if e.hypotheses_json is not None), None)
    elif report_id is not None and evento != "versao_anterior":
        # Na versão anterior as respostas já podem ser as do documento novo: melhor não registrar.
        hipoteses = _hipoteses_do_laudo(sessao, report_id)
    else:
        hipoteses = None

    pasta = f"{owner_id}/{patient_id or 'sem-paciente'}"
    registro_id = uuid.uuid4()
    caminho_origem = f"{pasta}/{resumo}.html.gz"
    caminho = caminho_origem if formato == "html" else f"{pasta}/{registro_id}.{formato}"
    storage = get_generated_storage()
    try:
        if not storage.exists(caminho_origem):
            storage.save(caminho_origem, gzip.compress(origem, compresslevel=6))
        if formato != "html":
            storage.save(caminho, conteudo)
        sessao.add(
            GeneratedDocument(
                id=registro_id,
                owner_id=owner_id,
                patient_id=patient_id,
                report_id=report_id,
                event=evento,
                format=formato,
                file_path=caminho,
                source_path=caminho_origem,
                source_hash=resumo,
                generator_version=versao_do_gerador(html),
                hypotheses_json=hipoteses,
            )
        )
        sessao.commit()
    except Exception:
        # Arquivo sem registro ficaria para sempre (a exclusão do paciente não o acharia).
        sessao.rollback()
        for chave in caminhos_sem_registro(sessao, {caminho, caminho_origem}):
            storage.delete(chave)
        raise


def _hipoteses_do_laudo(sessao: Session, report_id: UUID) -> list[str] | None:
    """Só o protocolo padrão tem as caixas `hip_*`; nos outros modelos, nada a registrar."""
    respostas, esquema = (
        sessao.query(Report.answers_json, ReportTemplate.schema_json)
        .join(ReportTemplate, Report.template_id == ReportTemplate.id)
        .filter(Report.id == report_id)
        .one()
    )
    if (esquema or {}).get("rule_type") != "custom_form":
        return None
    return hipoteses_marcadas(respostas)


def caminhos_sem_registro(db: Session, caminhos: set[str]) -> set[str]:
    """Dos caminhos dados, os que nenhum registro usa mais (podem ser apagados do storage)."""
    if not caminhos:
        return set()
    usados = (
        db.query(GeneratedDocument.file_path, GeneratedDocument.source_path)
        .filter(or_(GeneratedDocument.file_path.in_(caminhos), GeneratedDocument.source_path.in_(caminhos)))
        .all()
    )
    return caminhos - {chave for linha in usados for chave in linha}


def apagar_registros_do_paciente(db: Session, *, owner_id: UUID, patient_id: UUID, report_ids: list[UUID]) -> set[str]:
    """Apaga os registros do paciente (sem commit) e devolve os arquivos que ficaram sem uso. Inclui os
    registros sem vínculo (baixados antes de o paciente ser salvo) cujo documento é igual a um do paciente."""
    registros = (
        db.query(GeneratedDocument)
        .filter(or_(GeneratedDocument.patient_id == patient_id, GeneratedDocument.report_id.in_(report_ids)))
        .all()
    )
    if registros:
        registros += (
            db.query(GeneratedDocument)
            .filter(
                GeneratedDocument.owner_id == owner_id,
                GeneratedDocument.patient_id.is_(None),
                GeneratedDocument.source_hash.in_({r.source_hash for r in registros}),
            )
            .all()
        )
    caminhos = {chave for r in registros for chave in (r.file_path, r.source_path)}
    for registro in registros:
        db.delete(registro)
    db.flush()
    return caminhos_sem_registro(db, caminhos)
