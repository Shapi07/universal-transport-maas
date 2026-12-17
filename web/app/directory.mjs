import { localDate, utc } from "./planner.mjs";

export function directory(rows, filters, now = new Date()) {
  const today = Date.parse(localDate(now));
  const counts = [0, 0, 0, 0];
  const term = filters.search?.trim().toLowerCase();
  const matches = rows.filter(row => {
    const age = (today - Date.parse(localDate(utc(row.registered_at)))) / 86400000;
    const real = row.provider !== "demo";
    if (real) {
      counts[0]++;
      if (age === 0) counts[1]++;
      if (age >= 0 && age < 7) counts[2]++;
      if (age >= 0 && age < 30) counts[3]++;
    }
    return (filters.days == null || (real && (!filters.days || (age >= 0 && age < filters.days))))
      && (!term || [row.user.email, row.user.name].some(s => s.toLowerCase().includes(term)))
      && (!filters.role || filters.role === row.user.role)
      && (!filters.provider || filters.provider === row.provider)
      && (!filters.status || row.suspended === (filters.status === "blocked"));
  });
  matches.sort((a, b) => b.registered_at.localeCompare(a.registered_at) || b.user.id - a.user.id);
  return { counts, matches };
}
