import { useState } from "react";
import toast from "react-hot-toast";
import { generateQuiz, regenerateQuiz, submitQuiz } from "../api/quizApi";
import type { QuizQuestion, QuizSubmitResponse, QuizSubmitRequest, SessionMode } from "../types";

interface Props {
  sessionId: string;
  mode?: SessionMode;
  generateFn?: (sessionId: string, numQuestions?: number, mode?: SessionMode) => Promise<QuizQuestion[]>;
  submitFn?: (payload: QuizSubmitRequest) => Promise<QuizSubmitResponse>;
}

type Phase = "idle" | "loading" | "active" | "submitting" | "results" | "error";

export default function QuizPanel({ sessionId, mode = "classic", generateFn, submitFn }: Props) {
  const doGenerate = generateFn ?? generateQuiz;
  const doSubmit = submitFn ?? submitQuiz;
  const [phase, setPhase] = useState<Phase>("idle");
  const [questions, setQuestions] = useState<QuizQuestion[]>([]);
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [results, setResults] = useState<QuizSubmitResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState("");
  const [attemptId, setAttemptId] = useState<string | null>(null);
  const [isRegenerating, setIsRegenerating] = useState(false);

  async function startQuiz() {
    setPhase("loading");
    setAnswers({});
    setResults(null);
    try {
      const fetchedQuestions = await doGenerate(sessionId, undefined, mode);
      setQuestions(fetchedQuestions);
      setPhase("active");
    } catch {
      setErrorMsg("Could not generate quiz. Make sure this session has been processed by the AI.");
      setPhase("error");
    }
  }

  async function handleSubmitQuiz() {
    if (Object.keys(answers).length < questions.length) {
      toast.error("Please answer all questions before submitting.");
      return;
    }
    setPhase("submitting");
    try {
      const payload = {
        session_id: sessionId,
        mode,
        answers: questions.map((q, i) => ({
          question: q.question,
          user_answer: answers[i],
          correct_answer: q.correct_answer,
        })),
        questions,
      };
      const data = await doSubmit(payload);
      setResults(data);
      setPhase("results");
      if (data.attempt_id) {
        setAttemptId(data.attempt_id);
      }
    } catch {
      setErrorMsg("Failed to submit quiz. Please try again.");
      setPhase("error");
    }
  }

  async function handleRegenerate(strategy: 'fresh' | 'adaptive') {
    setIsRegenerating(true);
    try {
      const regeneratedQuestions = await regenerateQuiz(
        sessionId,
        { mode: strategy, session_mode: mode, attempt_id: attemptId ?? undefined },
        10
      );
      setQuestions(regeneratedQuestions);
      setAnswers({});
      setResults(null);
      setAttemptId(null);
      setPhase("active");
    } catch {
      toast.error('Could not generate new quiz');
    } finally {
      setIsRegenerating(false);
    }
  }

  // ── Idle ───────────────────────────────────────────────────────
  if (phase === "idle") {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-4 px-6 text-center">
        <div className="w-14 h-14 rounded-2xl bg-indigo-600/20 flex items-center justify-center">
          <svg className="w-7 h-7 text-indigo-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
              d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
          </svg>
        </div>
        <div>
          <h2 className="text-white font-semibold mb-1">Knowledge Check</h2>
          <p className="text-gray-400 text-sm">
            Test your understanding of this session with an AI-generated quiz.
          </p>
        </div>
        <button
          onClick={startQuiz}
          className="px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500
            text-white text-sm font-medium transition-colors"
        >
          Start Quiz
        </button>
      </div>
    );
  }

  // ── Loading ────────────────────────────────────────────────────
  if (phase === "loading") {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-3 text-gray-400">
        <svg className="animate-spin h-6 w-6 text-indigo-500" viewBox="0 0 24 24" fill="none">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
        </svg>
        <p className="text-sm">Generating quiz…</p>
      </div>
    );
  }

  // ── Error ──────────────────────────────────────────────────────
  if (phase === "error") {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-4 px-6 text-center">
        <p className="text-red-400 text-sm">{errorMsg}</p>
        <button
          onClick={() => setPhase("idle")}
          className="px-4 py-2 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-300 text-sm transition-colors"
        >
          Try Again
        </button>
      </div>
    );
  }

  // ── Results ────────────────────────────────────────────────────
  if (phase === "results" && results) {
    const pct = Math.round(results.percentage);
    const passed = pct >= 70;
    return (
      <div className="flex flex-col h-full overflow-hidden">
        {/* Score summary header */}
        <div className="flex-shrink-0 px-4 py-4 border-b border-gray-800 flex items-center gap-4">
          <div className={`w-14 h-14 rounded-full flex-shrink-0 flex items-center justify-center text-lg font-bold
            ${passed ? "bg-green-500/20 text-green-400" : "bg-red-500/20 text-red-400"}`}>
            {pct}%
          </div>
          <div className="min-w-0">
            <h2 className="text-white font-semibold">
              {passed ? "Well done!" : "Keep studying"}
            </h2>
            <p className="text-gray-400 text-sm mt-0.5">
              {results.score} / {results.total} correct
            </p>
          </div>
          <button
            onClick={() => setPhase("idle")}
            className="ml-auto flex-shrink-0 px-3 py-1.5 rounded-lg bg-gray-800
              hover:bg-gray-700 text-gray-300 text-xs transition-colors"
          >
            Retake
          </button>
        </div>

        {/* Regenerate buttons */}
        <div className="flex-shrink-0 flex gap-2 px-4 py-3 border-b border-gray-800">
          <button
            onClick={() => handleRegenerate('fresh')}
            disabled={isRegenerating}
            className="flex-1 px-3 py-2 bg-gray-700 hover:bg-gray-600 disabled:opacity-40 rounded-lg text-xs text-white transition-colors"
          >
            New Quiz (Same Topic)
          </button>
          {attemptId && (
            <button
              onClick={() => handleRegenerate('adaptive')}
              disabled={isRegenerating}
              className="flex-1 px-3 py-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 rounded-lg text-xs text-white transition-colors"
            >
              Focus on Weak Areas
            </button>
          )}
        </div>

        {/* Per-question breakdown */}
        <div className="flex-1 overflow-y-auto px-4 py-4 space-y-5">
          {questions.map((q, qi) => {
            const userAns = answers[qi];
            const correct = q.correct_answer;
            const isCorrect = userAns === correct;
            return (
              <div key={qi} className="space-y-2">
                <p className="text-sm text-white font-medium">
                  <span className={`mr-1.5 font-semibold ${isCorrect ? "text-green-400" : "text-red-400"}`}>
                    {qi + 1}.
                  </span>
                  {q.question}
                </p>
                <div className="space-y-1.5">
                  {q.options.map((opt, oi) => {
                    const isUserChoice = oi === userAns;
                    const isCorrectAnswer = oi === correct;
                    let className = "w-full text-left px-3 py-2 rounded-lg text-sm border ";
                    if (isCorrectAnswer) {
                      className += "bg-green-500/15 border-green-500/50 text-green-300";
                    } else if (isUserChoice && !isCorrect) {
                      className += "bg-red-500/15 border-red-500/50 text-red-300";
                    } else {
                      className += "bg-gray-800/50 border-gray-700 text-gray-500";
                    }
                    return (
                      <div key={oi} className={className}>
                        <span className="mr-2 opacity-60">{String.fromCharCode(65 + oi)}.</span>
                        {opt}
                        {isCorrectAnswer && (
                          <span className="ml-2 text-xs text-green-400 font-medium">✓ correct</span>
                        )}
                        {isUserChoice && !isCorrect && (
                          <span className="ml-2 text-xs text-red-400 font-medium">✗ your answer</span>
                        )}
                      </div>
                    );
                  })}
                </div>
                {q.explanation && (
                  <p className="text-xs text-gray-400 bg-gray-800/60 rounded-lg px-3 py-2 leading-relaxed">
                    <span className="text-indigo-400 font-medium">Explanation: </span>
                    {q.explanation}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  // ── Active quiz ────────────────────────────────────────────────
  return (
    <div className="flex flex-col h-full overflow-hidden">
      {/* Quiz header */}
      <div className="flex-shrink-0 px-4 py-3 border-b border-gray-800 flex items-center justify-between">
        <span className="text-sm font-medium text-white">
          Quiz — {Object.keys(answers).length}/{questions.length} answered
        </span>
        <button
          onClick={handleSubmitQuiz}
          disabled={phase === "submitting"}
          className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500
            disabled:opacity-50 text-white text-xs font-medium transition-colors"
        >
          {phase === "submitting" ? "Submitting…" : "Submit"}
        </button>
      </div>

      {/* Questions */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-6">
        {questions.map((q, qi) => (
          <div key={qi} className="space-y-2">
            <p className="text-sm text-white font-medium">
              <span className="text-indigo-400 mr-1">{qi + 1}.</span>
              {q.question}
            </p>
            <div className="space-y-1.5">
              {q.options.map((opt, oi) => (
                <button
                  key={oi}
                  onClick={() => setAnswers((prev) => ({ ...prev, [qi]: oi }))}
                  className={`w-full text-left px-3 py-2 rounded-lg text-sm border transition-colors
                    ${answers[qi] === oi
                      ? "bg-indigo-600/20 border-indigo-500 text-white"
                      : "bg-gray-800 border-gray-700 text-gray-300 hover:border-gray-500"
                    }`}
                >
                  <span className="text-gray-500 mr-2">
                    {String.fromCharCode(65 + oi)}.
                  </span>
                  {opt}
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
