import { env } from "../config/env";

/**
 * Fetch backend service health status for the Stage 1 connectivity card.
 */
export async function fetchBackendHealth() {
  const response = await fetch(`${env.apiBaseUrl}/health`, {
    headers: { Accept: "application/json" },
  });

  if (!response.ok) {
    throw new Error(`Health check failed (${response.status})`);
  }

  return response.json();
}
