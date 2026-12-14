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

Expected with the reference build: `Ran 15 tests` and `OK`. To use an already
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

Reference: `bessie-fuzzy-hub-search.zip` layered over `bessie-distinct-hubs.zip` and `bessie-map-hub-selection.zip`,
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
