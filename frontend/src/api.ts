// API configuration
const API_URL = import.meta.env.VITE_API_URL || '';

export function apiUrl(path: string): string {
  // If API_URL is set, use it; otherwise use relative path (works with proxy in dev)
  if (API_URL) {
    return `${API_URL}${path}`;
  }
  return path;
}

export async function apiFetch(path: string, options?: RequestInit): Promise<Response> {
  return fetch(apiUrl(path), options);
}
