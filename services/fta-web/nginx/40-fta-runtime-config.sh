#!/bin/sh
# Runs before nginx starts (nginx image /docker-entrypoint.d hook).
# 1. Writes /config.js from environment variables (public values only).
# 2. Renders the nginx config with a Content-Security-Policy for this environment.
set -eu

html=/usr/share/nginx/html

json_string() {
  # Escape backslashes and double quotes for a JSON string literal.
  printf '"%s"' "$(printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')"
}

case "${GOOGLE_SIGN_IN:-false}" in
  true|TRUE|1) google=true ;;
  *) google=false ;;
esac

cat > "$html/config.js" <<EOF
window.__FTA_CONFIG__ = {
  apiBaseUrl: $(json_string "${API_BASE_URL}"),
  authMode: $(json_string "${AUTH_MODE}"),
  environment: $(json_string "${ENVIRONMENT}"),
  firebaseApiKey: $(json_string "${FIREBASE_API_KEY}"),
  firebaseAuthDomain: $(json_string "${FIREBASE_AUTH_DOMAIN}"),
  firebaseProjectId: $(json_string "${FIREBASE_PROJECT_ID}"),
  googleSignIn: ${google},
};
EOF

cat > "$html/version.json" <<EOF
{"service": "fta-web", "git_sha": $(json_string "${GIT_SHA:-unknown}"), "build_time": $(json_string "${BUILD_TIME:-unknown}"), "environment": $(json_string "${ENVIRONMENT}")}
EOF

# Only the API origin and the sign-in endpoints may be called from the page.
api_origin=$(printf '%s' "${API_BASE_URL}" | sed -E 's#^(https?://[^/]+).*#\1#')
auth_frames=""
if [ -n "${FIREBASE_AUTH_DOMAIN}" ]; then
  auth_frames="https://${FIREBASE_AUTH_DOMAIN}"
fi
export CSP_CONNECT_SRC="'self' ${api_origin} https://identitytoolkit.googleapis.com https://securetoken.googleapis.com"
export CSP_FRAME_SRC="'self' ${auth_frames}"
# Substitute only our two variables; nginx's own $uri etc. must stay literal.
# shellcheck disable=SC2016
envsubst '${CSP_CONNECT_SRC} ${CSP_FRAME_SRC}'   < /etc/nginx/fta/default.conf.template > /etc/nginx/conf.d/default.conf
echo "fta-web: runtime config written for environment ${ENVIRONMENT}"
