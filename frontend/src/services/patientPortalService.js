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

export async function getMyRecords() {
  return apiRequest('/api/records/my')
}

export async function getMyConsents() {
  return apiRequest('/api/consents/my')
}
export async function grantConsent(researcherEmail, purpose, expiresAt) {
  return apiRequest('/api/consents/', {
    method: 'POST',
    body: JSON.stringify({
      researcher_email: researcherEmail,
      purpose,
      expires_at: expiresAt,
    }),
  })
}

export async function revokeConsent(consentId) {
  return apiRequest(`/api/consents/${consentId}/revoke`, {
    method: 'POST',
  })
}
export async function getMyPredictionHistory() {
  return apiRequest('/api/predictions/my-history')
}
