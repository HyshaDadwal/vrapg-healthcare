
const TOKEN_KEY = 'vrapg_access_token'

async function apiRequest(endpoint, options = {}) {
  const token = sessionStorage.getItem(TOKEN_KEY)

  const response = await fetch(endpoint, {
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  })

  const data = await response.json().catch(() => ({}))

  if (!response.ok) {
    const error = new Error(data.error || 'Something went wrong.')
    error.status = response.status
    throw error
  }

  return data
}

export async function getPatients() {
  return apiRequest('/api/patients/')
}

export async function createPatient(patientCode) {
  return apiRequest('/api/patients/', {
    method: 'POST',
    body: JSON.stringify({
      patient_code: patientCode,
      source: 'synthetic',
    }),
  })
}

export async function getPatientById(patientId) {
  return apiRequest(`/api/patients/${patientId}`)
}

export async function createClinicalRecord(patientId, recordData) {
  return apiRequest('/api/records/', {
    method: 'POST',
    body: JSON.stringify({
      patient_id: Number(patientId),
      record_type: 'diabetes_prediction',
      source: 'synthetic',
      source_reference: `SYNTHETIC-${crypto.randomUUID()}`,
      record_data: recordData,
    }),
  })
}

export async function getRecordBlockchain(recordId) {
  return apiRequest(`/api/records/${recordId}/blockchain`)
}

export async function retryRecordBlockchain(recordId) {
  return apiRequest(`/api/records/${recordId}/blockchain/retry`, {
    method: 'POST',
  })
}

export async function verifyRecordBlockchain(recordId) {
  return apiRequest(`/api/records/${recordId}/blockchain/verify`, {
    method: 'POST',
  })
}

export async function runPrediction(recordId) {
  return apiRequest(`/api/predictions/records/${recordId}`, {
    method: 'POST',
  })
}

export async function getPredictionAudits(limit = 50) {
  return apiRequest(`/api/predictions/audits?limit=${limit}`)
}
