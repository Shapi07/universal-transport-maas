const minute = 60000;
const instant = (stamp) => Date.parse(stamp.replace(" ", "T") + "+05:00");

export function upcoming(rows, now) {
  return rows.map(row => {
    const times = (row.times ?? []).filter(time => instant(time) > now);
    const eta = times.length ? Math.ceil((instant(times[0]) - now) / minute) : null;
    return { ...row, times, eta };
  }).sort((a, b) => (a.eta ?? Infinity) - (b.eta ?? Infinity));
}

export function reachable(rows, now, walk) {
  const ready = now + (walk + 2) * minute;
  return rows
    .flatMap((row) => {
      const time = row.times?.find((s) => instant(s) >= ready);
      return time ? [{ ...row, time }] : [];
    })
    .sort((a, b) => instant(a.time) - instant(b.time))
    .slice(0, 3);
}

export function suggestion(rows, names) {
  for (const name of names) {
    for (const row of rows) {
      if (row.start === name) return row;
      if (row.end === name) return { ...row, start: name, end: row.start };
    }
  }
}

export function guide(trip, option) {
  const steps = [];
  let end;
  trip.legs.forEach(({ number, stops }, i) => {
    const times = option.legs[i].times;
    const board = instant(times[0]);
    const start = i
      ? end
      : board - (Math.ceil((trip.approach_m || 0) / 75) + 2) * minute;
    steps.push(
      { type: i ? "change" : "leave", at: start, stop: stops[0], number },
      { type: "board", at: board, stop: stops[0], number },
    );
    end = instant(times.at(-1));
    steps.push({
      type: "exit",
      at: end - Math.min(2 * minute, (end - board) / 2),
      stop: stops.at(-1),
      number,
    });
  });
  const arrival = instant(option.arrival);
  if (arrival > end) steps.push({ type: "walk", at: end });
  steps.push({ type: "finish", at: arrival });
  return steps;
}
