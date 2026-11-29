import { useCallback, useEffect, useState } from 'react'
import {
  createPatient,
  getPatients,
  createClinicalRecord,
  getRecordBlockchain,
  retryRecordBlockchain,
  verifyRecordBlockchain,
  runPrediction,
  getPredictionAudits,
} from '../services/patientService'

const initialRecord = {
  Pregnancies: '2',
  Glucose: '120',
  BloodPressure: '70',
  SkinThickness: '25',
  Insulin: '80',
  BMI: '28.5',
  DiabetesPedigreeFunction: '0.45',
  Age: '30',
}

function formatDate(value) {
  if (!value) return '—'

  return new Date(value).toLocaleDateString('en-US', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  })
}

function formatDateTime(value) {
  if (!value) return '—'

  return new Date(value).toLocaleString('en-US', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function formatPercentage(value) {
  if (value === null || value === undefined) return '—'
  return `${(Number(value) * 100).toFixed(2)}%`
}

function getAdmissionDetails(result) {
  return result?.admission?.admission_decision ||
    result?.admission_decision ||
    'Unavailable'
}

export default function ResearcherDashboard() {
  const [patients, setPatients] = useState([])
  const [patientCode, setPatientCode] = useState('')
  const [selectedPatient, setSelectedPatient] = useState('2')
  const [recordData, setRecordData] = useState(initialRecord)

  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [recordSubmitting, setRecordSubmitting] = useState(false)

  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [recordError, setRecordError] = useState('')
  const [recordSuccess, setRecordSuccess] = useState('')

  const [blockchainRecords, setBlockchainRecords] = useState({})
  const [lastCreatedRecordId, setLastCreatedRecordId] = useState(null)
  const [blockchainLoading, setBlockchainLoading] = useState(false)
  const [blockchainAction, setBlockchainAction] = useState({})

  const [predictionResult, setPredictionResult] = useState(null)
  const [predictionLoading, setPredictionLoading] = useState(false)
  const [predictionError, setPredictionError] = useState('')

  const [predictionAudits, setPredictionAudits] = useState([])
  const [auditLoading, setAuditLoading] = useState(true)
  const [auditError, setAuditError] = useState('')

  const loadPatients = useCallback(async () => {
    setError('')

    try {
      const data = await getPatients()
      setPatients(data.patients || [])
    } catch (err) {
      setError(err.message || 'Unable to load patient records.')
    } finally {
      setLoading(false)
    }
  }, [])

  const loadAudits = useCallback(async () => {
    setAuditError('')

    try {
      const data = await getPredictionAudits(50)
      setPredictionAudits(data.audits || [])
    } catch (err) {
      setAuditError(err.message || 'Unable to load prediction audit history.')
    } finally {
      setAuditLoading(false)
    }
  }, [])

  useEffect(() => {
    loadPatients()
    loadAudits()
  }, [loadPatients, loadAudits])

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setSuccess('')

    const normalizedCode = patientCode.trim().toUpperCase()

    if (!/^[A-Z0-9_-]{3,64}$/.test(normalizedCode)) {
      setError('Patient code must contain 3–64 alphanumeric characters, hyphens, or underscores.')
      return
    }

    setSubmitting(true)

    try {
      await createPatient(normalizedCode)
      setPatientCode('')
      setSuccess('Pseudonymous patient registered successfully in registry.')
      await loadPatients()
    } catch (err) {
      setError(err.message || 'Unable to register patient.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleRecordSubmit = async (event) => {
    event.preventDefault()
    setRecordError('')
    setRecordSuccess('')
    setPredictionResult(null)
    setPredictionError('')

    if (!selectedPatient) {
      setRecordError('Please select a patient from the list.')
      return
    }

    const numericData = {}

    for (const [key, value] of Object.entries(recordData)) {
      if (value.trim() === '' || !Number.isFinite(Number(value))) {
        setRecordError(`Please enter a valid numeric value for ${key}.`)
        return
      }

      numericData[key] = Number(value)
    }

    setRecordSubmitting(true)

    try {
      const result = await createClinicalRecord(
        selectedPatient,
        numericData
      )

      setLastCreatedRecordId(result.record.id)

      setRecordSuccess(
        `Clinical record #${result.record.id} created securely. Blockchain anchor status: ${result.blockchain.status}.`
      )

      await loadBlockchainStatus(result.record.id)
    } catch (err) {
      setRecordError(err.message || 'Unable to create clinical record.')
    } finally {
      setRecordSubmitting(false)
    }
  }

  const activePatients = patients.filter(
    (patient) => patient.is_active
  )

  const loadBlockchainStatus = async (recordId) => {
    setBlockchainLoading(true)

    try {
      const result = await getRecordBlockchain(recordId)
      setBlockchainRecords((previous) => ({
        ...previous,
        [recordId]: result.blockchain,
      }))
    } catch (err) {
      setRecordError(err.message || 'Unable to load blockchain status.')
    } finally {
      setBlockchainLoading(false)
    }
  }

  const handleBlockchainRetry = async (recordId) => {
    setBlockchainAction((previous) => ({
      ...previous,
      [recordId]: 'retrying',
    }))
    setRecordError('')
    setRecordSuccess('')

    try {
      const result = await retryRecordBlockchain(recordId)

      setBlockchainRecords((previous) => ({
        ...previous,
        [recordId]: result.blockchain,
      }))

      setRecordSuccess(`Blockchain anchoring completed for record #${recordId}.`)
    } catch (err) {
      setRecordError(err.message || 'Blockchain anchoring retry failed.')
      await loadBlockchainStatus(recordId)
    } finally {
      setBlockchainAction((previous) => ({
        ...previous,
        [recordId]: '',
      }))
    }
  }

  const handleBlockchainVerify = async (recordId) => {
    setBlockchainAction((previous) => ({
      ...previous,
      [recordId]: 'verifying',
    }))
    setRecordError('')
    setRecordSuccess('')

    try {
      const result = await verifyRecordBlockchain(recordId)
      setRecordSuccess(
        `Record #${recordId} ledger verification: ${result.verification_status}.`
      )
    } catch (err) {
      setRecordError(err.message || 'Blockchain verification failed.')
    } finally {
      setBlockchainAction((previous) => ({
        ...previous,
        [recordId]: '',
      }))
    }
  }

  const handleRunPrediction = async () => {
    if (!lastCreatedRecordId) return

    setPredictionLoading(true)
    setPredictionError('')
    setPredictionResult(null)

    try {
      const result = await runPrediction(lastCreatedRecordId)
      setPredictionResult(result)
    } catch (err) {
      setPredictionError(err.message || 'Prediction execution encountered an error.')
    } finally {
      setPredictionLoading(false)
      await loadAudits()
    }
  }

  return (
    <main className="dashboard-page">
      <section className="dashboard-welcome">
        <div>
          <p className="eyebrow">RESEARCH INTELLIGENCE</p>
          <h1>Clinical Research Dashboard</h1>
          <p className="dashboard-description">
            Manage pseudonymous patient cohorts, anchor verifiable health records on the blockchain ledger, and run calibrated clinical prediction models with zero-trust governance.
          </p>
        </div>
        <span className="role-chip">Verified Researcher</span>
      </section>

      <section className="dashboard-summary">
        <article className="summary-card">
          <span className="summary-label">Total Patient Cohort</span>
          <strong>{loading ? '—' : patients.length}</strong>
          <span className="summary-detail">Pseudonymous patient records</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Active for Studies</span>
          <strong>{loading ? '—' : activePatients.length}</strong>
          <span className="summary-detail">Consent-enabled subjects</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Prediction Audits</span>
          <strong>{auditLoading ? '—' : predictionAudits.length}</strong>
          <span className="summary-detail">Verifiable ML evaluations</span>
        </article>
      </section>

      {/* PATIENT REGISTRATION */}
      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Register Synthetic Patient</h2>
            <p>Enroll a privacy-preserving pseudonymous patient identifier for research testing.</p>
          </div>
        </div>

        <form className="patient-form" onSubmit={handleSubmit}>
          <div className="patient-form-field">
            <label htmlFor="patientCode">Patient Identifier Code</label>
            <input
              id="patientCode"
              type="text"
              value={patientCode}
              onChange={(event) => setPatientCode(event.target.value)}
              placeholder="e.g. SYN_PATIENT_104"
              minLength={3}
              maxLength={64}
              pattern="[A-Za-z0-9_-]{3,64}"
              required
            />
          </div>

          <button className="primary-button" disabled={submitting}>
            {submitting ? 'Registering...' : 'Register Patient'}
          </button>
        </form>

        {error && <p className="form-error" role="alert">{error}</p>}
        {success && <p className="form-success" role="status">{success}</p>}
      </section>

      {/* CREATE CLINICAL RECORD */}
      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Generate Clinical Record</h2>
            <p>Input calibrated diagnostic indicators (PIMA benchmark suite) to store and anchor securely.</p>
          </div>
        </div>

        <form onSubmit={handleRecordSubmit}>
          <div style={{ marginBottom: '20px' }}>
            <label style={{ display: 'block', fontSize: '12px', fontWeight: 700, color: 'var(--slate-700)', textTransform: 'uppercase', marginBottom: '8px' }} htmlFor="recordPatient">
              Select Patient Cohort Subject
            </label>
            <select
              id="recordPatient"
              value={selectedPatient}
              onChange={(event) => setSelectedPatient(event.target.value)}
              required
              style={{
                width: '100%',
                padding: '11px 14px',
                borderRadius: 'var(--radius-sm)',
                border: '1px solid var(--border-light)',
                background: 'white',
                color: 'var(--slate-900)',
                fontSize: '14px',
                fontWeight: 500,
              }}
            >
              <option value="">-- Choose a patient --</option>
              {activePatients.map((patient) => (
                <option key={patient.id} value={patient.id}>
                  {patient.patient_code} (ID: #{patient.id})
                </option>
              ))}
            </select>
          </div>

          <div className="dashboard-grid" style={{ marginBottom: '20px' }}>
            {Object.entries(recordData).map(([key, value]) => (
              <div className="patient-form-field" key={key}>
                <label htmlFor={`feature-${key}`}>{key}</label>
                <input
                  id={`feature-${key}`}
                  type="number"
                  step="any"
                  value={value}
                  onChange={(event) =>
                    setRecordData((previous) => ({
                      ...previous,
                      [key]: event.target.value,
                    }))
                  }
                  required
                />
              </div>
            ))}
          </div>

          <button
            type="submit"
            className="primary-button"
            disabled={recordSubmitting || loading || activePatients.length === 0}
          >
            {recordSubmitting ? 'Securing & Anchoring Record...' : 'Create & Anchor Clinical Record'}
          </button>
        </form>

        {recordError && (
          <p className="form-error" role="alert" style={{ marginTop: '16px' }}>{recordError}</p>
        )}
        {recordSuccess && (
          <p className="form-success" role="status" style={{ marginTop: '16px' }}>{recordSuccess}</p>
        )}

        {/* BLOCKCHAIN MANAGEMENT */}
        {lastCreatedRecordId && (
          <div style={{ marginTop: '24px', padding: '20px', background: 'var(--slate-50)', borderRadius: 'var(--radius-md)', border: '1px solid var(--slate-200)' }}>
            <h3 style={{ margin: '0 0 12px', fontSize: '15px', color: 'var(--slate-900)' }}>
              Blockchain Anchor Status · Record #{lastCreatedRecordId}
            </h3>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '20px', marginBottom: '16px', fontSize: '13px' }}>
              <div>
                <span style={{ color: 'var(--text-muted)' }}>Status: </span>
                <strong style={{
                  padding: '2px 8px',
                  borderRadius: 'var(--radius-full)',
                  background: blockchainRecords[lastCreatedRecordId]?.status === 'anchored' ? 'var(--emerald-light)' : 'var(--amber-light)',
                  color: blockchainRecords[lastCreatedRecordId]?.status === 'anchored' ? 'var(--emerald)' : 'var(--amber)',
                  textTransform: 'uppercase',
                  fontSize: '11px',
                }}>
                  {blockchainRecords[lastCreatedRecordId]?.status || 'Querying...'}
                </strong>
              </div>

              {blockchainRecords[lastCreatedRecordId]?.transaction_id && (
                <div>
                  <span style={{ color: 'var(--text-muted)' }}>TxID: </span>
                  <code style={{ fontFamily: 'var(--font-mono)', fontSize: '12px', background: 'white', padding: '2px 6px', borderRadius: '4px', border: '1px solid var(--border-light)' }}>
                    {blockchainRecords[lastCreatedRecordId].transaction_id}
                  </code>
                </div>
              )}
            </div>

            <div style={{ display: 'flex', gap: '10px' }}>
              <button
                type="button"
                className="secondary-button"
                onClick={() => loadBlockchainStatus(lastCreatedRecordId)}
                disabled={blockchainLoading}
              >
                Refresh Anchor
              </button>

              {['failed', 'pending'].includes(
                blockchainRecords[lastCreatedRecordId]?.status
              ) && (
                <button
                  type="button"
                  className="primary-button"
                  onClick={() => handleBlockchainRetry(lastCreatedRecordId)}
                  disabled={!!blockchainAction[lastCreatedRecordId]}
                >
                  {blockchainAction[lastCreatedRecordId] === 'retrying'
                    ? 'Retrying...'
                    : 'Retry Anchoring'}
                </button>
              )}

              {blockchainRecords[lastCreatedRecordId]?.status === 'anchored' && (
                <button
                  type="button"
                  className="primary-button"
                  onClick={() => handleBlockchainVerify(lastCreatedRecordId)}
                  disabled={!!blockchainAction[lastCreatedRecordId]}
                >
                  {blockchainAction[lastCreatedRecordId] === 'verifying'
                    ? 'Verifying Ledger...'
                    : 'Verify Proof on Ledger'}
                </button>
              )}
            </div>
          </div>
        )}
      </section>

      {/* PREDICTION SECTION */}
      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Clinical Risk Prediction Workflow</h2>
            <p>Deploy calibrated AI model against the anchored record under patient consent controls.</p>
          </div>
        </div>

        {lastCreatedRecordId ? (
          <div>
            <div className="patient-empty" style={{ background: 'var(--primary-subtle)', borderColor: 'var(--primary-border)' }}>
              <p style={{ margin: '0 0 12px', color: 'var(--slate-800)', fontWeight: 600 }}>
                Selected Target Record: <span style={{ color: 'var(--primary)', fontWeight: 800 }}>#{lastCreatedRecordId}</span>
              </p>
              <p style={{ maxWidth: '600px', margin: '0 auto 16px', color: 'var(--text-muted)', fontSize: '13px' }}>
                Automated multi-point admission validation checks cryptographic signatures, researcher consent tokens, and feature range validity prior to executing the inference engine.
              </p>

              <button
                type="button"
                className="primary-button"
                onClick={handleRunPrediction}
                disabled={predictionLoading}
              >
                {predictionLoading ? 'Evaluating Governance & Model...' : 'Execute Calibrated Prediction'}
              </button>
            </div>

            {predictionError && (
              <p className="form-error" role="alert" style={{ marginTop: '16px' }}>{predictionError}</p>
            )}

            {predictionResult && (
              <div style={{ marginTop: '24px', padding: '24px', background: 'white', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-light)', boxShadow: 'var(--shadow-sm)' }}>
                <h3 style={{ margin: '0 0 16px', color: 'var(--slate-900)', fontSize: '16px' }}>
                  Inference Evaluation Summary · Record #{predictionResult.record_id}
                </h3>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '16px', marginBottom: '20px' }}>
                  <div style={{ padding: '14px', background: 'var(--slate-50)', borderRadius: 'var(--radius-sm)' }}>
                    <span style={{ fontSize: '11px', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 600 }}>Admission Status</span>
                    <p style={{ margin: '6px 0 0', fontSize: '16px', fontWeight: 800, color: 'var(--slate-900)' }}>
                      {getAdmissionDetails(predictionResult)}
                    </p>
                  </div>

                  {predictionResult.prediction_executed && (
                    <>
                      <div style={{ padding: '14px', background: 'var(--slate-50)', borderRadius: 'var(--radius-sm)' }}>
                        <span style={{ fontSize: '11px', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 600 }}>Estimated Probability</span>
                        <p style={{ margin: '6px 0 0', fontSize: '16px', fontWeight: 800, color: 'var(--primary)' }}>
                          {formatPercentage(predictionResult.prediction?.estimated_probability)}
                        </p>
                      </div>

                      <div style={{ padding: '14px', background: 'var(--slate-50)', borderRadius: 'var(--radius-sm)' }}>
                        <span style={{ fontSize: '11px', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 600 }}>Confidence Score</span>
                        <p style={{ margin: '6px 0 0', fontSize: '16px', fontWeight: 800, color: 'var(--accent)' }}>
                          {formatPercentage(predictionResult.prediction?.confidence)}
                        </p>
                      </div>

                      <div style={{ padding: '14px', background: 'var(--slate-50)', borderRadius: 'var(--radius-sm)' }}>
                        <span style={{ fontSize: '11px', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 600 }}>Model Decision</span>
                        <p style={{ margin: '6px 0 0', fontSize: '16px', fontWeight: 800, color: 'var(--slate-900)' }}>
                          {predictionResult.prediction?.prediction_decision || '—'}
                        </p>
                      </div>
                    </>
                  )}
                </div>

                {predictionResult.admission?.checks && (
                  <div style={{ marginBottom: '20px', padding: '16px', background: 'var(--slate-50)', borderRadius: 'var(--radius-sm)' }}>
                    <h4 style={{ margin: '0 0 10px', fontSize: '13px', textTransform: 'uppercase', color: 'var(--slate-700)' }}>Governance Checks</h4>
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '10px' }}>
                      {Object.entries(predictionResult.admission.checks).map(([checkName, check]) => (
                        <div key={checkName} style={{ fontSize: '12px' }}>
                          <span style={{ fontWeight: 700, color: 'var(--slate-800)' }}>
                            {checkName.replaceAll('_', ' ').toUpperCase()}:{' '}
                          </span>
                          <span style={{ color: check.status === 'PASS' ? 'var(--emerald)' : 'var(--amber)', fontWeight: 600 }}>
                            {check.status}
                          </span>
                          <p style={{ margin: '2px 0 0', color: 'var(--text-muted)', fontSize: '11px' }}>{check.reason}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {!predictionResult.prediction_executed && (
                  <p className="form-error">
                    Inference was halted by admission protocol because prerequisites were not met. No clinical risk prediction generated.
                  </p>
                )}

                {predictionResult.prediction?.disclaimer && (
                  <p style={{ margin: '14px 0 0', fontSize: '11px', color: 'var(--text-light)', fontStyle: 'italic' }}>
                    {predictionResult.prediction.disclaimer}
                  </p>
                )}
              </div>
            )}
          </div>
        ) : (
          <p className="patient-empty">
            Generate or select a clinical record first to initiate automated prediction evaluation.
          </p>
        )}
      </section>

      {/* AUDIT LOG TABLE */}
      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Prediction Audit Log</h2>
            <p>Immutable verifiable log of clinical inference executions performed under your account.</p>
          </div>

          <button
            type="button"
            className="secondary-button"
            onClick={loadAudits}
            disabled={auditLoading}
          >
            {auditLoading ? 'Refreshing...' : 'Refresh Audits'}
          </button>
        </div>

        {auditError && (
          <p className="form-error" role="alert">{auditError}</p>
        )}

        {auditLoading ? (
          <p className="patient-empty">Loading audit records...</p>
        ) : predictionAudits.length === 0 ? (
          <p className="patient-empty">No prediction audit entries logged for this account.</p>
        ) : (
          <div className="patient-table-wrapper">
            <table className="patient-table">
              <thead>
                <tr>
                  <th>Audit ID</th>
                  <th>Record Ref</th>
                  <th>Timestamp</th>
                  <th>Admission</th>
                  <th>Executed</th>
                  <th>Model Architecture</th>
                  <th>Probability</th>
                  <th>Confidence</th>
                  <th>Decision</th>
                  <th>Class Result</th>
                  <th>Status Code</th>
                </tr>
              </thead>
              <tbody>
                {predictionAudits.map((audit) => (
                  <tr key={audit.id}>
                    <td><strong>#{audit.id}</strong></td>
                    <td>#{audit.requested_record_id}</td>
                    <td>{formatDateTime(audit.requested_at)}</td>
                    <td>
                      <span className={`badge-status ${audit.admission_decision === 'ADMIT' ? 'active' : 'inactive'}`}>
                        {audit.admission_decision || '—'}
                      </span>
                    </td>
                    <td>{audit.prediction_executed ? 'Yes' : 'No'}</td>
                    <td>{audit.model_name || '—'}</td>
                    <td><strong>{formatPercentage(audit.estimated_probability)}</strong></td>
                    <td>{formatPercentage(audit.confidence)}</td>
                    <td>
                      <span style={{ fontWeight: 600 }}>{audit.prediction_decision || '—'}</span>
                    </td>
                    <td>
                      {audit.predicted_class === null || audit.predicted_class === undefined
                        ? '—'
                        : audit.predicted_class === 1
                          ? <span className="badge-status positive">Positive</span>
                          : <span className="badge-status negative">Negative</span>
                      }
                    </td>
                    <td><code style={{ fontSize: '11px' }}>{audit.http_status}</code></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* REGISTERED PATIENTS TABLE */}
      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Registered Patient Cohorts</h2>
            <p>Active pseudonymous patient cohort entries available for clinical studies.</p>
          </div>

          <button
            type="button"
            className="secondary-button"
            onClick={loadPatients}
            disabled={loading}
          >
            Refresh
          </button>
        </div>

        {loading ? (
          <p className="patient-empty">Loading patient registry...</p>
        ) : patients.length === 0 ? (
          <p className="patient-empty">No patient cohort records found.</p>
        ) : (
          <div className="patient-table-wrapper">
            <table className="patient-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Patient Code</th>
                  <th>Data Source</th>
                  <th>Portal Account</th>
                  <th>Enrolled Date</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {patients.map((patient) => (
                  <tr key={patient.id}>
                    <td><strong>#{patient.id}</strong></td>
                    <td><code>{patient.patient_code}</code></td>
                    <td>{patient.source}</td>
                    <td>{patient.has_patient_account ? 'Linked' : 'Unlinked'}</td>
                    <td>{formatDate(patient.created_at)}</td>
                    <td>
                      <span className={`badge-status ${patient.is_active ? 'active' : 'inactive'}`}>
                        {patient.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  )
}
