/** Runtime platform detection plus UTF-8/binary helpers used at the SAF boundary. */
export function isAndroidRuntime(): boolean {
  if (typeof window === "undefined") return false;
  if ((window as Window & { __FORCE_ANDROID_PLATFORM?: unknown }).__FORCE_ANDROID_PLATFORM === true) return true;
  return typeof navigator !== "undefined" && /Android/i.test(navigator.userAgent) &&
    ("__TAURI_INTERNALS__" in window || "__PERF_FS" in window);
}

/** Convert bytes to base64 in bounded chunks so large exports never exhaust the call stack. */
export function bufferToBase64(buffer: ArrayBuffer | Uint8Array): string {
  const bytes = buffer instanceof Uint8Array ? buffer : new Uint8Array(buffer);
  const chunkSize = 0x8000;
  let binary = "";
  for (let offset = 0; offset < bytes.length; offset += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(offset, offset + chunkSize));
  }
  return btoa(binary);
}

/** Encode text as UTF-8 before base64 so CJK and emoji survive the IPC bridge. */
export function textToBase64Utf8(text: string): string {
  return bufferToBase64(new TextEncoder().encode(text));
}
