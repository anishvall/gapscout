"use client";

import { FormEvent, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { API_URL } from "@/lib/api";

export default function PublicSurveyPage() {
  const params = useParams<{ id: string }>();
  const [survey, setSurvey] = useState<any>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [consent, setConsent] = useState(false);
  const [commercial, setCommercial] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    fetch(`${API_URL}/api/public/surveys/${params.id}`)
      .then(async (res) => {
        if (!res.ok) throw new Error("Survey not found");
        setSurvey(await res.json());
      })
      .catch((err) => setError(err.message));
  }, [params.id]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    const res = await fetch(`${API_URL}/api/public/surveys/${params.id}/responses`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        answers,
        text: Object.values(answers).join(" "),
        consent_to_analyze: consent,
        commercial_rights: commercial,
        city: survey?.city ?? null,
        postal_code: survey?.postal_code ?? null,
        lat: typeof survey?.lat === "number" && Number.isFinite(survey.lat) ? survey.lat : null,
        lng: typeof survey?.lng === "number" && Number.isFinite(survey.lng) ? survey.lng : null,
      }),
    });
    if (!res.ok) {
      setError("Submission failed");
      return;
    }
    setMessage("Response stored. Thank you.");
  }

  if (!survey) return <div className="p-8">{error || "Loading survey…"}</div>;

  return (
    <div className="mx-auto max-w-2xl space-y-6 p-8">
      <h1 className="text-2xl font-semibold">{survey.title}</h1>
      <p className="text-sm text-[var(--muted)]">{survey.disclosure}</p>
      <p className="text-sm">Distribution is manual and founder-controlled. This page does not send email or SMS.</p>
      <form onSubmit={onSubmit} className="card space-y-4 p-5">
        {(survey.questions || []).map((question: any) => (
          <label key={question.id} className="block text-sm">
            {question.prompt}
            <textarea
              className="mt-1 min-h-20 w-full rounded border border-[var(--border)] bg-transparent px-3 py-2"
              value={answers[question.id] || ""}
              onChange={(e) => setAnswers({ ...answers, [question.id]: e.target.value })}
            />
          </label>
        ))}
        <label className="flex gap-2 text-sm"><input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} /> I consent to analysis of this response.</label>
        <label className="flex gap-2 text-sm"><input type="checkbox" checked={commercial} onChange={(e) => setCommercial(e.target.checked)} /> I understand responses may be used for commercial demand analysis.</label>
        <button className="rounded-lg bg-indigo-600 px-4 py-2 text-white">Submit response</button>
      </form>
      {message && <p className="text-sm">{message}</p>}
      {error && <p className="text-sm text-red-500">{error}</p>}
    </div>
  );
}
