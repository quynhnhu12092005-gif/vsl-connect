import { useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';

export type SearchSuggestion = { id: string | number; label: string; detail?: string };

function normalizeSearch(value: string) {
  return value.toLocaleLowerCase('vi-VN').normalize('NFD').replace(/\p{M}/gu, '').replace(/đ/g, 'd').trim();
}

export function collectSuggestions<T extends { id: number }>(
  query: string,
  available: readonly T[],
  remote: readonly T[],
  searchText: (item: T) => string,
) {
  const normalized = normalizeSearch(query);
  if (!normalized) return [];
  const matches = available.filter(item => normalizeSearch(searchText(item)).includes(normalized));
  return [...new Map([...matches, ...remote].map(item => [item.id, item])).values()].slice(0, 6);
}

type Props = {
  value: string;
  onChange: (value: string) => void;
  onSelect: (suggestion: SearchSuggestion) => void;
  suggestions: SearchSuggestion[];
  label: string;
  placeholder: string;
  className: string;
  inputClassName: string;
  leading?: ReactNode;
  trailing?: ReactNode;
};

export function SearchAutocomplete({
  value, onChange, onSelect, suggestions, label, placeholder,
  className, inputClassName, leading, trailing,
}: Props) {
  const listId = useId();
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const activeOption = useRef<HTMLLIElement>(null);
  const expanded = open && suggestions.length > 0;
  const active = expanded ? suggestions[activeIndex] : undefined;

  useEffect(() => {
    activeOption.current?.scrollIntoView({ block: 'nearest' });
  }, [activeIndex]);

  function close() {
    setOpen(false);
    setActiveIndex(-1);
  }

  function select(suggestion: SearchSuggestion) {
    close();
    onSelect(suggestion);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.nativeEvent.isComposing) return;
    if (event.key === 'Escape' && expanded) {
      event.preventDefault();
      close();
    } else if (event.key === 'Enter') {
      if (active) {
        event.preventDefault();
        select(active);
      } else {
        close();
      }
    } else if (suggestions.length && (event.key === 'ArrowDown' || event.key === 'ArrowUp')) {
      event.preventDefault();
      setOpen(true);
      const lastIndex = suggestions.length - 1;
      if (event.key === 'ArrowDown') {
        setActiveIndex(expanded && activeIndex < lastIndex ? activeIndex + 1 : 0);
      } else {
        setActiveIndex(expanded && activeIndex > 0 ? activeIndex - 1 : lastIndex);
      }
    }
  }

  return (
    <div className={`relative ${className}`}>
      {leading}
      <input
        role="combobox"
        aria-label={label}
        aria-autocomplete="list"
        aria-expanded={expanded}
        aria-controls={expanded ? listId : undefined}
        aria-activedescendant={active ? `${listId}-${active.id}` : undefined}
        autoComplete="off"
        maxLength={200}
        value={value}
        placeholder={placeholder}
        className={inputClassName}
        onFocus={() => setOpen(true)}
        onBlur={close}
        onKeyDown={handleKeyDown}
        onChange={(event) => {
          setOpen(true);
          setActiveIndex(-1);
          onChange(event.target.value);
        }}
      />
      {trailing}
      {expanded && (
        <ul id={listId} role="listbox" aria-label={label}
          className="absolute inset-x-0 top-full z-30 mt-2 max-h-64 overflow-y-auto rounded-xl bg-surface-container-lowest p-1.5 text-on-surface shadow-modal ring-1 ring-outline-variant">
          {suggestions.map((suggestion, index) => (
            <li
              key={suggestion.id}
              ref={index === activeIndex ? activeOption : undefined}
              id={`${listId}-${suggestion.id}`}
              role="option"
              aria-selected={index === activeIndex}
              className={`flex min-h-11 cursor-pointer flex-col justify-center rounded-lg px-3 py-2 ${index === activeIndex ? 'bg-secondary-container text-on-secondary-container' : 'hover:bg-surface-container-low'}`}
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => select(suggestion)}
            >
              <span className="break-words text-label-md">{suggestion.label}</span>
              {suggestion.detail && <span className="break-words text-body-sm text-on-surface-variant">{suggestion.detail}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
