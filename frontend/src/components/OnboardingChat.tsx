"use client";

import { useEffect, useRef, useState } from "react";
import { updateMyProfile } from "@/lib/api";
import s from "./OnboardingChat.module.css";

interface Props {
  getToken: () => Promise<string>;
  userName: string;
  onComplete: () => void;
}

interface Bubble {
  role: "bot" | "user";
  text: string;
}

type Step =
  | "welcome"
  | "name"
  | "field"
  | "preferences"
  | "style"
  | "tour"
  | "done";

const FIELD_OPTIONS = [
  "Werkvoorbereider", "Projectleider", "Junior adviseur", "Medior adviseur", "Senior adviseur",
  "Openbare ruimte", "Gebiedsontwikkeling", "Energie", "Circulair", "Kabels en leidingen",
];
const PREF_OPTIONS = ["Kort & bondig", "Uitgebreid & gedetailleerd", "Hangt van de vraag af"];
const STYLE_OPTIONS = ["Zakelijk & formeel", "Informeel & direct", "Technisch", "Geen voorkeur"];

const TOUR_ITEMS = [
  { icon: "🌐", title: "Web zoeken & Deep search", desc: "Actuele informatie ophalen via meerdere bronnen tegelijk." },
  { icon: "📁", title: "Projecten", desc: "Geef een project een eigen context en documenten zodat ik altijd de juiste achtergrond heb." },
  { icon: "🐍", title: "Code interpreter", desc: "Laat mij Python-code uitvoeren en bestanden genereren — Excel, PDF, grafieken." },
  { icon: "🤖", title: "Eigen GPTs", desc: "Maak je eigen AI-assistent met aangepaste instructies en deel hem met collega's." },
  { icon: "📚", title: "Kennisbank", desc: "Documenten uploaden die ik als bron gebruik bij jouw vragen." },
];

export default function OnboardingChat({ getToken, userName, onComplete }: Props) {
  const [bubbles, setBubbles] = useState<Bubble[]>([]);
  const [step, setStep] = useState<Step>("welcome");
  const [input, setInput] = useState("");
  const [fieldSelection, setFieldSelection] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);
  const [collected, setCollected] = useState({
    display_name: "",
    field_of_work: "",
    preferences: "",
    writing_style: "",
  });
  const bottomRef = useRef<HTMLDivElement>(null);
  const initDone = useRef(false);

  const addBot = (text: string) =>
    setBubbles((prev) => [...prev, { role: "bot", text }]);

  const addUser = (text: string) =>
    setBubbles((prev) => [...prev, { role: "user", text }]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [bubbles]);

  useEffect(() => {
    if (initDone.current) return;
    initDone.current = true;
    setTimeout(() => addBot(
      `Hoi bainder! Welkom bij **baind AI** — de interne AI-omgeving van baind.\n\n` +
      `Ik stel je een paar korte vragen zodat ik je beter kan helpen. Dit duurt minder dan een minuut.\n\n` +
      `🔒 **Privacy:** De informatie die je invult wordt opgeslagen in baind's eigen database en als context meegestuurd naar AI-providers. ` +
      `Deze gegevens worden **niet gebruikt door AI-providers** voor het trainen of verbeteren van hun modellen.`
    ), 300);
    setTimeout(() => setStep("name"), 1200);
  }, []);

  useEffect(() => {
    if (step === "name") {
      setTimeout(() => addBot("Hoe wil je dat ik je noem?"), 400);
    } else if (step === "field") {
      setTimeout(() => addBot("Wat is je vakgebied of rol bij baind?"), 400);
    } else if (step === "preferences") {
      setTimeout(() => addBot("Hoe wil je dat ik antwoord geef?"), 400);
    } else if (step === "style") {
      setTimeout(() => addBot("Wat voor schrijfstijl past bij jou?"), 400);
    } else if (step === "tour") {
      setTimeout(() => addBot("__TOUR__"), 400);
    }
  }, [step]);

  const handleName = () => {
    const name = input.trim();
    if (!name) return;
    addUser(name);
    setCollected((c) => ({ ...c, display_name: name }));
    setInput("");
    setStep("field");
  };

  const toggleField = (opt: string) =>
    setFieldSelection((prev) =>
      prev.includes(opt) ? prev.filter((o) => o !== opt) : [...prev, opt]
    );

  const confirmField = () => {
    if (fieldSelection.length === 0) return;
    const value = fieldSelection.join(", ");
    addUser(value);
    setCollected((c) => ({ ...c, field_of_work: value }));
    setFieldSelection([]);
    setStep("preferences");
  };

  const handleOption = (value: string, next: Step, key: keyof typeof collected) => {
    addUser(value);
    setCollected((c) => ({ ...c, [key]: value }));
    setStep(next);
  };

  const handleFinish = async () => {
    setSaving(true);
    try {
      const token = await getToken();
      await updateMyProfile(token, {
        display_name: collected.display_name || undefined,
        field_of_work: collected.field_of_work || undefined,
        preferences: collected.preferences || undefined,
        writing_style: collected.writing_style || undefined,
      });
    } catch {
      // opslaan mislukt — niet kritiek, gebruiker kan later profiel bijwerken
    } finally {
      setSaving(false);
      onComplete();
    }
  };

  return (
    <div className={s.container}>
      <div className={s.list}>
        {bubbles.map((b, i) => (
          <div key={i} className={`${s.row} ${b.role === "user" ? s.rowUser : s.rowBot}`}>
            {b.text === "__TOUR__" ? (
              <div className={s.tourCard}>
                <div className={s.tourTitle}>Dit kun je met baind AI</div>
                {TOUR_ITEMS.map((item) => (
                  <div key={item.title} className={s.tourItem}>
                    <span className={s.tourIcon}>{item.icon}</span>
                    <div>
                      <div className={s.tourItemTitle}>{item.title}</div>
                      <div className={s.tourItemDesc}>{item.desc}</div>
                    </div>
                  </div>
                ))}
                <button className={s.startBtn} onClick={handleFinish} disabled={saving}>
                  {saving ? "Opslaan..." : "Aan de slag →"}
                </button>
              </div>
            ) : (
              <div className={`${s.bubble} ${b.role === "user" ? s.bubbleUser : s.bubbleBot}`}>
                {b.text.split("\n").map((line, li) => (
                  <span key={li}>
                    {line.split(/\*\*(.+?)\*\*/g).map((part, pi) =>
                      pi % 2 === 1 ? <strong key={pi}>{part}</strong> : part
                    )}
                    {li < b.text.split("\n").length - 1 && <br />}
                  </span>
                ))}
              </div>
            )}
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      <div className={s.inputArea}>
        {step === "name" && (
          <div className={s.textRow}>
            <input
              className={s.textInput}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleName()}
              placeholder="Jouw naam..."
              autoFocus
            />
            <button className={s.sendBtn} onClick={handleName} disabled={!input.trim()}>
              →
            </button>
          </div>
        )}

        {step === "field" && (
          <div className={s.multiSelect}>
            <div className={s.options}>
              {FIELD_OPTIONS.map((opt) => (
                <button
                  key={opt}
                  className={`${s.optBtn} ${fieldSelection.includes(opt) ? s.optBtnActive : ""}`}
                  onClick={() => toggleField(opt)}
                >
                  {fieldSelection.includes(opt) ? "✓ " : ""}{opt}
                </button>
              ))}
            </div>
            <button
              className={s.confirmBtn}
              onClick={confirmField}
              disabled={fieldSelection.length === 0}
            >
              Bevestigen ({fieldSelection.length} geselecteerd)
            </button>
          </div>
        )}

        {step === "preferences" && (
          <div className={s.options}>
            {PREF_OPTIONS.map((opt) => (
              <button key={opt} className={s.optBtn} onClick={() => handleOption(opt, "style", "preferences")}>
                {opt}
              </button>
            ))}
          </div>
        )}

        {step === "style" && (
          <div className={s.options}>
            {STYLE_OPTIONS.map((opt) => (
              <button key={opt} className={s.optBtn} onClick={() => handleOption(opt, "tour", "writing_style")}>
                {opt}
              </button>
            ))}
          </div>
        )}

        {(step === "welcome" || step === "tour" || step === "done") && (
          <div className={s.skipRow}>
            <button className={s.skipBtn} onClick={handleFinish} disabled={saving}>
              {saving ? "Opslaan..." : "Overslaan en direct beginnen"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
