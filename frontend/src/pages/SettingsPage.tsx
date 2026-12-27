import { useEffect, useState } from 'react';
import { api, getStoredUser } from '../api';
import type { BrandSettings } from '../types';

const LANGS: Array<[string, string]> = [['en', 'English'], ['hi', 'Hindi'], ['hinglish', 'Hinglish'], ['ta', 'Tamil']];
const SLOTS = ['morning', 'afternoon', 'evening'];
const card = 'rounded-xl border border-slate-200 bg-white p-4 space-y-3';
const input = 'w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-50';

export function SettingsPage() {
  const isAdmin = getStoredUser()?.role === 'admin';
  const [brands, setBrands] = useState<string[]>([]);
  const [brand, setBrand] = useState('');
  const [form, setForm] = useState<BrandSettings | null>(null);
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const [saving, setSaving] = useState(false);
  const fail = (e: Error) => setNotice({ ok: false, text: e.message });

  useEffect(() => {
    api.brands().then((list) => { setBrands(list); setBrand(list[0] || ''); }).catch(fail);
  }, []);

  useEffect(() => {
    if (!brand) return;
    setForm(null);
    setNotice(null);
    api.brandSettings(brand).then(setForm).catch(fail);
  }, [brand]);

  const set = (patch: Partial<BrandSettings>) => form && setForm({ ...form, ...patch });
  const toggle = (list: string[], value: string) =>
    list.includes(value) ? list.filter((v) => v !== value) : [...list, value];

  async function save() {
    if (!form) return;
    setSaving(true);
    try {
      setForm(await api.saveBrandSettings(brand, form));
      setNotice({ ok: true, text: 'Saved. New conversations use these settings.' });
    } catch (e) {
      fail(e as Error);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="max-w-3xl space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Brand settings</h1>
        <p className="text-sm text-slate-500">
          {isAdmin ? 'Choose how the agent talks and what it may offer for each brand.' : 'View only. The Ops Head can change these.'}
        </p>
      </div>
      <select aria-label="Brand" value={brand} onChange={(e) => setBrand(e.target.value)} className={input}>
        {brands.map((b) => <option key={b}>{b}</option>)}
      </select>
      {notice && (
        <p role="status" className={`rounded-lg p-3 text-sm ${notice.ok ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'}`}>
          {notice.text}
        </p>
      )}
      {!form ? (
        <p className="text-sm text-slate-500">{brands.length ? 'Loading...' : 'No brands yet.'}</p>
      ) : (
        <fieldset disabled={!isAdmin} className="space-y-4">
          <div className={card}>
            <h2 className="text-sm font-semibold">Languages</h2>
            <div className="flex flex-wrap gap-4 text-sm">
              {LANGS.map(([code, name]) => (
                <label key={code} className="flex items-center gap-2">
                  <input type="checkbox" checked={form.languages.includes(code)}
                    onChange={() => set({ languages: toggle(form.languages, code) })} />
                  {name}
                </label>
              ))}
            </div>
            <label className="block text-xs text-slate-600">
              Default language
              <select className={input} value={form.default_language} onChange={(e) => set({ default_language: e.target.value })}>
                {LANGS.filter(([c]) => form.languages.includes(c)).map(([c, n]) => <option key={c} value={c}>{n}</option>)}
              </select>
            </label>
          </div>
          <div className={card}>
            <h2 className="text-sm font-semibold">Delivery policy</h2>
            <div className="flex flex-wrap gap-4 text-sm">
              {SLOTS.map((s) => (
                <label key={s} className="flex items-center gap-2 capitalize">
                  <input type="checkbox" checked={form.slots.includes(s)} onChange={() => set({ slots: toggle(form.slots, s) })} />
                  {s}
                </label>
              ))}
            </div>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={form.allow_prepaid} onChange={(e) => set({ allow_prepaid: e.target.checked })} />
              Offer COD to prepaid
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={form.allow_address_change} onChange={(e) => set({ allow_address_change: e.target.checked })} />
              Allow address correction
            </label>
          </div>
          <div className={card}>
            <h2 className="text-sm font-semibold">Reminder and escalation</h2>
            <label className="block text-xs text-slate-600">
              Send the one reminder after (minutes, 5 to 1440)
              <input type="number" min={5} max={1440} className={input} value={form.reminder_after_minutes}
                onChange={(e) => set({ reminder_after_minutes: Number(e.target.value) })} />
            </label>
            <label className="block text-xs text-slate-600">
              Unclear replies before handing to the desk (1 to 5)
              <input type="number" min={1} max={5} className={input} value={form.max_unclear_before_ops}
                onChange={(e) => set({ max_unclear_before_ops: Number(e.target.value) })} />
            </label>
          </div>
          <div className={card}>
            <h2 className="text-sm font-semibold">Opening message and tone</h2>
            <p className="text-xs text-slate-500">
              Leave blank to use the standard message. You may use {'{name}'}, {'{brand}'}, {'{awb}'} and {'{cod_amount}'}.
              Discounts, refunds and offers are rejected.
            </p>
            {LANGS.filter(([c]) => form.languages.includes(c)).map(([code, name]) => (
              <label key={code} className="block text-xs text-slate-600">
                {name}
                <textarea rows={2} maxLength={500} className={input} value={form.greetings[code] || ''}
                  onChange={(e) => set({ greetings: { ...form.greetings, [code]: e.target.value } })} />
              </label>
            ))}
          </div>
          {isAdmin && (
            <button type="button" onClick={() => void save()} disabled={saving}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60">
              {saving ? 'Saving...' : 'Save settings'}
            </button>
          )}
        </fieldset>
      )}
    </div>
  );
}
