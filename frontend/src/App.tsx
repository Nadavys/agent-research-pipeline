import { useState, useRef, useEffect, useCallback } from "react";
import Markdown from "react-markdown";

// ─── Global styles ────────────────────────────────────────────────────────────
const GLOBAL_CSS = `
  @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:ital,wght@0,400;0,500;0,600;0,700;1,400&family=Inter:wght@400;500;600&display=swap');

  :root {
    --bg:        oklch(0.16 0.012 250);
    --bg-soft:   oklch(0.19 0.012 250);
    --surface:   oklch(0.21 0.012 250);
    --surface-2: oklch(0.24 0.012 250);
    --border:    oklch(0.30 0.012 250);
    --border-2:  oklch(0.36 0.012 250);
    --ink:       oklch(0.94 0.006 250);
    --ink-2:     oklch(0.78 0.008 250);
    --muted:     oklch(0.58 0.012 250);
    --muted-2:   oklch(0.44 0.012 250);
    --planner:   oklch(0.74 0.15 285);
    --searcher:  oklch(0.82 0.14 78);
    --critic:    oklch(0.74 0.15 18);
    --synth:     oklch(0.80 0.13 148);
    --clarifier: oklch(0.78 0.12 195);
    --web:       oklch(0.76 0.10 220);
    --warn:      oklch(0.82 0.14 78);
    --err:       oklch(0.72 0.17 25);
    --mono: 'JetBrains Mono', ui-monospace, monospace;
    --sans: 'Inter', system-ui, sans-serif;
  }

  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  html, body, #root { height: 100%; }
  body {
    background: var(--bg);
    color: var(--ink);
    font-family: var(--mono);
    -webkit-font-smoothing: antialiased;
  }

  @keyframes pulse {
    0%   { box-shadow: 0 0 0 0   color-mix(in oklch, currentColor 60%, transparent); }
    70%  { box-shadow: 0 0 0 8px color-mix(in oklch, currentColor 0%,  transparent); }
    100% { box-shadow: 0 0 0 0   color-mix(in oklch, currentColor 0%,  transparent); }
  }
  @keyframes blink { 50% { opacity: 0; } }

  @keyframes waiting-dot {
    0%, 80%, 100% { opacity: 0.15; transform: translateY(0px); }
    40%           { opacity: 1;    transform: translateY(-3px); }
  }
  .waiting-dots span {
    display: inline-block;
    width: 4px; height: 4px; border-radius: 999px;
    background: currentColor;
    animation: waiting-dot 1.2s ease-in-out infinite;
  }
  .waiting-dots span:nth-child(2) { animation-delay: 0.2s; }
  .waiting-dots span:nth-child(3) { animation-delay: 0.4s; }

  @keyframes bulb-flash {
    0%,  49% { opacity: 1;    filter: brightness(1.15) drop-shadow(0 0 6px oklch(0.88 0.20 78)); }
    50%, 100% { opacity: 0.12; filter: none; }
  }
  .bulb-live {
    display: inline-block;
    width: 11px; height: 11px; border-radius: 999px;
    background: oklch(0.88 0.20 78);
    flex-shrink: 0;
    animation: bulb-flash 1.05s steps(1) infinite;
  }

  .dot-live {
    display: inline-block;
    width: 7px; height: 7px; border-radius: 999px;
    background: currentColor;
    animation: pulse 1.6s cubic-bezier(.4,0,.6,1) infinite;
    flex-shrink: 0;
  }
  .caret::after {
    content: "▎";
    color: currentColor;
    animation: blink 1s steps(1) infinite;
  }

  .thin-bar::-webkit-scrollbar { width: 6px; }
  .thin-bar::-webkit-scrollbar-thumb { background: var(--border-2); border-radius: 3px; }
  .thin-bar::-webkit-scrollbar-track { background: transparent; }

  .brief { font-family: var(--sans); color: var(--ink-2); line-height: 1.75; font-size: 14px; }
  .brief h1 { font-family: var(--mono); font-size: 1.4rem; font-weight: 700; color: var(--ink); margin: 0 0 14px; }
  .brief h2 { font-family: var(--mono); font-size: 1rem; font-weight: 600; color: var(--ink); margin: 22px 0 8px; text-transform: uppercase; letter-spacing: 0.04em; }
  .brief h3 { font-family: var(--mono); font-size: 0.9rem; font-weight: 600; color: var(--ink-2); margin: 16px 0 6px; }
  .brief p  { margin: 0 0 10px; }
  .brief ul, .brief ol { padding-left: 18px; margin: 0 0 10px; }
  .brief li { margin-bottom: 4px; }
  .brief hr { border: none; border-top: 1px solid var(--border); margin: 20px 0; }
  .brief code { font-family: var(--mono); font-size: 0.82em; background: var(--surface-2); padding: 1px 5px; border-radius: 3px; }
  .brief pre  { background: var(--surface); padding: 14px; border-radius: 8px; overflow-x: auto; margin: 0 0 12px; }
  .brief pre code { background: none; padding: 0; }
  .brief a { color: var(--planner); text-decoration: none; }
  .brief em { color: var(--muted); }
  .brief strong { color: var(--ink); font-weight: 600; }
`;

// ─── Agent definitions ────────────────────────────────────────────────────────
const AGENTS: Record<string, { name: string; glyph: string; cssVar: string }> = {
  clarifier: { name: "clarifier",  glyph: "?", cssVar: "--clarifier" },
  planner:   { name: "planner",    glyph: "§", cssVar: "--planner"   },
  searcher:  { name: "searcher",   glyph: "⌖", cssVar: "--searcher"  },
  web:       { name: "web search", glyph: "↗", cssVar: "--web"       },
  critic:    { name: "critic",     glyph: "✕", cssVar: "--critic"    },
  synth:     { name: "synthesizer",glyph: "≡", cssVar: "--synth"     },
};
const col = (id: string) => `var(${AGENTS[id]?.cssVar ?? "--ink"})`;

// ─── Types ────────────────────────────────────────────────────────────────────
type LLMCall   = { genTok: number; tokPerS: number; timeMs: number };
type WebResult = { title: string; href: string; score: number; body: string };

type ThreadEntry = {
  id: string;
  agent: string;
  lines: string[];
  status: "running" | "done";
  t: string;
  isLoop?: boolean;
  isContinuation?: boolean;
  calls?: LLMCall[];
  // set only when agent === "web"
  webData?: { query: string; reason: string; results: WebResult[] };
};

// ─── Helpers ──────────────────────────────────────────────────────────────────
const fmtSec = (ms: number) => {
  const s = Math.floor(ms / 1000);
  const m = Math.floor(s / 60);
  return m > 0 ? `${m}m ${s % 60}s` : `${s}s`;
};
const fmtTok = (n: number) => (n >= 1000 ? `${(n / 1000).toFixed(1)}k` : String(n));
const fmtT   = (ms: number) => `+${fmtSec(ms)}`;

// ─── Types ────────────────────────────────────────────────────────────────────
type Phase = "idle" | "clarifying" | "answering" | "running";
type ClarifyQ = { question: string; purpose: string };

// ─── App ──────────────────────────────────────────────────────────────────────
export default function App() {
  const [topic, setTopic]         = useState("");
  const [phase, setPhase]         = useState<Phase>("idle");
  const [clarifyQs, setClarifyQs] = useState<ClarifyQ[]>([]);
  const [answers, setAnswers]     = useState<string[]>([]);
  const [running, setRunning]     = useState(false);
  const [entries, setEntries]     = useState<ThreadEntry[]>([]);
  const [brief, setBrief]         = useState<string | null>(null);
  const [error, setError]         = useState<string | null>(null);
  const [elapsedMs, setElapsedMs] = useState(0);
  const [totalTok, setTotalTok]   = useState(0);
  const [tokPerSec, setTokPerSec] = useState(0);
  const [retries, setRetries]     = useState(0);
  const [rawLog, setRawLog]       = useState<{ time: string; type: string; msg: string }[]>([]);

  const startRef    = useRef(0);
  const tickRef     = useRef<ReturnType<typeof setInterval> | null>(null);
  const abortRef    = useRef<AbortController | null>(null);
  const threadEnd   = useRef<HTMLDivElement>(null);

  // search tracking
  const totalQsRef      = useRef(0);
  const doneQsRef       = useRef(0);
  const subQsRef        = useRef<string[]>([]);
  const criticPassRef   = useRef(0);
  const gapFillRef      = useRef(false);
  const searcherIdRef   = useRef<string>("searcher-1");
  const searcherCountRef = useRef(0);
  const activeCardRef   = useRef<string>("planner");
  const webCountRef     = useRef(0);

  useEffect(() => {
    threadEnd.current?.scrollIntoView({ behavior: "smooth" });
  }, [entries, brief]);

  const upsert = useCallback((
    id: string,
    patch: Partial<ThreadEntry> | ((prev: ThreadEntry) => ThreadEntry),
  ) => {
    setEntries(prev => {
      const idx = prev.findIndex(e => e.id === id);
      if (idx === -1) {
        const blank: ThreadEntry = { id, agent: "planner", lines: [], status: "running", t: "" };
        return [...prev, typeof patch === "function" ? patch(blank) : { ...blank, ...patch }];
      }
      const next = [...prev];
      next[idx] = typeof patch === "function" ? patch(prev[idx]) : { ...prev[idx], ...patch };
      return next;
    });
  }, []);

  const handleEvent = useCallback((evt: { type: string; message: string; data?: any }) => {
    const ms = Date.now() - startRef.current;
    const t  = fmtT(ms);

    switch (evt.type) {
      case "planning":
        activeCardRef.current = "planner";
        upsert("planner", { id: "planner", agent: "planner", status: "running", lines: ["drafting outline..."], t });
        break;

      case "plan_ready": {
        const qs = evt.data?.questions ?? [];
        totalQsRef.current = qs.length;
        doneQsRef.current  = 0;
        subQsRef.current   = [];
        gapFillRef.current = false;
        const areas = qs.map((q: any) => q.focus_area || q.question).filter(Boolean);
        upsert("planner", e => ({
          ...e, status: "done",
          lines: [
            `outline locked · ${qs.length} sub-questions`,
            ...areas,
          ],
        }));
        break;
      }

      case "searching": {
        const msg = evt.message;
        if (msg.startsWith("- ")) {
          subQsRef.current.push(msg.slice(2));
          const sqs = [...subQsRef.current];
          const header = gapFillRef.current
            ? `filling ${totalQsRef.current} gaps`
            : `fanning out ×${totalQsRef.current}`;
          upsert(searcherIdRef.current, e => ({ ...e, lines: [header, ...sqs] }));
        } else if (msg.startsWith("Filling")) {
          gapFillRef.current = true;
          searcherCountRef.current += 1;
          const newId = `searcher-gap-${searcherCountRef.current}`;
          searcherIdRef.current = newId;
          activeCardRef.current = newId;
          const m = msg.match(/(\d+)/);
          totalQsRef.current = m ? parseInt(m[1]) : 1;
          doneQsRef.current  = 0;
          subQsRef.current   = [];
          upsert(newId, { id: newId, agent: "searcher", status: "running", lines: ["filling gaps..."], t });
        } else {
          // "Searching N sub-questions..." — always a new block
          searcherCountRef.current += 1;
          const newId = `searcher-${searcherCountRef.current}`;
          searcherIdRef.current = newId;
          activeCardRef.current = newId;
          doneQsRef.current  = 0;
          subQsRef.current   = [];
          const m = msg.match(/(\d+)/);
          totalQsRef.current = m ? parseInt(m[1]) : 1;
          upsert(newId, { id: newId, agent: "searcher", status: "running", lines: [msg], t });
        }
        break;
      }

      case "web_search": {
        webCountRef.current += 1;
        const id = `web-${webCountRef.current}`;
        upsert(id, {
          id, agent: "web", status: "done", lines: [], t,
          webData: {
            query:   evt.data?.query  ?? "",
            reason:  evt.data?.reason ?? "",
            results: (evt.data?.results ?? []).map((r: any) => ({
              title: r.title ?? "",
              href:  r.href  ?? "",
              score: r.score ?? 0,
              body:  r.body  ?? "",
            })),
          },
        });
        break;
      }

      case "search_result": {
        doneQsRef.current += 1;
        const done  = doneQsRef.current;
        const total = totalQsRef.current || done;
        if (done >= total) {
          upsert(searcherIdRef.current, e => ({
            ...e, status: "done",
            lines: [`${done}/${total} sources resolved`],
          }));
        }
        break;
      }

      case "critiquing": {
        criticPassRef.current += 1;
        const pass = criticPassRef.current;
        activeCardRef.current = `critic-${pass}`;
        upsert(`critic-${pass}`, {
          id: `critic-${pass}`, agent: "critic", status: "running",
          lines: [`pass ${pass}/3 · evaluating…`],
          t, isLoop: pass > 1,
        });
        break;
      }

      case "critique_ready": {
        const pass  = criticPassRef.current;
        const score = evt.data ? Math.round(evt.data.overall_score * 100) : "?";
        const more  = evt.data?.needs_more_research;
        const gaps  = evt.data?.gaps?.slice(0, 2) ?? [];
        upsert(`critic-${pass}`, e => ({
          ...e, status: "done",
          lines: [
            `pass ${pass} · ${score}/100 · ${more ? "needs more research" : "sufficient"}`,
            ...gaps,
          ],
        }));
        break;
      }

      case "synthesizing":
        activeCardRef.current = "synth";
        upsert("synth", { id: "synth", agent: "synth", status: "running", lines: ["writing final brief…"], t });
        break;

      case "brief_ready":
        upsert("synth", e => ({ ...e, status: "done", lines: ["brief complete"] }));
        setBrief(evt.data?.markdown ?? null);
        break;

      case "llm_response": {
        const d = evt.data ?? {};
        const genTok  = d.gen_tokens  ?? 0;
        const tokPS   = d.tok_per_s   ?? 0;
        const timeMs  = d.time_ms     ?? 0;
        const attempt = d.attempt     ?? 0;
        if (genTok)  setTotalTok(p => p + genTok);
        if (tokPS)   setTokPerSec(tokPS);
        if (attempt) setRetries(p => p + 1);
        const cardId = activeCardRef.current;
        if (cardId) {
          upsert(cardId, e => ({
            ...e,
            calls: [...(e.calls ?? []), { genTok, tokPerS: tokPS, timeMs }],
          }));
        }
        break;
      }

      case "error":
        setError(evt.message);
        break;
    }
  }, [upsert]);

  const handleClarify = async () => {
    if (!topic.trim()) return;
    setPhase("clarifying");
    try {
      const res = await fetch("/api/clarify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic: topic.trim() }),
      });
      const data = await res.json();
      if (data.needs_clarification && data.questions?.length > 0) {
        setClarifyQs(data.questions);
        setAnswers(data.questions.map(() => ""));
        setPhase("answering");
      } else {
        start("");
      }
    } catch {
      start("");
    }
  };

  const start = async (clarifications: string) => {
    if (!topic.trim() || running) return;
    abortRef.current?.abort();

    setRunning(true); setPhase("running");
    setEntries([]); setBrief(null); setError(null); setRawLog([]);
    webCountRef.current = 0; searcherCountRef.current = 0;
    setElapsedMs(0); setTotalTok(0); setTokPerSec(0); setRetries(0);
    totalQsRef.current = 0; doneQsRef.current = 0;
    subQsRef.current = []; criticPassRef.current = 0;
    gapFillRef.current = false;
    startRef.current = Date.now();

    if (tickRef.current) clearInterval(tickRef.current);
    tickRef.current = setInterval(() => setElapsedMs(Date.now() - startRef.current), 1000);

    const ctrl = new AbortController();
    abortRef.current = ctrl;

    try {
      const res = await fetch("/api/research/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic: topic.trim(), clarifications }),
        signal: ctrl.signal,
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      const reader  = res.body!.getReader();
      const decoder = new TextDecoder();
      let buf = "";
      while (true) {
        const { done, value } = await reader.read();
        buf += decoder.decode(value ?? new Uint8Array(), { stream: !done });
        const lines = buf.split("\n");
        buf = lines.pop()!;
        for (const line of lines) {
          if (!line.startsWith("data:")) continue;
          const json = line.slice(5).trim();
          if (!json) continue;
          try {
            const parsed = JSON.parse(json);
            const now = new Date();
            const time = now.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
            setRawLog(prev => [...prev, { time, type: parsed.type, msg: parsed.message ?? "" }]);
            handleEvent(parsed);
          } catch { /* skip */ }
        }
        if (done) break;
      }
    } catch (e: any) {
      if (e.name !== "AbortError") setError(String(e.message ?? e));
    } finally {
      if (tickRef.current) clearInterval(tickRef.current);
      setElapsedMs(Date.now() - startRef.current);
      setRunning(false);
    }
  };

  const reset = () => { abortRef.current?.abort(); setPhase("idle"); setRunning(false); };

  const showSynthQueued = entries.some(e => e.agent === "critic")
    && !entries.some(e => e.agent === "synth")
    && !brief && running;

  const submitAnswers = () => {
    const formatted = clarifyQs
      .map((q, i) => `- ${q.question}: ${answers[i].trim() || "no preference"}`)
      .join("\n");
    start(formatted);
  };

  return (
    <>
      <style>{GLOBAL_CSS}</style>

      {phase === "idle" && (
        <StartScreen topic={topic} setTopic={setTopic} onStart={handleClarify}/>
      )}
      {phase === "clarifying" && (
        <ClarifyingSpinner topic={topic}/>
      )}
      {phase === "answering" && (
        <AnsweringScreen
          topic={topic} questions={clarifyQs} answers={answers}
          setAnswers={setAnswers}
          onSubmit={submitAnswers}
          onSkip={() => start("")}
        />
      )}
      {phase === "running" && (
        <ThreadView
          topic={topic} entries={entries}
          clarifyQs={clarifyQs} answers={answers}
          showSynthQueued={showSynthQueued}
          brief={brief} error={error} rawLog={rawLog}
          elapsedMs={elapsedMs} totalTok={totalTok} tokPerSec={tokPerSec} retries={retries}
          running={running} threadEnd={threadEnd}
          onReset={reset}
        />
      )}
    </>
  );
}

// ─── Start screen ─────────────────────────────────────────────────────────────
function StartScreen({ topic, setTopic, onStart }: {
  topic: string; setTopic: (v: string) => void;
  onStart: () => void;
}) {
  return (
    <div style={{
      height: "100vh", display: "flex", flexDirection: "column",
      alignItems: "center", justifyContent: "center", gap: 28, padding: "0 24px",
      background: `
        radial-gradient(900px 600px at 70% 20%, color-mix(in oklch, var(--planner) 6%, transparent), transparent 60%),
        radial-gradient(700px 500px at 20% 80%, color-mix(in oklch, var(--searcher) 4%, transparent), transparent 60%),
        var(--bg)
      `,
    }}>
      <div style={{ textAlign: "center", display: "flex", flexDirection: "column", gap: 10 }}>
        <Brand/>
        <div style={{ color: "var(--muted)", fontSize: 11, letterSpacing: "0.07em", textTransform: "uppercase" }}>
          multi-agent research pipeline
        </div>
      </div>

      <div style={{ width: "100%", maxWidth: 520, display: "flex", flexDirection: "column", gap: 8 }}>
        <div style={{
          display: "flex", alignItems: "center", gap: 10,
          padding: "10px 16px",
          background: "var(--bg-soft)", border: "1px solid var(--border-2)", borderRadius: 10,
        }}>
          <span style={{ color: "var(--synth)", fontSize: 14, userSelect: "none" }}>$</span>
          <input
            autoFocus value={topic}
            onChange={e => setTopic(e.target.value)}
            onKeyDown={e => e.key === "Enter" && onStart()}
            placeholder="research topic…"
            style={{
              flex: 1, background: "none", border: "none", outline: "none",
              color: "var(--ink)", fontFamily: "var(--mono)", fontSize: 14,
            }}
          />
        </div>

        <button
          onClick={onStart} disabled={!topic.trim()}
          style={{
            padding: "10px 20px", borderRadius: 8, border: "none",
            cursor: topic.trim() ? "pointer" : "default",
            background: topic.trim() ? "var(--planner)" : "var(--surface)",
            color: topic.trim() ? "oklch(0.16 0.012 250)" : "var(--muted)",
            fontFamily: "var(--mono)", fontSize: 13, fontWeight: 600,
            transition: "all 0.15s",
          }}
        >
          run research →
        </button>
      </div>

      <div style={{ display: "flex", gap: 20, color: "var(--muted-2)", fontSize: 11 }}>
        {["planner", "searcher", "critic", "synth"].map(id => (
          <span key={id} style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <AgentBadge id={id} size={16}/>
            <span>{AGENTS[id].name}</span>
          </span>
        ))}
      </div>
    </div>
  );
}

// ─── Clarifying spinner ───────────────────────────────────────────────────────
function ClarifyingSpinner({ topic }: { topic: string }) {
  return (
    <div style={{
      height: "100vh", display: "flex", flexDirection: "column",
      alignItems: "center", justifyContent: "center", gap: 20,
      background: "var(--bg)",
    }}>
      <Brand/>
      <div style={{ display: "flex", alignItems: "center", gap: 10, color: "var(--muted)", fontSize: 13 }}>
        <span className="dot-live" style={{ color: "var(--planner)" }}/>
        <span>checking topic…</span>
      </div>
      <div style={{ color: "var(--muted-2)", fontSize: 12, maxWidth: 360, textAlign: "center" }}>
        {topic}
      </div>
    </div>
  );
}

// Renders markdown inline — strips the wrapping <p> so it flows inside a <label>
function InlineMd({ children }: { children: string }) {
  return (
    <Markdown components={{ p: ({ children }) => <>{children}</> }}>
      {children}
    </Markdown>
  );
}

// ─── Answering screen ─────────────────────────────────────────────────────────
function AnsweringScreen({ topic, questions, answers, setAnswers, onSubmit, onSkip }: {
  topic: string;
  questions: ClarifyQ[];
  answers: string[];
  setAnswers: (a: string[]) => void;
  onSubmit: () => void;
  onSkip: () => void;
}) {
  const setAnswer = (i: number, v: string) => {
    const next = [...answers];
    next[i] = v;
    setAnswers(next);
  };

  const handleKey = (e: React.KeyboardEvent, i: number) => {
    if (e.key === "Enter" && i === questions.length - 1) onSubmit();
  };

  return (
    <div style={{
      height: "100vh", display: "flex", flexDirection: "column",
      alignItems: "center", justifyContent: "center", gap: 28, padding: "0 24px",
      background: `
        radial-gradient(900px 600px at 70% 20%, color-mix(in oklch, var(--planner) 6%, transparent), transparent 60%),
        var(--bg)
      `,
    }}>
      <div style={{ textAlign: "center", display: "flex", flexDirection: "column", gap: 10 }}>
        <Brand/>
        <div style={{ color: "var(--muted)", fontSize: 11, letterSpacing: "0.07em", textTransform: "uppercase" }}>
          a few quick questions
        </div>
      </div>

      <div style={{ width: "100%", maxWidth: 520, display: "flex", flexDirection: "column", gap: 6 }}>
        <div style={{ fontSize: 11, color: "var(--muted)", marginBottom: 6, padding: "0 2px" }}>
          topic: <span style={{ color: "var(--ink-2)" }}>{topic}</span>
        </div>

        {questions.map((q, i) => (
          <div key={i} style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <label style={{ fontSize: 12, color: "var(--ink-2)", padding: "0 2px" }}>
              <InlineMd>{q.question}</InlineMd>
              {q.purpose && (
                <span style={{ color: "var(--muted)", fontStyle: "italic" }}> — {q.purpose}</span>
              )}
            </label>
            <input
              autoFocus={i === 0}
              value={answers[i]}
              onChange={e => setAnswer(i, e.target.value)}
              onKeyDown={e => handleKey(e, i)}
              placeholder="your answer (or leave blank to skip)…"
              style={{
                padding: "9px 14px",
                background: "var(--bg-soft)", border: "1px solid var(--border-2)",
                borderRadius: 8, outline: "none",
                color: "var(--ink)", fontFamily: "var(--mono)", fontSize: 13,
              }}
            />
          </div>
        ))}

        <div style={{ display: "flex", gap: 8, marginTop: 6 }}>
          <button
            onClick={onSubmit}
            style={{
              flex: 1, padding: "10px 20px", borderRadius: 8, border: "none",
              cursor: "pointer",
              background: "var(--planner)",
              color: "oklch(0.16 0.012 250)",
              fontFamily: "var(--mono)", fontSize: 13, fontWeight: 600,
            }}
          >
            continue →
          </button>
          <button
            onClick={onSkip}
            style={{
              padding: "10px 16px", borderRadius: 8,
              background: "none", border: "1px solid var(--border)",
              color: "var(--muted)", fontFamily: "var(--mono)", fontSize: 12,
              cursor: "pointer",
            }}
          >
            skip
          </button>
        </div>
      </div>
    </div>
  );
}

// ─── Thread view ──────────────────────────────────────────────────────────────
function ThreadView({ topic, entries, clarifyQs, answers, showSynthQueued, brief, error, rawLog, elapsedMs, totalTok, tokPerSec, retries, running, threadEnd, onReset }: {
  topic: string; entries: ThreadEntry[];
  clarifyQs: ClarifyQ[]; answers: string[];
  showSynthQueued: boolean;
  brief: string | null; error: string | null; rawLog: { time: string; type: string; msg: string }[];
  elapsedMs: number; totalTok: number; tokPerSec: number; retries: number;
  running: boolean; threadEnd: React.RefObject<HTMLDivElement | null>;
  onReset: () => void;
}) {
  return (
    <div style={{
      height: "100vh", display: "flex", flexDirection: "column",
      background: `
        radial-gradient(1100px 550px at 85% -5%, color-mix(in oklch, var(--planner) 5%, transparent), transparent 55%),
        radial-gradient(800px 500px at -5% 105%, color-mix(in oklch, var(--searcher) 4%, transparent), transparent 55%),
        var(--bg)
      `,
    }}>
      {/* topbar */}
      <div style={{
        display: "flex", alignItems: "center", gap: 14, padding: "13px 28px",
        borderBottom: "1px solid var(--border)",
        background: "color-mix(in oklch, var(--bg) 80%, transparent)",
        backdropFilter: "blur(8px)", flexShrink: 0,
      }}>
        <Brand/>
        <div style={{ flex: 1 }}/>
        <span style={{ color: "var(--muted)", fontSize: 11.5 }}>thread view</span>
        <div style={{ flex: 1 }}/>
        {running && <span className="bulb-live"/>}
        <Stat label={fmtSec(elapsedMs)}/>
        <Sep/>
        <Stat label={`${fmtTok(totalTok)} tok`}/>
        {tokPerSec > 0 && <><Sep/><Stat label={`${tokPerSec.toFixed(0)} tok/s`}/></>}
        {retries > 0 && <><Sep/><Stat label={`${retries} retries`}/></>}
        <button onClick={onReset} style={{
          marginLeft: 6,
          background: "none", border: "1px solid var(--border)", borderRadius: 6,
          color: "var(--muted)", fontFamily: "var(--mono)", fontSize: 11,
          padding: "4px 10px", cursor: "pointer",
        }}>new</button>
      </div>

      {/* scrollable thread + brief */}
      <div className="thin-bar" style={{ flex: 1, overflowY: "auto" }}>
        <div style={{ maxWidth: 720, margin: "0 auto", padding: "32px 32px 80px", display: "flex", flexDirection: "column" }}>

          {/* topic header */}
          <div style={{ paddingBottom: 22, borderBottom: "1px solid var(--border)", marginBottom: 8 }}>
            <div style={{ fontSize: 10, letterSpacing: "0.07em", textTransform: "uppercase", color: "var(--muted)", marginBottom: 8 }}>topic</div>
            <h1 style={{ fontFamily: "var(--mono)", fontWeight: 600, fontSize: 22, letterSpacing: "-0.01em", lineHeight: 1.3, margin: "0 0 10px" }}>{topic}</h1>
            <div style={{ display: "flex", gap: 12, fontSize: 12, color: "var(--muted)" }}>
              <span>{fmtSec(elapsedMs)} elapsed</span>
              <span>·</span>
              <span>{fmtTok(totalTok)} tok</span>
              {tokPerSec > 0 && <><span>·</span><span>{tokPerSec.toFixed(0)} tok/s</span></>}
              {retries > 0 && <><span>·</span><span>{retries} retries</span></>}
            </div>
          </div>

          {/* clarifier card — only if questions were asked */}
          {clarifyQs.length > 0 && (() => {
            const c = col("clarifier");
            return (
              <div style={{ display: "grid", gridTemplateColumns: "32px 1fr", gap: 16, paddingTop: 8 }}>
                <div style={{ display: "flex", flexDirection: "column", alignItems: "center", paddingTop: 14 }}>
                  <AgentBadge id="clarifier" size={26}/>
                  <div style={{ flex: 1, width: 1, minHeight: 20, marginTop: 4, background: "var(--border)" }}/>
                </div>
                <div style={{
                  padding: "13px 16px", borderRadius: 10,
                  background: "var(--bg-soft)", border: "1px solid var(--border)",
                  borderLeft: `2px solid ${c}`,
                  display: "flex", flexDirection: "column", gap: 8,
                }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 11.5 }}>
                    <span style={{ color: c, fontWeight: 600 }}>clarifier</span>
                    <span style={{ color: "var(--muted)" }}>·</span>
                    <span style={{ color: "var(--muted)" }}>pre-flight</span>
                  </div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                    {clarifyQs.map((q, i) => (
                      <div key={i} style={{ fontSize: 12.5, lineHeight: 1.5 }}>
                        <div style={{ color: "var(--muted)", marginBottom: 1 }}>
                          <InlineMd>{q.question}</InlineMd>
                        </div>
                        <div style={{ color: "var(--ink-2)", paddingLeft: 10, borderLeft: `1px solid ${c}` }}>
                          {answers[i]?.trim() || <span style={{ color: "var(--muted-2)", fontStyle: "italic" }}>no preference</span>}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            );
          })()}

          {/* thread entries — web search entries render inline as WebSearchCard */}
          {(() => {
            const lastRunningId = [...entries].reverse().find(e => e.status === "running")?.id;
            return entries.map((entry, i) => {
            const isLast   = i === entries.length - 1 && !showSynthQueued && !brief;
            const isRun    = entry.status === "running";
            const isActive = entry.id === lastRunningId;
            const c        = col(entry.agent);
            const a        = AGENTS[entry.agent];

            if (entry.agent === "web" && entry.webData) {
              return (
                <WebSearchCard
                  key={entry.id}
                  t={entry.t}
                  webData={entry.webData}
                  hasNext={!isLast}
                />
              );
            }
            return (
              <div key={entry.id} style={{ display: "grid", gridTemplateColumns: "32px 1fr", gap: 16, paddingTop: 8 }}>
                {/* gutter */}
                <div style={{ display: "flex", flexDirection: "column", alignItems: "center", paddingTop: 14 }}>
                  <AgentBadge id={entry.agent} size={26}/>
                  {!isLast && (
                    <div style={{
                      flex: 1, width: 1, minHeight: 20, marginTop: 4,
                      background: entry.isLoop ? c : "var(--border)",
                    }}/>
                  )}
                </div>
                {/* card */}
                <div style={{
                  padding: "13px 16px", borderRadius: 10,
                  background: isRun ? `color-mix(in oklch, ${c} 8%, var(--bg-soft))` : "var(--bg-soft)",
                  border: `1px solid ${isRun ? `color-mix(in oklch, ${c} 45%, transparent)` : "var(--border)"}`,
                  borderLeft: `2px solid ${c}`,
                  display: "flex", flexDirection: "column", gap: 6,
                }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 11.5 }}>
                    <span style={{ color: c, fontWeight: 600 }}>{a?.name ?? entry.agent}</span>
                    <span style={{ color: "var(--muted)" }}>·</span>
                    <span style={{ color: "var(--muted)" }}>{entry.t}</span>
                    {entry.isContinuation && <><span style={{ color: "var(--muted)" }}>·</span><span style={{ color: "var(--muted)" }}>cont.</span></>}
                    {entry.isLoop && <><span style={{ color: "var(--muted)" }}>·</span><span style={{ color: "var(--critic)" }}>↰ feedback loop</span></>}
                    <div style={{ flex: 1 }}/>
                    {isRun && <span className="dot-live" style={{ color: c }}/>}
                  </div>
                  <div style={{ color: "var(--ink-2)", fontSize: 13.5, lineHeight: 1.6, display: "flex", flexDirection: "column", gap: 6 }}>
                    {entry.lines.map((line, li) => (
                      <div key={li} style={{ paddingTop: li > 0 ? 4 : 0, borderTop: li > 0 ? "1px solid var(--border)" : "none" }}>
                        <InlineMd>{line}</InlineMd>
                      </div>
                    ))}
                  </div>
                  {isActive && <WaitingDots color={c}/>}
                  <CardStats calls={entry.calls}/>
                </div>
              </div>
            );
          });
          })()}

          {/* synthesizer queued */}
          {showSynthQueued && (
            <div style={{ display: "grid", gridTemplateColumns: "32px 1fr", gap: 16, paddingTop: 8 }}>
              <div style={{ display: "flex", justifyContent: "center", paddingTop: 14 }}>
                <AgentBadge id="synth" size={26} dim/>
              </div>
              <div style={{
                padding: "13px 16px", borderRadius: 10,
                border: "1px dashed var(--border-2)", color: "var(--muted)", fontSize: 13,
              }}>
                <span style={{ color: "var(--synth)", fontWeight: 600 }}>synthesizer</span>
                {" queued — will write the final brief once critic clears."}
              </div>
            </div>
          )}

          {error && (
            <div style={{
              marginTop: 16, padding: "12px 16px", borderRadius: 10,
              border: "1px solid var(--err)", color: "var(--err)", fontSize: 13,
            }}>
              error: {error}
            </div>
          )}

          {/* raw event log */}
          {rawLog.length > 0 && (
            <RawLog lines={rawLog} running={running}/>
          )}

          {/* brief */}
          {brief !== null && (
            <>
              <div style={{ marginTop: 40, marginBottom: 24, height: 1, background: "var(--border)" }}/>
              <div className="brief">
                <Markdown>{brief}</Markdown>
              </div>
            </>
          )}

          <div ref={threadEnd}/>
        </div>
      </div>
    </div>
  );
}

// ─── Web search card ──────────────────────────────────────────────────────────
function WebSearchCard({ t, webData, hasNext }: {
  t: string;
  webData: { query: string; reason: string; results: WebResult[] };
  hasNext: boolean;
}) {
  const c = col("web");
  const sorted = [...webData.results].sort((a, b) => b.score - a.score);
  return (
    <div style={{ display: "grid", gridTemplateColumns: "32px 1fr", gap: 16, paddingTop: 8 }}>
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", paddingTop: 14 }}>
        <AgentBadge id="web" size={26}/>
        {hasNext && <div style={{ flex: 1, width: 1, minHeight: 20, marginTop: 4, background: "var(--border)" }}/>}
      </div>
      <div style={{
        padding: "13px 16px", borderRadius: 10,
        background: "var(--bg-soft)", border: "1px solid var(--border)",
        borderLeft: `2px solid ${c}`,
        display: "flex", flexDirection: "column", gap: 10,
      }}>
        {/* header */}
        <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 11.5 }}>
          <span style={{ color: c, fontWeight: 600 }}>web search</span>
          <span style={{ color: "var(--muted)" }}>·</span>
          <span style={{ color: "var(--muted)" }}>{t}</span>
          <span style={{ color: "var(--muted)" }}>·</span>
          <span style={{ color: "var(--muted)" }}>{webData.results.length} results</span>
        </div>
        {/* query */}
        <div style={{ fontSize: 12.5, color: "var(--ink-2)", lineHeight: 1.5 }}>
          <div style={{ color: "var(--muted)", fontSize: 11, marginBottom: 3 }}>query</div>
          {webData.query}
        </div>
        {/* reason */}
        {webData.reason && (
          <div style={{ fontSize: 12, color: "var(--muted)", lineHeight: 1.5, fontStyle: "italic" }}>
            <span style={{ color: "var(--muted-2)", fontStyle: "normal" }}>reason: </span>
            {webData.reason}
          </div>
        )}
        {/* results */}
        {sorted.length > 0 && (
          <div style={{ display: "flex", flexDirection: "column", gap: 6, paddingTop: 4, borderTop: "1px solid var(--border)" }}>
            {sorted.map((r, i) => {
              const domain = (() => { try { return new URL(r.href).hostname.replace(/^www\./, ""); } catch { return r.href; } })();
              const pct = Math.round(r.score * 100);
              return (
                <div key={i} style={{ display: "flex", gap: 10, alignItems: "flex-start" }}>
                  {/* score bar */}
                  <div style={{ flexShrink: 0, width: 32, display: "flex", flexDirection: "column", alignItems: "flex-end", paddingTop: 2, gap: 2 }}>
                    <span style={{ fontSize: 10, color: pct >= 70 ? c : "var(--muted)", fontWeight: 600 }}>{pct}%</span>
                    <div style={{ width: 28, height: 3, borderRadius: 2, background: "var(--border)" }}>
                      <div style={{ width: `${pct}%`, height: "100%", borderRadius: 2, background: pct >= 70 ? c : "var(--muted-2)" }}/>
                    </div>
                  </div>
                  {/* title + domain */}
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <a href={r.href} target="_blank" rel="noreferrer" style={{
                      color: "var(--ink-2)", fontSize: 12.5, fontWeight: 500,
                      textDecoration: "none", display: "block",
                      overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
                    }} title={r.title}>
                      {r.title}
                    </a>
                    <span style={{ fontSize: 10.5, color: "var(--muted)" }}>{domain}</span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

function WaitingDots({ color }: { color: string }) {
  return (
    <div className="waiting-dots" style={{ color, display: "flex", gap: 4, alignItems: "center", paddingTop: 4 }}>
      <span/><span/><span/>
    </div>
  );
}

// ─── Raw log ─────────────────────────────────────────────────────────────────
function RawLog({ lines, running }: { lines: { time: string; type: string; msg: string }[]; running: boolean }) {
  const [open, setOpen] = useState(true);
  const logEnd = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (open) logEnd.current?.scrollIntoView({ behavior: "smooth" });
  }, [lines, open]);

  return (
    <div style={{ marginTop: 32, borderRadius: 10, border: "1px solid var(--border)", overflow: "hidden" }}>
      <button
        onClick={() => setOpen(o => !o)}
        style={{
          width: "100%", display: "flex", alignItems: "center", gap: 10,
          padding: "9px 14px", background: "var(--bg-soft)", border: "none",
          color: "var(--muted)", fontFamily: "var(--mono)", fontSize: 11,
          cursor: "pointer", textAlign: "left",
        }}
      >
        {running && <span className="dot-live" style={{ color: "var(--muted)" }}/>}
        <span style={{ flex: 1 }}>stream log · {lines.length} events</span>
        <span>{open ? "▲" : "▼"}</span>
      </button>
      {open && (
        <div className="thin-bar" style={{
          maxHeight: 280, overflowY: "auto",
          background: "var(--bg)", padding: "10px 14px",
          display: "flex", flexDirection: "column", gap: 2,
        }}>
          {lines.map((entry, i) => (
            <div key={i} style={{ display: "flex", gap: 8, fontSize: 11, lineHeight: 1.6 }}>
              <span style={{ color: "var(--muted-2)", flexShrink: 0, userSelect: "none" }}>
                {String(i + 1).padStart(3, "0")}
              </span>
              <span style={{ color: "var(--muted-2)", flexShrink: 0 }}>{entry.time}</span>
              <span style={{ color: "var(--muted)", flexShrink: 0 }}>[{entry.type}]</span>
              <span style={{ color: "var(--ink-2)", wordBreak: "break-word" }}><InlineMd>{entry.msg}</InlineMd></span>
            </div>
          ))}
          <div ref={logEnd}/>
        </div>
      )}
    </div>
  );
}

// ─── Atoms ────────────────────────────────────────────────────────────────────
function Brand() {
  return (
    <span style={{ fontWeight: 600, fontSize: 14, display: "flex", alignItems: "center", gap: 8 }}>
      <span style={{
        width: 22, height: 22, border: "1.5px solid var(--ink)", borderRadius: 5,
        display: "inline-grid", placeItems: "center", fontSize: 11, flexShrink: 0,
      }}>◓</span>
      orchestra<span style={{ color: "var(--muted)" }}>.run</span>
    </span>
  );
}

function AgentBadge({ id, size = 24, dim = false }: { id: string; size?: number; dim?: boolean }) {
  const a = AGENTS[id];
  const c = col(id);
  return (
    <span style={{
      display: "inline-flex", alignItems: "center", justifyContent: "center",
      width: size, height: size, borderRadius: Math.round(size * 0.25), flexShrink: 0,
      background: `color-mix(in oklch, ${c} ${dim ? 10 : 18}%, transparent)`,
      border: `1px solid color-mix(in oklch, ${c} ${dim ? 25 : 55}%, transparent)`,
      color: dim ? `color-mix(in oklch, ${c} 50%, var(--muted))` : c,
      fontSize: Math.round(size * 0.52), lineHeight: 1,
    }}>
      {a?.glyph ?? "·"}
    </span>
  );
}

function CardStats({ calls }: { calls?: LLMCall[] }) {
  if (!calls?.length) return null;
  const totalTok = calls.reduce((s, c) => s + c.genTok, 0);
  const totalMs  = calls.reduce((s, c) => s + c.timeMs, 0);
  const avgPS    = totalMs > 0 ? totalTok / totalMs * 1000 : calls[calls.length - 1].tokPerS;
  const parts = [
    `${fmtTok(totalTok)} tok`,
    `${avgPS.toFixed(0)} tok/s`,
    fmtSec(totalMs),
    ...(calls.length > 1 ? [`${calls.length} calls`] : []),
  ];
  return (
    <div style={{
      marginTop: 2, paddingTop: 6, borderTop: "1px solid var(--border)",
      fontSize: 11, color: "var(--muted)",
      display: "flex", gap: 8, alignItems: "center",
    }}>
      {parts.map((p, i) => (
        <span key={i} style={{ display: "flex", gap: 8 }}>
          {i > 0 && <span style={{ color: "var(--border-2)" }}>·</span>}
          {p}
        </span>
      ))}
    </div>
  );
}

function Stat({ label }: { label: string }) {
  return <span style={{ color: "var(--muted)", fontSize: 11.5 }}>{label}</span>;
}

function Sep() {
  return <span style={{ color: "var(--border-2)", fontSize: 11 }}>·</span>;
}
