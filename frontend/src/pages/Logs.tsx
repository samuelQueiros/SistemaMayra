/** Registro de atividades (`/logs`): quem editou o quê, em qual laudo e quando, e os arquivos que o sistema gerou. */
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { listPatients } from '../api/patients'
import { listAllLogs } from '../api/reports'
import type { LogDeEdicao } from '../api/reports'
import type { Patient } from '../api/types'
import { Alert, Card, PageHeader, Select, Tabs } from '../components/ds'
import { nomeParaExibicao } from '../utils/exibicao'
import ArquivosGerados from './ArquivosGerados'
import styles from './Page.module.css'

const ROTULO_DO_CAMPO: Record<string, string> = {
  template_name_override: 'Modelo',
  classification_override: 'Classificação',
}

// Menu lateral → "Registro de atividades": aba "Alterações" (edições feitas em relatórios: quem,
// quando, o que mudou) e aba "Arquivos gerados" (o que o sistema produziu), com filtro por paciente.
export default function Logs() {
  const [params, setParams] = useSearchParams()
  const pacienteId = params.get('paciente') ?? ''
  const aba = params.get('aba') === 'arquivos' ? 'arquivos' : 'alteracoes'
  // Aba e paciente ficam no endereço, para o recarregar da página não perder.
  const navegar = (paciente: string, novaAba: string) =>
    setParams({ ...(paciente && { paciente }), ...(novaAba === 'arquivos' && { aba: novaAba }) }, { replace: true })
  const [patients, setPatients] = useState<Patient[]>([])
  const [logs, setLogs] = useState<LogDeEdicao[] | null>(null)
  const [erro, setErro] = useState(false)

  useEffect(() => {
    listPatients()
      .then((lista) => setPatients([...lista].sort((a, b) => a.name.localeCompare(b.name, 'pt-BR'))))
      .catch(() => setPatients([]))
  }, [])

  useEffect(() => {
    let ativo = true
    listAllLogs(pacienteId || undefined)
      .then((l) => ativo && setLogs(l))
      .catch(() => ativo && setErro(true))
    return () => {
      ativo = false
    }
  }, [pacienteId])

  return (
    <div>
      <PageHeader
        eyebrow="Sistema"
        title="Registro de atividades"
        description="O que mudou nos relatórios e os arquivos que o sistema gerou, para conferir e baixar."
      />
      <Tabs
        items={[
          { id: 'alteracoes', label: 'Alterações' },
          { id: 'arquivos', label: 'Arquivos gerados' },
        ]}
        activeId={aba}
        onSelect={(id) => navegar(pacienteId, id)}
        style={{ marginBottom: 'var(--s-4)', flexWrap: 'wrap' }}
      />
      <Card>
        <div style={{ maxWidth: 360, marginBottom: 'var(--s-4)' }}>
          <Select
            id="filtro-paciente-logs"
            label="Paciente"
            placeholder="Todos os pacientes"
            value={pacienteId}
            options={patients.map((p) => ({ value: p.id, label: nomeParaExibicao(p.name) }))}
            onChange={(e) => navegar(e.target.value, aba)}
          />
        </div>
        {aba === 'arquivos' ? (
          <ArquivosGerados key={pacienteId} pacienteId={pacienteId} />
        ) : (
          <>
            {erro && <Alert tone="danger">Não foi possível carregar o registro de atividades.</Alert>}
            {logs === null && !erro && <p className="text-2">Carregando…</p>}
            {logs?.length === 0 && <p className="text-2">Nenhuma edição registrada{pacienteId ? ' para este paciente' : ''}.</p>}
            {logs && logs.length > 0 && (
              <div className={styles.tableWrap}>
                <table className={styles.table}>
                  <thead>
                    <tr>
                      <th>Data</th>
                      <th>Paciente</th>
                      <th>Relatório</th>
                      <th>Alteração</th>
                      <th>Por</th>
                    </tr>
                  </thead>
                  <tbody>
                    {logs.map((log) => (
                      <tr key={log.id}>
                        <td style={{ whiteSpace: 'nowrap' }}>{new Date(log.created_at).toLocaleString('pt-BR')}</td>
                        <td>
                          <Link className={styles.rowLink} to={`/pacientes/${log.patient_id}/historico`}>
                            {nomeParaExibicao(log.patient_name)}
                          </Link>
                        </td>
                        <td>
                          {log.template_name}
                          <div className="caption">{new Date(log.report_created_at).toLocaleDateString('pt-BR')}</div>
                        </td>
                        <td>
                          <strong>{ROTULO_DO_CAMPO[log.field] ?? log.field}:</strong> "{log.old_value ?? '(vazio)'}" → "{log.new_value ?? '(vazio)'}"
                        </td>
                        <td>{log.psychologist_name}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </Card>
    </div>
  )
}
