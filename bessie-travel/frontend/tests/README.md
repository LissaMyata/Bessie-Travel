# Bessie Travel — frontend regression tests

These tests belong to Gil's `frontend/` directory. They test the client-side
contract, not Bar's A* algorithm or Lisa's persistence layer. No production files,
real backend, real database, map tile requests, or running dev server are needed.

## Run API unit tests (Node.js 20+ recommended)

From the directory containing `frontend/`:

```sh
node --version
node --test frontend/tests/test_api.mjs
```

Expected with the reference build: 13 tests, 13 pass. Uses Node's built-in test
runner and a temporary replacement for fetch; no npm install or package.json.

## Run browser UI/animation logic tests (Python 3.11+)

One-time setup in WSL/Linux (activate your existing virtual environment instead
if you prefer):

```sh
python3 -m venv ~/.venvs/bessie-frontend-tests
source ~/.venvs/bessie-frontend-tests/bin/activate
python -m pip install -r frontend/tests/requirements.txt
python -m playwright install chromium
```

If venv is unavailable on Ubuntu, install `python3-venv` via apt. If Chromium
reports missing system libraries, use `python -m playwright install-deps chromium`
(with permission to install packages), or consult Playwright's installation docs.

Run from the directory containing `frontend/`:

```sh
python -m unittest discover -s frontend/tests -p 'test_frontend.py' -v
```

Expected with the reference build: `Ran 22 tests` and `OK`. To use an already
installed compatible Chromium binary, set `BESSIE_CHROMIUM_PATH` to its path.

The tests automatically start a fresh copy of `frontend/mock/server.py` on a free
local port for each test, load the actual HTML, CSS and JavaScript into a headless
Chromium browser, replace Leaflet with a small test double, and bridge browser
fetch calls to the isolated HTTP mock using Python. They clean up browser
contexts and the server after each test. No need to stop your running development
server or start another one. The mock fixture is reset each time; mutations never
reach the real database. The harness imports the current app.js/animator.js/api.js
and rewrites the two relative module imports only inside the test browser.

## Coverage

- API client: six exports, all three preferences, JSON request/response shapes,
  query parameter encoding, no route, HTTP 400/422/500, network failures.
- UI: initial data load, dropdown population and disabled states, typo-tolerant city/country/hub search, keyboard navigation, selection by hub
  popup, distinct endpoints in both directions and in add-connection form,
  clearing prior results, route summaries for all preferences, comparison,
  no-route state, server errors, successful hub/leg creation, auto-walk count,
  duplicate hub rejection and preservation of form values, invalid coordinates.
- Animator: exploration/route calls, order and transport styles, final marker
  position, clearing layers while retaining hubs, cancellation during playback.

## Scope and limitations

Reference: `bessie-map-add-hub.zip` layered over `bessie-fuzzy-hub-search.zip` and `bessie-distinct-hubs.zip` and `bessie-map-hub-selection.zip`,
plus the original `api.js` and `bessie-mock.zip` fixtures. The 8 hubs / 11 legs,
route costs, exact route IDs and status text are fixture-specific. If you change
mock data or intended UI labels, update the relevant assertions deliberately.
The Python harness is not a full end-to-end live Leaflet test: geography, real
map rendering, popup positioning, actual browser HTTP/CORS and full visual timing
still require local integration checks. Most playback tests use reduced motion;
one specifically uses timed playback to check cancellation. No A* optimality or
real database persistence assertions are included.

For a manual integration check, start the real backend as agreed with the team,
load the actual page, test both map popup buttons, all preferences, comparison,
zoom, route playback, and no-route handling. Coordinate write tests with the
team and use a disposable database.

## Git

Add only test source files (never virtual environments, browser binaries or
`__pycache__`):

```sh
git add frontend/tests/test_api.mjs frontend/tests/test_frontend.py frontend/tests/leaflet_stub.js frontend/tests/requirements.txt frontend/tests/README.md
git commit -m "Add frontend API and UI regression tests"
git push origin gil/frontend
```

Then use your team's normal review/merge process to bring the tests into `dev`.

## Map-click hub creation

Click an unmarked point, then **Add hub here**. The Add a hub form opens,
coordinates are filled to six decimal places, and previous city/country values
are cleared. Other draft fields are preserved. Cancel leaves the draft unchanged.
The hub is not saved until **Create hub** is submitted.

Without a geocoding key, a city/country pair is suggested only when a known
network hub is within 1 km and all known hubs within 3 km agree on the labels.
This is a proximity heuristic, not authoritative administrative boundaries.

For optional worldwide reverse geocoding, create a Geoapify browser API key at
https://myprojects.geoapify.com/ and restrict it to your app's allowed origins
(e.g. http://localhost:8000 and http://127.0.0.1:8000 for local development).
Enter it in the optional lookup field above the Add Hub form. Do not commit keys.
The key is only kept in the current page; it is not saved to localStorage or the
backend. Browser keys are visible to the client and should not be secret server keys.
Only confirmed clicks send coordinates to Geoapify. The app requires both city
and country, city-level confidence >= 0.8, distance <= 1000 m, and a suitable
result type. These are conservative app heuristics, not statistical guarantees.
Failed, incomplete or low-confidence lookups leave both names blank. Verify all
suggestions manually. Documentation: https://apidocs.geoapify.com/docs/geocoding/reverse-geocoding/

The six added browser tests cover cancellation, nearby suggestions, missing
locations, successful/rejected external lookup, provider failure, and manual
edits while a lookup is pending. All provider responses are simulated; no real
Geoapify account or live network access is required for the tests. Existing hub
marker clicks remain endpoint-selection actions. Confirm real Leaflet behavior
and the live provider locally before deploying.

### Fixed-duration playback
With normal motion settings, a search with a nonempty exploration trace and winning path targets 10 seconds (7 seconds exploration, including its hold, and 3 seconds winning route). A nonempty single-phase playback gets the full budget. Empty playback is immediate; reduced-motion mode remains immediate. Backend request time is excluded. The browser test checks elapsed time with a tolerance; other tests use reduced motion except the cancellation test.
