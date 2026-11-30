/**
 * Aba "Arquivos gerados" do Registro de atividades: o documento salvo e os PDFs e Words que o sistema
 * entregou, para conferir e baixar.
 */
import { useEffect, useState } from 'react'
import { Download } from 'lucide-react'
import { Link } from 'react-router-dom'
import { downloadGeneratedDocument, downloadReportDocx, downloadReportPdf, listGeneratedDocuments } from '../api/reports'
import type { ArquivoGerado } from '../api/reports'
import { Alert, Button } from '../components/ds'
import { nomeParaExibicao } from '../utils/exibicao'
import styles from './Page.module.css'

type Formato = 'pdf' | 'docx'

const NOME_DO_FORMATO: Record<Formato, string> = { pdf: 'PDF', docx: 'Word' }

function oQueAconteceu(arquivo: ArquivoGerado): string {
  if (arquivo.event === 'gerado') return 'Relatório gerado e salvo'
  if (arquivo.event === 'versao_anterior') return 'Versão anterior, guardada antes de ser substituída'
  if (arquivo.event === 'versao_atual') return 'Versão atual salva'
  return `${arquivo.format === 'docx' ? 'Word' : 'PDF'} baixado`
}

// Diz, em cada botão, de onde vem o arquivo que será baixado.
function origem(arquivo: ArquivoGerado, formato: Formato): string {
  if (arquivo.event === 'versao_atual') return 'Convertido agora'
  return (formato === 'pdf' ? arquivo.pdf_original : arquivo.docx_original) ? 'Original' : 'Reconvertido'
}

function nomeDoArquivo(arquivo: ArquivoGerado, formato: Formato): string {
  const paciente = (arquivo.patient_name?.trim() || 'sem_paciente').replace(/[^a-zA-Z0-9À-ÿ]+/g, '_')
  const sufixo = origem(arquivo, formato) === 'Reconvertido' ? '_reconvertido' : ''
  // en-CA = AAAA-MM-DD, no fuso do navegador (a mesma data que a tabela mostra).
  const data = new Date(arquivo.created_at).toLocaleDateString('en-CA')
  return `Relatorio_${paciente}_${data}${sufixo}.${formato}`
}

function Hipoteses({ lista }: { lista: string[] | null }) {
  if (!lista) return <span className="caption">Não registradas</span>
  if (lista.length === 0) return <span className="caption">Nenhuma marcada</span>
  return (
    <>
      {lista.map((hipotese, i) => (
        <div key={i}>{hipotese}</div>
      ))}
    </>
  )
}

export default function ArquivosGerados({ pacienteId }: { pacienteId: string }) {
  const [arquivos, setArquivos] = useState<ArquivoGerado[] | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [baixando, setBaixando] = useState<string | null>(null)

  useEffect(() => {
    let ativo = true
    listGeneratedDocuments(pacienteId || undefined)
      .then((lista) => ativo && setArquivos(lista))
      .catch(() => ativo && setErro('Não foi possível carregar os arquivos gerados.'))
    return () => {
      ativo = false
    }
  }, [pacienteId])

  async function baixar(arquivo: ArquivoGerado, formato: Formato) {
    setErro(null)
    setBaixando(`${arquivo.id}-${formato}`)
    const nome = nomeDoArquivo(arquivo, formato)
    try {
      if (arquivo.event !== 'versao_atual') await downloadGeneratedDocument(arquivo.id, formato, nome)
      else if (formato === 'pdf') await downloadReportPdf(arquivo.report_id!, nome)
      else await downloadReportDocx(arquivo.report_id!, nome)
    } catch (e) {
      setErro(e instanceof Error ? e.message : 'Não foi possível baixar o arquivo.')
    } finally {
      setBaixando(null)
    }
  }

  return (
    <>
      <p className="caption" style={{ marginBottom: 'var(--s-4)' }}>
        “Original” é o mesmo arquivo que o sistema entregou. “Reconvertido” é um arquivo feito agora a partir do conteúdo
        guardado e pode ter diferenças. “Convertido agora” vale para laudos antigos, que ainda não tinham arquivo
        guardado. As mudanças que você faz no Word depois de baixar não aparecem aqui.
      </p>
      {erro && <Alert tone="danger">{erro}</Alert>}
      {arquivos === null && !erro && <p className="text-2">Carregando…</p>}
      {arquivos?.length === 0 && <p className="text-2">Nenhum arquivo gerado{pacienteId ? ' para este paciente' : ''}.</p>}
      {arquivos && arquivos.length > 0 && (
        <div className={styles.tableWrap}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Data</th>
                <th>Paciente</th>
                <th>O que aconteceu</th>
                <th>Hipóteses marcadas</th>
                <th>Versão do gerador</th>
                <th>Baixar</th>
              </tr>
            </thead>
            <tbody>
              {arquivos.map((arquivo) => (
                <tr key={arquivo.id}>
                  <td style={{ whiteSpace: 'nowrap' }}>
                    {new Date(arquivo.created_at).toLocaleString('pt-BR')}
                    {arquivo.event === 'versao_atual' && <div className="caption">criação do laudo</div>}
                  </td>
                  <td>
                    {arquivo.patient_id ? (
                      <Link className={styles.rowLink} to={`/pacientes/${arquivo.patient_id}/historico`}>
                        {nomeParaExibicao(arquivo.patient_name ?? '')}
                      </Link>
                    ) : (
                      'Sem paciente'
                    )}
                  </td>
                  <td>{oQueAconteceu(arquivo)}</td>
                  <td>
                    <Hipoteses lista={arquivo.hypotheses} />
                  </td>
                  <td style={{ whiteSpace: 'nowrap' }}>{arquivo.generator_version ?? 'Sem versão'}</td>
                  <td>
                    <div className={`${styles.rowActions} ${styles.rowActionsEnd}`}>
                      {(['pdf', 'docx'] as const).map((formato) => {
                        const idDaOrigem = `origem-${arquivo.id}-${formato}`
                        return (
                          <div key={formato}>
                            <Button
                              variant="secondary"
                              size="sm"
                              icon={<Download aria-hidden="true" />}
                              loading={baixando === `${arquivo.id}-${formato}`}
                              loadingLabel="Baixando…"
                              aria-describedby={idDaOrigem}
                              onClick={() => baixar(arquivo, formato)}
                            >
                              {NOME_DO_FORMATO[formato]}
                            </Button>
                            <div id={idDaOrigem} className="caption">
                              {origem(arquivo, formato)}
                            </div>
                          </div>
                        )
                      })}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
