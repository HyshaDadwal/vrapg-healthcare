import { Link } from 'react-router-dom'

const dashboardItems = [
  {
    title: 'Patient Records',
    description: 'Access authorized healthcare records and review patient information.',
    icon: '▤',
    status: 'Record management',
  },
  {
    title: 'Consent Management',
    description: 'Review patient consent and access permissions.',
    icon: '✓',
    status: 'Privacy and consent',
  },
  {
    title: 'Disease Prediction',
    description: 'Access the disease prediction workspace.',
    icon: '⌁',
    status: 'Prediction module',
  },
  {
    title: 'Data Integrity',
    description: 'Review record integrity and verification information.',
    icon: '◇',
    status: 'Blockchain verification',
  },
]

export default function ResearcherDashboard() {
  return (
    <main className="dashboard-page">
      <section className="dashboard-welcome">
        <div>
          <p className="eyebrow">RESEARCHER WORKSPACE</p>
          <h1>Research Dashboard</h1>
          <p className="dashboard-description">
            Manage authorized healthcare information, consent, and research tools.
          </p>
        </div>

        <span className="role-chip">Researcher</span>
      </section>

      <section className="dashboard-summary">
        <article className="summary-card">
          <span className="summary-label">Workspace</span>
          <strong>Research</strong>
          <span className="summary-detail">Researcher access</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Security</span>
          <strong>Role-based</strong>
          <span className="summary-detail">Protected workspace</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Record integrity</span>
          <strong>Blockchain</strong>
          <span className="summary-detail">Verification module</span>
        </article>
      </section>

      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Research tools</h2>
            <p>Choose a module to continue working.</p>
          </div>
        </div>

        <div className="dashboard-grid">
          {dashboardItems.map((item) => (
            <article className="module-card" key={item.title}>
              <div className="module-icon" aria-hidden="true">
                {item.icon}
              </div>

              <h3>{item.title}</h3>
              <p>{item.description}</p>

              <span className="module-status">{item.status}</span>
            </article>
          ))}
        </div>
      </section>

      <section className="dashboard-notice">
        <div>
          <h2>Backend integration pending</h2>
          <p>
            These dashboard modules are currently part of the frontend foundation.
            Live records, consent operations, predictions, and blockchain verification
            will be connected in subsequent integration steps.
          </p>
        </div>
        <Link to="/login">Return to sign-in</Link>
      </section>
    </main>
  )
}
