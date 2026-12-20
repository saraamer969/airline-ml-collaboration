// Runtime configuration. Overwritten at container start from API_BASE_URL.
// An empty apiBaseUrl means "same origin": nginx proxies /api to the PHP backend.
window.__env = { apiBaseUrl: '' };
