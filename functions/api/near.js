// Approximate visitor location from Cloudflare, for the homepage "Recommended in ..." row.
// Nothing is stored or logged.
export function onRequestGet({ request }) {
  const cf = request.cf || {};
  return Response.json(
    { city: cf.city || "", region: cf.regionCode || "", lat: parseFloat(cf.latitude), lng: parseFloat(cf.longitude) },
    { headers: { "Cache-Control": "private, no-store" } },
  );
}
