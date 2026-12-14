import { basemap } from "../provider.mjs";
export const dynamic = "force-dynamic";
export async function GET(request, { params }) {
  const { tile = [] } = await params;
  return basemap(tile, process.env);
}
