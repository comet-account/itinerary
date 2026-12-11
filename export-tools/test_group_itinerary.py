"""Group-aware source, renderer and safe static export regressions."""
import copy
import hashlib
import importlib.util
import json
import os
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

APP = Path(os.environ.get('ITINERARY_APP', Path(__file__).resolve().parents[1]))
spec = importlib.util.spec_from_file_location('group_export', APP / 'scripts/export_share.py')
assert spec is not None and spec.loader is not None
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)


class Elements(HTMLParser):
    def __init__(self, text):
        super().__init__(); self.tags=[]; self.feed(text)
    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def fixture():
    trip={'name':'Group fixture', 'startDate':'2027-01-30', 'endDate':'2027-02-08',
          'groupPlan':{'version':1, 'milestones':[
              {'date':'2027-02-06','kind':'kamakura-day-trip','participants':['dave','guni','dan','con'],
               'notes':'LEAK-note','phone':'LEAK-contact','startTime':'LEAK-time'}]},
          'visits':[]}
    places={}
    for i, (people, time) in enumerate([(['james'],'09:00'),(['dave','guni'],'10:00'),(['james'],'11:00'),(['dave','guni'],'12:00')]):
        key=f'p{i}'
        places[key]={'name':f'Venue {i}', 'category':'activity', 'location':{'address':f'Address {i}'}}
        trip['visits'].append({'id':key,'placeRef':key,'startTime':'2027-02-06T'+time,'durationMinutes':30,'participants':people})
    return trip, places


class GroupItineraryTest(unittest.TestCase):
    def test_three_arrival_groups_are_visible_and_machine_readable(self):
        trip, places=export.load_trip(APP,'japan-2027-feb')
        plan=export.public_itinerary_json(trip,places)['groupPlan']
        self.assertEqual([a['participants'] for a in plan['arrivalGroups']], [['dave','guni'],['dan','con'],['james']])
        self.assertEqual([a['arrivalDate'] for a in plan['arrivalGroups']],['2027-01-31','2027-02-02','2027-02-03'])
        html=export.render_trip_html(trip,places)
        self.assertIn('Three arrival groups',html)
        self.assertIn('James · Feb 2 → Feb 3',html)

    def test_source_visits_preserved_against_captured_baseline_digest(self):
        trip,_=export.load_trip(APP,'japan-2027-feb')
        stripped=[{k:v for k,v in visit.items() if k not in {'participants','attendance'}} for visit in trip['visits']]
        receipt=json.loads((Path(__file__).parent/'fixtures/group-preservation.json').read_text())
        self.assertEqual(hashlib.sha256(json.dumps(stripped,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),receipt['visitsSha256'])
        self.assertEqual(len(stripped),receipt['visitCount'])

    def test_all_dates_render_without_midnight_fake_visits(self):
        trip,places=fixture(); html=export.render_trip_html(trip,places)
        tags=Elements(html).tags
        dates=[a['data-day'] for tag,a in tags if tag=='section' and a.get('class')=='day']
        self.assertEqual(dates,['2027-01-30','2027-01-31']+[f'2027-02-{i:02}' for i in range(1,9)])
        self.assertNotIn('T00:00',html)
        self.assertIn('Date only / no fixed time',html)
        ids=[a['id'] for _,a in tags if 'id' in a]
        self.assertEqual(len(ids),len(set(ids)))
        for tag,a in tags:
            if tag=='a' and a.get('href','').startswith('#stop-'):
                self.assertIn(a['href'][1:],ids)

    def test_group_json_is_narrow_and_deterministic(self):
        trip,places=fixture(); data=export.public_itinerary_json(trip,places)
        self.assertEqual(data['schemaVersion'],2)
        self.assertEqual(set(data['groupPlan']['milestones'][0]),{'date','kind','participants','timePrecision','title'})
        self.assertNotIn('LEAK',json.dumps(data))
        self.assertTrue(all('participants' in s and 'attendance' in s for s in data['stops']))
        trip['groupPlan']['token']='LEAK-token'
        self.assertEqual(data,export.public_itinerary_json(trip,places))

    def test_private_and_unrecognized_group_events_fail_closed(self):
        trip,places=fixture(); base=copy.deepcopy(trip['groupPlan']['milestones'][0])
        for flag in [{'private':True},{'labels':['hidden']},{'published':False},{'kind':'LEAK-arbitrary'},{'participants':['LEAK-name']},{'date':'2027-02-30'}]:
            trip['groupPlan']['milestones']=[{**base,**flag}]
            data=export.public_itinerary_json(trip,places)
            self.assertEqual(data['groupPlan']['milestones'],[])
            self.assertNotIn('LEAK',export.render_trip_html(trip,places))
        places['private']={'name':'LEAK-venue','private':True}
        trip['groupPlan']['milestones']=[{**base,'placeRef':'private'}]
        self.assertEqual(export.public_itinerary_json(trip,places)['groupPlan']['milestones'],[])

    def test_excluded_group_plan_does_not_publish_participant_metadata(self):
        trip, places = fixture()
        trip['groupPlan']['private'] = True
        data = export.public_itinerary_json(trip, places)
        self.assertNotIn('groupPlan', data)
        self.assertTrue(all('participants' not in stop for stop in data['stops']))
        self.assertNotIn('id="group-picker"', export.render_trip_html(trip, places))
        text = export.public_text_itinerary(trip, export.public_visits(trip, places))
        self.assertNotIn('[James]', text)
        self.assertNotIn('[Dave + Guni]', text)

    def test_malformed_group_payloads_are_ignored_without_serializing_objects(self):
        trip, places = fixture()
        for malformed in [None, 'LEAK-string', {'kind': []}, {'kind': {}}, {'date': {'token': 'LEAK'}}, {'placeRef': {'phone': 'LEAK'}}, {'participants': 'james'}]:
            base = copy.deepcopy(fixture()[0]['groupPlan']['milestones'][0])
            trip['groupPlan']['milestones'] = [({**base, **malformed} if isinstance(malformed, dict) else malformed)]
            data = export.public_itinerary_json(trip, places)
            self.assertNotIn('LEAK', json.dumps(data))

    def test_previous_stop_routes_stay_inside_participant_lane(self):
        trip,places=fixture(); html=export.render_trip_html(trip,places)
        self.assertIn('origin=Venue+0%2C+Address+0&amp;destination=Venue+2%2C+Address+2',html)
        self.assertIn('origin=Venue+1%2C+Address+1&amp;destination=Venue+3%2C+Address+3',html)
        self.assertNotIn('origin=Venue+1%2C+Address+1&amp;destination=Venue+2',html)
        for tag,attrs in Elements(html).tags:
            if 'data-nav' in attrs:
                self.assertNotIn('origin=',attrs['data-nav'])

    def test_source_participant_splits_and_anchors(self):
        trip,places=export.load_trip(APP,'japan-2027-feb')
        visits = {v['id']: v for v in trip['visits']}
        borderless = visits['jp2027-thu-teamlab']
        self.assertEqual((borderless['startTime'], borderless['durationMinutes']), ('2027-02-04T14:45', 135))
        self.assertIn('14:30–15:00', borderless['activity'])
        self.assertIn('tickets-held', borderless['labels'])
        dinner = visits['jp2027-thu-wagyu']
        self.assertEqual((dinner['placeRef'], dinner['startTime']), ('jp2027-ginza-katsukami-2', '2027-02-04T18:00'))
        self.assertIn('confirmed', dinner['labels'])
        self.assertEqual(visits['jp2027-fri-idol-option']['placeRef'], 'jp2027-akiba-tour-concert-placeholder')
        for visit in trip['visits']:
            start=visit['startTime']
            if start.startswith('2027-02-06'):
                self.assertEqual(visit['participants'],['james'])
            if (start.startswith('2027-02-03') and start >= '2027-02-03T20:00') or (start.startswith('2027-02-08') and start < '2027-02-08T14:00'):
                self.assertEqual(set(visit['participants']), {'james','dave','guni','dan','con'})
                self.assertEqual(visit['attendance'], 'core-plan-verify-attendance')
            if start.startswith('2027-02-03') and start < '2027-02-03T20:00':
                self.assertEqual(visit['participants'], ['james'])
        milestones=export.public_itinerary_json(trip,places)['groupPlan']['milestones']
        nakano=next(e for e in milestones if e['kind']=='nakano-tentative')
        self.assertEqual(nakano['participants'],['dan'])
        kamakura=next(e for e in milestones if e['kind']=='kamakura-day-trip')
        self.assertEqual(set(kamakura['participants']),{'dave','guni','dan','con'})
        shiodome=next(e for e in milestones if e['kind']=='shiodome-base')
        self.assertEqual(shiodome['date'],'2027-02-02')
        self.assertIn('Shiodome Italia-gai',shiodome['venue']['name'])
        self.assertNotIn('Senso-ji',[places[v['placeRef']]['name'] for v in trip['visits']])

    def test_fixture_export_unlock_and_source_immutability(self):
        trip,places=fixture(); before=copy.deepcopy((trip,places))
        with tempfile.TemporaryDirectory() as td:
            page=export.export_trip(trip,places,Path(td),slug='fixture',token='disposable-fixture-only')
            plain=export.decrypt_html_payload(export.extract_encrypted_payload(page.read_text()),'disposable-fixture-only')
            self.assertIn('Kamakura day trip',plain)
            self.assertIn('id="group-picker"',plain)
            self.assertEqual(json.loads(page.with_name('itinerary.json').read_text()),export.public_itinerary_json(trip,places))
        self.assertEqual((trip,places),before)

    def test_offline_day_summary_scopes_date_only_context(self):
        trip,places=export.load_trip(APP,'japan-2027-feb')
        text=export.public_text_itinerary({**trip,'_textDays':['2027-02-06']},[])
        self.assertIn('Kamakura day trip',text)
        self.assertNotIn('Richmond',text)
        self.assertNotIn('Nakano',text)


if __name__=='__main__':
    unittest.main()
