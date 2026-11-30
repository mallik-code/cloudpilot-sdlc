// Local development defaults. In the container, docker-entrypoint.sh overwrites this
// file from environment variables, so one image runs in every environment.
window.__FTA_CONFIG__ = {
  apiBaseUrl: 'http://localhost:8080',
  authMode: 'dev',
  environment: 'local',
  firebaseApiKey: '',
  firebaseAuthDomain: '',
  firebaseProjectId: '',
  googleSignIn: false,
};
