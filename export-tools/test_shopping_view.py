"""Shopping is curated, encrypted-only; never scrape freeform trip/place notes."""
import copy
import importlib.util
import json
import os
import unittest
from pathlib import Path

APP = Path(os.environ.get('ITINERARY_APP', '/home/comet/itinerary'))
spec = importlib.util.spec_from_file_location('shopping_export', APP / 'scripts/export_share.py')
assert spec is not None and spec.loader is not None
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)


def fixture():
    return {'name': 'Test', 'startDate': '2027-02-05', 'endDate': '2027-02-05', 'visits': [],
            'shoppingList': {'schemaVersion': 1, 'items': [
                {'id': 'scissors', 'target': 'CANARY EL kitchen scissors', 'area': 'Kappabashi',
                 'day': '2027-02-05', 'status': 'planned', 'budget': 'Price unverified',
                 'guidance': 'Pack in checked baggage.', 'japaneseRequest': 'ELキッチンハサミはありますか？',
                 'shops': [{'placeRef': 'shop', 'sources': [{'label': 'Official shop', 'url': 'https://example.org/shop'}]}]}]}}, {
        'shop': {'name': 'KAMA-ASA', 'location': {'address': '2-24-1 Matsugaya, Tokyo'},
                 'googleMaps': {'placeId': 'ChIJtest'}, 'notes': 'LEAK-place'}}


class ShoppingViewTest(unittest.TestCase):
    def test_curated_shopping_in_own_view_not_day_schedule_or_public_json(self):
        trip, places = fixture()
        before = copy.deepcopy(trip)
        baseline = export.public_itinerary_json({k: v for k, v in trip.items() if k != 'shoppingList'}, places)
        page = export.render_trip_html(trip, places)
        self.assertIn('data-tab="shopping"', page)
        self.assertIn('id="shopping-view"', page)
        self.assertIn('CANARY EL kitchen scissors', page)
        self.assertIn('KAMA-ASA', page)
        self.assertIn('Official shop', page)
        self.assertIn('Pack in checked baggage.', page)
        self.assertNotIn('LEAK-place', page)
        self.assertEqual(export.public_itinerary_json(trip, places), baseline)
        self.assertEqual(trip, before)

    def test_invalid_schema_references_status_urls_and_types_fail_closed(self):
        for mutate in (
            lambda t, p: t['shoppingList'].update(schemaVersion=2),
            lambda t, p: t['shoppingList']['items'][0].update(status='booked'),
            lambda t, p: t['shoppingList']['items'][0].update(day='2027-02-30'),
            lambda t, p: t['shoppingList']['items'][0].update(target={'notes': 'secret'}),
            lambda t, p: t['shoppingList']['items'][0]['shops'][0].update(placeRef='missing'),
            lambda t, p: t['shoppingList']['items'][0]['shops'][0]['sources'][0].update(url='javascript:alert(1)'),
            lambda t, p: t['shoppingList']['items'][0]['shops'][0]['sources'][0].update(url='https://user:password@example.org/'),
            lambda t, p: t['shoppingList']['items'].append(copy.deepcopy(t['shoppingList']['items'][0])),
        ):
            trip, places = fixture()
            mutate(trip, places)
            with self.subTest(mutate=mutate), self.assertRaises(ValueError):
                export.render_shopping_view(trip, places)

    def test_privacy_flags_and_unknown_metadata_do_not_leak(self):
        trip, places = fixture()
        trip['shoppingList']['items'][0]['notes'] = 'LEAK-notes'
        trip['shoppingList']['items'][0]['booking'] = 'LEAK-booking'
        page = export.render_shopping_view(trip, places)
        self.assertNotIn('LEAK', page)
        places['shop']['hidden'] = True
        self.assertNotIn('KAMA-ASA', export.render_shopping_view(trip, places))

    def test_shop_address_override_keeps_saved_place_and_maps_identity(self):
        trip, places = fixture()
        trip['shoppingList']['items'][0]['shops'][0]['address'] = 'Exact branch B1F, Tokyo'
        before = copy.deepcopy(places)
        page = export.render_shopping_view(trip, places)
        self.assertIn('Exact branch B1F, Tokyo', page)
        self.assertIn('destination_place_id=ChIJtest', page)
        self.assertEqual(before, places)

    def test_real_trip_curated_targets_and_preservation_receipt(self):
        import hashlib
        trip_file = APP / 'data/trips.json'
        receipt_file = Path(__file__).parent / 'fixtures/shopping-preservation.json'
        if not trip_file.exists() or not receipt_file.exists():
            self.skipTest('Native source / captured preservation receipt not available')
        trip = next(t for t in json.loads(trip_file.read_text())['trips'] if t['id'] == 'japan-2027-feb')
        places = json.loads((APP / 'data/saved-places.json').read_text())
        receipt = json.loads(receipt_file.read_text())
        sha = lambda value: hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        self.assertEqual(sha(trip['visits']), receipt['visitsSha256'])
        self.assertEqual(sha(trip['groupPlan']), receipt['groupPlanSha256'])
        # Approved shopping-only additions must not rewrite any older saved place.
        baseline_places = {k: v for k, v in places.items() if k not in {
            'jp2027-mandarake-cocoo', 'jp2027-refa-ginza'}}
        baseline_places_bytes = (json.dumps(baseline_places, ensure_ascii=False, indent=2)+'\n').encode()
        self.assertEqual(hashlib.sha256(baseline_places_bytes).hexdigest(), receipt['placesFileSha256'])
        self.assertEqual(len(trip['visits']), receipt['visitCount'])
        items = export.validated_shopping_items(trip, places)
        self.assertEqual(len(items), len(trip['shoppingList']['items']))
        self.assertEqual({i['id'] for i in items}, {i['id'] for i in trip['shoppingList']['items']})
        self.assertTrue(all(i['shops'] for i in items))
        by_id = {i['id']: i for i in items}
        self.assertEqual(by_id['bizen']['status'], 'unscheduled')
        self.assertNotIn('day', by_id['bizen'])
        self.assertIn('CLOSED THURSDAY', by_id['bizen']['guidance'])
        self.assertEqual(by_id['mirumi']['status'], 'conditional')
        self.assertEqual(by_id['talkative']['status'], 'conditional')
        self.assertIn('under ¥50,000', by_id['randoseru']['budget'])
        self.assertNotIn('topologie', json.dumps(items).lower())
        payload = (json.dumps(export.public_itinerary_json(trip, places), ensure_ascii=False, indent=2)+'\n').encode()
        self.assertEqual(hashlib.sha256(payload).hexdigest(), receipt['publicJsonSha256'])

    def test_fixture_encryption_keeps_shopping_out_of_locked_html_and_json(self):
        import tempfile
        trip, places = fixture()
        with tempfile.TemporaryDirectory() as directory:
            page = export.export_trip(trip, places, Path(directory), slug='fixture', token='disposable-shopping-fixture')
            locked = page.read_text()
            self.assertNotIn('CANARY EL', locked)
            self.assertNotIn('CANARY EL', page.with_name('itinerary.json').read_text())
            plain = export.decrypt_html_payload(export.extract_encrypted_payload(locked), 'disposable-shopping-fixture')
            self.assertIn('CANARY EL', plain)
            self.assertNotIn('LEAK', plain)

    def test_escaped_target_and_current_location_directions(self):
        trip, places = fixture()
        trip['shoppingList']['items'][0]['target'] = '<script>alert(1)</script>'
        page = export.render_shopping_view(trip, places)
        self.assertIn('&lt;script&gt;', page)
        self.assertNotIn('<script>', page)
        self.assertIn('destination_place_id=ChIJtest', page)
        self.assertNotIn('origin=', page)
        self.assertNotIn('<details open', page)


if __name__ == '__main__':
    unittest.main()
