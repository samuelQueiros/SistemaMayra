"""Regra da cliente: tabela não se parte entre páginas, e o título vai junto com ela.

O teste monta os blocos do relatório (título → tabela → gráfico) com o CSS real do formulário e os empurra por
várias posições da página. No PDF, confere pelas caixas do WeasyPrint em que página cada parte caiu.
"""

import base64
import io
import re
from pathlib import Path

import pytest
from docx import Document
from PIL import Image
from weasyprint import HTML

from app.services.laudo_documento import html_para_docx, no_modelo_atual

FORMULARIO = Path(__file__).parents[2] / "frontend" / "public" / "formulario-novo-paciente.html"
CSS = re.search(r"const CSS_LAUDO = `(.*?)`;", FORMULARIO.read_text(encoding="utf-8"), re.S).group(1)
# Como estava nos laudos salvos antes da regra.
CSS_ANTIGO = (
    CSS.replace("table.tabela{break-inside:avoid;page-break-inside:avoid}\n", "")
    .replace("table+.grafico{break-before:auto;page-break-before:auto}\n", "")
    .replace(
        "p.titulo-tabela{margin:5mm 0 1mm;font-size:10.5pt;break-after:avoid;page-break-after:avoid}",
        "p.titulo-tabela{margin:5mm 0 1mm;font-size:10.5pt}",
    )
)


def _png(largura: int, altura: int) -> str:
    saida = io.BytesIO()
    Image.new("RGB", (largura, altura), "white").save(saida, "PNG")
    return "data:image/png;base64," + base64.b64encode(saida.getvalue()).decode()


def _tabela(nome: str, linhas: int, linhas_por_celula: int) -> str:
    celula = "<br>".join(["texto da célula"] * linhas_por_celula)
    corpo = "".join(f"<tr><td>Item {i}</td><td>{celula}</td></tr>" for i in range(linhas))
    return (
        f'<table class="tabela dupla compacta" id="{nome}" data-larguras="55,115">'
        f"<thead><tr><th>Habilidade</th><th>Observação</th></tr></thead>{corpo}</table>"
    )


def _documento(linhas_antes: int, css: str = CSS) -> str:
    grafico = f'<div class="grafico"><img src="{_png(1000, 640)}" data-mm="160" style="width:160mm"></div>'
    return (
        f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{css}</style></head><body><main class="documento">'
        + "<p>Linha de enchimento.</p>" * linhas_antes
        # Habilidades: título em parágrafo, tabela de 11 linhas e gráfico.
        + '<p class="centro titulo-tabela" id="t-habilidades">HABILIDADES MOTORAS</p>'
        + _tabela("habilidades", 11, 1)
        + grafico
        # Funções executivas: título h3, 6 linhas altas e gráfico.
        + '<h3 class="area" id="t-funcoes">Quadro – Aplicação das Funções Executivas</h3>'
        + _tabela("funcoes", 6, 7)
        + grafico
        + "</main></body></html>"
    )


def _paginas_de_cada_id(html: str) -> dict[str, set[int]]:
    paginas: dict[str, set[int]] = {}
    for numero, pagina in enumerate(HTML(string=no_modelo_atual(html)).render().pages):
        for caixa in pagina._page_box.descendants():
            elemento = getattr(caixa, "element", None)
            identificador = elemento.get("id") if elemento is not None else None
            if identificador:
                paginas.setdefault(identificador, set()).add(numero)
    return paginas


@pytest.mark.parametrize("css", [CSS, CSS_ANTIGO], ids=["laudo-novo", "laudo-ja-salvo"])
@pytest.mark.parametrize("linhas_antes", range(0, 44, 2))
def test_tabela_inteira_na_mesma_pagina_e_junto_do_titulo(linhas_antes, css):
    paginas = _paginas_de_cada_id(_documento(linhas_antes, css))
    for nome in ("habilidades", "funcoes"):
        assert len(paginas[nome]) == 1, f"tabela {nome} partida nas páginas {paginas[nome]}"
        assert paginas[f"t-{nome}"] == paginas[nome], f"título de {nome} separado da tabela"


@pytest.mark.parametrize("css", [CSS, CSS_ANTIGO], ids=["laudo-novo", "laudo-ja-salvo"])
@pytest.mark.parametrize("linhas_antes", range(0, 44, 4))
def test_grafico_depois_nao_empurra_a_tabela_para_outra_pagina(linhas_antes, css):
    """Sem espaço para o gráfico, só ele vai para a página seguinte: levar a tabela junto deixava páginas
    quase em branco."""
    com_grafico = _documento(linhas_antes, css)
    sem_grafico = re.sub(r'<div class="grafico">.*?</div>', "", com_grafico, count=1)
    assert _paginas_de_cada_id(com_grafico)["habilidades"] == _paginas_de_cada_id(sem_grafico)["habilidades"]


def test_word_nao_prende_a_tabela_ao_grafico_seguinte():
    documento = Document(io.BytesIO(html_para_docx(_documento(0))))
    for tabela in documento.tables:
        assert not tabela.rows[-1].cells[-1].paragraphs[-1].paragraph_format.keep_with_next


def test_tabela_maior_que_a_pagina_continua_sendo_gerada():
    """Não cabe em uma página: parte entre linhas e repete o cabeçalho, sem sumir conteúdo."""
    html = _documento(0).replace(_tabela("funcoes", 6, 7), _tabela("funcoes", 30, 4))
    assert len(_paginas_de_cada_id(html)["funcoes"]) > 1


def test_word_prende_todas_as_linhas_da_tabela():
    documento = Document(io.BytesIO(html_para_docx(_documento(0))))
    for tabela in documento.tables:
        # Todas as linhas presas à seguinte; a última fica livre.
        for linha in tabela.rows[:-1]:
            assert linha.cells[0].paragraphs[-1].paragraph_format.keep_with_next is True, linha.cells[0].text
    titulo = next(p for p in documento.paragraphs if p.text == "HABILIDADES MOTORAS")
    assert titulo.paragraph_format.keep_with_next is True
