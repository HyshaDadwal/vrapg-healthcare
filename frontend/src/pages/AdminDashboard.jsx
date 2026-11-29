const adminModules = [
  {
    title: 'Identity & Access Management',
    description: 'Manage platform accounts, credential lifecycle, and review granular role assignments.',
    icon: '🛡️',
    status: 'IAM Policy Active',
  },
  {
    title: 'Zero-Trust Access Control',
    description: 'Audit RBAC policies, resource scopes, and authorization tokens across nodes.',
    icon: '🔐',
    status: 'Enforced',
  },
  {
    title: 'Distributed Network Health',
    description: 'Real-time telemetry, API gateway latency, and service availability monitors.',
    icon: '⚡',
    status: 'Operational',
  },
  {
    title: 'Immutable Audit Trail',
    description: 'Inspect cryptographic proof logs, blockchain ledger sync, and consent histories.',
    icon: '📜',
    status: 'Ledger Synced',
  },
]

export default function AdminDashboard() {
  return (
    <main className="dashboard-page">
      <section className="dashboard-welcome">
        <div>
          <p className="eyebrow">SYSTEM GOVERNANCE</p>
          <h1>Platform Administration</h1>
          <p className="dashboard-description">
            Oversee decentralized node infrastructure, role-based authorization parameters, and compliance audit logs.
          </p>
        </div>

        <span className="role-chip">System Administrator</span>
      </section>

      <section className="dashboard-summary">
        <article className="summary-card">
          <span className="summary-label">Access Architecture</span>
          <strong>RBAC Matrix</strong>
          <span className="summary-detail">Zero-trust cryptographic validation</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Ledger Integrity</span>
          <strong>Hyperledger Fabric</strong>
          <span className="summary-detail">Anchor tracking & verification</span>
        </article>

        <article className="summary-card">
          <span className="summary-label">Platform Status</span>
          <strong>99.98%</strong>
          <span className="summary-detail">All nodes responding</span>
        </article>
      </section>

      <section className="dashboard-section">
        <div className="section-heading">
          <div>
            <h2>Governance Modules</h2>
            <p>Control center for platform security and decentralized services.</p>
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
          <h2>Telemetry & Ledger Sync Note</h2>
          <p>
            Administrative control modules operate under strict multi-signature protocols. Live node configuration, certificate renewal, and smart contract orchestration are bound to your authenticated admin session.
          </p>
        </div>
      </section>
    </main>
  )
}
