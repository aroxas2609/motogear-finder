const KEY = "motogear_client_key";

export function getClientKey(): string {
  if (typeof window === "undefined") return "server";
  let key = localStorage.getItem(KEY);
  if (!key) {
    key = `mgf_${crypto.randomUUID()}`;
    localStorage.setItem(KEY, key);
  }
  return key;
}
