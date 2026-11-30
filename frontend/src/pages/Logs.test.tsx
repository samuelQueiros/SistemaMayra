import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import * as reports from '../api/reports'
import Logs from './Logs'

vi.mock('../api/patients', () => ({
  listPatients: vi.fn().mockResolvedValue([{ id: 'p1', name: 'Ana Souza', birth_date: '2018-03-15', notes: null, sex: null, school_info: null }]),
}))
vi.mock('../api/reports', () => ({
  listGeneratedDocuments: vi.fn(),
  downloadGeneratedDocument: vi.fn(),
  downloadReportPdf: vi.fn(),
  downloadReportDocx: vi.fn(),
  listAllLogs: vi.fn().mockResolvedValue([
    {
      id: 'l1',
      field: 'classification_override',
      old_value: null,
      new_value: 'Leve',
      created_at: '2026-10-05T10:00:00',
      psychologist_name: 'Mayra',
      report_id: 'r1',
      report_created_at: '2026-10-01T10:00:00',
      patient_id: 'p1',
      patient_name: 'Ana Souza',
      template_name: 'Avaliação',
    },
  ]),
}))

describe('Registro de atividades', () => {
  it('lista as edições com paciente, relatório e o que mudou, e filtra por paciente', async () => {
    render(
      <MemoryRouter initialEntries={['/logs']}>
        <Logs />
      </MemoryRouter>,
    )
    expect(await screen.findByRole('link', { name: 'Ana Souza' })).toHaveAttribute('href', '/pacientes/p1/historico')
    expect(screen.getByText('Classificação:')).toBeInTheDocument()
    expect(screen.getByText(/"\(vazio\)" → "Leve"/)).toBeInTheDocument()
    expect(reports.listAllLogs).toHaveBeenLastCalledWith(undefined)

    await screen.findByRole('option', { name: 'Ana Souza' })
    fireEvent.change(screen.getByLabelText('Paciente'), { target: { value: 'p1' } })
    await vi.waitFor(() => expect(reports.listAllLogs).toHaveBeenLastCalledWith('p1'))
  })
})

const arquivo = (mudancas: Partial<reports.ArquivoGerado>): reports.ArquivoGerado => ({
  id: 'g1',
  created_at: '2026-11-30T10:00:00',
  patient_id: 'p1',
  patient_name: 'Paciente Teste',
  report_id: 'r1',
  event: 'baixado',
  format: 'docx',
  hypotheses: ['Hipótese A', 'Hipótese B'],
  generator_version: '2026-11-30',
  pdf_original: false,
  docx_original: true,
  ...mudancas,
})

function abrirArquivos(url = '/logs?aba=arquivos') {
  render(
    <MemoryRouter initialEntries={[url]}>
      <Logs />
    </MemoryRouter>,
  )
}

const linha = (texto: string | RegExp) => within(screen.getByText(texto).closest('tr')!)

describe('Registro de atividades → Arquivos gerados', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(reports.listGeneratedDocuments).mockResolvedValue([])
    vi.mocked(reports.downloadGeneratedDocument).mockResolvedValue()
    vi.mocked(reports.downloadReportPdf).mockResolvedValue()
    vi.mocked(reports.downloadReportDocx).mockResolvedValue()
  })

  it('abre pela aba e lista o que aconteceu, hipóteses e versão', async () => {
    vi.mocked(reports.listGeneratedDocuments).mockResolvedValue([
      arquivo({}),
      arquivo({ id: 'g2', event: 'gerado', format: 'html', docx_original: false }),
      arquivo({ id: 'g3', event: 'versao_anterior', format: 'html', docx_original: false, hypotheses: null, generator_version: null }),
      arquivo({ id: 'g4', patient_id: null, patient_name: null, format: 'pdf', hypotheses: [], pdf_original: true, docx_original: false }),
    ])
    abrirArquivos('/logs')
    expect(screen.getByRole('tab', { name: 'Alterações' })).toHaveAttribute('aria-selected', 'true')

    fireEvent.click(screen.getByRole('tab', { name: 'Arquivos gerados' }))

    expect(await screen.findByText('Word baixado')).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Arquivos gerados' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.queryByText('Classificação:')).not.toBeInTheDocument()
    const word = linha('Word baixado')
    expect(word.getByRole('link', { name: 'Paciente Teste' })).toHaveAttribute('href', '/pacientes/p1/historico')
    expect(word.getByText('Hipótese A')).toBeInTheDocument()
    expect(word.getByText('2026-11-30')).toBeInTheDocument()
    expect(linha('Relatório gerado e salvo').getByText('Hipótese B')).toBeInTheDocument()
    expect(linha(/Versão anterior/).getByText('Não registradas')).toBeInTheDocument()
    const semVinculo = linha('PDF baixado')
    expect(semVinculo.getByText('Sem paciente')).toBeInTheDocument()
    expect(semVinculo.getByText('Nenhuma marcada')).toBeInTheDocument()
  })

  it('mostra quando é o arquivo original e quando é reconvertido, e baixa pelo registro', async () => {
    vi.mocked(reports.listGeneratedDocuments).mockResolvedValue([arquivo({})])
    abrirArquivos()
    await screen.findByText('Word baixado')

    const word = screen.getByRole('button', { name: /Word/ })
    const pdf = screen.getByRole('button', { name: /PDF/ })
    expect(word).toHaveAccessibleDescription('Original')
    expect(pdf).toHaveAccessibleDescription('Reconvertido')

    fireEvent.click(word)
    await vi.waitFor(() =>
      expect(reports.downloadGeneratedDocument).toHaveBeenCalledWith('g1', 'docx', 'Relatorio_Paciente_Teste_2026-11-30.docx'),
    )
    await vi.waitFor(() => expect(pdf).toBeEnabled())
    fireEvent.click(pdf)
    await vi.waitFor(() =>
      expect(reports.downloadGeneratedDocument).toHaveBeenLastCalledWith('g1', 'pdf', 'Relatorio_Paciente_Teste_2026-11-30_reconvertido.pdf'),
    )
  })

  it('laudo antigo sem registro usa os downloads do próprio laudo', async () => {
    vi.mocked(reports.listGeneratedDocuments).mockResolvedValue([
      arquivo({ id: 'r9', report_id: 'r9', event: 'versao_atual', format: null, hypotheses: null, docx_original: false }),
    ])
    abrirArquivos()
    expect(await screen.findByText('Versão atual salva')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /PDF/ })).toHaveAccessibleDescription('Convertido agora')

    fireEvent.click(screen.getByRole('button', { name: /PDF/ }))
    await vi.waitFor(() => expect(reports.downloadReportPdf).toHaveBeenCalledWith('r9', expect.stringMatching(/\.pdf$/)))
    await vi.waitFor(() => expect(screen.getByRole('button', { name: /Word/ })).toBeEnabled())
    fireEvent.click(screen.getByRole('button', { name: /Word/ }))
    await vi.waitFor(() => expect(reports.downloadReportDocx).toHaveBeenCalledWith('r9', expect.stringMatching(/\.docx$/)))
    expect(reports.downloadGeneratedDocument).not.toHaveBeenCalled()
  })

  it('usa o mesmo filtro por paciente e avisa quando não há nada', async () => {
    abrirArquivos()
    expect(await screen.findByText('Nenhum arquivo gerado.')).toBeInTheDocument()
    expect(reports.listGeneratedDocuments).toHaveBeenLastCalledWith(undefined)

    await screen.findByRole('option', { name: 'Ana Souza' })
    fireEvent.change(screen.getByLabelText('Paciente'), { target: { value: 'p1' } })

    expect(await screen.findByText('Nenhum arquivo gerado para este paciente.')).toBeInTheDocument()
    expect(reports.listGeneratedDocuments).toHaveBeenLastCalledWith('p1')
    expect(screen.getByRole('tab', { name: 'Arquivos gerados' })).toHaveAttribute('aria-selected', 'true')
  })

  it('mostra o carregamento e o erro da lista', async () => {
    vi.mocked(reports.listGeneratedDocuments).mockRejectedValue(new Error('falhou'))
    abrirArquivos()
    expect(screen.getByText('Carregando…')).toBeInTheDocument()
    expect(await screen.findByRole('alert')).toHaveTextContent('Não foi possível carregar os arquivos gerados.')
    expect(screen.queryByText('Carregando…')).not.toBeInTheDocument()
  })

  it('mostra o motivo quando o download falha', async () => {
    vi.mocked(reports.listGeneratedDocuments).mockResolvedValue([arquivo({})])
    vi.mocked(reports.downloadGeneratedDocument).mockRejectedValue(new Error('O arquivo deste registro não foi encontrado.'))
    abrirArquivos()
    await screen.findByText('Word baixado')

    fireEvent.click(screen.getByRole('button', { name: /Word/ }))

    expect(await screen.findByRole('alert')).toHaveTextContent('O arquivo deste registro não foi encontrado.')
  })
})
