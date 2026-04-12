import { useEffect, useState } from "react";
import { getAdminAnalytics } from "../api/analyticsApi";
import type { AdminAnalyticsResponse } from "../types";

function StatCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="bg-gray-800 rounded-2xl p-5 flex flex-col gap-2 border border-gray-700">
      <span className="text-xs text-gray-400 font-medium uppercase tracking-wide">{label}</span>
      <span className="text-2xl font-bold text-white">{value}</span>
    </div>
  );
}

export default function AdminAnalytics() {
  const [data, setData] = useState<AdminAnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getAdminAnalytics()
      .then(setData)
      .catch(() => setError("Could not load analytics. Please try again."))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center">
        <svg className="animate-spin h-8 w-8 text-indigo-500" viewBox="0 0 24 24" fill="none">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
        </svg>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="min-h-screen bg-gray-950 flex items-center justify-center px-4">
        <div className="bg-gray-900 border border-gray-800 rounded-2xl p-8 max-w-md w-full text-center">
          <p className="text-red-400 text-sm">{error ?? "No data available."}</p>
        </div>
      </div>
    );
  }

  const avgScore = data.global_average_score != null
    ? `${Math.round(data.global_average_score)}%`
    : "—";

  return (
    <div className="min-h-screen bg-gray-950 px-6 py-10">
      <div className="max-w-2xl mx-auto">
        <h1 className="text-xl font-bold text-white mb-1">Platform Analytics</h1>
        <p className="text-sm text-gray-400 mb-8">Live snapshot of learner activity</p>

        <div className="grid grid-cols-2 gap-4">
          <StatCard label="Registered Trainees" value={data.total_registered_trainees} />
          <StatCard label="Active Sessions" value={data.active_sessions} />
          <StatCard label="Quizzes Taken" value={data.total_quizzes_taken} />
          <StatCard label="Global Avg Score" value={avgScore} />
        </div>
      </div>
    </div>
  );
}
