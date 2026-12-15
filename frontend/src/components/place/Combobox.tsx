import { ChevronDownIcon, XIcon } from "lucide-react";
import { useMemo, useRef, useState } from "react";

import { filterOptions, type PlaceOption } from "../../lib/places";
import { Icon } from "../ds";

export type ComboboxProps = {
  id: string;
  label: string;
  options: readonly PlaceOption[];
  /** the chosen option's value; "" is the first (reset) option */
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  /** shown under the box while it is disabled, and linked with aria-describedby */
  hint?: string;
  placeholder?: string;
};

/**
 * Editable combobox with list autocomplete (WAI-ARIA APG "combobox-autocomplete-list"): DOM focus
 * stays in the text box and `aria-activedescendant` points at the highlighted option. Down/Up open
 * the list and move (wrapping), Enter picks, Escape closes then restores the chosen name, Alt+Down
 * opens without moving. Typing filters; a clear button resets to the first option.
 */
export function Combobox({ id, label, options, value, onChange, disabled = false, hint, placeholder }: ComboboxProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const listId = `${id}-list`;
  const hintId = `${id}-hint`;
  const chosen = options.find((o) => o.value === value) ?? options[0];
  const chosenLabel = chosen?.label ?? "";
  // while typing the box shows the typed text; otherwise always the chosen option (map click, Back)
  const [typed, setText] = useState("");
  const [editing, setEditing] = useState(false);
  const text = editing ? typed : chosenLabel;
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);

  const shown = useMemo(() => (editing ? filterOptions(options, text) : [...options]), [editing, options, text]);
  const optionId = (i: number) => `${id}-opt-${String(i)}`;

  const close = () => {
    setOpen(false);
    setActive(-1);
  };
  const pick = (o: PlaceOption) => {
    setEditing(false);
    setText(o.label);
    close();
    if (o.value !== value) onChange(o.value);
  };
  const revert = () => {
    setEditing(false);
    setText(chosenLabel);
    close();
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    const n = shown.length;
    switch (e.key) {
      case "ArrowDown":
        e.preventDefault();
        if (!open) setOpen(true);
        if (e.altKey) return;
        if (n > 0) setActive((a) => (a + 1) % n);
        return;
      case "ArrowUp":
        e.preventDefault();
        if (!open) setOpen(true);
        if (n > 0) setActive((a) => (a <= 0 ? n - 1 : a - 1));
        return;
      case "Enter": {
        if (!open && !editing) return;
        e.preventDefault();
        const exact = shown.find((o) => o.label.toLowerCase() === text.trim().toLowerCase());
        const target = active >= 0 ? shown[active] : (exact ?? (editing && n === 1 ? shown[0] : undefined));
        if (target) pick(target);
        else close();
        return;
      }
      case "Escape":
        if (open) {
          e.preventDefault();
          close();
        } else if (editing || text !== chosenLabel) {
          e.preventDefault();
          revert();
        }
        return;
      case "Home":
      case "End":
      case "ArrowLeft":
      case "ArrowRight":
        setActive(-1);
        return;
      default:
    }
  };

  const describedBy = disabled && hint ? hintId : undefined;
  const canClear = !disabled && value !== "" && options[0]?.value === "";

  return (
    <div className="combo" data-open={open || undefined}>
      <label htmlFor={id} className="combo__label">
        {label}
      </label>
      <div className="combo__box">
        <input
          ref={inputRef}
          id={id}
          type="text"
          role="combobox"
          className="combo__input"
          aria-autocomplete="list"
          aria-expanded={open}
          aria-controls={listId}
          aria-activedescendant={open && active >= 0 ? optionId(active) : undefined}
          aria-describedby={describedBy}
          autoComplete="off"
          spellCheck={false}
          disabled={disabled}
          placeholder={placeholder}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setEditing(true);
            setOpen(true);
            setActive(-1);
          }}
          onFocus={(e) => {
            e.target.select();
          }}
          onClick={() => {
            if (!open) setOpen(true);
          }}
          onBlur={revert}
          onKeyDown={onKeyDown}
        />
        {canClear ? (
          <button
            type="button"
            className="combo__clear"
            aria-label={`Clear ${label}`}
            onMouseDown={(e) => {
              e.preventDefault(); // keep focus in the box
            }}
            onClick={() => {
              const first = options[0];
              if (first) pick(first);
              inputRef.current?.focus();
            }}
          >
            <Icon icon={XIcon} />
          </button>
        ) : null}
        <button
          type="button"
          className="combo__toggle"
          tabIndex={-1}
          aria-label={`Show ${label} options`}
          aria-controls={listId}
          aria-expanded={open}
          disabled={disabled}
          onMouseDown={(e) => {
            e.preventDefault();
          }}
          onClick={() => {
            if (open) close();
            else setOpen(true);
            inputRef.current?.focus();
          }}
        >
          <Icon icon={ChevronDownIcon} />
        </button>
      </div>
      {open ? (
        <ul id={listId} role="listbox" aria-label={label} className="combo__list">
          {shown.map((o, i) => (
            <li
              key={o.value || "reset"}
              id={optionId(i)}
              role="option"
              aria-selected={i === active}
              data-chosen={o.value === value || undefined}
              className="combo__option"
              onMouseDown={(e) => {
                e.preventDefault(); // pick before the box blurs
              }}
              onClick={() => {
                pick(o);
              }}
            >
              <span className="combo__option-label">{o.label}</span>
              {o.detail ? <span className="combo__option-detail">{o.detail}</span> : null}
            </li>
          ))}
          {shown.length === 0 ? <li className="combo__empty">No matches</li> : null}
        </ul>
      ) : null}
      <span role="status" className="visually-hidden">
        {open && editing ? (shown.length === 1 ? "1 result" : `${String(shown.length)} results`) : ""}
      </span>
      {disabled && hint ? (
        <p id={hintId} className="combo__hint muted">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
