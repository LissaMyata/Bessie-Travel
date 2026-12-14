// Stage 1: map initialization and hub markers (TEAM_CONTRACT §7.3).
// Exploration and winning-route animations will be added next.
let map;
let hubLayer;
const hubColors = {
  bus_stop: '#f97316', train_station: '#2563eb',
  airport: '#9333ea', multimodal_hub: '#116e6a'
};

export function initMap(containerId) {
  if (map) return map;
  if (!globalThis.L) throw new Error('Leaflet could not load. Check your internet connection.');
  map = L.map(containerId, { worldCopyJump: true }).setView([35, 15], 3);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }).addTo(map);
  hubLayer = L.layerGroup().addTo(map);
  return map;
}

export function renderHubMarkers(hubs) {
  if (!map || !hubLayer) throw new Error('Initialize the map first.');
  hubLayer.clearLayers();
  const coordinates = [];
  for (const hub of hubs) {
    const coords = [hub.latitude, hub.longitude];
    const color = hubColors[hub.hub_type] || '#64748b';
    const marker = L.circleMarker(coords, {
      radius: 7, color: '#ffffff', weight: 2, fillColor: color, fillOpacity: 0.95
    }).addTo(hubLayer);
    // Build DOM nodes rather than inserting untrusted names as HTML.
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
    marker.bindPopup(popup);
    coordinates.push(coords);
  }
  if (coordinates.length) map.fitBounds(coordinates, { padding: [35, 35], maxZoom: 9 });
}
