"use client";

import { useEffect, useState } from "react";
import { api, Retailer } from "@/lib/api";

const TOKEN_KEY = "motogear_admin_token";

export default function AdminPage() {
  const [token, setToken] = useState<string | null>(null);
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [dashboard, setDashboard] = useState<{
    retailers: Retailer[];
    recent_jobs: Array<Record<string, unknown>>;
    totals: Record<string, number>;
    exchange_rates: Array<Record<string, unknown>>;
  } | null>(null);
  const [query, setQuery] = useState("helmet");
  const [logs, setLogs] = useState<Array<{ level: string; message: string }>>([]);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    const saved = localStorage.getItem(TOKEN_KEY);
    if (saved) setToken(saved);
  }, []);

  useEffect(() => {
    if (!token) return;
    api.admin
      .dashboard(token)
      .then(setDashboard)
      .catch(() => {
        localStorage.removeItem(TOKEN_KEY);
        setToken(null);
      });
  }, [token]);

  async function login(e: React.FormEvent) {
    e.preventDefault();
    try {
      const res = await api.admin.login(username, password);
      localStorage.setItem(TOKEN_KEY, res.access_token);
      setToken(res.access_token);
      setError(null);
    } catch {
      setError("Invalid credentials");
    }
  }

  async function refreshDashboard() {
    if (!token) return;
    setDashboard(await api.admin.dashboard(token));
  }

  if (!token) {
    return (
      <div className="mx-auto max-w-md px-4 py-16">
        <h1 className="font-display text-4xl">Admin login</h1>
        <p className="mt-2 text-sm text-charcoal/60">
          Protected local admin. Change the default password before any public deployment.
        </p>
        <form onSubmit={login} className="mt-6 space-y-3">
          <input
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            className="w-full border border-charcoal/15 bg-white px-3 py-2"
            placeholder="Username"
          />
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full border border-charcoal/15 bg-white px-3 py-2"
            placeholder="Password"
          />
          {error && <p className="text-sm text-signal">{error}</p>}
          <button type="submit" className="w-full bg-charcoal py-2.5 font-semibold text-white">
            Sign in
          </button>
        </form>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 md:px-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-4xl md:text-5xl">Admin dashboard</h1>
          <p className="mt-2 text-charcoal/60">Retailer status, collection jobs, and FX cache.</p>
        </div>
        <button
          type="button"
          className="text-sm text-charcoal/50"
          onClick={() => {
            localStorage.removeItem(TOKEN_KEY);
            setToken(null);
          }}
        >
          Sign out
        </button>
      </div>

      {dashboard && (
        <>
          <div className="mt-8 grid grid-cols-2 gap-3 md:grid-cols-5">
            {Object.entries(dashboard.totals).map(([k, v]) => (
              <div key={k} className="border border-charcoal/10 bg-white px-3 py-3">
                <div className="text-xs uppercase tracking-wide text-charcoal/45">
                  {k.replaceAll("_", " ")}
                </div>
                <div className="font-display text-3xl">{v}</div>
              </div>
            ))}
          </div>

          <section className="mt-10">
            <h2 className="font-display text-3xl">Start collection</h2>
            <div className="mt-3 flex flex-wrap gap-2">
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                className="border border-charcoal/15 bg-white px-3 py-2 text-sm"
                placeholder="Query filter for sitemap match"
              />
              <button
                type="button"
                className="bg-signal px-4 py-2 text-sm font-semibold text-white"
                onClick={async () => {
                  setMessage("Starting Sportsbikeshop collection…");
                  const job = (await api.admin.startCollection(token, {
                    retailer_slug: "sportsbikeshop",
                    query,
                    max_items: 15,
                  })) as { id: number };
                  setMessage(`Job #${job.id} started. Polling…`);
                  // simple wait then refresh
                  setTimeout(async () => {
                    await refreshDashboard();
                    const jobLogs = await api.admin.jobLogs(token, job.id);
                    setLogs(jobLogs);
                    setMessage(`Job #${job.id} logs loaded.`);
                  }, 8000);
                }}
              >
                Collect Sportsbikeshop
              </button>
              <button
                type="button"
                className="border border-charcoal/20 bg-white px-4 py-2 text-sm"
                onClick={refreshDashboard}
              >
                Refresh dashboard
              </button>
            </div>
            {message && <p className="mt-2 text-sm text-charcoal/60">{message}</p>}
            {logs.length > 0 && (
              <pre className="mt-4 max-h-48 overflow-auto border border-charcoal/10 bg-charcoal p-3 text-xs text-paper">
                {logs.map((l) => `${l.level}: ${l.message}`).join("\n")}
              </pre>
            )}
          </section>

          <section className="mt-10">
            <h2 className="font-display text-3xl">Retailers</h2>
            <div className="mt-4 overflow-x-auto">
              <table className="min-w-full text-left text-sm">
                <thead className="border-b border-charcoal/15 text-xs uppercase tracking-wide text-charcoal/45">
                  <tr>
                    <th className="py-2 pr-4">Name</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2 pr-4">Offers</th>
                    <th className="py-2 pr-4">Enabled</th>
                    <th className="py-2">Notes</th>
                  </tr>
                </thead>
                <tbody>
                  {dashboard.retailers.map((r) => (
                    <tr key={r.slug} className="border-b border-charcoal/10 align-top">
                      <td className="py-3 pr-4 font-medium">{r.name}</td>
                      <td className="py-3 pr-4">{r.status.replaceAll("_", " ")}</td>
                      <td className="py-3 pr-4">{r.offer_count}</td>
                      <td className="py-3 pr-4">
                        <button
                          type="button"
                          className="underline"
                          onClick={async () => {
                            await api.admin.updateRetailer(token, r.slug, {
                              enabled: !r.enabled,
                            });
                            refreshDashboard();
                          }}
                        >
                          {r.enabled ? "Disable" : "Enable"}
                        </button>
                      </td>
                      <td className="max-w-sm py-3 text-charcoal/55">{r.status_notes}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="mt-10">
            <h2 className="font-display text-3xl">Recent jobs</h2>
            <ul className="mt-4 space-y-2">
              {dashboard.recent_jobs.map((job) => (
                <li
                  key={String(job.id)}
                  className="border border-charcoal/10 bg-white px-3 py-2 text-sm"
                >
                  #{String(job.id)} · {String(job.job_type)} · {String(job.status)} ·{" "}
                  {String(job.retailer_name || "n/a")} · collected{" "}
                  {String(job.items_collected)}
                  {job.error_message ? ` · ${String(job.error_message)}` : ""}
                </li>
              ))}
            </ul>
          </section>

          <section className="mt-10">
            <h2 className="font-display text-3xl">Exchange rates</h2>
            <ul className="mt-4 grid gap-2 sm:grid-cols-2">
              {dashboard.exchange_rates.map((r) => (
                <li
                  key={`${r.base}-${r.quote}`}
                  className="border border-charcoal/10 bg-white px-3 py-2 text-sm"
                >
                  {String(r.base)}→{String(r.quote)} = {String(r.rate)}
                  {r.is_stale ? " (stale)" : ""} · {String(r.rate_date || "")}
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </div>
  );
}
