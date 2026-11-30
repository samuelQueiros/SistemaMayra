import { readFileSync } from 'node:fs'
import { JSDOM, VirtualConsole } from 'jsdom'
import { afterEach, describe, expect, it, vi } from 'vitest'

// O PDF/Word pedido pelo formulário leva o laudo e o paciente, quando existem, para o registro dos
// arquivos gerados (página "Registro de atividades").

let dom

afterEach(() => dom?.window.close())

async function abrirFormulario(consulta) {
  const chamadas = []
  const resposta = (corpo) => ({ ok: true, status: 200, json: async () => corpo, blob: async () => new dom.window.Blob(['x']) })
  const buscar = vi.fn(async (url, init = {}) => {
    chamadas.push({ url, metodo: init.method ?? 'GET', corpo: typeof init.body === 'string' ? JSON.parse(init.body) : null })
    if (url === '/api/reports/laudo-1') return resposta({ id: 'laudo-1', patient_id: 'paciente-1', answers_json: {} })
    if (url === '/api/patients/paciente-1') return resposta({ id: 'paciente-1', name: 'Paciente Teste' })
    if (url === '/api/patients/paciente-1/photos') return resposta([])
    return resposta({})
  })
  dom = new JSDOM(readFileSync('public/formulario-novo-paciente.html', 'utf8'), {
    runScripts: 'dangerously',
    url: 'http://localhost/formulario-novo-paciente.html' + consulta,
    pretendToBeVisual: true,
    virtualConsole: new VirtualConsole(), // o clique no link de download não navega no jsdom
    beforeParse(janela) {
      janela.localStorage.setItem('formpsico_token', 'token-de-teste')
      janela.fetch = buscar
      janela.URL.createObjectURL = () => 'blob:teste'
      janela.URL.revokeObjectURL = () => {}
    },
  })
  await new Promise((resolve) => dom.window.addEventListener('load', resolve))
  return { janela: dom.window, chamadas }
}

const exportacao = (chamadas) => chamadas.find((c) => c.url === '/api/documents/docx').corpo

describe('exportação do formulário no sistema', () => {
  it('envia o laudo e o paciente, gravando antes as respostas pendentes', async () => {
    const { janela, chamadas } = await abrirFormulario('?laudo=laudo-1')
    await vi.waitFor(() => expect(janela.document.getElementById('btnConcluirHistorico')).not.toBeNull())
    const caixa = janela.document.getElementById('hip_tod')
    caixa.checked = true
    caixa.dispatchEvent(new janela.Event('change', { bubbles: true }))

    await janela.exportarLaudoNoSistema('docx', '<html></html>', 'Relatorio')

    expect(exportacao(chamadas)).toEqual({ html: '<html></html>', file_name: 'Relatorio', report_id: 'laudo-1', patient_id: 'paciente-1' })
    const ordem = chamadas.map((c) => c.metodo + ' ' + c.url)
    expect(ordem.indexOf('PUT /api/reports/laudo-1/answers')).toBeGreaterThan(-1)
    expect(ordem.indexOf('PUT /api/reports/laudo-1/answers')).toBeLessThan(ordem.indexOf('POST /api/documents/docx'))
  })

  it('antes de existir o laudo, envia só o paciente', async () => {
    const { janela, chamadas } = await abrirFormulario('?paciente=paciente-1')
    await vi.waitFor(() => expect(janela.document.getElementById('nomePaciente').value).toBe('Paciente Teste'))

    await janela.exportarLaudoNoSistema('docx', '<html></html>', 'Relatorio')

    expect(exportacao(chamadas)).toEqual({ html: '<html></html>', file_name: 'Relatorio', patient_id: 'paciente-1' })
  })

  it('sem paciente salvo, não inventa vínculo', async () => {
    const { janela, chamadas } = await abrirFormulario('')

    await janela.exportarLaudoNoSistema('docx', '<html></html>', 'Relatorio')

    expect(exportacao(chamadas)).toEqual({ html: '<html></html>', file_name: 'Relatorio' })
  })
})
