import {readFileSync} from 'node:fs';
import {closestApproach} from '../web/model.mjs';

// CHS IWLS station metadata checked 2026-11-26. Each code links to its published coordinates.
const stations = new Map([
  ['00490', [44.65914, -63.583386]],
  ['00491', [44.682262, -63.613239]],
  ['01700', [46.23012108, -63.1221766]],
]);

function utc(minute) {
  return new Date(Math.round(minute)*60000).toISOString().replace('.000Z', 'Z');
}

const [tracksPath, harboursPath] = process.argv.slice(2);
const archive = JSON.parse(readFileSync(tracksPath, 'utf8'));
const harbours = JSON.parse(readFileSync(harboursPath, 'utf8'));
const results = {};
for (const [id, event] of Object.entries(harbours.storms)) {
  const storm = archive.storms.find(item => item.id === id);
  if (!storm?.p?.length) throw new Error('No recorded positions for CHS storm ' + id);
  const approaches = {};
  for (const {code} of event.stations) {
    if (!stations.has(code)) throw new Error('Missing published CHS coordinates for station ' + code);
    const [lat, lon] = stations.get(code);
    const closest = closestApproach(storm, [lat, lon]);
    approaches[code] = {
      distanceKm: closest.distanceKm, utc: utc(closest.minute), fixUtc: utc(closest.fixMinute),
      lat, lon, stationUrl: 'https://tides.gc.ca/en/stations/' + code,
    };
  }
  results[id] = approaches;
}
console.log(JSON.stringify(results));
