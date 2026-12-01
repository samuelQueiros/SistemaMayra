"""Versão do gerador do relatório do protocolo padrão. O mesmo valor está em `VERSAO_GERADOR` no formulário
(`frontend/public/formulario-novo-paciente.html`), que o grava no documento; um teste confere os dois.
Subir quando o gerador mudar o que sai no relatório."""

VERSAO_GERADOR = "2026-11-30.3"
MARCA_DA_VERSAO = f'<meta name="versao-gerador" content="{VERSAO_GERADOR}">'
