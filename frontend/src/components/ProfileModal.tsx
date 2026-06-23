"use client";

import { FormEvent, useEffect, useState } from "react";
import { getMyProfile, updateMyProfile } from "@/lib/api";
import type { UserProfile } from "@/types/chat";
import s from "./ProfileModal.module.css";

interface Props {
  getToken: () => Promise<string>;
  onClose: () => void;
}

type ProfileForm = Pick<
  UserProfile,
  "display_name" | "field_of_work" | "hobbies" | "preferences" | "writing_style"
>;

const EMPTY_FORM: Record<keyof ProfileForm, string> = {
  display_name: "",
  field_of_work: "",
  hobbies: "",
  preferences: "",
  writing_style: "",
};

function toForm(profile: UserProfile): Record<keyof ProfileForm, string> {
  return {
    display_name: profile.display_name ?? "",
    field_of_work: profile.field_of_work ?? "",
    hobbies: profile.hobbies ?? "",
    preferences: profile.preferences ?? "",
    writing_style: profile.writing_style ?? "",
  };
}

function clean(value: string) {
  const trimmed = value.trim();
  return trimmed.length ? trimmed : null;
}

export default function ProfileModal({ getToken, onClose }: Props) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    setLoading(true);
    setError(null);
    getToken()
      .then((token) => getMyProfile(token))
      .then((profile) => setForm(toForm(profile)))
      .catch(() => setError("Kon profiel niet laden."))
      .finally(() => setLoading(false));
  }, []);

  const setField = (field: keyof ProfileForm, value: string) => {
    setSaved(false);
    setForm((prev) => ({ ...prev, [field]: value }));
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setSaved(false);

    try {
      const token = await getToken();
      const profile = await updateMyProfile(token, {
        display_name: clean(form.display_name),
        field_of_work: clean(form.field_of_work),
        hobbies: clean(form.hobbies),
        preferences: clean(form.preferences),
        writing_style: clean(form.writing_style),
      });
      setForm(toForm(profile));
      setSaved(true);
    } catch {
      setError("Opslaan mislukt.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className={s.overlay} onClick={onClose}>
      <form className={s.modal} onClick={(e) => e.stopPropagation()} onSubmit={handleSubmit}>
        <div className={s.header}>
          <div className={s.title}>Persoonlijk profiel</div>
          <button type="button" className={s.close} onClick={onClose}>x</button>
        </div>

        {loading ? (
          <div className={s.loading}>Laden...</div>
        ) : (
          <>
            <div className={s.body}>
              <label className={s.field}>
                <span>Naam</span>
                <input
                  value={form.display_name}
                  onChange={(e) => setField("display_name", e.target.value)}
                  placeholder="Bijv. Luuk"
                />
              </label>

              <label className={s.field}>
                <span>Vakgebied of rol</span>
                <input
                  value={form.field_of_work}
                  onChange={(e) => setField("field_of_work", e.target.value)}
                  placeholder="Bijv. recruitment, engineering, sales"
                />
              </label>

              <label className={s.field}>
                <span>Interesses</span>
                <textarea
                  value={form.hobbies}
                  onChange={(e) => setField("hobbies", e.target.value)}
                  placeholder="Hobby's, onderwerpen of terugkerende interesses"
                  rows={3}
                />
              </label>

              <label className={s.field}>
                <span>Voorkeuren</span>
                <textarea
                  value={form.preferences}
                  onChange={(e) => setField("preferences", e.target.value)}
                  placeholder="Bijv. kort en praktisch, eerst conclusie, Nederlandse toon"
                  rows={3}
                />
              </label>

              <label className={s.field}>
                <span>Schrijfstijl</span>
                <textarea
                  value={form.writing_style}
                  onChange={(e) => setField("writing_style", e.target.value)}
                  placeholder="Bijv. warm, direct, professioneel, weinig jargon"
                  rows={4}
                />
              </label>
            </div>

            {error && <div className={s.error}>{error}</div>}
            {saved && <div className={s.saved}>Profiel opgeslagen.</div>}

            <div className={s.footer}>
              <button type="button" className={s.secondary} onClick={onClose}>
                Sluiten
              </button>
              <button type="submit" className={s.primary} disabled={saving}>
                {saving ? "Opslaan..." : "Opslaan"}
              </button>
            </div>
          </>
        )}
      </form>
    </div>
  );
}
