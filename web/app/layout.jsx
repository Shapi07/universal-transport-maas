import "@fontsource-variable/manrope";
import "maplibre-gl/dist/maplibre-gl.css";
import "leaflet/dist/leaflet.css";
import "./style.css";
export const metadata = {
  title: "LezdeZheT · Актобе",
  description: "Городские поездки по Актобе",
};
export default function Layout({ children }) {
  return (
    <html lang="ru">
      <body>{children}</body>
    </html>
  );
}
