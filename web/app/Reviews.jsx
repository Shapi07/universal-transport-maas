import { useState } from "react";
import { api } from "./planner.mjs";

export function DriverScore({ rating, t }) {
  if (!rating) return null;
  return (
    <div className="driver-score">
      <span aria-hidden>★</span>
      {rating.count ? (
        <>
          <b>
            {rating.average.toLocaleString(t("ru-RU", "kk-KZ", "en-US"), {
              minimumFractionDigits: 1,
              maximumFractionDigits: 2,
            })}{" "}
            / 5
          </b>
          <small>
            {t("Оценок", "Бағалар", "Ratings")} · {rating.count}
          </small>
        </>
      ) : (
        t("Пока без оценок", "Әзірге баға жоқ", "No ratings yet")
      )}
    </div>
  );
}

function Feedback({ review }) {
  return (
    <div className="review-content">
      <span aria-label={review.stars + " / 5"} role="img">
        {"★".repeat(review.stars)}
        {"☆".repeat(5 - review.stars)}
      </span>
      {review.comment && <p>{review.comment}</p>}
    </div>
  );
}

export function DriverReviews({ data, t }) {
  return (
    <section className="job driver-reviews">
      <h2>{t("Мой рейтинг", "Менің рейтингім", "My rating")}</h2>
      <DriverScore rating={data.rating} t={t} />
      {!!data.reviews?.length && (
        <details>
          <summary>
            {t("Последние отзывы", "Соңғы пікірлер", "Recent reviews")}
          </summary>
          {data.reviews.map((review, i) => (
            <article key={i}>
              <small>{review.date}</small>
              <Feedback review={review} />
            </article>
          ))}
        </details>
      )}
    </section>
  );
}

export function ReviewForm({ b, t, busy, run, refresh }) {
  const [stars, choose] = useState(0);
  const [comment, write] = useState("");
  const [saved, save] = useState(null);
  const review = b.review || saved;
  const label = t("Оцените поездку", "Сапарды бағалаңыз", "Rate your ride");
  if (review)
    return (
      <section className="ride-review" role="status">
        <b>{t("Ваша оценка", "Сіздің бағаңыз", "Your rating")}</b>
        <Feedback review={review} />
      </section>
    );
  return (
    <form
      className="ride-review"
      onSubmit={(event) => {
        event.preventDefault();
        if (!stars) return;
        run(async () => {
          save(await api("bookings/" + b.id + "/review", { stars, comment }));
          refresh();
        });
      }}
    >
      <fieldset>
        <legend>{label}</legend>
        <div className="review-stars">
          {[1, 2, 3, 4, 5].map((n) => (
            <button
              key={n}
              type="button"
              aria-label={n + t(" из 5", " / 5", " out of 5")}
              aria-pressed={stars === n}
              className={n <= stars ? "selected" : ""}
              onClick={() => choose(n)}
            >
              {n <= stars ? "★" : "☆"}
            </button>
          ))}
        </div>
      </fieldset>
      <label>
        {t(
          "Отзыв (необязательно)",
          "Пікір (міндетті емес)",
          "Review (optional)",
        )}
        <textarea
          rows={3}
          maxLength={500}
          value={comment}
          onChange={(e) => write(e.target.value)}
        />
      </label>
      <small>
        {t(
          "Отзыв увидит водитель. Не указывайте личные данные.",
          "Пікірді жүргізуші көреді. Жеке деректерді жазбаңыз.",
          "The driver sees your review. Leave out personal details.",
        )}{" "}
        · {comment.length}/500
      </small>
      <button className="primary" disabled={!stars || busy}>
        {t("Отправить оценку", "Бағаны жіберу", "Submit rating")}
      </button>
    </form>
  );
}
