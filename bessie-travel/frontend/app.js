// TEAM_CONTRACT §7.4 — network initialization, route search and segment comparison.
import { fetchHubs, fetchLegs, searchBestRoute, compareSegment, submitNewHub, submitNewLeg } from './api.js';
import { initMap, renderHubMarkers, clearMapLayers, animateExplorationSteps, animateWinningRoute } from './animator.js';

const $ = id => document.getElementById(id);
const modeNames = { bus: 'Bus', train: 'Train', flight: 'Flight', walk_transfer: 'Walk' };
const modeColors = { bus: '#f97316', train: '#2563eb', flight: '#9333ea', walk_transfer: '#10b981' };
const preferences = { fastest: 'Fastest', cheapest: 'Cheapest', balanced: 'Balanced' };
const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const distance = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 });
let mapReady = false;
let refreshMapSelection = () => {};
let searchVersion = 0, comparisonVersion = 0;
let networkReady = false, busy = false, searching = false, hubCount = 0;
// Keep the opposite endpoint unavailable, without changing an existing selection.
function syncHubPair(originId, destinationId, changedId) {
  const origin = $(originId), destination = $(destinationId);
  // Defensive fallback for restored or programmatically changed values.
  if (origin.value && origin.value === destination.value) {
    (changedId === originId ? origin : destination).value = '';
  }
  for (const option of origin.options) {
    option.disabled = Boolean(option.value && option.value === destination.value);
  }
  for (const option of destination.options) {
    option.disabled = Boolean(option.value && option.value === origin.value);
  }
  return Boolean(origin.value && destination.value && origin.value !== destination.value);
}
function updateControls(changedId) {
  const locked = busy || searching;
  const validSearch = syncHubPair('origin-hub', 'destination-hub', changedId);
  syncHubPair('leg-origin', 'leg-destination', changedId);
  $('search-button').disabled = locked || !networkReady || hubCount < 2 || !validSearch;
  $('add-hub-button').disabled = locked || !networkReady;
  $('add-leg-button').disabled = locked || !networkReady || hubCount < 2;
  $('refresh-network').disabled = locked;
  for (const input of $('search-form').querySelectorAll('select, input[name="preference"]')) {
    input.disabled = locked || !networkReady;
  }
  refreshMapSelection();
}
function formStatus(id, message, state = '') {
  text(id, message);
  $(id).dataset.state = state;
}
function text(id, value) { $(id).textContent = value; }
function duration(mins) {
  if (!Number.isFinite(mins)) return '—';
  const m = Math.round(mins);
  return m >= 60 ? `${Math.floor(m/60)}h ${m%60}m` : `${m} min`;
}
function node(tag, value, className) {
  const element = document.createElement(tag);
  if (value !== undefined) element.textContent = value;
  if (className) element.className = className;
  return element;
}
function populateHubDropdowns(hubs) {
  const sorted = [...hubs].sort((a, b) => a.city.localeCompare(b.city) || a.name.localeCompare(b.name));
  for (const select of document.querySelectorAll('[data-hub-select]')) {
    const previous = select.value;
    select.replaceChildren(new Option(select.name === 'origin_hub_id' ? 'Select origin' : 'Select destination', ''));
    for (const hub of sorted) {
      select.add(new Option(`${hub.city} · ${hub.name}${hub.iata_code ? ` (${hub.iata_code})` : ''} — ${hub.country}`, hub.id));
    }
    if (sorted.some(hub => hub.id === previous)) select.value = previous;
  }
}
// Both map clicks and manual dropdown changes use the same search form.
function onSearchSelectionChanged(event) {
  updateControls(event?.target?.id);
  searchVersion++;
  clearMapLayers();
  resetResults('No route selected', 'Search for a connection to see its cost, duration and transfers.');
  const origin = $('origin-hub').value;
  const destination = $('destination-hub').value;
  text('search-status', !origin || !destination ? 'Choose an origin and destination.' :
    origin === destination ? 'Choose two different hubs.' : 'Ready to search.');
}
function hubSelectionError(hub, role) {
  if (busy || searching || !networkReady) return 'Please wait until the current request finishes.';
  const field = $(role === 'origin' ? 'origin-hub' : 'destination-hub');
  const other = $(role === 'origin' ? 'destination-hub' : 'origin-hub');
  if (![...field.options].some(option => option.value === hub.id)) return 'Hub unavailable. Refresh the network.';
  if (other.value === hub.id) return `Already selected as ${role === 'origin' ? 'destination' : 'origin'}. Choose a different hub.`;
  return null;
}
function selectHubFromMap(hub, role) {
  const error = hubSelectionError(hub, role);
  if (error) return error;
  const field = $(role === 'origin' ? 'origin-hub' : 'destination-hub');
  if (field.value !== hub.id) {
    field.value = hub.id;
    onSearchSelectionChanged();
  }
  text('search-status', `${hub.name} set as ${role}.`);
  return null;
}
function resetResults(message, detail) {
  comparisonVersion++;
  $('route-empty').hidden = false;
  $('route-empty').querySelector('p').textContent = message;
  $('route-empty').querySelector('small').textContent = detail;
  $('route-summary').hidden = true;
  $('route-preference').hidden = true;
  $('segment-comparison').hidden = true;
  $('comparison-options').replaceChildren();
  $('route-segments').replaceChildren();
  $('transfer-alerts').replaceChildren();
}
function renderRoute(result) {
  $('route-empty').hidden = true;
  $('route-summary').hidden = false;
  $('route-preference').hidden = false;
  text('route-preference', preferences[result.preference] ?? result.preference);
  text('total-duration', duration(result.total_duration_mins));
  text('total-cost', money.format(result.total_cost_usd));
  text('total-distance', `${distance.format(result.total_distance_km)} km`);
  text('transfer-count', result.transfer_count);
  for (const segment of result.best_path) {
    const mode = modeNames[segment.mode] ?? segment.mode;
    const li = node('li', undefined, 'route-leg');
    li.style.setProperty('--mode-color', modeColors[segment.mode] || '#64748b');
    if (segment.is_transfer) {
      const warning = `Transfer at ${segment.origin_hub.name} · ${duration(segment.transfer_penalty_mins)}`;
      li.append(node('p', warning, 'transfer-note'));
      $('transfer-alerts').append(node('p', warning, 'transfer-note'));
    }
    li.append(node('span', mode, 'leg-mode'), node('strong', segment.carrier_or_line),
      node('p', `${segment.origin_hub.name} → ${segment.destination_hub.name}`, 'leg-endpoints'),
      node('p', `${duration(segment.duration_mins)} · ${money.format(segment.cost_usd)} · ${distance.format(segment.distance_km)} km`, 'muted'));
    const button = node('button', 'Compare direct options', 'secondary-button');
    button.type = 'button';
    button.addEventListener('click', () => showComparison(segment, result.preference));
    li.append(button);
    $('route-segments').append(li);
  }
}
async function showComparison(segment, preference) {
  const token = ++comparisonVersion;
  $('segment-comparison').hidden = false;
  text('comparison-heading', 'Compare this segment');
  text('comparison-status', `Loading ${segment.origin_hub.name} → ${segment.destination_hub.name}…`);
  $('comparison-options').replaceChildren();
  try {
    const result = await compareSegment(segment.origin_hub.id, segment.destination_hub.id, preference);
    if (token !== comparisonVersion) return;
    text('comparison-status', `${segment.origin_hub.name} → ${segment.destination_hub.name} · ${preferences[preference]}`);
    if (!result.options.length) $('comparison-options').append(node('p', 'No direct options found.', 'muted'));
    for (const {rank, rank_score, leg} of result.options) {
      const item = node('div', undefined, 'comparison-option');
      item.append(node('strong', `${rank}. ${leg.carrier_or_line}`),
        node('p', `${modeNames[leg.mode] ?? leg.mode} · ${duration(leg.duration_mins)} · ${money.format(leg.cost_usd)}`, 'muted'),
        node('p', `Rank score: ${distance.format(rank_score)}${leg.id === segment.leg_id ? ' · Selected route' : ''}`, 'muted'));
      $('comparison-options').append(item);
    }
  } catch (error) {
    if (token === comparisonVersion) text('comparison-status', `Comparison failed: ${error.message}`);
  }
}
async function onSearchFormSubmit(event) {
  event.preventDefault();
  if (busy || searching || !networkReady) return;
  const data = new FormData(event.currentTarget);
  const origin = data.get('origin_hub_id'), destination = data.get('destination_hub_id');
  const preference = data.get('preference');
  if (!origin || !destination || origin === destination) {
    text('search-status', 'Choose two different hubs.');
    return;
  }
  const token = ++searchVersion;
  clearMapLayers();
  resetResults('Searching…', 'Calculating a route through the network.');
  text('search-status', 'Searching the transportation graph…');
  text('animation-status', 'Waiting for backend');
  searching = true;
  updateControls();
  let result;
  try {
    result = await searchBestRoute(origin, destination, preference);
    if (token !== searchVersion) return;
    if (result.found) {
      renderRoute(result);
      text('search-status', 'Route found. You can search again at any time.');
    } else {
      resetResults('No route found', 'Try different hubs or a different preference.');
      text('search-status', 'No connection was found.');
    }
  } catch (error) {
    if (token === searchVersion) {
      resetResults('Search failed', error.message);
      text('search-status', error.message);
      text('animation-status', 'Search failed');
    }
    return;
  } finally {
    searching = false;
    updateControls();
  }
  if (!mapReady) {
    text('animation-status', 'Map unavailable; results are shown in the sidebar.');
    return;
  }
  try {
    await animateExplorationSteps(result.explored_steps ?? [], 500, async () => {
      if (token !== searchVersion) return;
      if (result.found) await animateWinningRoute(result.best_path);
      else text('animation-status', 'Exploration complete · no route found');
    });
  } catch (error) {
    if (token === searchVersion) text('animation-status', `Animation failed: ${error.message}`);
  }
}
// Reload authoritative network data, including auto-generated walking legs.
async function refreshNetwork() {
  networkReady = false;
  updateControls();
  text('connection-status', 'Refreshing network…');
  try {
    const [hubs, legs] = await Promise.all([fetchHubs(), fetchLegs()]);
    if (!Array.isArray(hubs) || !Array.isArray(legs)) throw new Error('Invalid network response.');
    populateHubDropdowns(hubs);
    hubCount = hubs.length;
    text('hub-count', hubCount);
    text('leg-count', legs.length);
    networkReady = true;
    text('connection-status', 'API connected');
    $('connection-dot').classList.remove('offline');
    $('connection-dot').classList.add('online');
    if (mapReady) {
      try { refreshMapSelection = renderHubMarkers(hubs, selectHubFromMap, hubSelectionError); $('map-status').hidden = true; }
      catch (error) { $('map-status').hidden = false; text('map-status', `Map update failed: ${error.message}`); }
    }
  } catch (error) {
    text('connection-status', 'Network refresh failed');
    $('connection-dot').classList.remove('online');
    $('connection-dot').classList.add('offline');
    throw error;
  } finally { updateControls(); }
}
function invalidateRoute() {
  searchVersion++;
  clearMapLayers();
  resetResults('Network updated', 'Search again using the updated transportation network.');
  text('search-status', 'Choose an origin, destination and preference.');
}
function requiredText(data, key, label) {
  const value = String(data.get(key) ?? '').trim();
  if (!value) throw new Error(`${label} is required.`);
  return value;
}
function numeric(data, key, label, min, max = Infinity, integer = false, optional = false) {
  const raw = String(data.get(key) ?? '').trim();
  if (!raw && optional) return undefined;
  const value = Number(raw);
  if (!raw || !Number.isFinite(value) || value < min || value > max || (integer && !Number.isInteger(value))) {
    throw new Error(`${label} must be ${integer ? 'a whole number' : 'a number'} ${max === Infinity ? `of at least ${min}` : `between ${min} and ${max}`}.`);
  }
  return value;
}
function hubPayload(data) {
  const payload = {
    name: requiredText(data, 'name', 'Hub name'),
    city: requiredText(data, 'city', 'City'),
    country: requiredText(data, 'country', 'Country'),
    hub_type: requiredText(data, 'hub_type', 'Hub type'),
    latitude: numeric(data, 'latitude', 'Latitude', -90, 90),
    longitude: numeric(data, 'longitude', 'Longitude', -180, 180),
    iata_code: String(data.get('iata_code') ?? '').trim().toUpperCase() || null
  };
  if (!['bus_stop', 'train_station', 'airport', 'multimodal_hub'].includes(payload.hub_type)) throw new Error('Invalid hub type.');
  if (payload.iata_code && !/^[A-Z]{3}$/.test(payload.iata_code)) throw new Error('IATA code must contain three letters.');
  const id = String(data.get('id') ?? '').trim();
  if (id) payload.id = id;
  const buffer = numeric(data, 'min_transfer_buffer_mins', 'Transfer buffer', 0, Infinity, true, true);
  if (buffer !== undefined) payload.min_transfer_buffer_mins = buffer;
  return payload;
}
function legPayload(data) {
  const origin = requiredText(data, 'origin_hub_id', 'Origin hub');
  const destination = requiredText(data, 'destination_hub_id', 'Destination hub');
  if (origin === destination) throw new Error('Origin and destination must be different.');
  const mode = requiredText(data, 'mode', 'Transport mode');
  if (!['bus', 'train', 'flight'].includes(mode)) throw new Error('Invalid transport mode.');
  const departure = String(data.get('departure_time_utc') ?? '').trim() || null;
  if (departure && !/^([01]\d|2[0-3]):[0-5]\d$/.test(departure)) throw new Error('Departure must be in HH:MM UTC format.');
  const payload = {
    origin_hub_id: origin, destination_hub_id: destination, mode,
    carrier_or_line: requiredText(data, 'carrier_or_line', 'Carrier / line'),
    departure_time_utc: departure,
    duration_mins: numeric(data, 'duration_mins', 'Duration', 1, Infinity, true),
    cost_usd: numeric(data, 'cost_usd', 'Cost', 0),
    frequency_mins: numeric(data, 'frequency_mins', 'Frequency', 1, Infinity, true, true) ?? null,
    is_active: data.has('is_active')
  };
  const km = numeric(data, 'distance_km', 'Distance', 0, Infinity, false, true);
  if (km !== undefined) payload.distance_km = km;
  return payload;
}
async function submitNetworkForm(event, kind) {
  event.preventDefault();
  if (busy || searching || !networkReady) return;
  const form = event.currentTarget;
  const isHub = kind === 'hub';
  const statusId = isHub ? 'hub-form-status' : 'leg-form-status';
  let payload;
  try { payload = (isHub ? hubPayload : legPayload)(new FormData(form)); }
  catch (error) { formStatus(statusId, error.message, 'error'); return; }
  busy = true;
  updateControls();
  formStatus(statusId, isHub ? 'Creating hub…' : 'Creating connection…');
  try {
    const result = await (isHub ? submitNewHub(payload) : submitNewLeg(payload));
    // POST succeeded. Do not retry it if the subsequent GET fails.
    invalidateRoute();
    form.reset();
    let message;
    if (isHub) {
      const count = result.auto_walk_legs_created;
      message = `Created ${result.hub.name} (${result.hub.id}). ${count} automatic walking connection${count === 1 ? '' : 's'} created.`;
    } else {
      message = `Created ${result.leg.carrier_or_line} (${result.leg.id}). ${distance.format(result.leg.distance_km)} km.${result.leg.is_active ? '' : ' Connection is inactive.'}`;
    }
    formStatus(statusId, `${message} Refreshing network…`, 'success');
    try {
      await refreshNetwork();
      formStatus(statusId, message, 'success');
      text('network-refresh-status', 'Network updated.');
    } catch (error) {
      formStatus(statusId, `${message} Saved, but refresh failed. Use Refresh network; do not submit again.`, 'error');
      text('network-refresh-status', error.message);
    }
  } catch (error) {
    // A network failure may occur after the server has already saved the object.
    formStatus(statusId, error.status ? `Creation failed: ${error.message}` : `Could not confirm creation: ${error.message} Refresh network before retrying.`, 'error');
    if (!error.status || error.status >= 500) {
      networkReady = false;
      invalidateRoute();
      text('network-refresh-status', 'Refresh network to verify whether the change was saved.');
    }
  } finally { busy = false; updateControls(); }
}
function onAddHubFormSubmit(event) { return submitNetworkForm(event, 'hub'); }
function onAddLegFormSubmit(event) { return submitNetworkForm(event, 'leg'); }
async function onRefreshNetwork() {
  if (busy || searching) return;
  busy = true; updateControls();
  invalidateRoute();
  text('network-refresh-status', 'Refreshing network…');
  try { await refreshNetwork(); text('network-refresh-status', 'Network refreshed.'); }
  catch (error) { text('network-refresh-status', `Refresh failed: ${error.message}`); }
  finally { busy = false; updateControls(); }
}
async function initialize() {
  try { initMap('map'); mapReady = true; }
  catch (error) { text('map-status', error.message); }
  busy = true; updateControls();
  try {
    await refreshNetwork();
    text('search-status', hubCount < 2 ? 'At least two hubs are needed.' : 'Choose an origin, destination and preference.');
    text('animation-status', mapReady ? 'Ready to search' : 'Map unavailable');
    text('hub-form-status', 'Enter the new hub details.');
    text('leg-form-status', 'Select two different hubs.');
  } catch (error) {
    text('search-status', error.message);
    text('network-refresh-status', 'Network load failed. Use Refresh network to retry.');
  } finally { busy = false; updateControls(); }
}
$('search-form').addEventListener('submit', onSearchFormSubmit);
$('search-form').addEventListener('change', onSearchSelectionChanged);
$('add-hub-form').addEventListener('submit', onAddHubFormSubmit);
$('add-leg-form').addEventListener('submit', onAddLegFormSubmit);
$('add-leg-form').addEventListener('change', event => updateControls(event.target.id));
$('refresh-network').addEventListener('click', onRefreshNetwork);
$('hub-iata').addEventListener('input', event => { event.currentTarget.value = event.currentTarget.value.toUpperCase(); });
initialize();
