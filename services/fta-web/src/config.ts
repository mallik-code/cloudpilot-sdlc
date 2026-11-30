/**
 * Runtime configuration, injected by /config.js (written at container start),
 * so one image runs in every environment. Nothing here is secret: the
 * Identity Platform web API key is public by design and origin-restricted.
 */
export type AuthMode = 'dev' | 'identity_platform';

export interface AppConfig {
  apiBaseUrl: string;
  authMode: AuthMode;
  environment: string;
  firebaseApiKey: string;
  firebaseAuthDomain: string;
  firebaseProjectId: string;
  googleSignIn: boolean;
}

declare global {
  interface Window {
    __FTA_CONFIG__?: Partial<AppConfig>;
  }
}

const DEFAULTS: AppConfig = {
  apiBaseUrl: 'http://localhost:8080',
  authMode: 'dev',
  environment: 'local',
  firebaseApiKey: '',
  firebaseAuthDomain: '',
  firebaseProjectId: '',
  googleSignIn: false,
};

export function loadConfig(source: Partial<AppConfig> | undefined = window.__FTA_CONFIG__): AppConfig {
  const merged = { ...DEFAULTS, ...source };
  const authMode: AuthMode = merged.authMode === 'identity_platform' ? 'identity_platform' : 'dev';
  return {
    ...merged,
    authMode,
    apiBaseUrl: merged.apiBaseUrl.replace(/\/+$/, ''),
    // The entrypoint may inject "true" as text; accept both forms.
    googleSignIn: String(merged.googleSignIn) === 'true',
  };
}

export const config: AppConfig = loadConfig();
