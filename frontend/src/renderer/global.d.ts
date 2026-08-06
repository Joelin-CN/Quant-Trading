export {};

declare global {
  interface Window {
    api?: {
      apiBaseUrl: string;
      appVersion: string;
    };
  }
}

