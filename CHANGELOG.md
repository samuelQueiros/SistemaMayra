# Histórico de mudanças

Resumo por data, em linguagem simples, montado a partir do git. Os detalhes estão em
[ENTREGAS.md](ENTREGAS.md) e o panorama em [docs/ESCOPO.md](docs/ESCOPO.md).

## 2026-11-30

### Corrigido
* Menos espaço em branco: o gráfico que vem depois de uma tabela pode ir sozinho para a página seguinte, em vez de levar a tabela junto. As tabelas continuam inteiras e a ordem do relatório não muda. Vale também para os laudos já salvos. Versão do gerador: 2026-11-30.4.
* Tabelas deixam de se partir entre páginas, no PDF e no Word: quando não cabe no resto da página, a tabela vai inteira para a seguinte, com o título. Vale também para os laudos já salvos, ao baixar de novo. A causa no PDF era o gráfico, que puxava a última linha da tabela para acompanhá-lo. Versão do gerador: 2026-11-30.3.
* A legenda do gráfico de Funções Executivas usa as mesmas cores das barras (laranja e azul), no lugar de rosa e roxo. Versão do gerador: 2026-11-30.2.
* A atualização na VPS (`atualizar.sh`) agora confere se o endereço público entrega a versão nova e avisa com erro quando não entrega. Antes dizia "Pronto" mesmo com o site antigo no ar.
* A stack do Portainer apontava para o nome antigo da imagem (`psicologa`), que não recebe versões novas; agora aponta para `sistemamayra`.
* O relatório só fala das hipóteses marcadas. Sem TEA marcado, CARS, ATA e M-CHAT continuam com a pontuação, mas em texto neutro (o nome oficial em inglês permanece). O mesmo vale para o SNAP-IV sem TDAH e para o Protocolo TOD sem TOD. Sem a hipótese e sem o protocolo respondido, o TOD não aparece. Com a hipótese marcada, os textos são os de antes. Os textos neutros aguardam revisão da Mayra.
* Textos de TDAH só citam TOD e TPAC quando eles também estão marcados. As linhas automáticas dos quadros só citam TEA e TDAH quando marcados.
* Ao reabrir um laudo antigo, os textos automáticos que não foram editados são trocados.

### Adicionado
* Aviso na tela quando um texto editado cita um diagnóstico que não está marcado (não impede gerar o relatório).
* No Histórico, o aviso "Gerado por versão anterior: abra e atualize o relatório" nos laudos do protocolo padrão salvos antes desta versão. O PDF e o Word desses laudos continuam com o texto antigo até serem atualizados.
* No Registro de atividades, a aba "Arquivos gerados": o que o sistema produziu (relatório salvo, versões anteriores, PDFs e Words baixados), com data, paciente, hipóteses marcadas e versão do gerador, para baixar em PDF ou Word. "Original" é o mesmo arquivo que foi entregue; "Reconvertido" é feito na hora a partir do conteúdo guardado e pode ter diferenças. Só vale para o que for gerado a partir desta versão; laudos antigos aparecem como "Versão atual salva". O que for editado no Word depois de baixado não aparece.
* Esses arquivos ocupam espaço no servidor (cada documento tem alguns MB) e não são apagados sozinhos: saem quando o paciente é excluído de vez. A atualização cria uma tabela nova no banco (a migration roda sozinha).

## 2026-11-24

### Corrigido
* Texto de TEA aparecendo em relatório de TDAH: a conclusão (após o gráfico de domínios), o 1º parágrafo das Considerações Finais e a frase "Partindo de uma hipótese diagnóstica de…" da metodologia agora seguem a hipótese principal. Para outras hipóteses (ex.: TPAC) o texto é neutro e usa o nome da hipótese. Os textos de TDAH e o neutro são adaptações e aguardam revisão da Mayra.
* Texto-padrão de um diagnóstico aparecendo para outra hipótese: a frase "Partindo de uma hipótese diagnóstica de…" da Metodologia vinha com TEA fixo na tela (e saía no relatório sem hipótese marcada); "Aspectos comportamentais" e o texto do Portage vinham com o texto de TDAH para TPAC ou sem hipótese; a "Corroboração SNAP-IV" (texto de TDAH) entrava em todo relatório. Agora cada texto-padrão só vem do diagnóstico marcado (TEA, TDAH) e, para as demais hipóteses ou sem hipótese, é neutro. Os textos neutros aguardam revisão da Mayra.
* Cabeçalho do paciente no Word (foto + identificação) saía com bordas em todas as células e o texto sem negrito, num parágrafo só.
* XML do Word fora da ordem do schema (elementos repetidos e fora de ordem), que o Word do Windows perdoa mas Word para Mac, Pages e Google Docs não.
* Título e cabeçalho das tabelas de quadros ficam presos à primeira linha no Word.
* Gráfico do Portage: legenda movida para baixo, sem encostar nos números.

### Alterado
* Gráficos CARS e ATA menores (110 mm de largura em vez de 170 e 165 mm).

## 2026-10-30

### Alterado
* Fechamento do relatório no padrão da Mayra: texto novo "A análise dos comportamentos…" antes do "Vale ressaltar", "Desde já…" junto da assinatura, sem caixa azul.
* Documentação, organização e nomes mais claros (sem mudar o funcionamento): README, `docs/`, comentários no código, `pdf.py` virou `pdf_do_laudo.py`.

### Corrigido
* Removida a frase "OBSERVAÇÃO: este relatório não configura um laudo médico".
* Removido o bloco "Sobre a profissional" que repetia um parágrafo.

## 2026-10-27

### Adicionado
* Testes com gráficos reais no relatório, no PDF e no Word.

## 2026-10-23

### Corrigido
* Considerações Finais duplicadas e texto de TDAH aparecendo com hipótese de TEA.

## 2026-10-21

### Alterado
* Paleta, ordem das seções e aviso legal conforme o relatório-modelo; assinatura em caligrafia com credencial e registro.

### Corrigido
* Assinatura sempre com o nome completo da profissional.

## 2026-10-18 e 2026-10-19

### Adicionado
* Pontuação da ATA feita pelo sistema; hipóteses CID-11 com subtipos e encaminhamentos escolhidos antes de gerar; desfralde, ano escolar e habilidades escolhidos pela psicóloga.
* Barra de progresso na geração do Laudo por IA.

### Alterado
* Documento e estética iguais ao relatório-modelo de referência; Laudo por IA mais rápido.

### Corrigido
* O documento não trava mais em silêncio; gráficos com nomes completos; observação do Portage fora de laudos já gerados.

## 2026-10-14 e 2026-10-15

### Adicionado
* Laudo por IA como único fluxo por PDFs, em segundo plano, com agentes e cache.
* Pendências: completar dados digitando ou por foto/documento, e "Atualizar relatório".
* Identidade visual "Lavanda Premium"; ícone do aplicativo.
* Exclusão definitiva de paciente com confirmação.

### Alterado
* Várias otimizações de velocidade (listas leves, índices, compressão, capa menor, 2 processos).

### Corrigido
* A geração não trava mais com 3 ou mais PDFs; erros de IA com mensagens claras.

## 2026-10-05

### Adicionado
* Modelos de protocolo próprios; capa personalizável; Relatório por IA a partir de PDFs; todos os principais provedores de IA; menu Pacientes e Registro de atividades; configurações em submenu.
* Imagem Docker sem segredos, container sem root e roteiro de deploy.

### Alterado
* Auditoria de segurança (cabeçalhos, limites de upload).

## 2026-09-28

### Adicionado
* Formulários dos responsáveis; considerações finais e sugestões por IA; deploy com docker-compose e Caddy; stack para Portainer com imagem no GHCR; ícones de escala na metodologia.

### Corrigido
* Nota sobre os percentuais, termo "percentil" retirado, só a hipótese selecionada, ressalva da faixa do Portage, aviso de divergência nas funções executivas.

## 2026-09-20 a 2026-09-23

### Alterado
* O sistema passou a girar em torno do protocolo fixo da Mayra, com autosave no banco.

### Adicionado
* Relatório idêntico ao modelo oficial em PDF e Word; formulário em etapas; fotos sincronizadas com a galeria.

## 2026-09-12 a 2026-09-14

### Adicionado
* Primeira versão completa: login, pacientes, motor de regras, histórico, gráficos, PDF, IA no texto do parecer, segurança básica e preparação para implantação.
