// TEAM_CONTRACT §7.4 — network initialization, route search and segment comparison.
import { fetchHubs, fetchLegs, searchBestRoute, compareSegment, submitNewHub, submitNewLeg } from './api.js';
import { initMap, enableMapHubCreation, renderHubMarkers, clearMapLayers, animateExplorationSteps, animateWinningRoute } from './animator.js';

const $ = id => document.getElementById(id);
const SEARCH_PLAYBACK_MS = 10000;
const EXPLORATION_SHARE = 0.7;
const modeNames = { bus: 'Bus', train: 'Train', flight: 'Flight', walk_transfer: 'Walk' };
const modeColors = { bus: '#f97316', train: '#2563eb', flight: '#9333ea', walk_transfer: '#10b981' };
const preferences = { fastest: 'Fastest', cheapest: 'Cheapest', balanced: 'Balanced' };
const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const distance = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 });
let mapReady = false;
let refreshMapSelection = () => {};
let hubPickers = [];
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
  for (const picker of hubPickers) picker.sync();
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
// Normalize names for accent-, case- and punctuation-insensitive matching.
function normalizeHubText(value) {
  return String(value ?? '').normalize('NFKD').toLowerCase().replace(/\p{M}/gu, '')
    .replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
}
// Optimal string alignment distance: insertion, deletion, substitution or adjacent swap.
function typoDistance(a, b) {
  let older = null, previous = Array.from({length: b.length + 1}, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const row = [i];
    for (let j = 1; j <= b.length; j++) {
      row[j] = Math.min(row[j-1]+1, previous[j]+1, previous[j-1]+(a[i-1] !== b[j-1] ? 1 : 0));
      if (i > 1 && j > 1 && a[i-1] === b[j-2] && a[i-2] === b[j-1]) {
        row[j] = Math.min(row[j], older[j-2]+1);
      }
    }
    older = previous; previous = row;
  }
  return previous[b.length];
}
function indexHub(hub) {
  const fields = [hub.city, hub.country, hub.name, hub.iata_code].map(normalizeHubText).filter(Boolean);
  return {hub, fields, words: [...new Set(fields.flatMap(field => field.split(' ')))]};
}
function hubMatchScore(entry, query) {
  if (!query) return 0;
  if (entry.fields.includes(query)) return 0;
  let total = 0;
  for (const token of query.split(' ')) {
    let best = Infinity;
    for (const word of entry.words) {
      if (word === token) best = Math.min(best, 1);
      else if (word.startsWith(token)) best = Math.min(best, 2);
      else if (token.length >= 3 && word.includes(token)) best = Math.min(best, 3);
      else if (token.length >= 4) {
        const tolerance = token.length >= 8 ? 2 : 1;
        if (Math.abs(word.length-token.length) <= tolerance) {
          const edits = typoDistance(token, word);
          if (edits <= tolerance) best = Math.min(best, 5 + edits);
        }
      }
    }
    if (!Number.isFinite(best)) return Infinity;
    total += best;
  }
  return total;
}
function hubLabel(hub) {
  return `${hub.city} · ${hub.name}${hub.iata_code ? ` (${hub.iata_code})` : ''} — ${hub.country}`;
}
let hubSearchIndex = [];
// The text box is just a search UI. The hidden select remains the authoritative hub ID.
function createHubPicker(role) {
  const input = $(`${role}-query`), select = $(`${role}-hub`);
  const menu = $(`${role}-menu`), list = $(`${role}-suggestions`), hint = $(`${role}-hint`);
  let lastValue = select.value, matches = [], active = -1;
  function highlight(index) {
    active = index;
    [...list.children].forEach((el, i) => el.setAttribute('aria-selected', String(i === active)));
    if (active >= 0) {
      input.setAttribute('aria-activedescendant', list.children[active].id);
      list.children[active].scrollIntoView({block:'nearest'});
    } else input.removeAttribute('aria-activedescendant');
  }
  function close() {
    menu.hidden = true;
    input.setAttribute('aria-expanded', 'false');
    input.removeAttribute('aria-activedescendant');
    active = -1;
  }
  function render() {
    if (input.disabled) return close();
    const query = select.value ? '' : normalizeHubText(input.value);
    const available = new Set([...select.options].filter(o => o.value && !o.disabled).map(o => o.value));
    const ranked = hubSearchIndex.filter(entry => available.has(entry.hub.id))
      .map(entry => ({hub:entry.hub, score:hubMatchScore(entry,query)}))
      .filter(entry => Number.isFinite(entry.score)).sort((a,b) => a.score-b.score);
    matches = ranked.slice(0,30).map(entry => entry.hub);
    list.replaceChildren();
    matches.forEach((hub,i) => {
      const option = node('li', undefined, 'hub-suggestion');
      option.id = `${role}-suggestion-${i}`;
      option.dataset.hubId = hub.id;
      option.setAttribute('role','option');
      option.setAttribute('aria-selected','false');
      option.append(node('strong',hub.name), node('small',`${hub.city}, ${hub.country}${hub.iata_code ? ` · ${hub.iata_code}` : ''}`));
      list.append(option);
    });
    hint.textContent = !matches.length ? 'No available hubs match. Try another spelling.' :
      ranked.length > matches.length ? `Showing ${matches.length} of ${ranked.length} hubs. Type to narrow results.` : '';
    menu.hidden = false;
    input.setAttribute('aria-expanded','true');
    highlight(-1);
  }
  function choose(hub) {
    if (input.disabled || !hub || hubSelectionError(hub, role)) return;
    close();
    if (select.value !== hub.id) {
      select.value = hub.id;
      select.dispatchEvent(new Event('change', {bubbles:true}));
    } else input.value = hubLabel(hub);
  }
  input.addEventListener('focus', () => { if (select.value) input.select(); render(); });
  input.addEventListener('click', () => { if (menu.hidden) render(); });
  input.addEventListener('input', () => {
    if (select.value) {
      select.value = ''; lastValue = '';
      select.dispatchEvent(new Event('change',{bubbles:true}));
    }
    render();
  });
  input.addEventListener('blur', close);
  list.addEventListener('pointerdown', event => event.preventDefault());
  list.addEventListener('click', event => {
    const option = event.target.closest('[role="option"]');
    if (option) choose(matches.find(hub => hub.id === option.dataset.hubId));
  });
  input.addEventListener('keydown', event => {
    if (event.key === 'Escape') { close(); return; }
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      if (menu.hidden) render();
      if (matches.length) highlight(active < 0 ? (event.key === 'ArrowDown' ? 0 : matches.length-1) :
        (active + (event.key === 'ArrowDown' ? 1 : -1) + matches.length) % matches.length);
    } else if (event.key === 'Enter' && (!menu.hidden || !select.value)) {
      event.preventDefault();
      if (active >= 0) choose(matches[active]);
    }
  });
  return {sync() {
    input.disabled = select.disabled;
    if (select.value !== lastValue) {
      lastValue = select.value;
      const hub = hubSearchIndex.find(entry => entry.hub.id === lastValue)?.hub;
      input.value = hub ? hubLabel(hub) : '';
      close();
    } else if (input.disabled) close();
    else if (!menu.hidden) render();
  }};
}
function populateHubDropdowns(hubs) {
  const sorted = [...hubs].sort((a, b) => a.city.localeCompare(b.city) || a.name.localeCompare(b.name));
  hubSearchIndex = sorted.map(indexHub);
  for (const select of document.querySelectorAll('[data-hub-select]')) {
    const previous = select.value;
    select.replaceChildren(new Option(select.name === 'origin_hub_id' ? 'Select origin' : 'Select destination', ''));
    for (const hub of sorted) {
      select.add(new Option(hubLabel(hub), hub.id));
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
    const steps = result.explored_steps ?? [];
    const path = result.found ? result.best_path ?? [] : [];
    // Give both phases a share of the budget, or all of it to the only phase.
    const explorationMs = steps.length
      ? (path.length ? SEARCH_PLAYBACK_MS * EXPLORATION_SHARE : SEARCH_PLAYBACK_MS)
      : 0;
    const routeMs = path.length ? SEARCH_PLAYBACK_MS - explorationMs : 0;
    await animateExplorationSteps(steps, 500, async () => {
      if (token !== searchVersion) return;
      if (result.found) await animateWinningRoute(path, routeMs);
      else text('animation-status', 'Exploration complete · no route found');
    }, explorationMs);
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
// Suggest a location without creating a hub or changing its clicked coordinates.
let locationVersion = 0, locationRequest = null;
function cancelLocationLookup() {
  locationVersion++;
  locationRequest?.abort();
  locationRequest = null;
}
function kmBetween(lat, lon, hub) {
  const radians = n => n * Math.PI / 180;
  const a = Math.sin(radians(hub.latitude-lat)/2)**2 +
    Math.cos(radians(lat))*Math.cos(radians(hub.latitude))*Math.sin(radians(hub.longitude-lon)/2)**2;
  return 6371 * 2 * Math.asin(Math.sqrt(Math.min(1, Math.max(0, a))));
}
function nearbyLocation(lat, lon) {
  // Heuristic, not boundary data: require a hub within 1 km and no conflicting
  // city/country within 3 km. Do not copy labels from distant hubs.
  const nearby = hubSearchIndex.map(({hub}) => ({hub, km: kmBetween(lat, lon, hub)}))
    .filter(x => x.km <= 3).sort((a,b) => a.km-b.km);
  const first = nearby[0];
  if (!first || first.km > 1 || !first.hub.city?.trim() || !first.hub.country?.trim()) return null;
  const key = h => `${normalizeHubText(h.city)}|${normalizeHubText(h.country)}`;
  if (nearby.some(x => key(x.hub) !== key(first.hub))) return null;
  return {city:first.hub.city, country:first.hub.country};
}
function setLocationSuggestion(suggestion, message, external = false) {
  if (suggestion) {
    $('hub-city').value = suggestion.city;
    $('hub-country').value = suggestion.country;
  }
  text('hub-location-status', message);
  if (external) {
    const link = node('a', 'Geoapify');
    link.href = 'https://www.geoapify.com/'; link.target = '_blank'; link.rel = 'noopener noreferrer';
    $('hub-location-status').append(' · Powered by ', link, ' · © OpenStreetMap contributors');
  }
}
async function lookupLocation(lat, lon, key, token) {
  const controller = new AbortController();
  locationRequest = controller;
  const timer = setTimeout(() => controller.abort(), 8000);
  try {
    const url = new URL('https://api.geoapify.com/v1/geocode/reverse');
    url.search = new URLSearchParams({lat:String(lat), lon:String(lon), format:'json', lang:'en', limit:'1', apiKey:key});
    const response = await fetch(url.toString(), {signal:controller.signal, credentials:'omit'});
    if (!response.ok) throw new Error('Location lookup unavailable');
    const data = await response.json();
    if (token !== locationVersion) return;
    const result = data.results?.[0];
    // Conservative local acceptance rules, not calibrated probabilities.
    const city = typeof result?.city === 'string' ? result.city.trim() : '';
    const country = typeof result?.country === 'string' ? result.country.trim() : '';
    const confidence = result?.rank?.confidence_city_level;
    const meters = result?.distance;
    if (city && country && Number.isFinite(confidence) && confidence >= .8 &&
        Number.isFinite(meters) && meters >= 0 && meters <= 1000 &&
        ['amenity','building','street','suburb','district','postcode','city'].includes(result.result_type)) {
      setLocationSuggestion({city,country}, 'Suggested city and country. Verify before creating the hub.', true);
    } else {
      setLocationSuggestion(null, 'No sufficiently reliable city and country found. Enter them manually.', true);
    }
  } catch {
    if (token === locationVersion) setLocationSuggestion(null, 'Location lookup unavailable. Enter city and country manually.');
  } finally {
    clearTimeout(timer);
    if (locationRequest === controller) locationRequest = null;
  }
}
function prepareHubAtLocation(lat, lon) {
  if (busy || searching || !networkReady) return 'Please wait until the current request finishes.';
  if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat)>90 || Math.abs(lon)>180) return 'Invalid coordinates.';
  cancelLocationLookup();
  const form = $('add-hub-form');
  form.closest('details').open = true;
  $('hub-latitude').value = lat.toFixed(6);
  $('hub-longitude').value = lon.toFixed(6);
  // Old location labels must not be reused for a different map point.
  $('hub-city').value = ''; $('hub-country').value = '';
  formStatus('hub-form-status', 'Map coordinates filled. Complete and review the form, then click Create hub.');
  const key = $('geocoding-key').value.trim();
  if (key) {
    setLocationSuggestion(null, 'Looking up city and country…');
    void lookupLocation(lat, lon, key, locationVersion);
  } else {
    const suggestion = nearbyLocation(lat, lon);
    setLocationSuggestion(suggestion, suggestion ? 'Estimated from a nearby hub (within 1 km). Verify city and country.' : 'No reliable nearby hub. Enter city and country manually, or configure worldwide lookup.');
  }
  form.scrollIntoView({block:'nearest'});
  $('hub-name').focus({preventScroll:true});
  return null;
}
function onAddHubFormSubmit(event) { cancelLocationLookup(); return submitNetworkForm(event, 'hub'); }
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
  try { initMap('map'); enableMapHubCreation(prepareHubAtLocation); mapReady = true; }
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
$('search-form').addEventListener('change', event => {
  if (event.target.matches('select, input[name="preference"]')) onSearchSelectionChanged(event);
});
hubPickers = ['origin', 'destination'].map(createHubPicker);
$('add-hub-form').addEventListener('submit', onAddHubFormSubmit);
$('add-hub-form').addEventListener('input', event => {
  if (['hub-latitude','hub-longitude','hub-city','hub-country'].includes(event.target.id)) {
    cancelLocationLookup();
    text('hub-location-status', 'Location edited manually. Verify coordinates, city and country.');
  }
});
$('add-hub-form').addEventListener('reset', () => { cancelLocationLookup(); text('hub-location-status', ''); });
$('add-leg-form').addEventListener('submit', onAddLegFormSubmit);
$('add-leg-form').addEventListener('change', event => updateControls(event.target.id));
$('refresh-network').addEventListener('click', onRefreshNetwork);
$('hub-iata').addEventListener('input', event => { event.currentTarget.value = event.currentTarget.value.toUpperCase(); });
initialize();
