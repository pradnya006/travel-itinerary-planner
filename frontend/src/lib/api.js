const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Request failed');
  }
  return res.json();
}

export function generateItinerary(payload) {
  return request('/api/itineraries/generate', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function refineDay(payload) {
  return request('/api/itineraries/refine-day', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function fetchSavedItineraries(userId) {
  const query = userId ? `?user_id=${encodeURIComponent(userId)}` : '';
  return request(`/api/itineraries${query}`);
}

export function saveItinerary(payload) {
  return request('/api/itineraries', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function deleteItinerary(id) {
  return request(`/api/itineraries/${id}`, {
    method: 'DELETE',
  });
}
