// TEAM_CONTRACT §7.3 — map and visual playback of backend search results.
let map, hubLayer, explorationLayer, routeLayer, vehicleLayer, activeSearchLayer;
let generation = 0;
const pending = new Map();
const hubColors = {
  bus_stop: '#f97316', train_station: '#2563eb',
  airport: '#9333ea', multimodal_hub: '#116e6a'
};
const modeNames = { bus: 'Bus', train: 'Train', flight: 'Flight', walk_transfer: 'Walk' };

function _getModeVisualStyle(mode) {
  const styles = {
    bus: { color: '#f97316', dashArray: '8, 6', weight: 5 },
    train: { color: '#2563eb', dashArray: null, weight: 5 },
    flight: { color: '#9333ea', dashArray: '2, 8', weight: 5 },
    walk_transfer: { color: '#10b981', dashArray: '4, 4', weight: 3 }
  };
  return styles[mode] || { color: '#64748b', dashArray: null, weight: 3 };
}
function _drawSegment(fromCoords, toCoords, style, layerGroup) {
  return L.polyline([fromCoords, toCoords], { ...style, interactive: false }).addTo(layerGroup);
}
function coords(hub) { return [hub.latitude, hub.longitude]; }
function reduceMotion() { return globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false; }
function status(message) {
  const el = document.getElementById('animation-status');
  if (el) el.textContent = message;
}
function delay(ms, token) {
  if (token !== generation) return Promise.resolve(false);
  return new Promise(resolve => {
    const timer = setTimeout(() => { pending.delete(timer); resolve(token === generation); }, ms);
    pending.set(timer, resolve);
  });
}
export function initMap(containerId) {
  if (map) return map;
  if (!globalThis.L) throw new Error('Leaflet could not load. Check your internet connection.');
  map = L.map(containerId, { worldCopyJump: true }).setView([35, 15], 3);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }).addTo(map);
  explorationLayer = L.layerGroup().addTo(map);
  routeLayer = L.layerGroup().addTo(map);
  hubLayer = L.layerGroup().addTo(map);
  vehicleLayer = L.layerGroup().addTo(map);
  activeSearchLayer = L.layerGroup().addTo(map);
  return map;
}
export function renderHubMarkers(hubs, onSelectHub, getSelectionError = () => null) {
  if (!map || !hubLayer) throw new Error('Initialize the map first.');
  hubLayer.clearLayers();
  const coordinates = [];
  const refreshActions = [];
  for (const hub of hubs) {
    const point = coords(hub);
    const color = hubColors[hub.hub_type] || '#64748b';
    const marker = L.circleMarker(point, {
      radius: 7, color: '#ffffff', weight: 2, fillColor: color, fillOpacity: 0.95
    }).addTo(hubLayer);
    const tooltip = document.createElement('span');
    tooltip.textContent = hub.name;
    marker.bindTooltip(tooltip);
    const popup = document.createElement('div');
    popup.className = 'hub-popup';
    const title = document.createElement('strong');
    title.textContent = hub.name;
    popup.append(title);
    for (const value of [`${hub.city}, ${hub.country}`, hub.hub_type.replaceAll('_', ' '), hub.iata_code]) {
      if (!value) continue;
      const line = document.createElement('span');
      line.textContent = value;
      popup.append(line);
    }
    if (typeof onSelectHub === 'function') {
      const actions = document.createElement('div');
      actions.className = 'hub-popup-actions';
      const feedback = document.createElement('span');
      feedback.setAttribute('role', 'status');
      const buttons = [];
      for (const [role, label] of [['origin', 'Set as origin'], ['destination', 'Set as destination']]) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = `hub-select-button ${role}`;
        button.textContent = label;
        button.setAttribute('aria-label', `${label}: ${hub.name}`);
        button.addEventListener('click', event => {
          event.stopPropagation();
          // app.js owns the search form and decides whether selection is allowed.
          const error = onSelectHub(hub, role);
          if (error) feedback.textContent = error;
          else { feedback.textContent = ''; marker.closePopup(); }
        });
        buttons.push({ button, role });
        actions.append(button);
      }
      const syncActions = () => {
        const reasons = [];
        for (const {button, role} of buttons) {
          const reason = getSelectionError(hub, role);
          button.disabled = Boolean(reason);
          button.title = reason || '';
          if (reason && !reasons.includes(reason)) reasons.push(reason);
        }
        feedback.textContent = reasons.join(' ');
      };
      // Refresh on popup opening and whenever the search form changes.
      marker.on('popupopen', syncActions);
      refreshActions.push(() => { if (marker.isPopupOpen()) syncActions(); });
      popup.append(actions, feedback);
    }
    marker.bindPopup(popup);
    coordinates.push(point);
  }
  if (coordinates.length) map.fitBounds(coordinates, { padding: [35, 35], maxZoom: 9, animate: false });
  return () => { for (const refresh of refreshActions) refresh(); };
}
export function clearMapLayers() {
  // Cancel pending playback before removing layers; hub markers stay on the map.
  generation++;
  for (const [timer, resolve] of pending) { clearTimeout(timer); resolve(false); }
  pending.clear();
  explorationLayer?.clearLayers();
  activeSearchLayer?.clearLayers();
  routeLayer?.clearLayers();
  vehicleLayer?.clearLayers();
  status('Ready to search');
}
export async function animateExplorationSteps(exploredSteps, intervalMs = 500, onDone) {
  const token = generation;
  if (!map) throw new Error('Initialize the map first.');
  const steps = [...exploredSteps].sort((a,b) => a.step_index - b.step_index);
  const instant = reduceMotion() || intervalMs <= 0;
  status(`Exploring connections · 0/${steps.length}`);
  if (steps.length) map.fitBounds(steps.flatMap(s => [s.from_coords, s.to_coords]), { padding: [35,35], maxZoom: 9, animate: false });

  // Small traces show every connection. Batch only large traces to cap playback time.
  const batch = Math.max(1, Math.ceil(steps.length / 30));
  for (let i = 0; i < steps.length; i++) {
    if (token !== generation) return false;
    const step = steps[i];
    const style = _getModeVisualStyle(step.mode);
    _drawSegment(step.from_coords, step.to_coords, {
      ...style, weight: 4, opacity: .8
    }, explorationLayer);
    if ((i+1) % batch === 0 || i === steps.length-1) {
      activeSearchLayer.clearLayers();
      // A contrasting outline and endpoint rings make the active edge visible,
      // even when different services overlap at exactly the same coordinates.
      _drawSegment(step.from_coords, step.to_coords, {
        color: '#ffffff', weight: 11, opacity: .95
      }, activeSearchLayer);
      _drawSegment(step.from_coords, step.to_coords, {
        ...style, weight: 7, opacity: 1
      }, activeSearchLayer);
      for (const point of [step.from_coords, step.to_coords]) {
        L.circleMarker(point, {
          radius: 11, color: style.color, weight: 3,
          fillColor: '#ffffff', fillOpacity: .45, interactive: false
        }).addTo(activeSearchLayer);
      }
      const mode = modeNames[step.mode] || step.mode;
      status(`Exploring ${i+1}/${steps.length} · ${mode} · ${step.carrier_or_line || ''}`);
      if (!instant && !(await delay(intervalMs, token))) return false;
    }
  }
  if (token !== generation) return false;
  activeSearchLayer.clearLayers();
  status(`Exploration complete · ${steps.length} connections examined`);
  // Hold the finished search trace briefly before showing the winning path.
  if (steps.length && !instant && !(await delay(1000, token))) return false;
  if (token !== generation) return false;
  if (onDone) await onDone();
  return token === generation;
}
export async function animateWinningRoute(bestPath) {
  const token = generation;
  if (!map) throw new Error('Initialize the map first.');
  if (!bestPath.length) { status('No route to display'); return true; }
  // Keep the search trace visible but dim it beneath the winning route.
  explorationLayer.eachLayer(line => line.setStyle({ opacity: .32 }));
  map.fitBounds(bestPath.flatMap(s => [coords(s.origin_hub), coords(s.destination_hub)]), { padding: [40,40], maxZoom: 10, animate: false });
  const instant = reduceMotion();
  const marker = L.circleMarker(coords(bestPath[0].origin_hub), {
    radius: 9, color: '#fff', weight: 3, fillColor: '#116e6a', fillOpacity: 1, interactive: false
  }).addTo(vehicleLayer);
  for (const [i, segment] of bestPath.entries()) {
    if (token !== generation) return false;
    const from = coords(segment.origin_hub), to = coords(segment.destination_hub);
    const style = _getModeVisualStyle(segment.mode);
    const mode = modeNames[segment.mode] || segment.mode;
    if (segment.is_transfer) {
      status(`Transfer at ${segment.origin_hub.name} · ${segment.transfer_penalty_mins} min`);
      if (!instant && !(await delay(600, token))) return false;
    }
    status(`Winning route · ${i+1}/${bestPath.length} · ${mode}`);
    _drawSegment(from, to, { ...style, opacity: 1 }, routeLayer);
    marker.setStyle({ fillColor: style.color });
    marker.setLatLng(from);
    if (!instant) {
      for (let frame = 1; frame <= 20; frame++) {
        if (!(await delay(30, token))) return false;
        const t = frame/20;
        marker.setLatLng([from[0]+(to[0]-from[0])*t, from[1]+(to[1]-from[1])*t]);
      }
    }
    marker.setLatLng(to);
  }
  status(`Route complete · ${bestPath.length} legs`);
  return true;
}
