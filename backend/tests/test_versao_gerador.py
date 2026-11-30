"""Versão do gerador do relatório: o documento salvo leva a marca e o Histórico aponta os antigos."""

import re
from pathlib import Path

from pypdf import PdfReader

from app.core.versao import VERSAO_GERADOR
from app.services.laudo_documento import html_para_docx, html_para_pdf
from tests.test_reports_edit_log import _criar_relatorio
from tests.helpers import registrar_e_logar

FORMULARIO = Path(__file__).resolve().parents[2] / "frontend" / "public" / "formulario-novo-paciente.html"


def _documento(versao: str | None) -> str:
    meta = f'<meta name="versao-gerador" content="{versao}">' if versao else ""
    return (
        f'<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">{meta}<title>Relatório - Paciente Teste</title>'
        '</head><body><main class="documento"><p>Texto do relatório.</p></main></body></html>'
    )


def test_health_informa_a_versao_do_gerador(client):
    assert client.get("/api/health").json() == {"status": "ok", "versao_gerador": VERSAO_GERADOR}


def test_formulario_e_backend_tem_a_mesma_versao():
    achado = re.search(r'const VERSAO_GERADOR="([^"]+)";', FORMULARIO.read_text(encoding="utf-8"))
    assert achado and achado.group(1) == VERSAO_GERADOR


def test_historico_marca_documento_de_versao_anterior(client):
    headers = registrar_e_logar(client)
    report_id = _criar_relatorio(client, headers)
    patient_id = client.get(f"/api/reports/{report_id}", headers=headers).json()["patient_id"]

    def listado():
        resumo = client.get(f"/api/patients/{patient_id}/reports", headers=headers).json()[0]
        assert "generated_text" not in resumo
        return resumo["documento_desatualizado"]

    assert listado() is False  # ainda sem documento salvo
    for versao, desatualizado in [(None, True), ("2026-01-01", True), (VERSAO_GERADOR, False)]:
        salvo = client.put(
            f"/api/reports/{report_id}/text", json={"generated_text": _documento(versao)}, headers=headers
        )
        assert salvo.status_code == 200
        assert salvo.json()["documento_desatualizado"] is desatualizado
        assert listado() is desatualizado
        assert (
            client.get(f"/api/reports/{report_id}/resumo", headers=headers).json()["documento_desatualizado"]
            is desatualizado
        )


def test_a_marca_de_versao_nao_aparece_no_pdf_nem_no_word():
    from io import BytesIO

    from docx import Document

    html = _documento(VERSAO_GERADOR)
    pdf = "".join(p.extract_text() for p in PdfReader(BytesIO(html_para_pdf(html))).pages)
    word = "\n".join(p.text for p in Document(BytesIO(html_para_docx(html))).paragraphs)
    for texto in (pdf, word):
        assert "Texto do relatório." in texto
        assert VERSAO_GERADOR not in texto
