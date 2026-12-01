import { readFileSync } from 'node:fs'
import { JSDOM } from 'jsdom'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'

// Regra da cliente: o relatório só fala das hipóteses diagnósticas marcadas.
//
// Menções que NÃO contam como falar de um diagnóstico (lista de exceções):
// 1. nome oficial em inglês das escalas: "Childhood Autism Rating Scale" (CARS) e
//    "Modified Checklist for Autism in Toddlers" (M-CHAT);
// 2. nome do instrumento TOD ("Protocolo TOD", também no título "Protocolo TOD — Transtorno Opositor
//    Desafiador") e a lista de instrumentos "SNAP IV, TOD e PORTAGE", só com o protocolo respondido;
// 3. apresentação da profissional ("atuação junto a crianças com Transtorno do Espectro Autista");
// 4. o que a psicóloga escreveu ou escolheu na anamnese/histórico e nos encaminhamentos (a matriz não
//    preenche esses campos; há um teste separado para eles).

let dom
let w
let graficos

beforeEach(async () => {
  const html = readFileSync('public/formulario-novo-paciente.html', 'utf8')
  dom = new JSDOM(html, { runScripts: 'dangerously', url: 'http://localhost/formulario-novo-paciente.html?modo=catalogo', pretendToBeVisual: true })
  await new Promise(resolve => dom.window.addEventListener('load', resolve))
  w = dom.window
  w.gerarCapaRelatorio = async () => 'data:image/png;base64,CAPA'
  w.prepararFoto = async (src) => src
  // Os gráficos são montados de verdade (títulos, rótulos e legendas entram na conferência);
  // só o desenho no canvas é trocado.
  graficos = []
  w.graficoPNG = (config) => {
    graficos.push(JSON.stringify(config))
    return 'data:image/png;base64,GRAFICO'
  }
})

afterEach(() => dom.window.close())

const EXCECOES = [
  /Childhood Autism Rating Scale/g,
  /Modified Checklist (for|For) Autism (in|In) Toddlers/g,
  /Protocolo TOD( — Transtorno Opositor Desafiador)?/g,
  /SNAP IV, TOD e PORTAGE/g,
  /atuação junto a crianças com Transtorno do Espectro Autista/g,
]

const DIAGNOSTICOS = {
  TEA: /\bTEA\b|aut[ií]s|espectro/i,
  TDAH: /TDAH|d[ée]ficit de aten/i,
  TOD: /\bTOD\b|[Oo]positor[ -][Dd]esafiador|[Tt]ranstorno [Oo]positor/,
  TPAC: /TPAC|[Tt]ranstorno d[oe] [Pp]rocessamento [Aa]uditivo/,
  DI: /defici[êe]ncia intelectual/i,
  TA: /dislexia|discalculia|transtorno (espec[ií]fico )?da aprendizagem/i,
}

const texto = (doc) => EXCECOES.reduce(
  (t, excecao) => t.replace(excecao, ''),
  doc.replace(/<style>[\s\S]*?<\/style>/g, '').replace(/data:[^"')]+/g, ''),
)

const citados = (doc) => {
  const tudo = texto(doc) + graficos.join(' ')
  return Object.keys(DIAGNOSTICOS).filter((chave) => DIAGNOSTICOS[chave].test(tudo))
}

const trecho = (doc, chave) => {
  const tudo = texto(doc) + graficos.join(' ')
  const m = DIAGNOSTICOS[chave].exec(tudo)
  return m ? tudo.slice(Math.max(0, m.index - 150), m.index + 150) : ''
}

function preencherTodasAsEscalas(dataNascimento, extras) {
  const itens = (prefixo, n, v) => Object.fromEntries(Array.from({ length: n }, (_, i) => [`${prefixo}_${i}`, v]))
  const meses = dataNascimento > '2023' ? '13-24' : '61-72'
  const portage = {}
  for (let a = 0; a < 5; a++) for (let i = 0; i < 12; i++) portage[`portage_${meses}_${a}_${i}`] = '0.5'
  w.aplicarDados({
    nomePaciente: 'Paciente Teste', sexo: 'Masculino', dataNascimento, dataRelatorio: '2026-11-30',
    cidade: 'Gama – DF',
    estudoCaso: 'chamado olhar social fala repetitivo rotina hiperfoco barulho atenção agressão faz de conta autonomia desatenção hiperatividade leitura raciocínio processamento auditivo opositor',
    ...itens('cars', 15, '3'),
    ...itens('ata_item', 22, '2'),
    ...itens('ata_perc', 22, '80'),
    ...itens('snap', 18, '3'),
    ...itens('tod', w.document.querySelectorAll('[id^="tod_"]').length, '1'),
    ...itens('mchat', 23, 'sim'),
    ...itens('fe_perc', 6, '80'),
    ...itens('hcog', 10, 'Sim'),
    ...portage,
    dom_atencao: '30', dom_sociais: '20', dom_comportamento: '20', dom_aprendizagem: '20', dom_fe: '10',
    ...extras,
  })
  w.calcularATA()
  w.aplicarTextosPadrao(false) // na tela, marcar a hipótese dispara a troca dos textos-padrão
}

const MATRIZ = [
  ['TEA', { hip_tea: true }, ['TEA']],
  ['TDAH', { hip_tdah: true }, ['TDAH']],
  ['TDAH + TOD', { hip_tdah: true, hip_tod: true }, ['TDAH', 'TOD']],
  ['TDAH + TPAC', { hip_tdah: true, hip_tpac: true }, ['TDAH', 'TPAC']],
  ['TPAC', { hip_tpac: true }, ['TPAC']],
  ['TOD', { hip_tod: true }, ['TOD']],
  ['TEA + TDAH', { hip_tea: true, hip_tdah: true }, ['TEA', 'TDAH']],
  ['nenhuma', {}, []],
]
const IDADES = [['7 anos, com SNAP-IV', '2019-11-02'], ['2 anos, com M-CHAT', '2024-11-02']]

describe.each(IDADES)('%s', (_idade, nascimento) => {
  it.each(MATRIZ)('hipótese %s: o documento só cita o que foi marcado', async (_nome, hipoteses, marcadas) => {
    preencherTodasAsEscalas(nascimento, hipoteses)
    const conferir = (doc) => {
      for (const chave of citados(doc)) expect(marcadas, `${chave}: …${trecho(doc, chave)}…`).toContain(chave)
      for (const chave of marcadas) expect(citados(doc), chave).toContain(chave)
    }
    conferir(await w.gerarDocumentoLaudoHTML()) // quadros com as linhas do modelo
    expect(w.diagnosticosNaoMarcadosNosCampos()).toEqual([]) // o texto-padrão nunca gera aviso
    graficos = []
    w.gerarQuadroPeloEstudoCaso() // quadros preenchidos pelas regras do estudo de caso
    conferir(await w.gerarDocumentoLaudoHTML())
    expect(w.diagnosticosNaoMarcadosNosCampos()).toEqual([])
  })
})

// Combinação de um teste da cliente em 30/11/2026: nenhuma hipótese é TEA, TDAH ou TPAC.
it('DI, linguagem, escrita, discalculia e TOD: não cita TEA, TDAH nem TPAC', async () => {
  preencherTodasAsEscalas('2019-11-20', {
    hip_di: true, hip_di_6a00_2: true,
    hip_linguagem: true, hip_linguagem_6a01_22: true, hip_linguagem_6a01_z: true,
    hip_ta: true, hip_ta_6a03_1: true, hip_ta_6a03_2: true,
    hip_tod: true,
  })
  const conferir = (doc) => {
    expect(citados(doc).filter((c) => ['TEA', 'TDAH', 'TPAC'].includes(c))
      .map((c) => `${c}: …${trecho(doc, c)}…`)).toEqual([])
    expect(doc).toContain('Deficiência intelectual grave')
    expect(doc).toContain('Transtorno Opositor Desafiador – TOD')
    expect(doc).toContain('CID-11 6C90 / CID-10 F91.3')
  }
  conferir(await w.gerarDocumentoLaudoHTML())
  w.gerarQuadroPeloEstudoCaso()
  conferir(await w.gerarDocumentoLaudoHTML())
  expect(w.diagnosticosNaoMarcadosNosCampos()).toEqual([])
})

it('sem TEA, CARS, ATA e M-CHAT continuam no relatório com a pontuação, em texto neutro', async () => {
  preencherTodasAsEscalas('2024-11-02', { hip_tdah: true })
  const doc = await w.gerarDocumentoLaudoHTML()
  expect(doc).toContain('Childhood Autism Rating Scale')
  expect(doc).toContain('utilizando a <strong>Escala CARS.</strong>')
  expect(doc).toContain('45 PONTOS')
  expect(doc).toContain('Leve-moderado &nbsp;- 30 à 36,5 pontos')
  expect(doc).toContain('<mark class="amarelo">Grave – acima de 37 pontos</mark>')
  expect(doc).toContain('44 pontos na análise da escala ATA')
  expect(doc).toContain('(rastreada por essa escala).</p>')
  expect(doc).toContain('Presença expressiva dos comportamentos rastreados')
  expect(doc).toContain('M-CHAT — Modified Checklist For Autism In Toddlers')
})

it('com TEA, os textos das escalas ficam como antes', async () => {
  preencherTodasAsEscalas('2024-11-02', { hip_tea: true })
  const doc = await w.gerarDocumentoLaudoHTML()
  expect(doc).toContain('em português escala de pontuação para Autismo na infância')
  expect(doc).toContain('Escala de avaliação de Traços Autísticos <strong>(ATA)</strong>')
  expect(doc).toContain('identificar sinais precoces de autismo')
  expect(doc).toContain('que caracterizam o <strong>TEA-Transtorno do Espectro Autista.</strong>')
  expect(doc).toContain('Autismo leve-moderado &nbsp;- 30 à 36,5 pontos')
  expect(doc).toContain('Autismo grave – acima de 37 pontos')
  expect(doc).toContain('que correspondem ao <strong>TEA- Transtorno do Espectro Autista.</strong>')
  expect(doc).toContain('Pontuação acima 20 pontos&nbsp; - &nbsp;Traços Autísticos')
})

it('com TDAH e TOD, os textos de SNAP-IV, TOD e contexto ficam como antes', async () => {
  preencherTodasAsEscalas('2019-11-02', { hip_tdah: true, hip_tod: true, hip_tpac: true })
  const doc = await w.gerarDocumentoLaudoHTML()
  expect(doc).toContain('laudado com <strong>TDAH e TOD</strong>')
  expect(doc).toContain('compatíveis com características <strong>do Transtorno do Processamento Auditivo Central (TPAC)</strong>')
  expect(doc).toContain('sintomas do <strong>TDAH</strong>')
  expect(doc).toContain('para os comportamentos do <strong>TDAH - Transtorno do Déficit de Atenção e Hiperatividade,</strong>')
  expect(doc).toContain('sintomas primários do TDAH.')
  expect(doc).toContain('O Transtorno Opositor Desafiador (TOD)</strong> é um distúrbio')
  expect(doc).toContain('compatíveis com o Transtorno Opositor Desafiador (TOD)')
})

it('protocolo TOD sem resposta e sem a hipótese: o relatório não fala em TOD', async () => {
  w.aplicarDados({ nomePaciente: 'Paciente Teste', dataNascimento: '2019-11-02', dataRelatorio: '2026-11-30', hip_tdah: true })
  w.aplicarTextosPadrao(false)
  const doc = await w.gerarDocumentoLaudoHTML()
  expect(doc).not.toMatch(/\bTOD\b|Opositor Desafiador/)
  expect(doc).toContain('SNAP IV e PORTAGE')
})

it('texto livre em "Hipóteses como devem sair" substitui as caixas marcadas também nos textos', async () => {
  preencherTodasAsEscalas('2019-11-02', { hip_tea: true, hipotesesTexto: 'TPAC - Transtorno do Processamento Auditivo Central' })
  const doc = await w.gerarDocumentoLaudoHTML()
  expect(citados(doc)).toEqual(['TPAC'])
})

it('subtipos marcados contam como a hipótese principal', async () => {
  preencherTodasAsEscalas('2019-11-02', { hip_tea: true, hip_tea_6a02_0: true, hip_tdah: true, hip_tdah_6a05_0: true })
  const doc = await w.gerarDocumentoLaudoHTML()
  expect(citados(doc).filter((c) => c !== 'DI')).toEqual(['TEA', 'TDAH']) // "sem deficiência intelectual" é o nome do subtipo
})

it('o que a psicóloga escreveu na anamnese e escolheu nos encaminhamentos continua no relatório', async () => {
  w.aplicarDados({
    nomePaciente: 'Paciente Teste', dataRelatorio: '2026-11-30', hip_tdah: true,
    filhoUnico: 'Não', filhoUnicoDescricao: '9 anos, com laudo de TEA',
    enc_avaliacao_do_processamento_auditivo_central_tpac: true,
  })
  w.aplicarTextosPadrao(false)
  const doc = await w.gerarDocumentoLaudoHTML()
  expect(doc).toContain('9 anos, com laudo de TEA')
  expect(doc).toContain('<li>Avaliação Do Processamento Auditivo Central – TPAC</li>')
  expect(w.diagnosticosNaoMarcadosNosCampos()).toEqual([])
})

// Laudos salvos antes da correção trazem os textos-padrão antigos nos campos.
const METODOLOGIA_ANTIGA = [
  '**Escala CARS** - **(Childhood Autism Rating Scale)**, em português escala de pontuação para Autismo na infância, é um questionário frequentemente utilizado por profissionais da área da saúde para averiguar a possibilidade da presença de Autismo em crianças e adolescentes **(2 anos de idade e adolescentes até 17 anos e 11 meses)** e é considerada uma ferramenta pré-diagnóstica bastante confiável. Dentre todas as escalas de avaliação do Autismo, a **CARS** é a de maior validação e preferência.',
  'Escala **SNAP-IV** é composta pela descrição de 18 sintomas do **TDAH** e entre os sintomas de desatenção **(9 primeiros itens)** e hiperatividade/impulsividade **(itens 10 ao 18)**, os quais devem ser pontuados por pais e/ou professores, em uma escala de quatro níveis de gravidade. Existem chances de o paciente ser portador de **TDAH** caso seja identificado pelo menos **6** em cada uma das partes “bastante” e/ou “demais”.',
  '**Protocolo TOD** - **O Transtorno Opositor Desafiador (TOD)** é um distúrbio que ocorre na infância e adolescência e provoca sintomas como comportamento desafiador e impulsivo, dificuldade de lidar com frustrações, teimosia, entre outros. Ele geralmente **surge antes dos 8 anos de idade**, mas também pode ser diagnosticado em crianças mais velhas ou adolescentes.',
  'Partindo de uma hipótese diagnóstica de **TDAH - Transtorno do Déficit de Atenção com Hiperatividade** a ==Análise dos Comportamentos== foi realizada com as expectativas na queixa apresentada. Entretanto, outras características cognitivas foram observadas durante o processo. Essas foram realizadas com a utilização de recursos lúdicos e gráficos com ênfase nas observações ao desenvolvimento das Funções Executivas e Cognitivas **(Planejamento, Monitoramento, Controle inibitório, Atenção Seletiva, Memória de Trabalho, Flexibilidade Cognitiva e comportamental).**',
  'Linha escrita pela psicóloga.',
].join('\n')

function reabrirComTextosAntigos(hipoteses) {
  const campo = (id) => w.document.getElementById(id)
  w.aplicarDados({ nomePaciente: 'Paciente Teste', sexo: 'Masculino', dataNascimento: '2019-11-02', dataRelatorio: '2026-11-30', hip_tdah: true, hip_tod: true, hip_tpac: true })
  w.aplicarTextosPadrao(false)
  const antigos = { parecerContexto: campo('parecerContexto').value, textoSintese: campo('textoSintese').value }
  expect(antigos.parecerContexto).toContain('**TDAH e TOD**')
  expect(antigos.textoSintese).toContain('(TPAC)')
  w.aplicarDados({ hip_tdah: false, hip_tod: false, hip_tpac: false, ...hipoteses, ...antigos, metodologia: METODOLOGIA_ANTIGA })
  w.aplicarTextosPadrao(true) // o que carregarLaudo() faz ao reabrir
  return campo
}

it('reabrir um laudo antigo de TDAH troca os textos não editados que citavam TOD, TPAC e autismo', () => {
  const campo = reabrirComTextosAntigos({ hip_tdah: true })
  expect(campo('parecerContexto').value).toContain('laudado com **TDAH** e por estar')
  expect(campo('textoSintese').value).toContain('**Transtorno do Déficit de Atenção com Hiperatividade (TDAH)**. O paciente apresenta')
  expect(campo('textoSintese').value).not.toContain('TPAC')
  expect(campo('metodologia').value).not.toMatch(/para Autismo|Opositor Desafiador/)
  expect(campo('metodologia').value).toContain('sintomas do **TDAH**')
  expect(campo('metodologia').value).toContain('Linha escrita pela psicóloga.')
  expect(w.diagnosticosNaoMarcadosNosCampos()).toEqual([])
})

it('reabrir com outra hipótese troca também a metodologia de TDAH não editada', async () => {
  const campo = reabrirComTextosAntigos({ hip_tpac: true })
  expect(campo('metodologia').value.split('\n').filter((l) => l.includes('TDAH'))).toEqual([])
  expect(campo('metodologia').value).toContain('Partindo de uma hipótese diagnóstica de **{HIPOTESE}**')
  expect(await w.gerarDocumentoLaudoHTML()).toContain('Partindo de uma hipótese diagnóstica de <strong>Transtorno do Processamento Auditivo Central – TPAC</strong>')
  expect(w.diagnosticosNaoMarcadosNosCampos()).toEqual([])
})

it('quadro salvo com texto de regra antigo e não editado deixa de citar o que não está marcado', async () => {
  const antigo = 'Pode estar associado a TOD, desregulação emocional, dificuldades parentais, ansiedade, TDAH, TEA ou dificuldade de comunicação funcional, devendo ser interpretado de forma contextual.'
  w.aplicarDados({
    nomePaciente: 'Paciente Teste', dataRelatorio: '2026-11-30', hip_tod: true,
    __quadros: { TOD: { rotulo: 'TOD', linhas: 1 } },
    qd_TOD_0_comp: 'Oposição', qd_TOD_0_desc: 'Resiste a comandos.', qd_TOD_0_rel: antigo, qd_TOD_0_dsm: 'Critério escrito.',
  })
  const doc = await w.gerarDocumentoLaudoHTML() // mesmo sem passar por aplicarTextosPadrao
  expect(doc).toContain('dificuldades parentais, ansiedade ou dificuldade de comunicação funcional')
  expect(doc).not.toMatch(/ansiedade, TDAH/)
  expect(w.diagnosticosNaoMarcadosNosCampos()).toEqual([])
  w.aplicarTextosPadrao(true)
  expect(w.document.getElementById('qd_TOD_0_rel').value).not.toMatch(/TDAH|TEA/)
})

it('o parágrafo da escala ligado pelo ícone segue as hipóteses marcadas', () => {
  w.aplicarDados({ hip_tdah: true })
  w.aplicarTextosPadrao(false)
  const metodologia = () => w.document.getElementById('metodologia').value
  w.alternarEscalaMetodologia('TOD')
  expect(metodologia()).not.toContain('Protocolo TOD')
  w.alternarEscalaMetodologia('TOD')
  expect(metodologia()).toContain('**Protocolo TOD**')
  expect(metodologia()).not.toContain('Opositor Desafiador')
})

it('campo editado à mão que cita diagnóstico não marcado é apontado e avisado, sem bloquear', async () => {
  w.aplicarDados({ nomePaciente: 'Paciente Teste', hip_tdah: true })
  w.aplicarTextosPadrao(false)
  w.aplicarDados({
    textoSintese: 'Perfil compatível com o Transtorno do Espectro Autista, sem descartar TOD.',
    fe_manif_0: 'Sinais autísticos observados.',
  })
  expect(w.diagnosticosNaoMarcadosNosCampos()).toEqual([
    { id: 'textoSintese', rotulo: 'Síntese Clínica', diagnosticos: ['TEA', 'TOD'] },
    { id: 'fe_manif_0', rotulo: 'Funções Executivas – Metacognição', diagnosticos: ['TEA'] },
  ])
  w.Element.prototype.scrollIntoView = () => {}
  const html = await w.gerarRelatorio()
  expect(html).toContain('Perfil compatível com o Transtorno do Espectro Autista')
  const aviso = w.document.getElementById('notificacoes').textContent
  expect(aviso).toContain('não está marcado')
  expect(aviso).toContain('Síntese Clínica (TEA, TOD)')

  w.aplicarDados({ hip_tea: true, hip_tod: true })
  expect(w.diagnosticosNaoMarcadosNosCampos()).toEqual([])
})

it('a detecção reconhece siglas e nomes por extenso e ignora o nome dos instrumentos', () => {
  const casos = {
    'traços de autismo': ['TEA'],
    'Déficit de Atenção': ['TDAH'],
    'transtorno opositor desafiador': ['TOD'],
    'Transtorno do Processamento Auditivo Central': ['TPAC'],
    'quadro de dislexia': ['TA'],
    'Deficiência Intelectual': ['DI'],
    'Childhood Autism Rating Scale e Modified Checklist for Autism in Toddlers': [],
    'Protocolo TOD; escalas (ATA, CARS, SNAP IV, TOD e PORTAGE)': [],
    'comportamento opositor, todo o processamento auditivo e a linguagem': [],
    'TEA sem deficiência intelectual': ['TEA'],
  }
  for (const [frase, chaves] of Object.entries(casos)) expect(w.diagnosticosCitados(frase), frase).toEqual(chaves)
})

it('o documento leva a versão do gerador', async () => {
  w.aplicarDados({ nomePaciente: 'Paciente Teste' })
  const doc = await w.gerarDocumentoLaudoHTML()
  expect(doc).toContain('<head><meta charset="utf-8"><meta name="versao-gerador" content="2026-11-30.2">')
})
