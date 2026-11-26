import { useCallback, useEffect, useState } from 'react'
import {
  createPatient,
  getPatients,
  createClinicalRecord,
  getRecordBlockchain,
  retryRecordBlockchain,
  verifyRecordBlockchain,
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

  useEffect(() => {
    loadPatients()
  }, [loadPatients])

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
          <span className="summary-label">Workspace</span>
          <strong>Research</strong>
          <span className="summary-detail">Role-based access</span>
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
