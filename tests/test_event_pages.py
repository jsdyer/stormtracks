from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
import gzip
import json
import sys
import unittest
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from build import ROOT, build
from event_pages import summarize


class Links(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.urls, self.canonicals = [], []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a':
            self.urls.append(attrs['href'])
        if tag == 'link' and attrs.get('rel') == 'canonical':
            self.canonicals.append(attrs['href'])


class HarbourEventPages(unittest.TestCase):
    def test_outputs_match_observations_and_replay_urls(self):
        import shutil
        with TemporaryDirectory() as directory:
            source = Path(directory)
            shutil.copytree(ROOT/'web', source/'web')
            shutil.copyfile(ROOT/'tool.json', source/'tool.json')
            build(source)
            site = source/'dist'
            snapshots = json.loads((site/'data/harbours.json').read_text())['storms']
            tracks = {s['id']: s for s in json.loads(gzip.decompress((ROOT/'web/data/tracks.json.gz').read_bytes()))['storms']}
            base = 'https://coolcode.ca/stormtracks/events/'
            urls = [e.text for e in ElementTree.parse(site/'sitemap.xml').findall('.//{*}loc')]
            expected = [base]
            browse = Links((site/'events/index.html').read_text())
            self.assertEqual(browse.canonicals, [base])
            for storm_id, window in snapshots.items():
                event = summarize(tracks[storm_id], window)
                if not event:
                    continue
                slug = event['slug']
                url = base + slug + '/'
                expected.append(url)
                self.assertIn('./'+slug+'/', browse.urls)
                page = (site/'events'/slug/'index.html').read_text()
                links = Links(page)
                self.assertEqual(links.canonicals, [url])
                for station in event['stations']:
                    self.assertIn(f'{station["count"]} of {event["steps"]} quarter-hours matched', page)
                    self.assertIn('https://tides.gc.ca/en/stations/'+station['code'], links.urls)
                    if station['count']:
                        stamp = station['at'].strftime('%Y-%m-%dT%H%%3A%M%%3A00Z')
                        self.assertIn(f'../../#storm={storm_id}&gauge={stamp}',links.urls)
                    else:
                        self.assertIn('No paired readings', page)
                self.assertTrue(any(f'#storm={storm_id}&fix=' in url for url in links.urls))
                self.assertIn('This product is not to be used for navigation.', page)
            self.assertCountEqual(urls, expected)

    def test_zero_is_measured_missing_is_not(self):
        start = '2020-01-01T00:00:00Z'
        storm = {'id':'example', 'year':2020, 'p': [[0],[15]]}
        station = {'code':'0123', 'label':'Example gauge', 'differences':[None, None]}
        window = {'label':'Example','start':start,'end':'2020-01-01T00:15:00Z','stations':[station]}
        self.assertIsNone(summarize(storm, window))
        station['differences'] = [None, 0]
        result = summarize(storm,window)
        self.assertEqual(result['best']['peak'],0)
        self.assertEqual(result['best']['at'].minute,15)
        station['differences'] = [0]
        with self.assertRaises(ValueError): summarize(storm,window)
