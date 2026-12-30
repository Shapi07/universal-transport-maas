const fold = value => value.toLowerCase().replace(/[әғқңөұүһіё]/gu,
  c => "агкноуухие"["әғқңөұүһіё".indexOf(c)]).replace(/[^а-яa-z0-9]+/gu, " ").trim();

export function stopIndex(routes) {
  const index = new Map();
  for (const { number, stops, archived } of routes) {
    if (archived) continue;
    for (const [i, name] of [...new Set(stops)].entries()) {
      if (!index.has(name)) index.set(name, { name, key: fold(name), lines: [], order: {} });
      index.get(name).lines.push(number);
      index.get(name).order[number] = i;
    }
  }
  return [...index.values()];
}

function near(a, b) {
  if (a.length < 4 || /\d/.test(a+b) || Math.abs(a.length-b.length)>1) return false;
  if (a.length < b.length) [a,b] = [b,a];
  let i = 0;
  while (i < b.length && a[i] === b[i]) i++;
  if (a.length !== b.length) return a.slice(i+1) === b.slice(i);
  return a.slice(i+1) === b.slice(i+1) ||
    (a[i] === b[i+1] && a[i+1] === b[i] && a.slice(i+2) === b.slice(i+2));
}

export function findStops(index, query) {
  const key = fold(query).replace(/^(?:остановка|аялдама|stop|актобе) /, "");
  const route = key.match(/^(?:(?:автобус|маршрут|bus) *)?(\d+)[ ]?([аa]?)$/u);
  if (route) {
    const number = route[1] + (route[2] ? "А" : "");
    const stops = index.filter(s => s.lines.includes(number)).sort((a,b) => a.order[number]-b.order[number]);
    if (stops.length || query.includes("№")) return stops;
  }
  if (!key) return index;
  const words = key.split(" ");
  const ranked = [];
  for (const stop of index) {
    const tokens = stop.key.split(" ");
    let score = stop.key === key ? 0 : stop.key.startsWith(key) ? 1 : stop.key.includes(key) ? 2 : 3;
    if (score === 3) {
      if (!words.every(w => tokens.some(token => token.startsWith(w) || near(w, token)))) continue;
    }
    ranked.push({stop,score});
  }
  return ranked.sort((a,b) => a.score-b.score).map(item => item.stop);
}
