"""Arquivos gerados pelo sistema: o que fica registrado, quem vê, como se baixa e quando é apagado."""

import gzip
import logging
import re
from html import unescape
from io import BytesIO
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from docx import Document
from sqlalchemy import create_engine, inspect

import app.api.reports as reports_api
import app.services.arquivos_gerados as arquivos_gerados
import app.services.storage as storage_module
from app.core.config import settings
from app.core.database import Base
from app.core.hipoteses import HIPOTESES, SUBTIPOS, hipoteses_marcadas
from app.core.versao import VERSAO_GERADOR
from app.models.generated_document import GeneratedDocument
from app.models.report import Report
from tests.helpers import registrar_e_logar
from tests.test_reports_edit_log import _criar_relatorio

RAIZ = Path(__file__).resolve().parents[2]
FORMULARIO = RAIZ / "frontend" / "public" / "formulario-novo-paciente.html"
LISTA = "/api/generated-documents"
RESPOSTAS = {"hip_tdah": True, "hip_tdah_6a05_2": True, "hip_tod": False, "hipotesesTexto": ""}
ROTULO_TDAH_COMBINADO = "TDAH combinado (CID-11 6A05.2 / CID-10 F90.0)"


@pytest.fixture(autouse=True)
def storage_temporario(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_module, "_LOCAL_STORAGE_ROOT", tmp_path / "storage_teste")


def _html(texto="Texto do relatório.", versao=VERSAO_GERADOR):
    return (
        f'<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="versao-gerador" content="{versao}">'
        f'<title>Relatório</title></head><body><main class="documento"><p>{texto}</p></main></body></html>'
    )


def _criar_laudo(client, headers, nome="Paciente Teste", respostas=RESPOSTAS):
    paciente = client.post("/api/patients", json={"name": nome, "birth_date": "2020-05-10"}, headers=headers).json()
    modelo = client.post("/api/templates/custom-form-avaliacao", headers=headers).json()
    laudo = client.post(
        f"/api/patients/{paciente['id']}/reports",
        json={"template_id": modelo["id"], "answers": respostas},
        headers=headers,
    ).json()
    return paciente["id"], laudo["id"]


def _salvar(client, headers, laudo_id, html):
    resposta = client.put(f"/api/reports/{laudo_id}/text", json={"generated_text": html}, headers=headers)
    assert resposta.status_code == 200, resposta.text
    return resposta


def _listar(client, headers, **filtros):
    resposta = client.get(LISTA, params=filtros, headers=headers)
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def _gravar_direto(client, laudo_id, html):
    """Simula um laudo salvo antes de existir o registro de arquivos."""
    with client.db_session_factory() as db:
        db.get(Report, UUID(laudo_id)).generated_text = html
        db.commit()


def _arquivos_no_storage():
    pasta = storage_module._LOCAL_STORAGE_ROOT / "gerados"
    return sorted(p for p in pasta.rglob("*") if p.is_file()) if pasta.exists() else []


def _texto_do_word(conteudo: bytes) -> str:
    return "\n".join(p.text for p in Document(BytesIO(conteudo)).paragraphs)


def _baixar(client, headers, registro, formato):
    return client.get(f"{LISTA}/{registro['id']}/{formato}", headers=headers)


# ------------------------------------------------------------ registro


def test_salvar_o_documento_registra_o_html_com_hipoteses_e_versao(client):
    headers = registrar_e_logar(client)
    paciente_id, laudo_id = _criar_laudo(client, headers)

    _salvar(client, headers, laudo_id, _html())

    [registro] = _listar(client, headers)
    assert registro["event"] == "gerado"
    assert registro["format"] == "html"
    assert registro["patient_id"] == paciente_id
    assert registro["patient_name"] == "Paciente Teste"
    assert registro["report_id"] == laudo_id
    assert registro["generator_version"] == VERSAO_GERADOR
    assert registro["hypotheses"] == [ROTULO_TDAH_COMBINADO]
    assert registro["pdf_original"] is False and registro["docx_original"] is False
    assert "generated_text" not in registro
    [arquivo] = _arquivos_no_storage()
    assert gzip.decompress(arquivo.read_bytes()).decode() == _html()


def test_salvar_o_mesmo_documento_de_novo_nao_duplica(client):
    headers = registrar_e_logar(client)
    _, laudo_id = _criar_laudo(client, headers)

    _salvar(client, headers, laudo_id, _html())
    _salvar(client, headers, laudo_id, _html())

    assert len(_listar(client, headers)) == 1
    assert len(_arquivos_no_storage()) == 1


def test_versao_anterior_sem_registro_e_guardada_antes_de_ser_sobrescrita(client):
    headers = registrar_e_logar(client)
    _, laudo_id = _criar_laudo(client, headers)
    _gravar_direto(client, laudo_id, _html("Documento antigo.", versao="2026-01-01"))

    _salvar(client, headers, laudo_id, _html("Documento novo."))

    novo, anterior = _listar(client, headers)
    assert (novo["event"], anterior["event"]) == ("gerado", "versao_anterior")
    assert anterior["generator_version"] == "2026-01-01"
    # As respostas atuais já são as do documento novo: não são atribuídas ao antigo.
    assert anterior["hypotheses"] is None
    antigo = _baixar(client, headers, anterior, "docx")
    assert "Documento antigo." in _texto_do_word(antigo.content)


def test_versao_anterior_ja_registrada_nao_e_repetida(client):
    headers = registrar_e_logar(client)
    _, laudo_id = _criar_laudo(client, headers)

    _salvar(client, headers, laudo_id, _html("Primeiro."))
    _salvar(client, headers, laudo_id, _html("Segundo."))

    assert [r["event"] for r in _listar(client, headers)] == ["gerado", "gerado"]


def test_geracao_de_texto_por_ia_tambem_preserva_o_documento_anterior(client, monkeypatch):
    class Secoes:
        def como_texto(self):
            return "Texto novo da IA."

    monkeypatch.setattr(reports_api, "resolve_ai_credentials", lambda _: ("anthropic", "modelo", "chave"))
    monkeypatch.setattr(reports_api, "generate_report_text", lambda **_: Secoes())
    headers = registrar_e_logar(client)
    _, laudo_id = _criar_laudo(client, headers)
    _gravar_direto(client, laudo_id, _html("Documento antigo."))

    assert client.post(f"/api/reports/{laudo_id}/generate-text", headers=headers).status_code == 200

    [registro] = _listar(client, headers)
    assert registro["event"] == "versao_anterior"


@pytest.mark.parametrize("formato", ["pdf", "docx"])
def test_download_do_historico_guarda_os_bytes_entregues_e_o_html_de_origem(client, formato):
    headers = registrar_e_logar(client)
    _, laudo_id = _criar_laudo(client, headers)
    _gravar_direto(client, laudo_id, _html())

    entregue = client.get(f"/api/reports/{laudo_id}/{formato}", headers=headers)
    assert entregue.status_code == 200, entregue.text
    repetido = client.get(f"/api/reports/{laudo_id}/{formato}", headers=headers)
    assert repetido.status_code == 200

    [registro] = _listar(client, headers)
    assert (registro["event"], registro["format"]) == ("baixado", formato)
    assert registro["hypotheses"] == [ROTULO_TDAH_COMBINADO]
    assert registro[f"{formato}_original"] is True
    original = _baixar(client, headers, registro, formato)
    assert original.status_code == 200
    assert original.content == entregue.content
    assert original.headers["x-arquivo-origem"] == "original"
    origens = [a for a in _arquivos_no_storage() if a.name.endswith(".html.gz")]
    assert [gzip.decompress(a.read_bytes()).decode() for a in origens] == [_html()]


@pytest.mark.parametrize("guardado, pedido", [("pdf", "docx"), ("docx", "pdf")])
def test_o_outro_formato_e_reconvertido_do_html_guardado(client, guardado, pedido):
    headers = registrar_e_logar(client)
    _, laudo_id = _criar_laudo(client, headers)
    _salvar(client, headers, laudo_id, _html("Conteúdo guardado."))
    client.get(f"/api/reports/{laudo_id}/{guardado}", headers=headers)
    registro = next(r for r in _listar(client, headers) if r["format"] == guardado)
    # O documento salvo muda depois: a reconversão usa o que ficou guardado.
    _salvar(client, headers, laudo_id, _html("Conteúdo novo."))

    resposta = _baixar(client, headers, registro, pedido)

    assert resposta.status_code == 200, resposta.text
    assert resposta.headers["x-arquivo-origem"] == "reconvertido"
    assert "reconvertido" in resposta.headers["content-disposition"]
    assert registro[f"{pedido}_original"] is False
    if pedido == "docx":
        assert "Conteúdo guardado." in _texto_do_word(resposta.content)
    else:
        assert resposta.content.startswith(b"%PDF")


def test_um_mesmo_documento_gera_um_registro_por_formato(client):
    headers = registrar_e_logar(client)
    _, laudo_id = _criar_laudo(client, headers)
    _salvar(client, headers, laudo_id, _html())
    # As respostas mudam sem o documento ser refeito: o registro do download mantém as hipóteses dele.
    client.put(f"/api/reports/{laudo_id}/answers", json={"answers": {"hip_tod": True}}, headers=headers)
    client.get(f"/api/reports/{laudo_id}/pdf", headers=headers)
    client.get(f"/api/reports/{laudo_id}/docx", headers=headers)

    registros = _listar(client, headers)

    assert sorted(r["format"] for r in registros) == ["docx", "html", "pdf"]
    assert all(r["hypotheses"] == [ROTULO_TDAH_COMBINADO] for r in registros)
    assert len([a for a in _arquivos_no_storage() if a.name.endswith(".html.gz")]) == 1


@pytest.mark.parametrize("formato", ["pdf", "docx"])
def test_exportacao_do_formulario_guarda_os_bytes_entregues(client, formato):
    headers = registrar_e_logar(client)
    paciente_id, laudo_id = _criar_laudo(client, headers)
    corpo = {"html": _html(), "report_id": laudo_id, "patient_id": paciente_id}

    entregue = client.post(f"/api/documents/{formato}", json=corpo, headers=headers)
    assert entregue.status_code == 200, entregue.text
    client.post(f"/api/documents/{formato}", json=corpo, headers=headers)

    [registro] = _listar(client, headers, patient_id=paciente_id)
    assert (registro["event"], registro["format"], registro["report_id"]) == ("baixado", formato, laudo_id)
    assert registro["hypotheses"] == [ROTULO_TDAH_COMBINADO]
    assert _baixar(client, headers, registro, formato).content == entregue.content


def test_exportacao_sem_laudo_ou_sem_paciente_tambem_e_registrada(client):
    headers = registrar_e_logar(client)
    paciente_id, laudo_id = _criar_laudo(client, headers)

    for corpo in (
        {"html": _html("Só o laudo."), "report_id": laudo_id},
        {"html": _html("Só o paciente."), "patient_id": paciente_id},
        {"html": _html("Sem vínculo.")},
    ):
        assert client.post("/api/documents/docx", json=corpo, headers=headers).status_code == 200

    sem_vinculo, so_paciente, so_laudo = _listar(client, headers)
    assert (so_laudo["patient_id"], so_laudo["report_id"]) == (paciente_id, laudo_id)
    assert (so_paciente["patient_id"], so_paciente["report_id"], so_paciente["hypotheses"]) == (paciente_id, None, None)
    assert (sem_vinculo["patient_id"], sem_vinculo["patient_name"], sem_vinculo["report_id"]) == (None, None, None)


@pytest.mark.parametrize("formato", ["pdf", "docx"])
def test_exportacao_com_laudo_ou_paciente_de_outra_conta_responde_404(client, formato):
    dona = registrar_e_logar(client)
    paciente_id, laudo_id = _criar_laudo(client, dona)
    outra = registrar_e_logar(client, email="outra@example.com")

    for vinculo in ({"report_id": laudo_id}, {"patient_id": paciente_id}):
        resposta = client.post(f"/api/documents/{formato}", json={"html": _html(), **vinculo}, headers=outra)
        assert resposta.status_code == 404, resposta.text

    assert _listar(client, dona) == [] and _listar(client, outra) == []
    assert _arquivos_no_storage() == []


def test_download_do_modelo_antigo_guarda_o_pdf_entregue(client):
    headers = registrar_e_logar(client)
    laudo_id = _criar_relatorio(client, headers)

    entregue = client.get(f"/api/reports/{laudo_id}/pdf", headers=headers)
    assert entregue.status_code == 200, entregue.text

    [registro] = _listar(client, headers)
    assert registro["format"] == "pdf" and registro["hypotheses"] is None
    assert _baixar(client, headers, registro, "pdf").content == entregue.content
    word = _baixar(client, headers, registro, "docx")
    assert word.status_code == 400 and "Word" in word.json()["detail"]


# ------------------------------------------------------------ listagem e acesso


def test_outra_psicologa_nao_ve_nem_baixa(client):
    dona = registrar_e_logar(client)
    paciente_id, laudo_id = _criar_laudo(client, dona)
    _salvar(client, dona, laudo_id, _html())
    [registro] = _listar(client, dona)
    outra = registrar_e_logar(client, email="outra@example.com")

    assert _listar(client, outra) == []
    assert _listar(client, outra, patient_id=paciente_id) == []
    for formato in ("pdf", "docx"):
        assert _baixar(client, outra, registro, formato).status_code == 404
    assert client.get(LISTA).status_code == 401
    assert client.get(f"{LISTA}/{registro['id']}/pdf").status_code == 401


def test_lista_os_mais_recentes_primeiro_filtra_por_paciente_e_respeita_o_limite(client, monkeypatch):
    headers = registrar_e_logar(client)
    primeiro_paciente, primeiro_laudo = _criar_laudo(client, headers, nome="Paciente Um")
    _, segundo_laudo = _criar_laudo(client, headers, nome="Paciente Dois")
    _salvar(client, headers, primeiro_laudo, _html("Um."))
    _salvar(client, headers, segundo_laudo, _html("Dois."))

    assert [r["patient_name"] for r in _listar(client, headers)] == ["Paciente Dois", "Paciente Um"]
    assert [r["patient_name"] for r in _listar(client, headers, patient_id=primeiro_paciente)] == ["Paciente Um"]
    monkeypatch.setattr(reports_api, "LIMITE_DE_LOGS", 1)
    assert [r["patient_name"] for r in _listar(client, headers)] == ["Paciente Dois"]


def test_laudo_antigo_sem_registro_aparece_como_versao_atual_salva(client):
    headers = registrar_e_logar(client)
    paciente_id, laudo_id = _criar_laudo(client, headers)
    _criar_laudo(client, headers, nome="Sem Documento")
    _gravar_direto(client, laudo_id, _html(versao="2026-01-01"))

    [item] = _listar(client, headers)

    assert item["event"] == "versao_atual"
    assert (item["report_id"], item["patient_id"], item["format"]) == (laudo_id, paciente_id, None)
    assert item["generator_version"] == "2026-01-01"
    assert item["hypotheses"] is None
    assert item["pdf_original"] is False and item["docx_original"] is False
    outra = registrar_e_logar(client, email="outra@example.com")
    assert _listar(client, outra) == []
    # Depois do primeiro download pelo endpoint do laudo, passa a ser um registro comum.
    assert client.get(f"/api/reports/{laudo_id}/docx", headers=headers).status_code == 200
    assert [r["event"] for r in _listar(client, headers)] == ["baixado"]


def test_original_que_sumiu_do_storage_nao_e_trocado_por_reconversao(client):
    headers = registrar_e_logar(client)
    _, laudo_id = _criar_laudo(client, headers)
    _gravar_direto(client, laudo_id, _html())
    client.get(f"/api/reports/{laudo_id}/docx", headers=headers)
    [registro] = _listar(client, headers)
    for arquivo in _arquivos_no_storage():
        arquivo.unlink()

    for formato in ("docx", "pdf"):
        resposta = _baixar(client, headers, registro, formato)
        assert resposta.status_code == 404 and "arquivo" in resposta.json()["detail"].lower()


# ------------------------------------------------------------ falhas


class _StorageCheio(storage_module.LocalDiskStorage):
    def __init__(self, base, so_extensao=""):
        super().__init__(base)
        self.so_extensao = so_extensao

    def save(self, key, content):
        if key.endswith(self.so_extensao):
            raise OSError(28, "Sem espaço em disco: Paciente Teste")
        super().save(key, content)


def test_falha_do_storage_nao_impede_salvar_nem_baixar(client, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(arquivos_gerados, "get_generated_storage", lambda: _StorageCheio(tmp_path / "cheio"))
    headers = registrar_e_logar(client)
    paciente_id, laudo_id = _criar_laudo(client, headers)
    _gravar_direto(client, laudo_id, _html("Antigo."))

    with caplog.at_level(logging.ERROR, logger=arquivos_gerados.__name__):
        _salvar(client, headers, laudo_id, _html("Novo."))
        for formato in ("pdf", "docx"):
            assert client.get(f"/api/reports/{laudo_id}/{formato}", headers=headers).status_code == 200
            corpo = {"html": _html(), "report_id": laudo_id, "patient_id": paciente_id}
            assert client.post(f"/api/documents/{formato}", json=corpo, headers=headers).status_code == 200

    assert client.get(f"/api/reports/{laudo_id}", headers=headers).json()["generated_text"] == _html("Novo.")
    assert [r["event"] for r in _listar(client, headers)] == ["versao_atual"]
    mensagens = [r.getMessage() for r in caplog.records if r.name == arquivos_gerados.__name__]
    assert mensagens and all("OSError" in m for m in mensagens)
    assert not any("Paciente" in m or laudo_id in m or paciente_id in m for m in mensagens)


def test_falha_no_meio_do_registro_nao_deixa_arquivo_solto(client, tmp_path, monkeypatch):
    monkeypatch.setattr(
        arquivos_gerados, "get_generated_storage", lambda: _StorageCheio(tmp_path / "cheio", so_extensao=".docx")
    )
    headers = registrar_e_logar(client)
    resposta = client.post("/api/documents/docx", json={"html": _html()}, headers=headers)

    assert resposta.status_code == 200
    assert _listar(client, headers) == []
    assert [p for p in (tmp_path / "cheio").rglob("*") if p.is_file()] == []


# ------------------------------------------------------------ exclusão


def test_excluir_o_paciente_apaga_registros_e_arquivos_so_dele(client):
    headers = registrar_e_logar(client)
    paciente_id, laudo_id = _criar_laudo(client, headers, nome="Paciente Um")
    outro_paciente, outro_laudo = _criar_laudo(client, headers, nome="Paciente Dois")
    # Baixado antes de o laudo existir (sem vínculo), com o mesmo conteúdo salvo depois.
    client.post("/api/documents/docx", json={"html": _html("Um.")}, headers=headers)
    _salvar(client, headers, laudo_id, _html("Um."))
    client.get(f"/api/reports/{laudo_id}/pdf", headers=headers)
    client.post("/api/documents/docx", json={"html": _html("Só paciente."), "patient_id": paciente_id}, headers=headers)
    _salvar(client, headers, outro_laudo, _html("Dois."))
    client.get(f"/api/reports/{outro_laudo}/docx", headers=headers)
    do_outro = [a for a in _arquivos_no_storage() if outro_paciente in str(a)]
    assert len(do_outro) == 2 and len(_arquivos_no_storage()) > 2

    resposta = client.delete(f"/api/patients/{paciente_id}?confirmar_historico=true", headers=headers)

    assert resposta.status_code == 204, resposta.text
    assert _arquivos_no_storage() == do_outro
    with client.db_session_factory() as db:
        assert {r.patient_id for r in db.query(GeneratedDocument).all()} == {UUID(outro_paciente)}


def test_excluir_nao_apaga_arquivo_usado_por_outro_registro(client):
    headers = registrar_e_logar(client)
    paciente_id, laudo_id = _criar_laudo(client, headers)
    outro_paciente, _ = _criar_laudo(client, headers, nome="Paciente Dois")
    _salvar(client, headers, laudo_id, _html())
    [arquivo] = _arquivos_no_storage()
    chave = arquivo.relative_to(storage_module._LOCAL_STORAGE_ROOT / "gerados").as_posix()
    with client.db_session_factory() as db:
        dono = db.query(GeneratedDocument).one().owner_id
        db.add(
            GeneratedDocument(
                owner_id=dono,
                patient_id=UUID(outro_paciente),
                event="gerado",
                format="html",
                file_path=chave,
                source_path=chave,
                source_hash="x" * 64,
            )
        )
        db.commit()

    resposta = client.delete(f"/api/patients/{paciente_id}?confirmar_historico=true", headers=headers)

    assert resposta.status_code == 204, resposta.text
    assert arquivo.exists()


# ------------------------------------------------------------ hipóteses


def test_rotulos_das_hipoteses_sao_os_do_formulario():
    formulario = FORMULARIO.read_text(encoding="utf-8")
    caixas = re.findall(r'<input type="checkbox" class="hipotese"[^>]*? id="(hip_\w+)" value="([^"]+)"', formulario)
    subtipos = re.findall(
        r'<input type="checkbox" class="hipotese-sub" data-pai="(hip_\w+)" id="(hip_\w+)" value="([^"]+)"', formulario
    )

    assert list(HIPOTESES.items()) == [(i, unescape(v)) for i, v in caixas]
    assert [(pai, i, r) for pai, itens in SUBTIPOS.items() for i, r in itens.items()] == [
        (pai, i, unescape(v)) for pai, i, v in subtipos
    ]


def test_hipoteses_marcadas_seguem_a_regra_do_relatorio():
    assert hipoteses_marcadas(RESPOSTAS) == [ROTULO_TDAH_COMBINADO]
    assert hipoteses_marcadas({"hip_tod": True, "hip_tdah": True}) == [HIPOTESES["hip_tdah"], HIPOTESES["hip_tod"]]
    # Texto livre substitui as caixas marcadas.
    assert hipoteses_marcadas({"hip_tdah": True, "hipotesesTexto": " Primeira \n\n Segunda "}) == [
        "Primeira",
        "Segunda",
    ]
    # Subtipo sem a hipótese principal não conta; caixas antigas viram "não especificada".
    assert hipoteses_marcadas({"hip_tdah_6a05_2": True}) == []
    assert hipoteses_marcadas({"hip_di": True}) == [HIPOTESES["hip_di_6a00_z"]]
    assert hipoteses_marcadas(None) == []


# ------------------------------------------------------------ migration


def test_migration_sobe_desce_e_bate_com_o_modelo(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'migracao.db'}"
    monkeypatch.setattr(settings, "database_url", url)
    # Sem o alembic.ini, o env.py não reconfigura o logging do processo de testes.
    config = Config()
    config.set_main_option("script_location", str(RAIZ / "backend" / "alembic"))
    engine = create_engine(url)

    command.upgrade(config, "head")
    assert "generated_documents" in inspect(engine).get_table_names()
    with engine.connect() as conexao:
        diferencas = compare_metadata(MigrationContext.configure(conexao), Base.metadata)
    assert not [d for d in diferencas if "generated_documents" in str(d)]

    command.downgrade(config, "f2b8d4e6a1c7")
    assert "generated_documents" not in inspect(engine).get_table_names()
    command.upgrade(config, "head")
    assert "generated_documents" in inspect(engine).get_table_names()
    engine.dispose()
