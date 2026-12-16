"use client";

import { useEffect, useState } from "react";
import { api, formatAud } from "@/lib/api";
import { getClientKey } from "@/lib/clientKey";

type Alert = {
  id: number;
  label: string | null;
  product_name: string | null;
  target_price_aud: string | number;
  current_price_aud: string | number | null;
  triggered: boolean;
  use_delivered_price: boolean;
};

export default function AlertsPage() {
  const [items, setItems] = useState<Alert[]>([]);
  const [note, setNote] = useState<string | null>(null);

  async function load() {
    const data = (await api.alerts.list(getClientKey())) as Alert[];
    setItems(data);
  }

  useEffect(() => {
    load().catch((e) => setNote(e instanceof Error ? e.message : "Failed"));
  }, []);

  async function evaluate() {
    const triggered = (await api.alerts.evaluate(getClientKey())) as Alert[];
    if (
      triggered.length > 0 &&
      typeof window !== "undefined" &&
      "Notification" in window
    ) {
      const permission =
        Notification.permission === "granted"
          ? "granted"
          : await Notification.requestPermission();
      if (permission === "granted") {
        triggered.forEach((a) => {
          new Notification("MotoGear Finder price alert", {
            body: `${a.label || a.product_name || "Product"} is now ${formatAud(
              a.current_price_aud
            )} (target ${formatAud(a.target_price_aud)})`,
          });
        });
      }
    }
    setNote(
      triggered.length
        ? `${triggered.length} alert(s) triggered. Browser notifications only work while this app is open.`
        : "No alerts triggered right now."
    );
    load();
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 md:px-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-4xl md:text-5xl">Price alerts</h1>
          <p className="mt-2 max-w-xl text-charcoal/60">
            In-app alerts with optional browser notifications while MotoGear Finder is running.
            Background push is not implemented.
          </p>
        </div>
        <button
          type="button"
          onClick={evaluate}
          className="bg-signal px-4 py-2 text-sm font-semibold text-white hover:bg-signal-dark"
        >
          Check alerts now
        </button>
      </div>
      {note && <p className="mt-4 text-sm text-charcoal/60">{note}</p>}
      {items.length === 0 ? (
        <div className="mt-8 border border-dashed border-charcoal/20 px-4 py-10 text-charcoal/60">
          No alerts yet. Open a product and choose Set Alert.
        </div>
      ) : (
        <ul className="mt-8 divide-y divide-charcoal/10 border-y border-charcoal/10">
          {items.map((a) => (
            <li key={a.id} className="flex items-center justify-between gap-4 py-4">
              <div>
                <div className="font-display text-2xl">{a.label || a.product_name}</div>
                <div className="text-sm text-charcoal/55">
                  Target {formatAud(a.target_price_aud)}
                  {a.use_delivered_price ? " delivered" : ""} · Current{" "}
                  {formatAud(a.current_price_aud)}
                  {a.triggered ? " · Triggered" : ""}
                </div>
              </div>
              <button
                type="button"
                className="text-sm text-charcoal/50 hover:text-signal"
                onClick={async () => {
                  await api.alerts.remove(a.id, getClientKey());
                  load();
                }}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
