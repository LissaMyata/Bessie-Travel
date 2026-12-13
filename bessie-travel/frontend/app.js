// Stage 1: load network data and populate the new page.
// Route search, add forms and animation event handlers are added in the next stages.
import { fetchHubs, fetchLegs } from './api.js';
import { initMap, renderHubMarkers } from './animator.js';

function populateHubDropdowns(hubs) {
  const sorted = [...hubs].sort((a, b) => a.city.localeCompare(b.city) || a.name.localeCompare(b.name));
  for (const select of document.querySelectorAll('[data-hub-select]')) {
    const previous = select.value;
    const placeholder = new Option(select.name === 'origin_hub_id' ? 'Select origin' : 'Select destination', '');
    select.replaceChildren(placeholder);
    for (const hub of sorted) {
      select.add(new Option(`${hub.city} · ${hub.name}${hub.iata_code ? ` (${hub.iata_code})` : ''} — ${hub.country}`, hub.id));
    }
    if (sorted.some(hub => hub.id === previous)) select.value = previous;
  }
}

async function initialize() {
  const connection = document.querySelector('#connection-status');
  const dot = document.querySelector('#connection-dot');
  const mapStatus = document.querySelector('#map-status');
  let mapReady = false;
  try {
    initMap('map');
    mapReady = true;
  } catch (error) {
    mapStatus.textContent = error.message;
  }
  try {
    const [hubs, legs] = await Promise.all([fetchHubs(), fetchLegs()]);
    populateHubDropdowns(hubs);
    document.querySelector('#hub-count').textContent = hubs.length;
    document.querySelector('#leg-count').textContent = legs.length;
    connection.textContent = 'API connected';
    dot.classList.add('online');
    if (mapReady) {
      renderHubMarkers(hubs);
      mapStatus.hidden = true;
    }
  } catch (error) {
    connection.textContent = 'Network load failed';
    dot.classList.remove('online');
    dot.classList.add('offline');
    mapStatus.textContent = error.message;
  }
}

// The forms are layout-only at this stage; also prevent implicit submission.
for (const form of document.querySelectorAll('form')) {
  form.addEventListener('submit', event => event.preventDefault());
}
initialize();
