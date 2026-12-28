import "@fontsource-variable/noto-sans";
import "maplibre-gl/dist/maplibre-gl.css";
import "leaflet/dist/leaflet.css";
import "./style.css";
import "./rose.css";
export const viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#121012" },
    { media: "(prefers-color-scheme: light)", color: "#ffc1d7" },
  ],
};
export const metadata = {
  appleWebApp: { capable: true, title: "LezdeZheT", statusBarStyle: "default" },
  icons: { apple: "/app-180.png", icon: "/app-192.png" },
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
