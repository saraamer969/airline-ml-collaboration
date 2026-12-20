#!/bin/sh
# Write the runtime API base URL for the Angular app (12-factor config via .env).
set -eu
cat > /usr/share/nginx/html/env.js <<JS
window.__env = { apiBaseUrl: "${API_BASE_URL:-}" };
JS
echo "env.js written (apiBaseUrl='${API_BASE_URL:-}')"
