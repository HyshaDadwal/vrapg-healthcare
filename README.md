# AuraHealth (VRAPG Healthcare)
### Verified-Record-Aware Prediction Gate & Decentralized Clinical Intelligence Exchange

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Frontend](https://img.shields.io/badge/Frontend-React%2019%20%2B%20Vite-61dafb.svg?logo=react&logoColor=black)](frontend/)
[![Backend](https://img.shields.io/badge/Backend-Flask%20%2B%20SQLAlchemy-000000.svg?logo=flask&logoColor=white)](backend/)
[![Blockchain](https://img.shields.io/badge/Ledger-Hyperledger%20Fabric-2F3134.svg?logo=hyperledger&logoColor=white)](blockchain/)
[![Standards](https://img.shields.io/badge/Clinical%20Standard-HL7%20FHIR%20R4-e06f1f.svg)](fhir/)

**AuraHealth** (formerly VRAPG) is an enterprise-grade research prototype for privacy-preserving, decentralized healthcare data exchange and verifiable disease risk prediction. 

It introduces a **Verified-Record-Aware Prediction Gate (VRAPG)**: a zero-trust governance layer ensuring that machine learning models execute exclusively on cryptographically anchored clinical records with active, purpose-specific patient consent and strict calibration thresholds.

---

## 🌟 Key Highlights

- **AuraHealth UI / UX:** Modern, responsive medical portal with role-differentiated interfaces for **Researchers**, **Patients**, and **Administrators**.
- **Cryptographic Record Anchoring:** Clinical records are hashed, signed, and anchored to an immutable **Hyperledger Fabric** blockchain ledger with verification proofs.
- **Patient Sovereignty & Granular Consent:** Patients retain complete ownership over their medical records, granting or revoking time-bound, purpose-specific research permissions at any time.
- **Calibrated Prediction & Selective Inference:** Machine learning models (e.g., PIMA diabetes benchmark) feature strict confidence thresholds; models issue predictions only when confidence criteria are met, abstaining when uncertain.
- **FHIR R4 Compliant:** Built to map cleanly to HL7 FHIR clinical interoperability standards.
- **Zero-Trust Access Control (RBAC):** Token-based authorization ensuring patients only access their data, researchers only query authorized cohorts, and administrators oversee governance.

---

## 🏗️ Architecture Overview

```mermaid
flowchart TD
    subgraph UI ["AuraHealth Frontend (React 19 + Vite)"]
        A[Patient Portal]
        B[Researcher Workspace]
        C[Admin Governance]
    end

    subgraph API ["Flask Backend & API Gateway"]
        D[JWT & RBAC Auth Engine]
        E[Patient Registry & Record Service]
        F[Consent Verification Gate]
        G[VRAPG Prediction Engine]
    end

    subgraph Ledger ["Decentralized Infrastructure"]
        H[(PostgreSQL Database)]
        I[Hyperledger Fabric Node]
        J[Calibrated ML Model Engine]
    end

    UI --> API
    D --> H
    E --> H
    E --> I
    F --> H
    G --> F
    G --> I
    G --> J
```

---

## 📁 Repository Structure

```text
vrapg-healthcare/
├── backend/                  # Flask REST API & Core Services
│   ├── app/
│   │   ├── auth/             # JWT auth, user credentials & role models
│   │   ├── patients/         # Pseudonymous patient cohort registry
│   │   ├── records/          # Clinical data encryption & integrity verification
│   │   ├── consents/         # Time-bound patient consent governance
│   │   ├── blockchain/       # Hyperledger Fabric anchor tracking
│   │   ├── admission/        # Multi-point clinical gate admission checks
│   │   └── predictions/      # Calibrated inference engine & audit trails
│   ├── migrations/           # Alembic database migrations
│   └── run.py                # Backend entry point
├── frontend/                 # AuraHealth Web Interface
│   ├── src/
│   │   ├── components/       # AppLayout, Navbar, and shared UI components
│   │   ├── context/          # AuthContext & session management
│   │   ├── pages/            # Login, Register, Dashboards (Patient/Researcher/Admin)
│   │   └── services/         # API integration client services
│   ├── package.json
│   └── vite.config.js
├── gateway/                  # Hyperledger Fabric Client Gateway
├── ml/                       # ML models, calibration routines & validation scripts
├── blockchain/               # Hyperledger chaincode & network topology configs
└── fhir/                     # HL7 FHIR R4 schema mappings & test fixtures
```

---

## 🚀 Getting Started

### Prerequisites

- **Node.js** (v18+ recommended) & **npm**
- **Python** (v3.10+ recommended) & **pip**
- **Docker & Docker Compose** (for PostgreSQL, Gateway & Ledger)

---

### 1. Frontend Setup (AuraHealth)

```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

The frontend will be available at `http://localhost:5173`.

---

### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# Linux/macOS:
# source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env

# Run database migrations
flask db upgrade

# Start Flask server
python run.py
```

---

### 3. Running with Docker Compose (Recommended)

To run the complete system with database and gateway support:

```bash
docker-compose up -d
```

---

## 🔒 Security & Research Ethics

- **Synthetic & Benchmark Data:** The default prediction workflows utilize synthetic data and public research benchmarks (PIMA Indians Diabetes Database).
- **Privacy First:** Real identifiable health data must never be committed to this repository.
- **Zero-Trust Boundaries:** All prediction triggers require cryptographic proof verification and consent validation before weights are evaluated.

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).
