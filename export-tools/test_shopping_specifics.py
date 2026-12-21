import json,unittest
from pathlib import Path
class ShoppingSpecificsTest(unittest.TestCase):
 def test_requested_quantities_and_models(self):
  t=next(t for t in json.loads(Path('/home/comet/itinerary/data/trips.json').read_text())['trips'] if t['id']=='japan-2027-feb');items={i['id']:i for i in t['shoppingList']['items']}
  for key,value in [('bedding','1 × Nishikawa pillow'),('duvet-covers','2 × down-comforter covers'),('down-comforter','1 × down comforter'),('silver','2 × First Arrows pendants')]:self.assertEqual(items[key]['target'],value)
  self.assertIn('MP-10',items['vintage-robots']['target']);self.assertIn('EVA',items['vintage-robots']['target'])
  self.assertEqual(items['shin-godzilla']['shops'][0]['placeRef'],'jp2027-mandarake-cocoo')
  self.assertIn('non-figma',items['gyro-zeppeli']['target']);self.assertIn('SEGA',items['gyro-zeppeli']['guidance'])
  self.assertEqual(items['refa-pink']['status'],'conditional');self.assertIn('RE-BM-05A',items['refa-pink']['target'])
  self.assertEqual(sum(i['id']=='silver' for i in t['shoppingList']['items']),1)
if __name__=='__main__':unittest.main()
