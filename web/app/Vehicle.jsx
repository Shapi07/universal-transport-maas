import { useId } from "react";
export default function Vehicle({ mode, comfort = false }) {
  const uid = useId();
  if (mode === 3)
    return (
      <svg viewBox="0 0 130 70" aria-hidden="true" className="vehicle">
        <defs>
          <linearGradient id="mint-body" x2="0" y2="1">
            <stop stopColor="#b8fff0" />
            <stop offset="1" stopColor="#1b9987" />
          </linearGradient>
        </defs>
        <ellipse cx="65" cy="61" rx="53" ry="5" fill="#253059" opacity=".14" />
        <path
          d="M10 49Q9 37 20 34L37 30 51 15Q58 10 94 15L110 30Q121 32 121 43V54L13 57Z"
          fill="url(#mint-body)"
          stroke="#17786d"
          strokeWidth="2"
        />
        <path
          fill="#253451"
          d="M43 30L55 17 72 17 70 30ZM76 17L92 18 104 30H75Z"
        />
        <path stroke="#fff" strokeWidth="4" d="M14 41L31 39M58 36H67" />
        <path fill="#e55578" d="M111 33H118L120 42 112 40Z" />
        <path stroke="#223246" strokeWidth="5" d="M13 54H120" />
        {[35, 98].map((x) => (
          <g key={x}>
            <circle cx={x} cy="54" r="11" fill="#1e293e" />
            <circle cx={x} cy="54" r="6" fill="#ccd5e5" />
            <circle cx={x} cy="54" r="3" fill="#47566e" />
          </g>
        ))}
      </svg>
    );
  const train = mode === 2,
    gold = mode === 1;
  const color = comfort ? "#48516a" : ["#eb84ab", "#ffbd18", "#317bdf"][mode],
    shadow = comfort ? "#141726" : ["#9b3863", "#e5960c", "#1449a6"][mode];
  return (
    <svg viewBox="0 0 130 70" aria-hidden="true" className="vehicle">
      <defs>
        <linearGradient id={uid + "-body"} x2="0" y2="1">
          <stop stopColor="#fff" />
          <stop
            offset=".21"
            stopColor={comfort ? "#bcc2d2" : gold ? "#ffe385" : train ? "#fafbff" : "#ffcada"}
          />
          <stop offset=".82" stopColor={train ? "#d5e1f3" : color} />
          <stop offset="1" stopColor={train ? color : shadow} />
        </linearGradient>
        <linearGradient id={uid + "-glass"} x2=".8" y2="1">
          <stop stopColor="#415176" />
          <stop offset="1" stopColor="#11192f" />
        </linearGradient>
      </defs>
      <ellipse cx="66" cy="60" rx="54" ry="5" fill="#253059" opacity=".14" />
      <g transform="translate(130 0) scale(-1 1)">
        {gold ? (
          <>
            <path
              fill={`url(#${uid}-body)`}
              stroke="#f3ae08"
              d="M9 54Q8 39 22 37L37 33 55 20Q62 16 90 20L107 32 119 36 122 51 118 55 38 60 12 58Z"
            />
            <path
              fill={`url(#${uid}-glass)`}
              d="M39 34L56 21 75 21 63 33ZM67 33L78 21 88 22 104 32Z"
            />
            <path stroke="#e99b0e" strokeWidth="3" d="M85 21L86 34" />
            <path
              fill="#fff"
              d="M11 44L27 45 30 49 14 48M45 45L53 42 51 46 45 48"
            />
            <path
              fill="#222942"
              d="M13 53L33 53 31 58 14 57M60 56L103 52 103 55 61 59"
            />
            <path fill="#ffb400" d="M70 18L73 12H85L88 19Z" />
            <path
              stroke="#202437"
              strokeDasharray="4 4"
              strokeWidth="4"
              d="M66 41H96M70 45H97M76 15H86"
            />
            <path fill="#c77b00" d="M70 34H77L74 38H68Z" />
            <path stroke="#fff" d="M34 36L12 41" />
          </>
        ) : train ? (
          <>
            <path
              stroke="#919ab0"
              strokeWidth="2"
              fill="none"
              d="M12 64L116 55M40 67L124 57M76 13L86 4H100L90 12"
            />
            <path
              fill={`url(#${uid}-body)`}
              stroke="#aabdda"
              d="M9 49Q20 22 48 13Q64 7 117 14L119 50 49 61 18 59Q6 58 9 49Z"
            />
            <path
              fill={`url(#${uid}-glass)`}
              d="M21 34Q32 19 51 16L65 15Q53 22 46 35L27 37Z"
            />
            <path
              fill={color}
              d="M10 50Q39 58 54 42L118 33V47L49 59 18 58Q9 57 10 50Z"
            />
            <path fill="#f04b44" d="M32 55L119 42V45Z" />
            <path stroke="white" strokeWidth="3" d="M17 45L26 47M39 46L46 42" />
            {[0, 1, 2, 3, 4].map((i) => (
              <rect
                key={i}
                x={62 + i * 11}
                y={22 - i * 0.3}
                width="8"
                height="10"
                rx="2"
                fill="#233352"
              />
            ))}
          </>
        ) : (
          <>
            <path
              fill={`url(#${uid}-body)`}
              d="M14 20Q15 10 24 10L62 6 117 14 118 50 52 60 13 56Z"
            />
            <path fill={shadow} d="M54 15L117 17 117 51 53 60Z" />
            <path fill={`url(#${uid}-glass)`} d="M16 20Q16 15 21 15H49L50 42 15 40Z" />
            <path fill="#121834" d="M17 16L21 13H48V20H17Z" />
            <path stroke="#fcc642" strokeWidth="2" d="M25 17H40" />
            <path
              fill="#fff"
              opacity=".18"
              d="M18 21L31 21 18 35ZM36 21H43L24 40H18Z"
            />
            {[0, 1, 2, 3, 4].map((i) => (
              <path
                key={i}
                fill={`url(#${uid}-glass)`}
                d={`M${56 + 12 * i} ${17 + i * 0.6}h10v${20 - i}h-10Z`}
              />
            ))}
            <path fill={color} d="M55 40L117 37V46L55 54Z" />
            <path fill="#202441" d="M57 18H67V55L57 57ZM91 19H101V49L91 51Z" />
            <path fill="white" d="M16 46L24 48V51L16 50M39 48L49 47V51L39 52" />
            <path
              stroke="#221d58"
              strokeWidth="3"
              d="M24 55H42M13 24H8V32M51 23H55V32"
            />
          </>
        )}
        {!train &&
          [gold ? 49 : 74, 107].map((x, i) => (
            <g key={x}>
              <ellipse
                cx={x}
                cy={i ? 51 : 55}
                rx={i ? 7 : 9}
                ry={i ? 9 : 10}
                fill="#19223a"
              />
              <ellipse
                cx={x - 1}
                cy={i ? 51 : 55}
                rx={i ? 3.5 : 5}
                ry="6"
                fill="#a5aec2"
              />
              <ellipse
                cx={x - 1}
                cy={i ? 51 : 55}
                rx="2"
                ry="3"
                fill="#45516b"
              />
            </g>
          ))}
      </g>
    </svg>
  );
}
