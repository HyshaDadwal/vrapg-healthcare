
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

  return new Date(value).toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  })
}

function formatDateTime(value) {
  if (!value) return '—'

  return new Date(value).toLocaleString('en-IN', {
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
      setError('Patient code must contain 3–64 valid characters.')
      return
    }

    setSubmitting(true)

    try {
      await createPatient(normalizedCode)
      setPatientCode('')
      setSuccess('Synthetic patient registered successfully.')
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
      setRecordError('Please select a patient.')
      return
    }

    const numericData = {}

    for (const [key, value] of Object.entries(recordData)) {
      if (value.trim() === '' || !Number.isFinite(Number(value))) {
        setRecordError(`Please enter a valid number for ${key}.`)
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
        `Clinical record #${result.record.id} created successfully. Blockchain status: ${result.blockchain.status}.`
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

      setRecordSuccess(`Blockchain anchoring succeeded for record #${recordId}.`)
    } catch (err) {
      setRecordError(err.message || 'Blockchain retry failed.')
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
        `Record #${recordId} verification: ${result.verification_status}.`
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
      setPredictionError(err.message || 'Prediction could not be completed.')
    } finally {
      setPredictionLoading(false)
      await loadAudits()
    }
  }

  return (
    <main className="dashboard-page">
      <section className="dashboard-welcome">
        <div>
          <p className="eyebrow">RESEARCHER WORKSPACE</p>
          <h1>Research Dashboard</h1>
          <p className="dashboard-description">
            Manage authorized healthcare information, patient records,
            and research tools.
          </p>
        </div>
        <span className="role-chip">Researcher</span>
      </section>

      <section className="dashboard-summary">
        <article className="summary-card">
          <span className="summary-label">Total patient records</span>
          <strong>{loading ? '—' : patients.length}</strong>
          <span className="summary-detail">Registered records</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Active records</span>
          <strong>{loading ? '—' : activePatients.length}</strong>
          <span className="summary-detail">Currently active</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Prediction audits</span>
          <strong>{auditLoading ? '—' : predictionAudits.length}</strong>
          <span className="summary-detail">Recent researcher requests</span>
        </article>
      </section>

      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Register synthetic patient</h2>
            <p>Create a pseudonymous patient record for research.</p>
          </div>
        </div>

        <form className="patient-form" onSubmit={handleSubmit}>
          <div className="patient-form-field">
            <label htmlFor="patientCode">Patient code</label>
            <input
              id="patientCode"
              type="text"
              value={patientCode}
              onChange={(event) => setPatientCode(event.target.value)}
              placeholder="Example: SYN_PATIENT_002"
              minLength={3}
              maxLength={64}
              pattern="[A-Za-z0-9_-]{3,64}"
              required
            />
          </div>

          <button className="primary-button" disabled={submitting}>
            {submitting ? 'Registering...' : 'Register patient'}
          </button>
        </form>

        {error && <p className="form-error" role="alert">{error}</p>}
        {success && <p className="form-success" role="status">{success}</p>}
      </section>

      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Create synthetic clinical record</h2>
            <p>
              Enter illustrative PIMA benchmark features for research testing.
              These are not real patient measurements.
            </p>
          </div>
        </div>

        <form className="patient-form" onSubmit={handleRecordSubmit}>
          <div className="patient-form-field">
            <label htmlFor="recordPatient">Patient</label>
            <select
              id="recordPatient"
              value={selectedPatient}
              onChange={(event) => setSelectedPatient(event.target.value)}
              required
            >
              <option value="">Select patient</option>
              {activePatients.map((patient) => (
                <option key={patient.id} value={patient.id}>
                  {patient.patient_code} (ID: {patient.id})
                </option>
              ))}
            </select>
          </div>

          <div className="dashboard-grid">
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
            {recordSubmitting ? 'Creating record...' : 'Create clinical record'}
          </button>
        </form>

        {recordError && (
          <p className="form-error" role="alert">{recordError}</p>
        )}
        {recordSuccess && (
          <p className="form-success" role="status">{recordSuccess}</p>
        )}

        {lastCreatedRecordId && (
          <div className="dashboard-section">
            <h3>Blockchain management — Record #{lastCreatedRecordId}</h3>

            <p>
              Status:{' '}
              <strong>
                {blockchainRecords[lastCreatedRecordId]?.status || 'Loading...'}
              </strong>
            </p>

            {blockchainRecords[lastCreatedRecordId]?.transaction_id && (
              <p>
                Transaction ID:{' '}
                {blockchainRecords[lastCreatedRecordId].transaction_id}
              </p>
            )}

            <div className="patient-form">
              <button
                type="button"
                className="secondary-button"
                onClick={() => loadBlockchainStatus(lastCreatedRecordId)}
                disabled={blockchainLoading}
              >
                Refresh status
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
                    : 'Retry anchoring'}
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
                    ? 'Verifying...'
                    : 'Verify on blockchain'}
                </button>
              )}
            </div>
          </div>
        )}
      </section>

      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Diabetes prediction</h2>
            <p>
              Run the prediction workflow on the most recently created
              clinical record.
            </p>
          </div>
        </div>

        {lastCreatedRecordId ? (
          <>
            <div className="patient-empty">
              Selected clinical record: <strong>#{lastCreatedRecordId}</strong>
              <p>
                The backend evaluates governance and clinical admission
                checks before allowing the prediction model to execute.
              </p>

              <button
                type="button"
                className="primary-button"
                onClick={handleRunPrediction}
                disabled={predictionLoading}
              >
                {predictionLoading ? 'Evaluating and predicting...' : 'Run diabetes prediction'}
              </button>
            </div>

            {predictionError && (
              <p className="form-error" role="alert">{predictionError}</p>
            )}

            {predictionResult && (
              <div className="dashboard-section">
                <h3>Prediction result — Record #{predictionResult.record_id}</h3>

                <p>
                  Admission decision:{' '}
                  <strong>{getAdmissionDetails(predictionResult)}</strong>
                </p>
                {predictionResult.admission?.checks && (
                  <div className="dashboard-section">
                     <h3>Admission check details</h3>

                     {Object.entries(predictionResult.admission.checks).map(
                       ([checkName, check]) => (
                         <div key={checkName}>
                           <p>
                             <strong>
                               {checkName.replaceAll('_', ' ').toUpperCase()}:
                               {' '}{check.status}
                             </strong>
                           </p>
                           <p className="summary-detail">{check.reason}</p>
                         </div>
                       )
                     )}
                  </div>
                )}

                {predictionResult.prediction_executed ? (
                  <>
                    <p>
                      Prediction model:{' '}
                      <strong>{predictionResult.prediction?.model || '—'}</strong>
                    </p>

                    <p>
                      Estimated probability:{' '}
                      <strong>
                        {formatPercentage(
                          predictionResult.prediction?.estimated_probability
                        )}
                      </strong>
                    </p>

                    <p>
                      Model confidence:{' '}
                      <strong>
                        {formatPercentage(
                          predictionResult.prediction?.confidence
                        )}
                      </strong>
                    </p>

                    <p>
                      Prediction decision:{' '}
                      <strong>
                        {predictionResult.prediction?.prediction_decision || '—'}
                      </strong>
                    </p>

                    <p>
                      Predicted class:{' '}
                      <strong>
                        {predictionResult.prediction?.predicted_label ||
                          'No classification issued'}
                      </strong>
                    </p>

                    {predictionResult.prediction?.prediction_decision === 'ABSTAIN' && (
                      <p className="form-error">
                        The model withheld its classification because
                        confidence did not meet the required threshold.
                      </p>
                    )}

                    <p className="summary-detail">
                      Classification threshold: 50%. Confidence threshold: 80%.
                    </p>

                    <p>
                      {predictionResult.prediction?.disclaimer}
                    </p>
                  </>
                ) : (
                  <p className="form-error">
                    Prediction was not executed because the record did not
                    receive an ADMIT decision. No classification was generated.
                  </p>
                )}
              </div>
            )}
          </>
        ) : (
          <p className="patient-empty">
            Create a clinical record first to enable prediction.
          </p>
        )}

        <p className="summary-detail">
          Research prototype using the PIMA benchmark dataset.
          Results are experimental and are not a clinical diagnosis.
        </p>
      </section>

      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Prediction audit history</h2>
            <p>
              Recent prediction requests submitted by your researcher account.
            </p>
          </div>

          <button
            type="button"
            className="secondary-button"
            onClick={loadAudits}
            disabled={auditLoading}
          >
            {auditLoading ? 'Refreshing...' : 'Refresh audits'}
          </button>
        </div>

        {auditError && (
          <p className="form-error" role="alert">{auditError}</p>
        )}

        {auditLoading ? (
          <p className="patient-empty">Loading prediction audits...</p>
        ) : predictionAudits.length === 0 ? (
          <p className="patient-empty">No prediction audit entries found.</p>
        ) : (
          <div className="patient-table-wrapper">
            <table className="patient-table">
              <thead>
                <tr>
                  <th>Audit ID</th>
                  <th>Record ID</th>
                  <th>Requested at</th>
                  <th>Admission</th>
                  <th>Executed</th>
                  <th>Model</th>
                  <th>Probability</th>
                  <th>Confidence</th>
                  <th>Decision</th>
                  <th>Predicted class</th>
                  <th>HTTP status</th>
                </tr>
              </thead>
              <tbody>
                {predictionAudits.map((audit) => (
                  <tr key={audit.id}>
                    <td>#{audit.id}</td>
                    <td>#{audit.requested_record_id}</td>
                    <td>{formatDateTime(audit.requested_at)}</td>
                    <td>{audit.admission_decision || '—'}</td>
                    <td>{audit.prediction_executed ? 'Yes' : 'No'}</td>
                    <td>{audit.model_name || '—'}</td>
                    <td>{formatPercentage(audit.estimated_probability)}</td>
                    <td>{formatPercentage(audit.confidence)}</td>
                    <td>{audit.prediction_decision || '—'}</td>
                    <td>
                      {audit.predicted_class === null ||
                      audit.predicted_class === undefined
                        ? '—'
                        : audit.predicted_class === 1
                          ? 'Positive'
                          : 'Negative'}
                    </td>
                    <td>{audit.http_status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Patient records</h2>
            <p>Registered pseudonymous healthcare records.</p>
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
          <p className="patient-empty">Loading patient records...</p>
        ) : patients.length === 0 ? (
          <p className="patient-empty">No patient records found.</p>
        ) : (
          <div className="patient-table-wrapper">
            <table className="patient-table">
              <thead>
                <tr>
                  <th>Record ID</th>
                  <th>Patient code</th>
                  <th>Source</th>
                  <th>Account</th>
                  <th>Registered</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {patients.map((patient) => (
                  <tr key={patient.id}>
                    <td>#{patient.id}</td>
                    <td>{patient.patient_code}</td>
                    <td>{patient.source}</td>
                    <td>
                      {patient.has_patient_account ? 'Linked' : 'Not linked'}
                    </td>
                    <td>{formatDate(patient.created_at)}</td>
                    <td>{patient.is_active ? 'Active' : 'Inactive'}</td>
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
