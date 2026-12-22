"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { api, setSession, User } from "@/lib/api";

export default function RegisterPage() {
  const router = useRouter();
  const [form, setForm] = useState({ email: "", password: "", full_name: "", organization_name: "" });
  const [error, setError] = useState("");

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      const res = await api<{ access_token: string; user: User }>("/api/auth/register", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setSession(res.access_token, res.user);
      router.push("/app");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
    }
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6">
      <h1 className="text-2xl font-semibold">Create your GapScout workspace</h1>
      <p className="mt-2 text-sm text-[var(--muted)]">Each organization is isolated. Password must be at least 8 characters.</p>
      <form onSubmit={onSubmit} className="card mt-6 space-y-4 p-6">
        {[
          ["organization_name", "Organization", "text"],
          ["full_name", "Your name", "text"],
          ["email", "Email", "email"],
          ["password", "Password", "password"],
        ].map(([key, label, type]) => (
          <label key={key} className="block text-sm">{label}
            <input
              className="mt-1 w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2"
              type={type}
              required={key !== "full_name"}
              minLength={key === "password" ? 8 : undefined}
              value={(form as Record<string, string>)[key]}
              onChange={(e) => setForm({ ...form, [key]: e.target.value })}
            />
          </label>
        ))}
        {error ? <p className="text-sm text-red-500">{error}</p> : null}
        <button className="w-full rounded-lg bg-indigo-600 py-2 text-white">Create account</button>
      </form>
      <p className="mt-4 text-sm text-[var(--muted)]">Already registered? <Link href="/login" className="underline">Sign in</Link></p>
    </div>
  );
}
