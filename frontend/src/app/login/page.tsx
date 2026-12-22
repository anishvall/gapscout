"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { api, setSession, User } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      const res = await api<{ access_token: string; user: User }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setSession(res.access_token, res.user);
      router.push("/app");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    }
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6">
      <h1 className="text-2xl font-semibold">Sign in to GapScout</h1>
      <form onSubmit={onSubmit} className="card mt-6 space-y-4 p-6">
        <label className="block text-sm">Email
          <input className="mt-1 w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={email} onChange={(e) => setEmail(e.target.value)} type="email" required />
        </label>
        <label className="block text-sm">Password
          <input className="mt-1 w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={password} onChange={(e) => setPassword(e.target.value)} type="password" required />
        </label>
        {error ? <p className="text-sm text-red-500">{error}</p> : null}
        <button className="w-full rounded-lg bg-indigo-600 py-2 text-white">Sign in</button>
      </form>
      <p className="mt-4 text-sm text-[var(--muted)]">No account? <Link href="/register" className="underline">Create one</Link></p>
    </div>
  );
}
