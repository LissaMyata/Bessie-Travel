// TEAM_CONTRACT §7.4 — network initialization, route search and segment comparison.
import { fetchHubs, fetchLegs, searchBestRoute, compareSegment } from './api.js';
import { initMap, renderHubMarkers, clearMapLayers, animateExplorationSteps, animateWinningRoute } from './animator.js';

const $ = id => document.getElementById(id);
const modeNames = { bus: 'Bus', train: 'Train', flight: 'Flight', walk_transfer: 'Walk' };
const modeColors = { bus: '#f97316', train: '#2563eb', flight: '#9333ea', walk_transfer: '#10b981' };
const preferences = { fastest: 'Fastest', cheapest: 'Cheapest', balanced: 'Balanced' };
const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const distance = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 });
let mapReady = false;
let searchVersion = 0, comparisonVersion = 0;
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
  $('search-button').disabled = true;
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
    if (token === searchVersion) $('search-button').disabled = false;
  }
  if (!mapReady) {
    text('animation-status', 'Map unavailable; results are shown in the sidebar.');
    return;
  }
  try {
    await animateExplorationSteps(result.explored_steps ?? [], 100, async () => {
      if (token !== searchVersion) return;
      if (result.found) await animateWinningRoute(result.best_path);
      else text('animation-status', 'Exploration complete · no route found');
    });
  } catch (error) {
    if (token === searchVersion) text('animation-status', `Animation failed: ${error.message}`);
  }
}
async function initialize() {
  try { initMap('map'); mapReady = true; }
  catch (error) { text('map-status', error.message); }
  try {
    const [hubs, legs] = await Promise.all([fetchHubs(), fetchLegs()]);
    populateHubDropdowns(hubs);
    text('hub-count', hubs.length); text('leg-count', legs.length);
    text('connection-status', 'API connected');
    $('connection-dot').classList.add('online');
    $('search-button').disabled = hubs.length < 2;
    text('search-status', hubs.length < 2 ? 'At least two hubs are needed.' : 'Choose an origin, destination and preference.');
    if (mapReady) {
      renderHubMarkers(hubs); $('map-status').hidden = true;
      text('animation-status', 'Ready to search');
    } else text('animation-status', 'Map unavailable');
  } catch (error) {
    text('connection-status', 'Network load failed');
    $('connection-dot').classList.remove('online'); $('connection-dot').classList.add('offline');
    text('map-status', error.message); text('search-status', error.message);
  }
}
$('search-form').addEventListener('submit', onSearchFormSubmit);
// Network management submission is deliberately reserved for the next stage.
for (const id of ['add-hub-form', 'add-leg-form']) $(id).addEventListener('submit', event => event.preventDefault());
initialize();
