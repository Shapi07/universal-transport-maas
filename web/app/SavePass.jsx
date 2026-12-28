import { useState, useEffect, useRef } from "react";
import { QRCodeSVG } from "qrcode.react";
import { expiry, readPasses, storePasses } from "./offline.mjs";

export default function SavePass({ b, t, offline }) {
  const code = useRef(null);
  const [large, enlarge] = useState(false);
  const [saved, set] = useState(false),
    [error, fail] = useState(false);
  useEffect(() => {
    set(readPasses().some((c) => c.id === b.id));
  }, [b]);
  function toggle() {
    try {
      const copies = readPasses().filter((c) => c.id !== b.id);
      if (!saved) {
        const expires = Math.min(expiry(b), Number(sessionStorage.getItem("lez.deadline")));
        if (
          !expires ||
          !navigator.serviceWorker?.controller ||
          !navigator.onLine
        )
          throw Error();
        const svg = code.current;
        const image =
          "data:image/svg+xml," +
          encodeURIComponent(new XMLSerializer().serializeToString(svg));
        copies.unshift({
          id: b.id,
          reference: b.booking_reference,
          expires,
          image,
          checked: Date.now(),
        });
      }
      storePasses(copies);
      set(!saved);
      fail(false);
    } catch {
      fail(true);
    }
  }
  return (
    <>
      <button
        className="qr-display"
        type="button"
        aria-expanded={large}
        onClick={() => enlarge(!large)}
      >
        <QRCodeSVG
          ref={code}
          value={b.qr_code_payload}
          size={182}
          bgColor="#ffffff"
          fgColor="#000000"
          marginSize={4}
          title={"Demo QR " + b.booking_reference}
        />
        <span>{large
          ? t("Уменьшить QR", "QR кодын кішірейту", "Reduce QR")
          : t("Увеличить QR", "QR кодын үлкейту", "Enlarge QR")}</span>
      </button>
      {!b.car && (
        <div className="stack">
          <button
            className="secondary save-pass"
            disabled={!saved && offline}
            onClick={toggle}
          >
            {saved
              ? t(
                  "Удалить офлайн-копию",
                  "Офлайн көшірмені жою",
                  "Remove offline copy",
                )
              : t(
                  "Сохранить QR офлайн",
                  "QR кодын офлайн сақтау",
                  "Save QR offline",
                )}
          </button>
          <small role="status">
            {error
              ? t(
                  "Не удалось сохранить. Проверьте сеть и обновите страницу.",
                  "Сақталмады. Желіні тексеріп, бетті жаңартыңыз.",
                  "Could not save. Check your connection and reload.",
                )
              : t(
                  "Только в этой вкладке до выхода, максимум 8 часов. Не сохраняйте на чужом устройстве.",
                  "Осы бетте ғана, жүйеден шыққанға дейін, ең көбі 8 сағат. Бөтен құрылғыға сақтамаңыз.",
                  "This tab only, until sign-out or up to 8 hours. Use a private device.",
                )}
          </small>
        </div>
      )}
    </>
  );
}
