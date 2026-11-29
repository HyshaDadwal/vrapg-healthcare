import { useEffect, useState } from 'react'
import {
  getMyRecords,
  getMyConsents,
  getMyPredictionHistory,
  grantConsent,
  revokeConsent,
} from '../services/patientPortalService'

function formatDate(value) {
  if (!value) return 'Not available'

  const date = new Date(value)

  return Number.isNaN(date.getTime())
    ? 'Not available'
    : date.toLocaleString('en-US', {
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      })
}

function formatPercentage(value) {
  return typeof value === 'number'
    ? `${(value * 100).toFixed(1)}%`
    : 'Not available'
}

export default function PatientDashboard() {
  const [records, setRecords] = useState([])
  const [consents, setConsents] = useState([])
  const [predictions, setPredictions] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [consentMessage, setConsentMessage] = useState('')
  const [researcherEmail, setResearcherEmail] = useState('')
  const [expiry, setExpiry] = useState('')
  const [consentLoading, setConsentLoading] = useState(false)

  async function loadDashboard() {
    const [recordData, consentData, predictionData] = await Promise.all([
      getMyRecords(),
      getMyConsents(),
      getMyPredictionHistory(),
    ])

    setRecords(recordData.records || [])
    setConsents(consentData.consents || [])
    setPredictions(predictionData.history || [])
  }

  useEffect(() => {
    let active = true

    async function load() {
      try {
        setLoading(true)
        setError('')

        const [recordData, consentData, predictionData] = await Promise.all([
          getMyRecords(),
          getMyConsents(),
          getMyPredictionHistory(),
        ])

        if (!active) return

        setRecords(recordData.records || [])
        setConsents(consentData.consents || [])
        setPredictions(predictionData.history || [])
      } catch (err) {
        if (active) {
          setError(err.message || 'Unable to load your healthcare information.')
        }
      } finally {
        if (active) setLoading(false)
      }
    }

    load()

    return () => {
      active = false
    }
  }, [])

  async function handleGrantConsent(event) {
    event.preventDefault()
    setConsentLoading(true)
    setConsentMessage('')
    setError('')

    try {
      const expiresAt = new Date(expiry)

      if (Number.isNaN(expiresAt.getTime()) || expiresAt <= new Date()) {
        throw new Error('Please select a future expiry date and time.')
      }

      await grantConsent(
        researcherEmail.trim(),
        'diabetes_prediction',
        expiresAt.toISOString()
      )

      await loadDashboard()
      setResearcherEmail('')
      setExpiry('')
      setConsentMessage('Researcher consent granted successfully and anchored to governance registry.')
    } catch (err) {
      setError(err.message || 'Unable to grant consent.')
    } finally {
      setConsentLoading(false)
    }
  }

  async function handleRevokeConsent(consentId) {
    if (!window.confirm('Are you sure you want to revoke this consent immediately? The researcher will lose all query permissions.')) {
      return
    }

    setConsentLoading(true)
    setConsentMessage('')
    setError('')

    try {
      await revokeConsent(consentId)
      await loadDashboard()
      setConsentMessage('Consent revoked successfully. Access tokens invalidated.')
    } catch (err) {
      setError(err.message || 'Unable to revoke consent.')
    } finally {
      setConsentLoading(false)
    }
  }

  return (
    <main className="dashboard-page">
      <section className="dashboard-welcome">
        <div>
          <p className="eyebrow">PATIENT SOVEREIGNTY PORTAL</p>
          <h1>My Health & Privacy Hub</h1>
          <p className="dashboard-description">
            Retain complete ownership over your personal clinical records, audit every algorithmic analysis, and control fine-grained research consent.
          </p>
        </div>
        <span className="role-chip">Verified Patient</span>
      </section>

      <section className="dashboard-summary">
        <article className="summary-card">
          <span className="summary-label">Clinical Records</span>
          <strong>{loading ? '...' : records.length}</strong>
          <span className="summary-detail">Encrypted health snapshots</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Active Consents</span>
          <strong>{loading ? '...' : consents.filter(c => c.status === 'active').length}</strong>
          <span className="summary-detail">Granted research authorizations</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Prediction Audits</span>
          <strong>{loading ? '...' : predictions.length}</strong>
          <span className="summary-detail">Evaluations conducted</span>
        </article>
      </section>

      {error && (
        <div className="form-error" role="alert" style={{ marginBottom: '24px' }}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="12" cy="12" r="10" />
            <line x1="12" y1="8" x2="12" y2="12" />
            <line x1="12" y1="16" x2="12.01" y2="16" />
          </svg>
          {error}
        </div>
      )}

      {consentMessage && (
        <div className="form-success" role="status" style={{ marginBottom: '24px' }}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
            <polyline points="22 4 12 14.01 9 11.01" />
          </svg>
          {consentMessage}
        </div>
      )}

      {/* CLINICAL RECORDS */}
      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>My Clinical Records</h2>
            <p>End-to-end encrypted clinical diagnostics linked to your patient identity.</p>
          </div>
        </div>

        {loading ? (
          <div className="patient-empty">Loading your clinical records securely...</div>
        ) : records.length === 0 ? (
          <div className="patient-empty">
            No clinical records are currently linked to your portal account.
          </div>
        ) : (
          <div className="patient-table-wrapper">
            <table className="patient-table">
              <thead>
                <tr>
                  <th>Record Classification</th>
                  <th>Clinical Date</th>
                  <th>System Ingested</th>
                  <th>Diagnostic Parameters</th>
                </tr>
              </thead>
              <tbody>
                {records.map((record, index) => (
                  <tr key={`${record.record_type}-${record.created_at}-${index}`}>
                    <td><strong>{record.record_type}</strong></td>
                    <td>{formatDate(record.recorded_at)}</td>
                    <td>{formatDate(record.created_at)}</td>
                    <td>
                      {record.record_data &&
                      typeof record.record_data === 'object' ? (
                        <details>
                          <summary>Inspect metrics ({Object.keys(record.record_data).length} values)</summary>
                          <ul>
                            {Object.entries(record.record_data).map(([key, value]) => (
                              <li key={key}>
                                <strong>{key}:</strong> <code>{String(value)}</code>
                              </li>
                            ))}
                          </ul>
                        </details>
                      ) : 'No metrics available'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* GRANT CONSENT FORM */}
      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Authorize Researcher Access</h2>
            <p>Issue a time-bound, purpose-specific consent token for an accredited medical researcher.</p>
          </div>
        </div>

        <form className="patient-form" onSubmit={handleGrantConsent}>
          <div className="patient-form-field">
            <label htmlFor="researcher-email">Researcher Institutional Email</label>
            <input
              id="researcher-email"
              type="email"
              value={researcherEmail}
              onChange={(event) => setResearcherEmail(event.target.value)}
              placeholder="e.g. researcher@clinic.org"
              required
            />
          </div>

          <div className="patient-form-field">
            <label htmlFor="consent-purpose">Authorized Purpose</label>
            <input
              id="consent-purpose"
              value="Diabetes Prediction Analysis (Calibrated AI Model)"
              readOnly
              style={{ background: 'var(--slate-50)', color: 'var(--slate-700)' }}
            />
          </div>

          <div className="patient-form-field">
            <label htmlFor="consent-expiry">Revocation Expiry Date & Time</label>
            <input
              id="consent-expiry"
              type="datetime-local"
              value={expiry}
              onChange={(event) => setExpiry(event.target.value)}
              min={new Date(Date.now() + 60000).toISOString().slice(0, 16)}
              required
            />
          </div>

          <div style={{ alignSelf: 'flex-end', width: '100%', marginTop: '8px' }}>
            <button
              type="submit"
              className="primary-button"
              disabled={consentLoading || loading}
            >
              {consentLoading ? 'Authorizing...' : 'Issue Cryptographic Consent'}
            </button>
          </div>
        </form>
      </section>

      {/* CONSENT PERMISSIONS TABLE */}
      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Data Sharing & Privacy Controls</h2>
            <p>Active and past permissions granted to third-party medical researchers.</p>
          </div>
        </div>

        {loading ? (
          <div className="patient-empty">Loading consent ledger...</div>
        ) : consents.length === 0 ? (
          <div className="patient-empty">
            You have not granted any data-sharing permissions yet.
          </div>
        ) : (
          <div className="patient-table-wrapper">
            <table className="patient-table">
              <thead>
                <tr>
                  <th>Researcher Email</th>
                  <th>Authorized Scope</th>
                  <th>Status</th>
                  <th>Granted On</th>
                  <th>Expires On</th>
                  <th>Revocation Action</th>
                </tr>
              </thead>
              <tbody>
                {consents.map((consent) => (
                  <tr key={consent.id}>
                    <td><code>{consent.researcher_email || 'Unavailable'}</code></td>
                    <td>{consent.purpose}</td>
                    <td>
                      <span className={`badge-status ${consent.status === 'active' ? 'active' : 'inactive'}`}>
                        {consent.status}
                      </span>
                    </td>
                    <td>{formatDate(consent.granted_at)}</td>
                    <td>{formatDate(consent.expires_at)}</td>
                    <td>
                      {consent.status === 'active' ? (
                        <button
                          type="button"
                          className="secondary-button"
                          style={{ color: 'var(--rose)', borderColor: '#fecdd3', padding: '6px 12px' }}
                          onClick={() => handleRevokeConsent(consent.id)}
                          disabled={consentLoading}
                        >
                          Revoke Access
                        </button>
                      ) : (
                        <span style={{ color: 'var(--text-light)', fontSize: '12px' }}>Terminated</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* PREDICTION HISTORY TABLE */}
      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Clinical Prediction Audit Log</h2>
            <p>Transparent audit history of risk calculations evaluated on your records.</p>
          </div>
        </div>

        {loading ? (
          <div className="patient-empty">Loading prediction history...</div>
        ) : predictions.length === 0 ? (
          <div className="patient-empty">
            No algorithmic predictions have been executed for your profile yet.
          </div>
        ) : (
          <div className="patient-table-wrapper">
            <table className="patient-table">
              <thead>
                <tr>
                  <th>Execution Timestamp</th>
                  <th>Model System</th>
                  <th>Estimated Probability</th>
                  <th>Confidence Score</th>
                  <th>Decision Flag</th>
                  <th>Classification</th>
                </tr>
              </thead>
              <tbody>
                {predictions.map((prediction) => (
                  <tr key={prediction.id}>
                    <td>{formatDate(prediction.requested_at)}</td>
                    <td>{prediction.model_name || 'Calibrated Model'}</td>
                    <td><strong>{formatPercentage(prediction.estimated_probability)}</strong></td>
                    <td>{formatPercentage(prediction.confidence)}</td>
                    <td><span style={{ fontWeight: 600 }}>{prediction.prediction_decision || '—'}</span></td>
                    <td>
                      {prediction.predicted_class === null
                        ? <span style={{ color: 'var(--text-muted)' }}>Withheld / Inconclusive</span>
                        : prediction.predicted_class === 1
                          ? <span className="badge-status positive">Elevated Risk</span>
                          : <span className="badge-status negative">Standard Risk</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <p style={{ marginTop: '16px', color: 'var(--text-light)', fontSize: '12px', fontStyle: 'italic' }}>
          Note: Algorithmic predictions are provided for research collaboration and clinical decision support. They do not constitute an independent diagnosis without physician consultation.
        </p>
      </section>
    </main>
  )
}
