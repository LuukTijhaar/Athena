"use client";

import { useEffect, useState } from "react";
import { getMyUsage, type UsageSummary } from "@/lib/api";
import s from "./UsageModal.module.css";

type Period = "week" | "month" | "year" | "all";

const PERIOD_LABELS: Record<Period, string> = {
  week: "Deze week",
  month: "Deze maand",
  year: "Dit jaar",
  all: "Alles",
};

const MODEL_LABELS: Record<string, string> = {
  "gpt-4o": "GPT-4o",
  "gpt-4o-mini": "GPT-4o mini",
  "claude-sonnet-4-6": "Claude Sonnet",
  "claude-opus-4-7": "Claude Opus",
  "gemini/gemini-2.0-flash": "Gemini 2.0 Flash",
  "gpt-image-1": "gpt-image-1",
};

function fmt(n: number) {
  return n.toLocaleString("nl-NL");
}

function fmtCost(n: number) {
  if (n < 0.01) return "< $0,01";
  return `$${n.toLocaleString("nl-NL", { minimumFractionDigits: 2, maximumFractionDigits: 4 })}`;
}

interface Props {
  getToken: () => Promise<string>;
  onClose: () => void;
}

export default function UsageModal({ getToken, onClose }: Props) {
  const [period, setPeriod] = useState<Period>("month");
  const [data, setData] = useState<UsageSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    getToken()
      .then((t) => getMyUsage(t, period))
      .then(setData)
      .catch(() => setError("Kon gebruik niet laden"))
      .finally(() => setLoading(false));
  }, [period]);

  return (
    <div className={s.overlay} onClick={onClose}>
      <div className={s.modal} onClick={(e) => e.stopPropagation()}>
        <div className={s.header}>
          <div className={s.title}>Mijn gebruik</div>
          <div className={s.tabs}>
            {(Object.keys(PERIOD_LABELS) as Period[]).map((p) => (
              <button
                key={p}
                className={`${s.tab} ${period === p ? s.tabActive : ""}`}
                onClick={() => setPeriod(p)}
              >
                {PERIOD_LABELS[p]}
              </button>
            ))}
          </div>
          <button className={s.close} onClick={onClose}>✕</button>
        </div>

        {loading && <div className={s.loading}>Laden…</div>}
        {error && <div className={s.error}>{error}</div>}

        {data && !loading && (
          <>
            <div className={s.totals}>
              <div className={s.totalCard}>
                <div className={s.totalValue}>{fmtCost(data.total_cost_usd)}</div>
                <div className={s.totalLabel}>Totale kosten</div>
              </div>
              <div className={s.totalCard}>
                <div className={s.totalValue}>{fmt(data.total_calls)}</div>
                <div className={s.totalLabel}>Berichten</div>
              </div>
              <div className={s.totalCard}>
                <div className={s.totalValue}>{fmt(data.total_input_tokens + data.total_output_tokens)}</div>
                <div className={s.totalLabel}>Tokens totaal</div>
              </div>
            </div>

            {data.by_model.length > 0 ? (
              <table className={s.table}>
                <thead>
                  <tr>
                    <th>Model</th>
                    <th className={s.right}>Berichten</th>
                    <th className={s.right}>Input tokens</th>
                    <th className={s.right}>Output tokens</th>
                    <th className={s.right}>Kosten</th>
                  </tr>
                </thead>
                <tbody>
                  {data.by_model.map((m) => (
                    <tr key={m.model}>
                      <td className={s.modelName}>{MODEL_LABELS[m.model] ?? m.model}</td>
                      <td className={s.right}>{fmt(m.calls)}</td>
                      <td className={s.right}>{fmt(m.input_tokens)}</td>
                      <td className={s.right}>{fmt(m.output_tokens)}</td>
                      <td className={`${s.right} ${s.cost}`}>{fmtCost(m.cost_usd)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <div className={s.empty}>Geen gebruik in deze periode</div>
            )}

            <div className={s.footer}>
              Berekend via LiteLLM tarieven · {data.period_start} – {data.period_end}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
