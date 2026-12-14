// Bessie Travel — frontend/api.js
// Public functions follow TEAM_CONTRACT.md, section 7.2.

const API_BASE = "/api";

// Internal helper: all API calls go through this function.
async function request(endpoint, method = "GET", payload) {
  const options = {
    method,
    headers: { Accept: "application/json" },
  };

  if (payload !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(payload);
  }

  let response;
  try {
    response = await fetch(`${API_BASE}${endpoint}`, options);
  } catch (cause) {
    throw new Error("Could not connect to the backend.", { cause });
  }

  if (!response.ok) {
    // FastAPI may return a string or a list of validation errors in detail.
    const body = await response.json().catch(() => null);
    const detail = body?.detail;
    const message = typeof detail === "string"
      ? detail
      : Array.isArray(detail)
        ? detail.map(item => `${(item.loc || []).join(".")}: ${item.msg || "Invalid value"}`).join("; ")
        : typeof body?.error?.message === "string"
          ? body.error.message
          : `Request failed (HTTP ${response.status}).`;
    const error = new Error(message);
    error.status = response.status;
    error.details = body;
    throw error;
  }

  return response.json();
}

// GET /api/hubs — return the array, not the response envelope.
export async function fetchHubs() {
  const data = await request("/hubs");
  return data.hubs;
}

// GET /api/legs — return the array, not the response envelope.
export async function fetchLegs() {
  const data = await request("/legs");
  return data.legs;
}

// POST /api/hubs — { hub, auto_walk_legs_created }
export async function submitNewHub(payload) {
  return request("/hubs", "POST", payload);
}

// POST /api/legs — { leg }
export async function submitNewLeg(payload) {
  return request("/legs", "POST", payload);
}

// POST /api/route/search — route result, including explored_steps.
export async function searchBestRoute(originHubId, destinationHubId, preference) {
  return request("/route/search", "POST", {
    origin_hub_id: originHubId,
    destination_hub_id: destinationHubId,
    preference,
  });
}

// GET /api/segment/compare — ranked direct transport options.
export async function compareSegment(originHubId, destinationHubId, preference) {
  const params = new URLSearchParams({
    origin_hub_id: originHubId,
    destination_hub_id: destinationHubId,
    preference,
  });
  return request(`/segment/compare?${params.toString()}`);
}
