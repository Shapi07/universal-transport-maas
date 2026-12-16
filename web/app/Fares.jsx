export function label(t, tier) {
  if (tier === "student")
    return t("Студенческий", "Студенттік", "Student") + " −50%";
  if (tier === "social")
    return t("Социальный", "Әлеуметтік", "Social") + " −100%";
  return t("Обычный", "Қалыпты", "Standard");
}

export function FarePicker({ t, tier, approved, onChange }) {
  return (
    <label className="fare-picker grid gap-1">
      <span className="text-sm font-semibold">
        {t("Тариф на автобус", "Автобус тарифі", "Bus fare")}
      </span>
      <select
        className="min-h-11 rounded-xl px-3 border border-[var(--border)] bg-[var(--surface)]"
        value={tier}
        onChange={(e) => onChange(e.target.value)}
      >
        {(approved ? ["standard", approved] : ["standard"]).map((k) => (
          <option key={k} value={k}>
            {label(t, k)}
          </option>
        ))}
      </select>
      <small>
        {!approved
          ? t(
              "Заявка на льготу в профиле",
              "Жеңілдікке өтінім профильде",
              "Apply for a benefit in your profile",
            )
          : t(
              "Демо · только для автобусов",
              "Демо · тек автобустарға",
              "Demo · buses only",
            )}
      </small>
    </label>
  );
}

export function FareSaving({ t, tier, saved }) {
  if (!(saved > 0)) return null;
  return (
    <span className="fare-saving block text-sm font-semibold text-[var(--accent)]">
      {label(t, tier)} · {t("Экономия", "Үнем", "Saved")}{" "}
      {Math.round(saved * 100) / 100} ₸
    </span>
  );
}
