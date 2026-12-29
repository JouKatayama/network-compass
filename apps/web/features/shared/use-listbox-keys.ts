"use client";

import type { KeyboardEvent } from "react";
import { useState } from "react";

/**
 * Keyboard choice in a text box with a list of suggestions under it (FR-NET-10.4, 12.4):
 * ArrowDown and ArrowUp move through the list, Enter picks the one marked, Escape closes it.
 * The box keeps the focus; the marked option is named by aria-activedescendant.
 */
export function useListboxKeys({
  count,
  idPrefix,
  onClose,
  onOpen,
  onPick,
  open,
}: {
  count: number;
  idPrefix: string;
  onClose: () => void;
  onOpen: () => void;
  onPick: (index: number) => void;
  open: boolean;
}) {
  const [active, setActive] = useState(-1);
  const marked = open && active >= 0 && active < count ? active : -1;

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (!open) onOpen();
      if (count === 0) return;
      const step = event.key === "ArrowDown" ? 1 : -1;
      setActive((marked + step + count) % count);
    } else if (event.key === "Enter" && marked >= 0) {
      event.preventDefault();
      onPick(marked);
      setActive(-1);
    } else if (event.key === "Escape" && open) {
      event.preventDefault();
      onClose();
      setActive(-1);
    }
  };

  return {
    /** Spread on the text box. */
    inputProps: {
      "aria-activedescendant":
        marked >= 0 ? `${idPrefix}-${marked}` : undefined,
      "aria-autocomplete": "list" as const,
      "aria-controls": `${idPrefix}-list`,
      "aria-expanded": open && count > 0,
      onKeyDown,
      role: "combobox" as const,
    },
    listId: `${idPrefix}-list`,
    /** Whether the option at this index is the marked one (its aria-selected). */
    isMarked: (index: number) => index === marked,
    optionId: (index: number) => `${idPrefix}-${index}`,
    reset: () => setActive(-1),
  };
}
