"""Browser integration tests for Bessie Travel, using only the isolated mock server.
Run: python -m unittest discover -s frontend/tests -p 'test_frontend.py' -v
"""
import base64
import re
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import importlib.util
import os
import threading
import time
import unittest
from pathlib import Path
from http.server import HTTPServer
from playwright.sync_api import sync_playwright, expect

HERE = Path(__file__).resolve().parent
JRS, TLV, PAR, AMS = 'hub_jrs_central', 'hub_tlv_hahagana', 'hub_par_gare_du_nord', 'hub_ams_airport'

class FrontendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        opts = {}
        if os.getenv('BESSIE_CHROMIUM_PATH'):
            opts['executable_path'] = os.environ['BESSIE_CHROMIUM_PATH']
        cls.browser = cls.pw.chromium.launch(**opts)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        # A fresh import creates a fresh network in memory for every test.
        spec = importlib.util.spec_from_file_location('bessie_mock_test', HERE.parent / 'mock' / 'server.py')
        mock = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mock)
        class QuietHandler(mock.Handler):
            delay = 0
            def log_message(self, *args): pass
        self.server = HTTPServer(('127.0.0.1', 0), QuietHandler)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        def stop():
            self.server.shutdown(); self.server.server_close(); thread.join(timeout=3)
        self.addCleanup(stop)
        self.context = self.browser.new_context(reduced_motion='reduce')
        self.addCleanup(self.context.close)
        # Load the actual HTML and JS in Chromium without external network access.
        # Bridge fetch to our isolated HTTP mock using Python. No live backend can be reached.
        self.page = self.context.new_page()
        self.errors = []
        self.page.on('pageerror', lambda error: self.errors.append(str(error)))
        self.posts = []
        self.fail_search = False
        self.geo_requests = []
        self.geo_response = {"results": []}
        self.geo_status = 200
        def backend_fetch(path, options):
            if path.startswith('https://api.geoapify.com/v1/geocode/reverse?'):
                self.geo_requests.append(path)
                return {'status':self.geo_status,'body':json.dumps(self.geo_response)}
            if not path.startswith('/api/'):
                raise ValueError('Only local mock API paths are allowed')
            method = options.get('method', 'GET')
            body = options.get('body')
            if method == 'POST': self.posts.append((path, json.loads(body)))
            if path == '/api/route/search' and self.fail_search:
                return {'status':503, 'body':json.dumps({'detail':'Test backend unavailable'})}
            req = Request(f'http://127.0.0.1:{self.server.server_port}'+path,
                          data=body.encode() if body is not None else None,
                          method=method, headers=options.get('headers', {}))
            try:
                with urlopen(req, timeout=5) as response:
                    return {'status':response.status, 'body':response.read().decode()}
            except HTTPError as error:
                return {'status':error.code, 'body':error.read().decode()}
        self.page.expose_function('mockFetch', backend_fetch)
        html = (HERE.parent/'index.html').read_text(encoding='utf-8')
        html = re.sub(r'<script\b[^>]*>.*?</script>', '', html, flags=re.S|re.I)
        html = re.sub(r'<link\b[^>]*>', '', html, flags=re.I)
        self.page.set_content(html)
        self.page.add_style_tag(path=str(HERE.parent/'styles.css'))
        self.page.add_script_tag(path=str(HERE/'leaflet_stub.js'))
        self.page.evaluate("""() => {window.fetch = async (path, options = {}) => {
          const response = await window.mockFetch(path, {method:options.method, body:options.body, headers:options.headers});
          return new Response(response.body, {status: response.status, headers: {'Content-Type':'application/json'}});
        };}""")
        def module_url(source): return 'data:text/javascript;base64,' + base64.b64encode(source.encode()).decode()
        app = (HERE.parent/'app.js').read_text(encoding='utf-8')
        for name in ('api.js', 'animator.js'):
            app = app.replace('./'+name, module_url((HERE.parent/name).read_text(encoding='utf-8')))
        self.page.evaluate('(url) => import(url)', module_url(app))
        expect(self.page.locator('#connection-status')).to_have_text('API connected')
        expect(self.page.locator('#refresh-network')).to_be_enabled()

    def tearDown(self):
        self.assertEqual(self.errors, [], 'Uncaught JavaScript errors')

    def field(self, id): return self.page.locator('#'+id)
    def select(self, id, value):
        if id not in ('origin-hub','destination-hub'):
            self.field(id).select_option(value)
            return
        role = id.removesuffix('-hub')
        query = self.field(role+'-query')
        if not value:
            query.fill(''); query.press('Escape'); return
        label = self.field(id).locator(f'option[value="{value}"]').text_content()
        query.fill(label)
        self.field(role+'-suggestions').locator(f'[data-hub-id="{value}"]').click()
    def disabled_option(self, id, value):
        return self.field(id).locator(f'option[value="{value}"]')
    def choose_route(self, dest=PAR):
        self.select('origin-hub', JRS); self.select('destination-hub', dest)
    def search(self): self.field('search-button').click()
    def popup(self, name):
        self.page.get_by_role('button',name=name,exact=True).click()
        return self.page.locator('.hub-popup')
    def open_form(self, id): self.field(id).locator('..').evaluate('(el) => el.open = true')
    def fill_hub(self, id='hub_ui_test'):
        self.open_form('add-hub-form')
        for name, value in {'hub-name':'Test UI Stop','hub-city':'Tel Aviv','hub-country':'Israel','hub-latitude':'32.0552','hub-longitude':'34.7848','hub-buffer':'5','hub-id':id}.items(): self.field(name).fill(value)
    def fill_leg(self):
        self.open_form('add-leg-form'); self.select('leg-origin',JRS);self.select('leg-destination',TLV)
        for id,value in {'leg-carrier':'Test UI Bus','leg-duration':'45','leg-cost':'4.50','leg-frequency':'15'}.items(): self.field(id).fill(value)

    def click_location(self, lat, lon):
        self.page.evaluate('([lat,lon]) => window.__testMap.clickAt(lat,lon)', [lat,lon])
        expect(self.page.locator('.new-hub-popup')).to_be_visible()
    def confirm_location(self):
        self.page.get_by_role('button',name='Add hub here',exact=True).click()
        expect(self.page.locator('.new-hub-popup')).to_have_count(0)

    def test_map_location_cancel_does_not_change_form(self):
        self.fill_hub()
        self.click_location(48.8, 2.3)
        self.page.get_by_role('button',name='Cancel',exact=True).click()
        expect(self.field('hub-latitude')).to_have_value('32.0552')
        expect(self.field('hub-city')).to_have_value('Tel Aviv')
        self.assertEqual(self.posts, [])

    def test_map_location_populates_draft_nearby_hub(self):
        self.click_location(32.0552, 34.7848); self.confirm_location()
        expect(self.field('hub-latitude')).to_have_value('32.055200')
        expect(self.field('hub-longitude')).to_have_value('34.784800')
        expect(self.field('hub-city')).to_have_value('Tel Aviv')
        expect(self.field('hub-country')).to_have_value('Israel')
        expect(self.field('hub-count')).to_have_text('8')
        self.assertEqual(self.posts, [])
        self.field('hub-name').fill('Map Test Hub')
        self.field('add-hub-button').click()
        expect(self.field('hub-count')).to_have_text('9')
        self.assertEqual(self.posts[-1][1]['latitude'], 32.0552)

    def test_map_location_unknown_clears_previous_location(self):
        self.fill_hub()
        self.click_location(0, -150); self.confirm_location()
        expect(self.field('hub-latitude')).to_have_value('0.000000')
        expect(self.field('hub-longitude')).to_have_value('-150.000000')
        expect(self.field('hub-city')).to_have_value('')
        expect(self.field('hub-country')).to_have_value('')
        expect(self.field('hub-name')).to_have_value('Test UI Stop')
        self.assertEqual(self.posts, [])
        self.assertEqual(self.geo_requests, [])

    def test_worldwide_lookup_accepts_only_reliable_result(self):
        self.open_form('add-hub-form'); self.field('geocoding-key').fill('test-key')
        self.geo_response = {'results':[{'city':'Berlin','country':'Germany','distance':40,'result_type':'street','rank':{'confidence_city_level':.95}}]}
        self.click_location(52.52,13.405); self.confirm_location()
        expect(self.field('hub-city')).to_have_value('Berlin')
        expect(self.field('hub-country')).to_have_value('Germany')
        expect(self.field('hub-latitude')).to_have_value('52.520000')
        self.geo_response['results'][0]['rank']['confidence_city_level'] = .3
        self.click_location(52.53,13.4); self.confirm_location()
        expect(self.field('hub-location-status')).to_contain_text('No sufficiently reliable')
        expect(self.field('hub-city')).to_have_value('')
        expect(self.field('hub-country')).to_have_value('')
        self.assertEqual(len(self.geo_requests), 2)
        self.assertEqual(self.posts, [])

    def test_worldwide_lookup_failure_keeps_coordinates(self):
        self.open_form('add-hub-form'); self.field('geocoding-key').fill('test-key')
        self.geo_status = 503
        self.click_location(52.52,13.405); self.confirm_location()
        expect(self.field('hub-location-status')).to_contain_text('Location lookup unavailable')
        expect(self.field('hub-latitude')).to_have_value('52.520000')
        expect(self.field('hub-city')).to_have_value('')
        self.assertEqual(self.posts, [])

    def test_manual_location_edits_ignore_late_geocoding(self):
        self.open_form('add-hub-form'); self.field('geocoding-key').fill('test-key')
        self.page.evaluate("""() => {
            const previous = window.fetch;
            window.fetch = (url, opts) => String(url).startsWith('https://api.geoapify.com/')
                ? new Promise(resolve => {window.finishLookup = () => resolve(new Response(JSON.stringify({results:[{city:'Berlin',country:'Germany',distance:1,result_type:'street',rank:{confidence_city_level:1}}]}), {status:200}));})
                : previous(url, opts);
        }""")
        self.click_location(52.52,13.405); self.confirm_location()
        self.field('hub-city').fill('Manual city')
        self.field('hub-country').fill('Manual country')
        self.page.evaluate('window.finishLookup()')
        self.page.wait_for_timeout(100)
        expect(self.field('hub-city')).to_have_value('Manual city')
        expect(self.field('hub-country')).to_have_value('Manual country')
        self.assertEqual(self.posts, [])

    def test_initial_network_and_search_disabled(self):
        expect(self.field('hub-count')).to_have_text('8')
        expect(self.field('leg-count')).to_have_text('11')
        expect(self.field('origin-hub').locator('option')).to_have_count(9)
        expect(self.field('destination-hub').locator('option')).to_have_count(9)
        expect(self.page.locator('.test-map-marker')).to_have_count(8)
        expect(self.field('search-button')).to_be_disabled()

    def test_dropdowns_prevent_same_hub_both_directions(self):
        self.select('origin-hub',JRS)
        expect(self.disabled_option('destination-hub',JRS)).to_be_disabled()
        self.select('destination-hub',PAR)
        expect(self.disabled_option('origin-hub',PAR)).to_be_disabled()
        expect(self.field('search-button')).to_be_enabled()
        self.select('origin-hub',TLV)
        expect(self.disabled_option('destination-hub',JRS)).to_be_enabled()
        expect(self.disabled_option('destination-hub',TLV)).to_be_disabled()
        self.select('destination-hub','')
        expect(self.disabled_option('origin-hub',PAR)).to_be_enabled()
        expect(self.field('search-button')).to_be_disabled()

    def test_typo_tolerant_city_and_country(self):
        origin = self.field('origin-query')
        origin.fill('Jersualem')
        expect(self.field('origin-suggestions').locator(f'[data-hub-id="{JRS}"]')).to_be_visible()
        origin.press('ArrowDown'); origin.press('Enter')
        expect(self.field('origin-hub')).to_have_value(JRS)
        expect(origin).to_have_value(re.compile('Jerusalem'))
        dest = self.field('destination-query')
        dest.fill('Frnace')
        expect(self.field('destination-suggestions').locator('[role=option]')).to_have_count(3)
        self.field('destination-suggestions').locator(f'[data-hub-id="{PAR}"]').click()
        expect(self.field('destination-hub')).to_have_value(PAR)
        expect(self.field('search-button')).to_be_enabled()
        self.search()
        expect(self.field('route-summary')).to_be_visible()
        self.assertEqual(self.posts[-1][1]['origin_hub_id'], JRS)
        self.assertEqual(self.posts[-1][1]['destination_hub_id'], PAR)

    def test_partial_name_airport_code_and_accents(self):
        query = self.field('origin-query')
        for text, hub in [('pAr', PAR), ('CDG', 'hub_par_cdg'), ('Gáre du Nrod', PAR), ('Amsterdm', AMS), ('tel aviv israel', TLV)]:
            query.fill(text)
            expect(self.field('origin-suggestions').locator(f'[data-hub-id="{hub}"]')).to_be_visible()
        query.press('Escape')
        expect(self.field('origin-menu')).to_be_hidden()
        expect(self.field('origin-hub')).to_have_value('')

    def test_editing_invalidates_route_and_excludes_selected_hub(self):
        self.choose_route(); self.search()
        expect(self.field('route-summary')).to_be_visible()
        self.field('destination-query').fill('Jerusalem')
        expect(self.field('destination-hint')).to_contain_text('No available hubs match')
        expect(self.field('destination-hub')).to_have_value('')
        expect(self.field('route-summary')).to_be_hidden()
        expect(self.field('search-button')).to_be_disabled()
        self.field('destination-query').fill('zzzzzzzzzzz')
        self.field('destination-query').press('Enter')
        expect(self.field('destination-hub')).to_have_value('')
        self.assertEqual(len(self.posts), 1)
        self.select('origin-hub',TLV)
        self.field('destination-query').fill('Jerusalem')
        expect(self.field('destination-suggestions').locator(f'[data-hub-id="{JRS}"]')).to_be_visible()

    def test_map_selection_respects_distinct_endpoints(self):
        popup=self.popup('Gare du Nord')
        expect(self.page.locator('.new-hub-popup')).to_have_count(0)
        popup.get_by_role('button',name='Set as origin: Gare du Nord').click()
        expect(self.field('origin-hub')).to_have_value(PAR)
        expect(self.field('origin-query')).to_have_value(re.compile('Gare du Nord'))
        popup=self.popup('Gare du Nord')
        expect(popup.get_by_role('button',name='Set as destination: Gare du Nord')).to_be_disabled()
        popup=self.popup('Jerusalem Central Station')
        popup.get_by_role('button',name='Set as destination: Jerusalem Central Station').click()
        expect(self.field('destination-hub')).to_have_value(JRS)
        popup=self.popup('Jerusalem Central Station')
        expect(popup.get_by_role('button',name='Set as origin: Jerusalem Central Station')).to_be_disabled()
        expect(self.field('search-button')).to_be_enabled()
        self.assertEqual(self.posts, [])

    def test_route_preferences_results_and_comparison(self):
        self.choose_route()
        for pref, cost in [('fastest','$343.00'),('cheapest','$140.00'),('balanced','$173.00')]:
            self.page.locator(f'input[name=preference][value={pref}]').evaluate('(el) => el.click()')
            self.search()
            expect(self.field('route-summary')).to_be_visible()
            expect(self.field('total-cost')).to_have_text(cost)
            expect(self.field('route-segments').locator('li')).to_have_count(5)
            expect(self.field('animation-status')).to_have_text('Route complete · 5 legs')
            self.assertEqual(self.posts[-1][1], {'origin_hub_id':JRS,'destination_hub_id':PAR,'preference':pref})
        self.field('route-segments').get_by_role('button',name='Compare direct options').first.click()
        expect(self.field('comparison-options').locator('.comparison-option')).to_have_count(2)
        expect(self.field('comparison-options')).to_contain_text('Rank score:')

    def test_no_route_clears_previous_result(self):
        self.choose_route();self.search()
        expect(self.field('animation-status')).to_have_text('Route complete · 5 legs')
        self.select('destination-hub',AMS)
        expect(self.field('route-summary')).to_be_hidden()
        self.search()
        expect(self.field('route-empty')).to_contain_text('No route found')
        expect(self.field('animation-status')).to_contain_text('no route found')
        expect(self.page.locator('.test-map-marker')).to_have_count(8)

    def test_exploration_order_and_transport_styles(self):
        self.choose_route(); self.search()
        expect(self.field('animation-status')).to_have_text('Route complete · 5 legs')
        trace = self.page.evaluate('window.__testMap.events.filter(e => e.group === 0)')
        route = self.page.evaluate('window.__testMap.events.filter(e => e.group === 1)')
        self.assertEqual(len(trace),9)
        self.assertEqual(len(route),5)
        self.assertEqual([e['style']['color'] for e in route],['#2563eb','#2563eb','#9333ea','#10b981','#2563eb'])
        self.assertEqual([e['style']['dashArray'] for e in route],[None,None,'2, 8','4, 4',None])
        self.assertEqual(trace[0]['points'],route[0]['points'])
        self.assertEqual(self.page.evaluate('window.__testMap.groups[3].layers[0].point'),route[-1]['points'][1])
        self.select('destination-hub',AMS)
        self.assertEqual(self.page.evaluate('window.__testMap.groups.map(g => g.layers.length)'),[0,0,8,0,0])

    def test_playback_takes_about_ten_seconds(self):
        self.page.emulate_media(reduced_motion='no-preference')
        self.choose_route(); self.search()
        expect(self.field('animation-status')).to_contain_text('Exploring')
        start = time.monotonic()
        expect(self.field('animation-status')).to_have_text('Route complete · 5 legs', timeout=15000)
        elapsed = time.monotonic() - start
        self.assertGreaterEqual(elapsed, 9.0)
        self.assertLess(elapsed, 12.5)

    def test_changing_endpoint_cancels_running_animation(self):
        self.page.emulate_media(reduced_motion='no-preference')
        self.choose_route(); self.search()
        expect(self.field('animation-status')).to_contain_text('Exploring')
        expect(self.field('destination-hub')).to_be_enabled()
        self.select('destination-hub',AMS)
        expect(self.field('animation-status')).to_have_text('Ready to search')
        # Longer than one playback interval: stale work must not redraw a route.
        self.page.wait_for_timeout(1100)
        self.assertEqual(self.page.evaluate('window.__testMap.groups.map(g => g.layers.length)'),[0,0,8,0,0])
        expect(self.field('route-summary')).to_be_hidden()

    def test_add_hub_updates_map_and_dropdowns(self):
        self.fill_hub(); self.field('add-hub-button').click()
        expect(self.field('hub-form-status')).to_contain_text('Created Test UI Stop')
        expect(self.field('hub-count')).to_have_text('9')
        expect(self.field('leg-count')).to_have_text('13')
        expect(self.field('origin-hub').locator('option[value="hub_ui_test"]')).to_have_count(1)
        self.field('origin-query').fill('Test UI Stpo')
        expect(self.field('origin-suggestions').locator('[data-hub-id="hub_ui_test"]')).to_be_visible()
        self.field('origin-query').press('Escape')
        popup=self.popup('Test UI Stop')
        popup.get_by_role('button',name='Set as origin: Test UI Stop').click()
        expect(self.field('origin-hub')).to_have_value('hub_ui_test')
        self.assertEqual(self.posts[-1][1]['latitude'],32.0552)

    def test_add_leg_and_distinct_hubs(self):
        self.fill_leg()
        expect(self.disabled_option('leg-destination',JRS)).to_be_disabled()
        expect(self.disabled_option('leg-origin',TLV)).to_be_disabled()
        self.field('add-leg-button').click()
        expect(self.field('leg-form-status')).to_contain_text('Created Test UI Bus')
        expect(self.field('leg-count')).to_have_text('12')
        payload=self.posts[-1][1]
        self.assertNotIn('distance_km',payload)
        self.assertEqual(payload['duration_mins'],45)
        self.assertEqual(payload['cost_usd'],4.5)
        self.assertIs(payload['is_active'],True)

    def test_duplicate_hub_preserves_input(self):
        self.fill_hub(JRS);self.field('add-hub-button').click()
        expect(self.field('hub-form-status')).to_contain_text('Duplicate hub id')
        expect(self.field('hub-name')).to_have_value('Test UI Stop')
        expect(self.field('hub-count')).to_have_text('8')

    def test_failed_search_shows_error(self):
        self.fail_search = True
        self.choose_route();self.search()
        expect(self.field('route-empty')).to_contain_text('Search failed')
        expect(self.field('search-status')).to_contain_text('Test backend unavailable')
        expect(self.field('search-button')).to_be_enabled()

    def test_invalid_hub_is_not_submitted(self):
        self.fill_hub();self.field('hub-latitude').fill('100');self.field('add-hub-button').click()
        self.assertFalse(self.field('hub-latitude').evaluate('(el)=>el.validity.valid'))
        self.assertEqual(self.posts,[])
        expect(self.field('hub-count')).to_have_text('8')

if __name__ == '__main__': unittest.main()
