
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
    : date.toLocaleString()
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
        throw new Error('Choose a future expiry date and time.')
      }

      await grantConsent(
        researcherEmail.trim(),
        'diabetes_prediction',
        expiresAt.toISOString()
      )

      await loadDashboard()
      setResearcherEmail('')
      setExpiry('')
      setConsentMessage('Consent granted successfully.')
    } catch (err) {
      setError(err.message || 'Unable to grant consent.')
    } finally {
      setConsentLoading(false)
    }
  }

  async function handleRevokeConsent(consentId) {
    if (!window.confirm('Are you sure you want to revoke this consent?')) {
      return
    }

    setConsentLoading(true)
    setConsentMessage('')
    setError('')

    try {
      await revokeConsent(consentId)
      await loadDashboard()
      setConsentMessage('Consent revoked successfully.')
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
          <p className="eyebrow">PATIENT WORKSPACE</p>
          <h1>My Health Dashboard</h1>
          <p className="dashboard-description">
            View your personal clinical records and manage your data-sharing information.
          </p>
        </div>
        <span className="role-chip">Patient</span>
      </section>

      <section className="dashboard-summary">
        <article className="summary-card">
          <span className="summary-label">Clinical Records</span>
          <strong>{loading ? '...' : records.length}</strong>
          <span className="summary-detail">Your personal records</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Consent Records</span>
          <strong>{loading ? '...' : consents.length}</strong>
          <span className="summary-detail">Data-sharing permissions</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Completed Predictions</span>
          <strong>{loading ? '...' : predictions.length}</strong>
          <span className="summary-detail">Your prediction history</span>
        </article>
      </section>

      {error && (
        <div className="dashboard-notice" role="alert">
          <div>
            <h2>Request failed</h2>
            <p>{error}</p>
          </div>
        </div>
      )}

      {consentMessage && (
        <div className="dashboard-notice" role="status">
          <p>{consentMessage}</p>
        </div>
      )}

      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>My Health Records</h2>
            <p>Your securely stored clinical information.</p>
          </div>
        </div>

        {loading ? (
          <div className="patient-empty">Loading your clinical records...</div>
        ) : records.length === 0 ? (
          <div className="patient-empty">
            No clinical records are currently available for your account.
          </div>
        ) : (
          <div className="patient-table-wrapper">
            <table className="patient-table">
              <thead>
                <tr>
                  <th>Record Type</th>
                  <th>Recorded At</th>
                  <th>Created At</th>
                  <th>Clinical Information</th>
                </tr>
              </thead>
              <tbody>
                {records.map((record, index) => (
                  <tr key={`${record.record_type}-${record.created_at}-${index}`}>
                    <td>{record.record_type}</td>
                    <td>{formatDate(record.recorded_at)}</td>
                    <td>{formatDate(record.created_at)}</td>
                    <td>
                      {record.record_data &&
                      typeof record.record_data === 'object' ? (
                        <details>
                          <summary>View details</summary>
                          <ul>
                            {Object.entries(record.record_data).map(([key, value]) => (
                              <li key={key}>
                                <strong>{key}:</strong> {String(value)}
                              </li>
                            ))}
                          </ul>
                        </details>
                      ) : 'No details available'}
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
            <h2>Grant Researcher Consent</h2>
            <p>Authorize an active researcher to use your data for a specific purpose.</p>
          </div>
        </div>

        <form className="patient-form" onSubmit={handleGrantConsent}>
          <label htmlFor="researcher-email">Researcher email</label>
          <input
            id="researcher-email"
            type="email"
            value={researcherEmail}
            onChange={(event) => setResearcherEmail(event.target.value)}
            placeholder="researcher@example.com"
            required
          />

          <label htmlFor="consent-purpose">Purpose</label>
          <input id="consent-purpose" value="Diabetes prediction" readOnly />

          <label htmlFor="consent-expiry">Consent expiry</label>
          <input
            id="consent-expiry"
            type="datetime-local"
            value={expiry}
            onChange={(event) => setExpiry(event.target.value)}
            min={new Date(Date.now() + 60000).toISOString().slice(0, 16)}
            required
          />

          <button
            type="submit"
            className="primary-button"
            disabled={consentLoading || loading}
          >
            {consentLoading ? 'Processing...' : 'Grant Consent'}
          </button>
        </form>
      </section>

      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Consent & Privacy</h2>
            <p>Review and revoke permissions you have granted to researchers.</p>
          </div>
        </div>

        {loading ? (
          <div className="patient-empty">Loading consent information...</div>
        ) : consents.length === 0 ? (
          <div className="patient-empty">
            You have not granted any data-sharing permissions yet.
          </div>
        ) : (
          <div className="patient-table-wrapper">
            <table className="patient-table">
              <thead>
                <tr>
                  <th>Researcher</th>
                  <th>Purpose</th>
                  <th>Status</th>
                  <th>Granted At</th>
                  <th>Expires At</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {consents.map((consent) => (
                  <tr key={consent.id}>
                    <td>{consent.researcher_email || 'Unavailable'}</td>
                    <td>{consent.purpose}</td>
                    <td>{consent.status}</td>
                    <td>{formatDate(consent.granted_at)}</td>
                    <td>{formatDate(consent.expires_at)}</td>
                    <td>
                      {consent.status === 'active' ? (
                        <button
                          type="button"
                          className="secondary-button"
                          onClick={() => handleRevokeConsent(consent.id)}
                          disabled={consentLoading}
                        >
                          Revoke
                        </button>
                      ) : 'No action available'}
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
            <h2>My Diabetes Prediction History</h2>
            <p>View completed predictions associated with your healthcare records.</p>
          </div>
        </div>

        {loading ? (
          <div className="patient-empty">Loading prediction history...</div>
        ) : predictions.length === 0 ? (
          <div className="patient-empty">
            No completed predictions are available for your account yet.
          </div>
        ) : (
          <div className="patient-table-wrapper">
            <table className="patient-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Model</th>
                  <th>Estimated Probability</th>
                  <th>Confidence</th>
                  <th>Decision</th>
                  <th>Predicted Class</th>
                </tr>
              </thead>
              <tbody>
                {predictions.map((prediction) => (
                  <tr key={prediction.id}>
                    <td>{formatDate(prediction.requested_at)}</td>
                    <td>{prediction.model_name || 'Not available'}</td>
                    <td>{formatPercentage(prediction.estimated_probability)}</td>
                    <td>{formatPercentage(prediction.confidence)}</td>
                    <td>{prediction.prediction_decision || 'Not available'}</td>
                    <td>
                      {prediction.predicted_class === null
                        ? 'Not assigned'
                        : prediction.predicted_class}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <p className="dashboard-description">
          Predictions are research outputs and are not a substitute for professional medical diagnosis.
        </p>
      </section>
    </main>
  )
}
