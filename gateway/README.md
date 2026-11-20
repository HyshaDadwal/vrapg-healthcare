# VRAPG Hyperledger Fabric Gateway

## Overview

A Node.js HTTP service connecting the Flask VRAPG backend to Hyperledger
Fabric through the Fabric Gateway SDK.

It supports synthetic patient registration, healthcare record anchoring,
record retrieval, and hash verification.

## Architecture

Flask Backend -> Node.js Gateway -> Fabric Peer -> Healthcare Chaincode

## Prerequisites

- Node.js 22 and npm
- Running Hyperledger Fabric network
- Channel: healthcare
- Chaincode: healthcare
- Authorized Fabric identity and private key
- Peer TLS CA certificate

Private keys and certificates must remain outside this repository.

## Installation

From the project root:

    cd gateway
    npm ci

## Environment configuration

Keep configuration in the project-root `.env` file. Never commit it.

Required settings:

    FABRIC_GATEWAY_URL=http://127.0.0.1:7072
    FABRIC_GATEWAY_TOKEN=<locally-generated-random-secret>
    FABRIC_NETWORK_ROOT=<absolute-path-to-fabric-test-network>

Generate a token locally:

    openssl rand -hex 32

Use the same token in the Gateway and Flask backend.

### Gateway settings

| Variable | Default | Purpose |
|---|---|---|
| GATEWAY_ENV_FILE | dotenv default | Explicit environment file |
| GATEWAY_HOST | 127.0.0.1 | HTTP listening interface |
| GATEWAY_PORT | 7070 | HTTP port |
| FABRIC_GATEWAY_TOKEN | None | Shared authentication token |
| FABRIC_NETWORK_ROOT | Relative test-network path | Fabric network directory |
| FABRIC_ADMIN_MSP | Derived from network root | Admin MSP directory |
| FABRIC_TLS_CERT_PATH | Derived from network root | Peer TLS CA certificate |
| FABRIC_PEER_ENDPOINT | localhost:7051 | Peer gRPC endpoint |
| FABRIC_PEER_HOST_ALIAS | peer0.org1.example.com | TLS server name |

## Starting the service

Start Fabric and the chaincode first.

    cd gateway
    GATEWAY_ENV_FILE="$HOME/projects/vrapg-healthcare/.env" npm start

The default listener is 127.0.0.1:7070. If another port is used,
update FABRIC_GATEWAY_URL in the backend `.env` file.

## Connection test

    npm run test:connection

A successful test ends with CONNECTION TEST PASSED.

## HTTP API

Every endpoint requires this header:

    Authorization: Bearer <shared-token>

All responses are JSON.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Gateway health check |
| POST | /patients/register | Register synthetic patient |
| POST | /records/anchor | Anchor record hash |
| GET | /records/:id | Retrieve ledger record |
| POST | /records/verify | Verify record hash |

### Example: register patient

    POST /patients/register

    {"patientId":"VRAPG-P001"}

### Example: anchor record

    POST /records/anchor

    {
      "recordId":"VRAPG-REC-3",
      "patientId":"VRAPG-P001",
      "recordHash":"<64-character-sha256-hex>",
      "recordType":"diabetes_observation"
    }

The Gateway checks for an existing record. Matching records are verified
and returned as already anchored. Reusing an ID with different data is
rejected.

Patient registration currently uses placeholder synthetic metadata.
Never submit real patient personal information through this operation.

## Security considerations

- Every route requires shared Bearer-token authentication.
- Token comparison uses a timing-safe comparison.
- The default listener is restricted to loopback.
- Request bodies are limited to 64 KiB.
- Record identifiers and SHA-256 hashes are validated.
- Unexpected internal errors return generic messages.
- Fabric communication uses gRPC with TLS.
- Never commit private keys, certificates, or `.env` files.
- The prototype currently uses an Org1 administrator identity; this is
  not a production least-privilege configuration.
- The shared token authenticates the backend service; it does not
  independently establish patient identity or consent.
- Certificate pinning requires fingerprint updates during certificate
  rotation.
- Production use requires a restricted Fabric identity and managed secrets.

## Relationship to the Flask backend

Flask remains responsible for authentication, role checks, consent,
record integrity, VRAPG admission, prediction execution, and audit logs.

The Gateway provides the Fabric ledger interface. Blockchain anchoring
does not replace clinical validation or the VRAPG admission policy.
