import { contextBridge } from "electron";

const apiBaseUrl = process.env.QUANT_API_BASE ?? "http://127.0.0.1:8000";

contextBridge.exposeInMainWorld("api", {
  apiBaseUrl,
  appVersion: process.env.npm_package_version ?? "0.1.0",
});

