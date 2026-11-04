"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";

/** Says who runs this copy. Shows nothing on a copy without a contact, such as your own. */
export function OperatorNote({ className }: { className?: string }) {
  const [contact, setContact] = useState("");

  useEffect(() => {
    api<{ operator_contact: string }>("/meta")
      .then((m) => setContact(m.operator_contact))
      .catch(() => undefined);
  }, []);

  if (!contact) return null;
  return (
    <p className={className}>
      This copy is run by {contact}. It&apos;s free, offered as is, and may stop at any time, so keep your own copy of
      anything important. You can export your data from Settings.
    </p>
  );
}
