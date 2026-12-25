"use client";
import { useEffect, useState } from "react";

/** A moment in the reader's own time zone, which only the browser knows. */
export function When({ at }: { at: string }) {
  const [text, setText] = useState("");
  useEffect(() => {
    const date = new Date(at);
    const today = date.toDateString() === new Date().toDateString();
    const time = date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
    setText(today ? `today, ${time}` : `${date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })}, ${time}`);
  }, [at]);
  return <time dateTime={at}>{text}</time>;
}
