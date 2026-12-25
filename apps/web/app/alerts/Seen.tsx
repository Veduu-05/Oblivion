"use client";
import { useEffect } from "react";
import { markRead } from "@/components/Bell";

/** Marks what this page shows as read once it is on screen. */
export function Seen({ upTo }: { upTo: string }) {
  useEffect(() => { void markRead({ up_to: upTo }); }, [upTo]);
  return null;
}
