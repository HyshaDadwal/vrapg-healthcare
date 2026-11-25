const patientModules = [
  {
    title: 'My Health Records',
    description: 'View your authorized healthcare information and medical records.',
    icon: '▤',
    status: 'Personal records',
  },
  {
    title: 'Consent & Privacy',
    description: 'Review your data-sharing permissions and consent information.',
    icon: '✓',
    status: 'Privacy controls',
  },
  {
    title: 'Health Predictions',
    description: 'Access available disease prediction results and information.',
    icon: '⌁',
    status: 'Prediction module',
  },
]

export default function PatientDashboard() {
  return (
    <main className="dashboard-page">
      <section className="dashboard-welcome">
        <div>
          <p className="eyebrow">PATIENT WORKSPACE</p>
          <h1>My Health Dashboard</h1>
          <p className="dashboard-description">
            Access your healthcare information and manage your data-sharing preferences.
          </p>
        </div>

        <span className="role-chip">Patient</span>
      </section>

      <section className="dashboard-summary">
        <article className="summary-card">
          <span className="summary-label">Workspace</span>
          <strong>Personal Health</strong>
          <span className="summary-detail">Patient access</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Privacy</span>
          <strong>Consent-based</strong>
          <span className="summary-detail">Data-sharing permissions</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Security</span>
          <strong>Protected</strong>
          <span className="summary-detail">Role-based access</span>
        </article>
      </section>

      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Your healthcare tools</h2>
            <p>Access your available patient services.</p>
          </div>
        </div>

        <div className="dashboard-grid">
          {patientModules.map((module) => (
            <article className="module-card" key={module.title}>
              <div className="module-icon" aria-hidden="true">
                {module.icon}
              </div>

              <h3>{module.title}</h3>
              <p>{module.description}</p>

              <span className="module-status">{module.status}</span>
            </article>
          ))}
        </div>
      </section>

      <section className="dashboard-notice">
        <div>
          <h2>Backend integration pending</h2>
          <p>
            This patient workspace is a frontend placeholder. Personal records,
            consent operations, and prediction results will be connected to
            authorized backend services in subsequent integration steps.
          </p>
        </div>
      </section>
    </main>
  )
}
