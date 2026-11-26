import { useCallback, useEffect, useState } from 'react'
import {
  createPatient,
  getPatients,
} from '../services/patientService'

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
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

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
  let cancelled = false

  getPatients()
    .then((data) => {
      if (!cancelled) {
        setPatients(data.patients || [])
      }
    })
    .catch((err) => {
      if (!cancelled) {
        setError(err.message || 'Unable to load patient records.')
      }
    })
    .finally(() => {
      if (!cancelled) {
        setLoading(false)
      }
    })

  return () => {
    cancelled = true
  }
}, [])

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setSuccess('')

    const normalizedCode = patientCode.trim().toUpperCase()

    if (!/^[A-Z0-9_-]{3,64}$/.test(normalizedCode)) {
      setError(
        'Patient code must contain 3–64 characters: letters, numbers, hyphens, or underscores.'
      )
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

  const activePatients = patients.filter(
    (patient) => patient.is_active
  ).length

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
          <strong>{loading ? '—' : activePatients}</strong>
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
            <p>
              Create a pseudonymous patient record for research purposes.
            </p>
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
              placeholder="Example: SYN_PATIENT_001"
              minLength={3}
              maxLength={64}
              pattern="[A-Za-z0-9_-]{3,64}"
              required
            />
            <small>
              Use 3–64 letters, numbers, hyphens, or underscores.
            </small>
          </div>

          <button
            type="submit"
            className="primary-button"
            disabled={submitting}
          >
            {submitting ? 'Registering...' : 'Register patient'}
          </button>
        </form>

        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}

        {success && (
          <p className="form-success" role="status">
            {success}
          </p>
        )}
      </section>

      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Patient records</h2>
            <p>Authorized pseudonymous healthcare records.</p>
          </div>

          <button
            type="button"
            className="secondary-button"
            onClick={loadPatients}
            disabled={loading}
          >
            {loading ? 'Loading...' : 'Refresh'}
          </button>
        </div>

        {loading ? (
          <p className="patient-empty">Loading patient records...</p>
        ) : patients.length === 0 ? (
          <p className="patient-empty">
            No patient records found. Register a synthetic patient to begin.
          </p>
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
                      {patient.has_patient_account
                        ? 'Linked'
                        : 'Not linked'}
                    </td>
                    <td>{formatDate(patient.created_at)}</td>
                    <td>
                      {patient.is_active ? 'Active' : 'Inactive'}
                    </td>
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
            <h2>Research tools</h2>
            <p>Additional modules planned for integration.</p>
          </div>
        </div>

        <div className="dashboard-grid">
          <article className="module-card">
            <div className="module-icon" aria-hidden="true">✓</div>
            <h3>Consent Management</h3>
            <p>Review patient consent and access permissions.</p>
            <span className="module-status">Integration pending</span>
          </article>

          <article className="module-card">
            <div className="module-icon" aria-hidden="true">⌁</div>
            <h3>Disease Prediction</h3>
            <p>Access the disease prediction workspace.</p>
            <span className="module-status">Integration pending</span>
          </article>

          <article className="module-card">
            <div className="module-icon" aria-hidden="true">◇</div>
            <h3>Data Integrity</h3>
            <p>Review record integrity and verification information.</p>
            <span className="module-status">Integration pending</span>
          </article>
        </div>
      </section>
    </main>
  )
}
