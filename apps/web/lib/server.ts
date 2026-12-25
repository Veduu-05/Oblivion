import { cookies, headers } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { cache } from "react";
import type { User } from "./api";

async function request(path: string) {
  // Render's network sets this header, and the API limits searches by it.
  const address = (await headers()).get("cf-connecting-ip");
  return fetch(`${process.env.API_URL ?? "http://localhost:8000"}/api/v1${path}`, {
    headers: { cookie: (await cookies()).toString(), ...(address && { "cf-connecting-ip": address }) }, cache: "no-store", signal: AbortSignal.timeout(10_000),
  });
}

/** Read from the API as the current visitor while rendering a page. */
export async function load<T>(path: string): Promise<T> {
  const response = await request(path);
  if (response.status === 404) notFound();
  if (response.status === 401) redirect("/sign-in");
  if (!response.ok) throw new Error(`API answered ${response.status} for ${path}`);
  return response.json();
}

/** The signed-in user, or null. Also null when the API is down, so public pages still render. */
export const getUser = cache(async (): Promise<User | null> => {
  if (!(await cookies()).has("session")) return null;
  const response = await request("/users/me").catch(() => null);
  return response?.ok ? response.json() : null;
});
