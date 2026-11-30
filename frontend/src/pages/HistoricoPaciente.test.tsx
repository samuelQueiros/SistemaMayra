import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import HistoricoPaciente from './HistoricoPaciente'

const laudo = (id: string, template_id: string, documento_desatualizado: boolean) => ({
  id, template_id, patient_id: 'p1', computed_json: null, template_name_override: id,
  classification_override: null, clinical_sections_json: null, created_at: '2026-11-01T10:00:00', documento_desatualizado,
})

vi.mock('../api/patients', () => ({
  getPatient: vi.fn().mockResolvedValue({ id: 'p1', name: 'Paciente Teste', birth_date: '2018-03-15' }),
  listPatientPhotos: vi.fn().mockResolvedValue([]),
}))
vi.mock('../api/reports', () => ({
  listReports: vi.fn(() => Promise.resolve([
    laudo('Protocolo antigo', 't-padrao', true),
    laudo('Protocolo atual', 't-padrao', false),
    laudo('Outro modelo', 't-outro', true),
  ])),
}))
vi.mock('../api/templates', () => ({
  listTemplates: vi.fn().mockResolvedValue([
    { id: 't-padrao', name: 'Protocolo padrão', schema_json: { rule_type: 'custom_form' } },
    { id: 't-outro', name: 'Outro', schema_json: { rule_type: 'protocolo' } },
  ]),
}))
vi.mock('../components/pacientes/FormulariosDeResponsaveis', () => ({ FormulariosDeResponsaveis: () => null }))

it('aponta só o protocolo padrão cujo documento salvo é de versão anterior', async () => {
  render(
    <MemoryRouter initialEntries={['/pacientes/p1/historico']}>
      <Routes>
        <Route path="/pacientes/:id/historico" element={<HistoricoPaciente />} />
      </Routes>
    </MemoryRouter>,
  )
  const avisos = await screen.findAllByText('Gerado por versão anterior: abra e atualize o relatório')
  expect(avisos).toHaveLength(1)
  expect(avisos[0].closest('tr')).toHaveTextContent('Protocolo antigo')
})
