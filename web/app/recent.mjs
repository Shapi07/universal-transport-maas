export function readRecent(raw, names) {
  try {
    const list = JSON.parse(raw);
    if (!Array.isArray(list)) return [];
    return list
      .filter(
        (r) =>
          names.includes(r?.start) &&
          names.includes(r?.end) &&
          ["fastest", "cheapest", "comfortable"].includes(r.priority) &&
          [0, 1, 2].includes(r.limit),
      )
      .slice(0, 5)
      .map(({ start, end, priority, limit }) => ({
        start,
        end,
        priority,
        limit,
      }));
  } catch {
    return [];
  }
}

export function remember(list, from, to, priority, limit) {
  if (from.pos || to.pos) return list;
  const start = from.name,
    end = to.name;
  return [
    { start, end, priority, limit },
    ...list.filter((r) => r.start !== start || r.end !== end),
  ].slice(0, 5);
}
