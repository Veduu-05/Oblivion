type Props = { label: string; name: string; hint?: string; options?: readonly string[]; long?: boolean } &
  Pick<React.InputHTMLAttributes<HTMLInputElement>, "required" | "minLength" | "maxLength" | "autoComplete" | "defaultValue" | "type"> &
  { onBlur?: React.FocusEventHandler<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement> };

export function Field({ label, name, hint, options, long, ...rest }: Props) {
  const shared = { name, className: "field mt-1", "aria-describedby": hint ? `${name}-hint` : undefined, ...rest };
  return (
    <label className="block">
      {label}{!rest.required && <span className="text-ash"> (optional)</span>}
      {options ? (
        <select {...shared}>{options.map((o) => <option key={o}>{o}</option>)}</select>
      ) : long ? <textarea rows={4} {...shared} /> : <input {...shared} />}
      {hint && <span id={`${name}-hint`} className="mt-1 block text-ash">{hint}</span>}
    </label>
  );
}

/** Text values of a submitted form, trimmed except for passwords. */
export const formValues = (form: HTMLFormElement) =>
  Object.fromEntries([...new FormData(form)].map(([k, v]) => [k, k === "password" ? String(v) : String(v).trim()]));

export const splitList = (text: string) => [...new Set(text.split(",").map((s) => s.trim()).filter(Boolean))];
