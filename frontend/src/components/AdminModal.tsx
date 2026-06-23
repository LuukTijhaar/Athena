"use client";

import { Fragment, useEffect, useState } from "react";
import {
  getAdminFeedback,
  getAdminSettings,
  getAdminUsage,
  getAdminUsers,
  setUserRole,
  updateAdminSettings,
  type AdminFeedbackSummary,
  type AdminSettings,
  type AdminUsageSummary,
  type AdminUser,
  type AdminUserUsage,
} from "@/lib/api";
import s from "./AdminModal.module.css";

interface Props {
  getToken: () => Promise<string>;
  onClose: () => void;
  isAdmin: boolean; // true = admin, false = management
}

type Tab = "usage" | "feedback" | "roles" | "settings";
type Period = "week" | "month" | "year" | "all";

const PERIOD_LABELS: Record<Period, string> = {
  week: "Deze week",
  month: "Deze maand",
  year: "Dit jaar",
  all: "Alles",
};

const ROLE_LABELS: Record<string, string> = {
  gebruiker: "Gebruiker",
  management: "Management",
  admin: "Admin",
};

const MODEL_OPTIONS = [
  "gpt-4o",
  "gpt-4o-mini",
  "claude-sonnet-4-6",
  "claude-opus-4-7",
  "gemini/gemini-2.0-flash",
];

const IMAGE_MODEL_OPTIONS = ["gpt-image-1"];

const SETTING_LABELS: Record<string, { label: string; desc: string; type: "model" | "image_model" | "number" }> = {
  default_model:        { label: "Standaard chatmodel",        desc: "Model dat standaard geselecteerd is voor nieuwe gesprekken.", type: "model" },
  image_model:          { label: "Afbeeldingen genereren",     desc: "Model voor het genereren van afbeeldingen.", type: "image_model" },
  query_model:          { label: "Zoekopdrachten genereren",   desc: "Model voor Tavily-zoekopdrachten formuleren (laag volume, goedkoop model volstaat).", type: "model" },
  clarification_model:  { label: "Verheldering beoordelen",   desc: "Model dat bepaalt of een vraag verduidelijking nodig heeft.", type: "model" },
  deep_search_results:  { label: "Zoekresultaten per query",  desc: "Aantal Tavily-resultaten per zoekopdracht (1–10). Meer = rijker maar trager en duurder.", type: "number" },
  rag_chunk_count:      { label: "Kennisbank chunks",          desc: "Aantal tekststukken uit de kennisbank per vraag (1–20).", type: "number" },
  max_attachment_mb:    { label: "Max. bijlagegrootte (MB)",   desc: "Maximale bestandsgrootte voor bijlagen.", type: "number" },
};

function fmt(usd: number) {
  return usd < 0.01 ? "<$0.01" : `$${usd.toFixed(2)}`;
}
function fmtK(n: number) {
  return n >= 1000 ? `${(n / 1000).toFixed(1)}K` : String(n);
}

export default function AdminModal({ getToken, onClose, isAdmin }: Props) {
  const [tab, setTab] = useState<Tab>("usage");

  // Usage
  const [period, setPeriod] = useState<Period>("month");
  const [usage, setUsage] = useState<AdminUsageSummary | null>(null);
  const [usageLoading, setUsageLoading] = useState(false);
  const [expandedUser, setExpandedUser] = useState<string | null>(null);

  // Feedback
  const [feedback, setFeedback] = useState<AdminFeedbackSummary | null>(null);
  const [feedbackLoading, setFeedbackLoading] = useState(false);

  // Roles
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [rolesLoading, setRolesLoading] = useState(false);
  const [savingRole, setSavingRole] = useState<string | null>(null);

  // Settings
  const [adminSettings, setAdminSettings] = useState<AdminSettings | null>(null);
  const [form, setForm] = useState<Record<string, string>>({});
  const [settingsLoading, setSettingsLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (tab === "usage") loadUsage();
    if (tab === "feedback" && !feedback) loadFeedback();
    if (tab === "roles" && users.length === 0) loadUsers();
    if (tab === "settings" && !adminSettings) loadSettings();
  }, [tab, period]);

  const loadUsage = async () => {
    setUsageLoading(true); setError(null);
    try { setUsage(await getAdminUsage(await getToken(), period)); }
    catch { setError("Kon gebruiksdata niet laden."); }
    finally { setUsageLoading(false); }
  };

  const loadFeedback = async () => {
    setFeedbackLoading(true); setError(null);
    try { setFeedback(await getAdminFeedback(await getToken(), period)); }
    catch { setError("Kon feedbackdata niet laden."); }
    finally { setFeedbackLoading(false); }
  };

  const loadUsers = async () => {
    setRolesLoading(true); setError(null);
    try { setUsers(await getAdminUsers(await getToken())); }
    catch { setError("Kon gebruikers niet laden."); }
    finally { setRolesLoading(false); }
  };

  const handleRoleChange = async (email: string, role: string) => {
    setSavingRole(email); setError(null);
    try {
      const updated = await setUserRole(await getToken(), email, role);
      setUsers((prev) => prev.map((u) => u.user_email === email ? { ...u, role: updated.role } : u));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Opslaan mislukt.");
    } finally {
      setSavingRole(null);
    }
  };

  const loadSettings = async () => {
    setSettingsLoading(true); setError(null);
    try {
      const data = await getAdminSettings(await getToken());
      setAdminSettings(data); setForm({ ...data.settings });
    } catch { setError("Kon instellingen niet laden."); }
    finally { setSettingsLoading(false); }
  };

  const handleSave = async () => {
    setSaving(true); setSaved(false); setError(null);
    try {
      const data = await updateAdminSettings(await getToken(), form);
      setAdminSettings(data); setForm({ ...data.settings });
      setSaved(true); setTimeout(() => setSaved(false), 3000);
    } catch { setError("Opslaan mislukt."); }
    finally { setSaving(false); }
  };

  return (
    <div className={s.overlay} onClick={onClose}>
      <div className={s.modal} onClick={(e) => e.stopPropagation()}>
        <div className={s.header}>
          <div className={s.title}>Beheer</div>
          <button className={s.close} onClick={onClose}>✕</button>
        </div>

        <div className={s.tabs}>
          <button className={`${s.tab} ${tab === "usage" ? s.tabActive : ""}`} onClick={() => setTab("usage")}>Gebruik</button>
          <button className={`${s.tab} ${tab === "feedback" ? s.tabActive : ""}`} onClick={() => setTab("feedback")}>Feedback</button>
          <button className={`${s.tab} ${tab === "roles" ? s.tabActive : ""}`} onClick={() => setTab("roles")}>Rollen</button>
          {isAdmin && (
            <button className={`${s.tab} ${tab === "settings" ? s.tabActive : ""}`} onClick={() => setTab("settings")}>Instellingen</button>
          )}
        </div>

        <div className={s.body}>
          {error && <div className={s.error}>{error}</div>}

          {/* ── Gebruik ── */}
          {tab === "usage" && (
            <>
              <div className={s.toolbar}>
                <div className={s.periodToggle}>
                  {(Object.keys(PERIOD_LABELS) as Period[]).map((p) => (
                    <button key={p} className={`${s.periodBtn} ${period === p ? s.periodBtnActive : ""}`} onClick={() => setPeriod(p)}>
                      {PERIOD_LABELS[p]}
                    </button>
                  ))}
                </div>
              </div>

              {usageLoading ? <div className={s.loading}>Laden...</div> : usage ? (
                <>
                  <div className={s.totals}>
                    <div className={s.totalCard}>
                      <div className={s.totalLabel}>Totale kosten</div>
                      <div className={s.totalValue}>{fmt(usage.total_cost_usd)}</div>
                    </div>
                    <div className={s.totalCard}>
                      <div className={s.totalLabel}>API-calls</div>
                      <div className={s.totalValue}>{fmtK(usage.total_calls)}</div>
                    </div>
                    <div className={s.totalCard}>
                      <div className={s.totalLabel}>Gebruikers actief</div>
                      <div className={s.totalValue}>{usage.users.length}</div>
                    </div>
                  </div>

                  <table className={s.table}>
                    <thead>
                      <tr>
                        <th>Collega</th>
                        <th className={s.num}>Calls</th>
                        <th className={s.num}>Input tokens</th>
                        <th className={s.num}>Output tokens</th>
                        <th className={s.num}>Kosten</th>
                      </tr>
                    </thead>
                    <tbody>
                      {usage.users.map((u: AdminUserUsage) => (
                        <Fragment key={u.user_email}>
                          <tr className={s.userRow} onClick={() => setExpandedUser(expandedUser === u.user_email ? null : u.user_email)}>
                            <td>
                              <span className={s.expandIcon}>{expandedUser === u.user_email ? "▾" : "▸"}</span>
                              {u.user_email}
                            </td>
                            <td className={s.num}>{fmtK(u.calls)}</td>
                            <td className={s.num}>{fmtK(u.input_tokens)}</td>
                            <td className={s.num}>{fmtK(u.output_tokens)}</td>
                            <td className={s.num}>{fmt(u.cost_usd)}</td>
                          </tr>
                          {expandedUser === u.user_email && u.by_model.map((m) => (
                            <tr key={m.model} className={s.modelRow}>
                              <td className={s.modelName}>{m.model}</td>
                              <td className={s.num}>{fmtK(m.calls)}</td>
                              <td className={s.num}>{fmtK(m.input_tokens)}</td>
                              <td className={s.num}>{fmtK(m.output_tokens)}</td>
                              <td className={s.num}>{fmt(m.cost_usd)}</td>
                            </tr>
                          ))}
                        </Fragment>
                      ))}
                    </tbody>
                  </table>
                  {usage.users.length === 0 && <div className={s.empty}>Geen gebruik gevonden voor deze periode.</div>}
                </>
              ) : null}
            </>
          )}

          {/* ── Feedback ── */}
          {tab === "feedback" && (
            feedbackLoading ? <div className={s.loading}>Laden...</div> : feedback ? (
              <>
                <div className={s.totals}>
                  <div className={s.totalCard}>
                    <div className={s.totalLabel}>Totaal beoordeeld</div>
                    <div className={s.totalValue}>{feedback.stats.total}</div>
                  </div>
                  <div className={s.totalCard}>
                    <div className={s.totalLabel}>👍 Positief</div>
                    <div className={s.totalValue} style={{ color: "#16a34a" }}>{feedback.stats.positive}</div>
                  </div>
                  <div className={s.totalCard}>
                    <div className={s.totalLabel}>👎 Negatief</div>
                    <div className={s.totalValue} style={{ color: "#dc2626" }}>{feedback.stats.negative}</div>
                  </div>
                  <div className={s.totalCard}>
                    <div className={s.totalLabel}>Score</div>
                    <div className={s.totalValue}>{feedback.stats.score_pct}%</div>
                  </div>
                </div>

                {feedback.recent_negative.length > 0 && (
                  <>
                    <div className={s.sectionTitle} style={{ marginTop: "1rem" }}>Recente negatieve beoordelingen</div>
                    <table className={s.table}>
                      <thead>
                        <tr>
                          <th>Collega</th>
                          <th>Antwoord (fragment)</th>
                          <th>Datum</th>
                        </tr>
                      </thead>
                      <tbody>
                        {feedback.recent_negative.map((item) => (
                          <tr key={item.message_id} className={s.roleRow}>
                            <td style={{ whiteSpace: "nowrap" }}>{item.user_email}</td>
                            <td className={s.snippet}>{item.content_snippet}</td>
                            <td style={{ whiteSpace: "nowrap", color: "#64748b" }}>
                              {new Date(item.created_at).toLocaleDateString("nl-NL")}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </>
                )}
                {feedback.stats.total === 0 && (
                  <div className={s.empty}>Nog geen feedback ontvangen voor deze periode.</div>
                )}
              </>
            ) : null
          )}

          {/* ── Rollen ── */}
          {tab === "roles" && (
            rolesLoading ? <div className={s.loading}>Laden...</div> : (
              <table className={s.table}>
                <thead>
                  <tr>
                    <th>Collega</th>
                    <th>Naam</th>
                    <th>Rol</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((u) => (
                    <tr key={u.user_email} className={s.roleRow}>
                      <td>{u.user_email}</td>
                      <td>{u.display_name ?? <span className={s.muted}>—</span>}</td>
                      <td>
                        <select
                          className={`${s.roleSelect} ${s[`role_${u.role}`]}`}
                          value={u.role}
                          disabled={savingRole === u.user_email}
                          onChange={(e) => handleRoleChange(u.user_email, e.target.value)}
                        >
                          {Object.entries(ROLE_LABELS).map(([val, lbl]) => (
                            // management mag geen admin aanwijzen
                            (!isAdmin && val === "admin") ? null : (
                              <option key={val} value={val}>{lbl}</option>
                            )
                          ))}
                        </select>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )
          )}

          {/* ── Instellingen ── */}
          {tab === "settings" && isAdmin && (
            <>
              {settingsLoading ? <div className={s.loading}>Laden...</div> : adminSettings ? (
                <div className={s.settingsGrid}>
                  <div className={s.settingsSection}>
                    <div className={s.sectionTitle}>Model per taak</div>
                    {(["default_model", "image_model", "query_model", "clarification_model"] as const).map((key) => {
                      const meta = SETTING_LABELS[key];
                      const opts = key === "image_model" ? IMAGE_MODEL_OPTIONS : MODEL_OPTIONS;
                      return (
                        <div key={key} className={s.settingRow}>
                          <div className={s.settingLabel}>
                            {meta.label}
                            <span className={s.settingDesc}>{meta.desc}</span>
                          </div>
                          <select className={s.select} value={form[key] ?? adminSettings.defaults[key]} onChange={(e) => setForm((f) => ({ ...f, [key]: e.target.value }))}>
                            {opts.map((o) => <option key={o} value={o}>{o}</option>)}
                          </select>
                        </div>
                      );
                    })}
                  </div>

                  <div className={s.settingsSection}>
                    <div className={s.sectionTitle}>Prestatie & kosten</div>
                    {(["deep_search_results", "rag_chunk_count", "max_attachment_mb"] as const).map((key) => {
                      const meta = SETTING_LABELS[key];
                      return (
                        <div key={key} className={s.settingRow}>
                          <div className={s.settingLabel}>
                            {meta.label}
                            <span className={s.settingDesc}>{meta.desc}</span>
                          </div>
                          <input
                            type="number" className={s.numInput} min={1}
                            max={key === "rag_chunk_count" ? 20 : key === "deep_search_results" ? 10 : 100}
                            value={form[key] ?? adminSettings.defaults[key]}
                            onChange={(e) => setForm((f) => ({ ...f, [key]: e.target.value }))}
                          />
                        </div>
                      );
                    })}
                  </div>
                </div>
              ) : null}

              <div className={s.footer}>
                {saved && <span className={s.savedMsg}>Opgeslagen</span>}
                <button className={s.saveBtn} onClick={handleSave} disabled={saving || settingsLoading}>
                  {saving ? "Opslaan..." : "Opslaan"}
                </button>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
