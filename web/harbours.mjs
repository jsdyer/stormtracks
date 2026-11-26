const formatUTC = iso => iso.replace('T', ' ').slice(0, 16) + ' UTC';
const difference = metres => metres == null ? 'Unavailable' : (metres > 0 ? '+' : '') + metres.toFixed(3) + ' m';
const quarterHour = 15 * 60 * 1000;
const instantAt = (event, index) => new Date(Date.parse(event.start) + index * quarterHour).toISOString().replace('.000Z', 'Z');
const timeAt = (event, index) => formatUTC(instantAt(event, index));

export function gaugeIndex(event, instant) {
  if (typeof instant !== 'string' || !instant.endsWith('Z')) return -1;
  const index = (Date.parse(instant) - Date.parse(event.start)) / quarterHour;
  if (!Number.isInteger(index) || index < 0 || index >= event.stations[0].differences.length) return -1;
  return instantAt(event, index) === instant ? index : -1;
}

export function peakIndex(values) {
  return values.reduce((best, value, index) =>
    value != null && (best === -1 || value > values[best]) ? index : best, -1);
}

export function enableHarbours(snapshot, openTrack, rememberGauge) {
  const el = id => document.getElementById(id);
  const select = el('harbour-event'), range = el('harbour-time');
  const storms = snapshot.storms;
  for (const [id, storm] of Object.entries(storms)) select.add(new Option(storm.label + ' · ' + storm.start.slice(0, 4), id));
  function show() {
    const event = storms[select.value], index = Number(range.value);
    el('harbour-instant').textContent = timeAt(event, index);
    el('harbour-window').textContent = formatUTC(event.start) + ' to ' + formatUTC(event.end) + ' · CHS retrieved ' + snapshot.retrieved + ' UTC';
    const rows = event.stations.map(station => {
      const peak = peakIndex(station.differences);
      const matched = station.differences.filter(v => v != null).length;
      const row = document.createElement('tr');
      const title = document.createElement('th');
      title.scope = 'row';
      const link = document.createElement('a');
      link.href = 'https://tides.gc.ca/en/stations/' + station.code;
      link.textContent = station.label;
      title.append(link);
      row.append(title);
      for (const value of [difference(station.differences[index]), peak === -1 ? 'Unavailable' : difference(station.differences[peak]) + ' · ' + timeAt(event, peak), matched + ' / ' + station.differences.length]) {
        const cell = document.createElement('td');
        cell.textContent = value;
        row.append(cell);
      }
      return row;
    });
    el('harbour-readings').replaceChildren(...rows);
  }
  function reset() {
    const station = storms[select.value].stations[0];
    range.max = station.differences.length - 1;
    range.value = Math.max(0,peakIndex(station.differences));
    show();
  }
  function remember() {
    rememberGauge(select.value, instantAt(storms[select.value], Number(range.value)));
  }
  select.onchange = () => { reset(); remember(); };
  range.oninput = () => { show(); remember(); };
  el('harbour-track').onclick = () => openTrack(select.value);
  reset();
  el('harbour-controls').hidden = false;
  return (id, instant = null) => {
    if (!Object.hasOwn(storms, id)) return false;
    const index = instant === null ? -1 : gaugeIndex(storms[id], instant);
    if (instant !== null && index < 0) return false;
    if (select.value !== id) {
      select.value = id;
      reset();
    }
    if (index >= 0) {
      range.value = index;
      show();
    }
    return true;
  };
}
