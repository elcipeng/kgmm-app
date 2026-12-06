// Route parameters can still contain percent escapes when passed through the
// client router. Normalize once before encoding the ID for the API request.
export function entityApiPath(routeId: string): string {
  let id = routeId;
  try {
    id = decodeURIComponent(routeId);
  } catch {
    // Let the API return its normal validation error for malformed IDs.
  }
  return `/api/entity/${encodeURIComponent(id)}`;
}
