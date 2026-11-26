"""Publish static station evidence from the same tracks and tide residuals as the explorer."""
from datetime import datetime, timedelta, timezone
from html import escape
import json
from math import isfinite
from pathlib import Path
import re
import subprocess
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

STEP = timedelta(minutes=15)
CHS_SERVICE = 'https://tides.gc.ca/en/web-services-offered-canadian-hydrographic-service'
CHS_LICENCE = 'https://tides.gc.ca/en/licence-agreement'
NOAA = 'https://www.ncei.noaa.gov/products/international-best-track-archive'
WEATHER_ARCHIVE = 'https://coolcode.ca/weatherarchive/'


def utc(stamp):
    value = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
    if not value.tzinfo or value.utcoffset() != timedelta(0):
        raise ValueError('Expected an explicit UTC timestamp')
    return value


def instant(stamp):
    return stamp.strftime('%d %b %Y, %H:%M UTC')


def link(url, label):
    return f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'


def view(storm_id, key, stamp, label):
    return link('../../#' + urlencode({'storm': storm_id, key: stamp}), label)


def difference(value):
    if value == 0:
        return 'equal to the predicted tide'
    direction = 'above' if value > 0 else 'below'
    return f'{abs(value):.3f} m {direction} the predicted tide'


def summarize(storm, window):
    start, end = utc(window['start']), utc(window['end'])
    steps, remainder = divmod(end - start, STEP)
    if remainder or steps <= 0:
        raise ValueError('Invalid harbour observation window')
    stations = []
    for source in window['stations']:
        values = source['differences']
        if len(values) != steps + 1 or any(v is not None and (type(v) not in (float, int) or not isfinite(v)) for v in values):
            raise ValueError('Invalid matched water levels for ' + source['code'])
        matches = [(i, v) for i, v in enumerate(values) if v is not None]
        peak = max(matches, key=lambda pair: pair[1]) if matches else None
        station = {**source, 'count': len(matches), 'peak': None, 'at': None}
        if peak is not None:
            station['peak'] = peak[1]
            station['at'] = start + peak[0] * STEP
        stations.append(station)
    available = [s for s in stations if s['count']]
    if not available:
        return None
    best = max(available, key=lambda s: s['peak'])
    label = window['label']
    slug = re.sub(r'[^a-z0-9]+', '-', label.lower()).strip('-')
    if not slug:
        raise ValueError('Missing event name')
    return dict(name=label, year=storm['year'], slug=f"{slug}-{storm['year']}", id=storm['id'],
                first_fix=datetime.fromtimestamp(storm['p'][0][0] * 60, timezone.utc),
                last_fix=datetime.fromtimestamp(storm['p'][-1][0] * 60, timezone.utc),
                start=start, end=end, steps=steps + 1, stations=stations, best=best, available=len(available))


def html_page(title, description, canonical, stylesheet, body):
    return f'''<!doctype html>
<html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · Storm Tracks</title>
<meta name="description" content="{escape(description, quote=True)}"><link rel="canonical" href="{escape(canonical, quote=True)}">
<meta property="og:title" content="{escape(title, quote=True)}"><meta property="og:description" content="{escape(description, quote=True)}">
<meta property="og:url" content="{escape(canonical, quote=True)}"><link rel="stylesheet" href="{stylesheet}"></head>
<body><main>{body}</main></body></html>
'''


def event_name(event):
    return f"{event['name']} ({event['year']})"


def finding(event):
    best = event['best']
    return f"{best['label']} recorded water {difference(best['peak'])} at {instant(best['at'])}."


def source_notice(template):
    notice = re.search(r'<aside class="chs-notice"[^>]*>.*?</aside>', template, flags=re.S)
    if not notice:
        raise ValueError('Missing required CHS attribution in explorer')
    return notice.group()


def station_card(station, event, approach, events):
    name = escape(station['label'])
    code = escape(station['code'])
    count = f"{station['count']} of {event['steps']} quarter-hours matched"
    official = link(approach['stationUrl'], f"CHS station {station['code']}")
    if station['count']:
        stamp = station['at'].isoformat(timespec='seconds').replace('+00:00', 'Z')
        peak = (f"<p class=\"reading\">{escape(difference(station['peak']))}</p>"
                f"<p>Highest observed-minus-predicted value at {escape(instant(station['at']))}.</p>")
        gauge = view(event['id'], 'gauge', stamp, 'Compare gauges at this time')
    else:
        peak = '<p class="reading">No paired readings</p><p>The available records cannot establish a peak at this gauge.</p>'
        gauge = ''
    gauge_link = f'<p>{gauge}</p>' if gauge else ''
    related = []
    if station['count']:
        for other in events:
            if other is not event and any(s['code'] == station['code'] and s['count'] for s in other['stations']):
                related.append(link('../' + other['slug'] + '/#station-' + station['code'],
                                    'This gauge during ' + event_name(other)))
    if station['code'] == '00490':
        related.append(link('https://coolcode.ca/tidereceipt/?station=00490', 'Recent Halifax measurements in Tide Receipt'))
    related_html = '<p>' + ' · '.join(related) + '</p>' if related else ''
    position = (f"<strong>{approach['distanceKm']:.0f} km</strong> from the station coordinates at "
                f"{escape(instant(utc(approach['utc'])))}.")
    fix = view(event['id'], 'fix', approach['fixUtc'], 'Open nearest recorded track position')
    return f'''<article class="gauge" id="station-{code}"><h3>{name}</h3>
<p class="meta">{official} · {count}</p>{peak}
{gauge_link}<h4>Closest storm centre</h4><p>{position} {fix}.</p>{related_html}</article>'''


def event_body(event, approaches, events, tracks, harbours, attribution):
    title = f"{event_name(event)} harbour water levels and storm track"
    best = event['best']
    lead = finding(event)
    desc = event_name(event) + ' · ' + lead
    stamp = best['at'].isoformat(timespec='seconds').replace('+00:00', 'Z')
    nav = '<nav aria-label="Breadcrumb"><a href="../../">Storm Tracks</a> / <a href="../">Harbour events</a></nav>'
    cards = ''.join(station_card(s, event, approaches[event['id']][s['code']], events) for s in event['stations'])
    others = [link('../' + other['slug'] + '/', event_name(other) + ' harbour readings') for other in events if other is not event]
    count = len(event['stations'])
    track_source = link(NOAA, f"NOAA IBTrACS {tracks['version'].removeprefix('IBTrACS ')}")
    first = event['start']
    last = event['end']
    body = f'''{nav}<header><h1>{escape(title)}</h1><p class="lead">{escape(lead)}</p>
<p>{event['available']} of {count} stations had matched observations and tide predictions from {instant(first)} to {instant(last)}.</p>
<p class="action">{view(event['id'], 'gauge', stamp, 'Open the gauges at this reading')}</p></header>
<section><h2>Harbour measurements</h2><p>Each station’s peak is its largest difference over the window. Station peaks can occur at different times.</p><div class="gauges">{cards}</div></section>
<section><h2>How to read these values</h2><p>For each quarter-hour, the Canadian Hydrographic Service observation with a good quality flag is paired with the astronomical tide prediction at the same station and time. Subtracting the prediction gives the difference shown here. Missing pairs remain gaps.</p>
<p>Wind, atmospheric pressure and other effects can contribute. The gauge difference alone cannot isolate storm surge or give the depth of flooding on land.</p>
<p>Storm-centre distances use the published CHS station coordinates and the NOAA best track. Between fixes up to 12 hours apart, the approach time assumes constant travel along the shorter great-circle arc. The replay opens the nearest recorded fix. A centre’s distance does not measure local weather or damage.</p></section>
<section><h2>Sources and related records</h2><ul><li>{track_source} · storm ID <code>{escape(event['id'])}</code> · track from {instant(event['first_fix'])} to {instant(event['last_fix'])}. Archive updated {escape(tracks['source_updated'])}, retrieved {escape(tracks['retrieved'])}.</li>
<li>{link(CHS_SERVICE, 'Canadian Hydrographic Service water levels and tidal predictions')} · retrieved {escape(harbours['retrieved'])}. Each station above links to its source.</li>
<li>{link(WEATHER_ARCHIVE, 'Explore Canadian weather station observations in Weather Archive')}.</li>
{''.join('<li>'+o+'</li>' for o in others)}</ul></section>
{attribution}<footer>{link(CHS_LICENCE,'CHS licence')} · <a href="../">All harbour events</a></footer>'''
    return title, desc, body


def write_events(stage, tool, tracks, harbours, template):
    helper = Path(__file__).with_name('station_approaches.mjs')
    archive = {s['id']: s for s in tracks['storms']}
    events = []
    for storm_id, window in harbours['storms'].items():
        if storm_id not in archive:
            raise ValueError('No track for harbour window ' + storm_id)
        event = summarize(archive[storm_id], window)
        if event:
            events.append(event)
    if len({e['slug'] for e in events}) != len(events):
        raise ValueError('Duplicate storm event URL')
    events.sort(key=lambda e: e['start'], reverse=True)
    command = ['node', str(helper), str(stage/'data/tracks.json'), str(stage/'data/harbours.json')]
    approaches = json.loads(subprocess.check_output(command, text=True))
    base = 'https://coolcode.ca' + tool['url']
    prefix = base + 'events/'
    target = stage/'events'
    target.mkdir()
    notice = source_notice(template)
    entries = []
    locations = [prefix]
    for event in events:
        url = prefix + event['slug'] + '/'
        out = target/event['slug']
        out.mkdir()
        title, description, body = event_body(event, approaches, events, tracks, harbours, notice)
        (out/'index.html').write_text(html_page(title, description, url, '../../event-pages.css', body), encoding='utf-8')
        entries.append(f'<article><h2>{link("./"+event["slug"]+"/", event_name(event))}</h2><p>{escape(description)}</p></article>')
        locations.append(url)
    title = 'Atlantic storm tracks and harbour water levels'
    desc = 'Explore Atlantic storms with archived Canadian tide-gauge measurements, station peak times and estimated closest storm-centre approaches.'
    body = f'''<nav aria-label="Breadcrumb"><a href="../">Storm Tracks</a> / Harbour events</nav>
<header><h1>{title}</h1><p class="lead">Choose a storm to see what coastal gauges measured, when the water differed most from the predicted tide, and how close the storm’s centre passed.</p></header>
<section class="event-list">{''.join(entries) or '<p>No storms currently have paired gauge records.</p>'}</section>
<footer><a href="../">Open the storm track explorer</a> · {link(CHS_SERVICE,'Canadian Hydrographic Service')} · {link(NOAA,'NOAA IBTrACS')}</footer>{notice}'''
    (target/'index.html').write_text(html_page(title, desc, prefix, '../event-pages.css', body), encoding='utf-8')
    sitemap = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for location in locations:
        ET.SubElement(ET.SubElement(sitemap, 'url'), 'loc').text = location
    ET.ElementTree(sitemap).write(stage/'sitemap.xml', encoding='utf-8', xml_declaration=True)
