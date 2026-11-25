const adminModules = [
  {
    title: 'User Management',
    description: 'Manage platform accounts and review assigned user roles.',
    icon: '♙',
    status: 'Account administration',
  },
  {
    title: 'Access Control',
    description: 'Review role-based access and authorization settings.',
    icon: '⌑',
    status: 'Authorization',
  },
  {
    title: 'System Monitoring',
    description: 'View system health and service availability.',
    icon: '⌁',
    status: 'System status',
  },
  {
    title: 'Audit Overview',
    description: 'Review audit and record-integrity activity.',
    icon: '▤',
    status: 'Audit management',
  },
]

export default function AdminDashboard() {
  return (
    <main className="dashboard-page">
      <section className="dashboard-welcome">
        <div>
          <p className="eyebrow">ADMINISTRATION WORKSPACE</p>
          <h1>Admin Dashboard</h1>
          <p className="dashboard-description">
            Oversee platform access, authorization, and system operations.
          </p>
        </div>

        <span className="role-chip">Administrator</span>
      </section>

      <section className="dashboard-summary">
        <article className="summary-card">
          <span className="summary-label">Workspace</span>
          <strong>Administration</strong>
          <span className="summary-detail">Administrative access</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Access model</span>
          <strong>RBAC</strong>
          <span className="summary-detail">Role-based authorization</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Oversight</span>
          <strong>System</strong>
          <span className="summary-detail">Platform administration</span>
        </article>
      </section>

      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Administration tools</h2>
            <p>Platform management modules.</p>
          </div>
        </div>

        <div className="dashboard-grid">
          {adminModules.map((module) => (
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
            These administrative modules are frontend placeholders. Live account
            management, access-control operations, monitoring, and audit data
            will be connected in subsequent integration steps.
          </p>
        </div>
      </section>
    </main>
  )
}
