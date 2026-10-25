"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowDownToLine, ArrowLeftRight, ArrowRight, BookOpen, BrainCircuit, Check,
  ChevronDown, ChevronRight, CircleAlert, CircleHelp, Command, FilePlus2,
  FileSearch, FileText, FolderOpen, GitCompareArrows, LayoutDashboard,
  LoaderCircle, Menu, MessageCircle, MoreHorizontal, Plus, Search,
  Send, Settings2, ShieldCheck, Sparkles, Trash2, UploadCloud, X,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
type View = "overview" | "library" | "chat" | "summaries" | "compare" | "settings";
type Paper = { paper_id: string; title: string; chunks: number };
type Evidence = { chunk_id?: string; text: string; title: string; page: number; section: string; rerank_score?: number };
type Answer = { answer: string; sources: Evidence[] };
type ChatTurn = { id: number; question: string; result?: Answer; error?: string };
type Summary = { paper_id: string; title: string; summary: string };
type Comparison = { paper_a: string; paper_b: string; comparison: string };

const nav: { id: View; label: string; icon: typeof LayoutDashboard; group: string }[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard, group: "WORKSPACE" },
  { id: "library", label: "Paper library", icon: FolderOpen, group: "WORKSPACE" },
  { id: "chat", label: "AI research chat", icon: MessageCircle, group: "INTELLIGENCE" },
  { id: "summaries", label: "Summaries", icon: FileSearch, group: "INTELLIGENCE" },
  { id: "compare", label: "Compare papers", icon: GitCompareArrows, group: "INTELLIGENCE" },
  { id: "settings", label: "Settings", icon: Settings2, group: "PREFERENCES" },
];

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, { cache: "no-store", ...options });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try { const data = await response.json(); if (typeof data.detail === "string") message = data.detail; } catch {}
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}
function saveMarkdown(name: string, content: string) {
  const blob = new Blob([readableText(content)], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a"); link.href = url; link.download = name; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function readableText(value: unknown): string {
  if (typeof value === "string") return value;
  if (value === null || value === undefined) return "";
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  if (Array.isArray(value)) return value.map(readableText).filter(Boolean).join("\n\n");
  if (typeof value === "object") {
    const obj = value as Record<string, unknown>;
    // Some analysis functions return an object containing generated text.
    for (const key of ["summary", "comparison", "answer", "content", "text", "result", "output"]) {
      if (key in obj && obj[key] != null) return readableText(obj[key]);
    }
    // Preserve structured summaries as readable Markdown instead of crashing.
    return Object.entries(obj)
      .filter(([key]) => !["paper_id", "paper_a", "paper_b", "title"].includes(key))
      .map(([key, entry]) => `## ${key.replace(/_/g, " ")}\n\n${readableText(entry)}`)
      .join("\n\n");
  }
  return "";
}
function Markdown({ text }: { text: unknown }) {
  const raw = readableText(text);
  // Some model responses contain escaped Markdown delimiters.
  // Normalize only recognized formatting escapes, leaving other content intact.
  const normalized = raw
    .replace(/\\\\([|*#_`~-])/g, "$1")
    .replace(/\\([|*#_`~-])/g, "$1");
  return (
    <div className="prose-text axiom-rich-markdown">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{normalized}</ReactMarkdown>
    </div>
  );
}

export default function Home() {
  const [view, setView] = useState<View>("overview");
  const [papers, setPapers] = useState<Paper[]>([]);
  const [loading, setLoading] = useState(true);
  const [online, setOnline] = useState(false);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [uploading, setUploading] = useState(false);
  const [search, setSearch] = useState("");
  const [mobileMenu, setMobileMenu] = useState(false);
  const [activePaper, setActivePaper] = useState("");
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [expandedSource, setExpandedSource] = useState<string | null>(null);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [summarizing, setSummarizing] = useState(false);
  const [compareA, setCompareA] = useState("");
  const [compareB, setCompareB] = useState("");
  const [comparison, setComparison] = useState<Comparison | null>(null);
  const [comparedIds, setComparedIds] = useState("");
  const [comparing, setComparing] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const refresh = useCallback(async () => {
    try {
      const data = await request<{ papers: Paper[] }>("/papers");
      setPapers(data.papers);
      setOnline(true);
      setError("");
      setActivePaper(old => data.papers.some(p => p.paper_id === old) ? old : (data.papers[0]?.paper_id || ""));
      setCompareA(old => data.papers.some(p => p.paper_id === old) ? old : (data.papers[0]?.paper_id || ""));
      setCompareB(old => data.papers.some(p => p.paper_id === old) ? old : (data.papers[1]?.paper_id || ""));
    } catch (e) { setOnline(false); setError(e instanceof Error ? e.message : "Cannot connect to API"); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void refresh(); }, [refresh]);
  useEffect(() => { if (view === "chat") bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [turns, asking, view]);
  useEffect(() => { if (toast) { const id = setTimeout(() => setToast(""), 4500); return () => clearTimeout(id); } }, [toast]);

  function navigate(to: View) { setView(to); setMobileMenu(false); setError(""); }
  async function upload(files: FileList | null) {
    if (!files?.length) return;
    setUploading(true); setError(""); let completed = 0;
    try {
      for (const file of Array.from(files)) {
        if (!file.name.toLowerCase().endsWith(".pdf")) throw new Error("Only PDF files are supported.");
        const data = new FormData(); data.append("file", file);
        await request("/papers/upload", { method: "POST", body: data }); completed++;
      }
      setToast(`${completed} paper${completed === 1 ? "" : "s"} added to your library`);
      await refresh(); navigate("library");
    } catch (e) { setError(e instanceof Error ? e.message : "Upload failed"); if (completed) await refresh(); }
    finally { setUploading(false); if (fileRef.current) fileRef.current.value = ""; }
  }
  async function remove(p: Paper) {
    if (!window.confirm(`Remove “${p.title}” from the indexed library?`)) return;
    try { await request(`/papers/${encodeURIComponent(p.paper_id)}`, { method: "DELETE" }); setToast("Paper removed"); await refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : "Deletion failed"); }
  }
  async function ask(q = question) {
    if (!q.trim() || !activePaper || asking) return;
    setQuestion(""); setAsking(true); setError("");
    const id = Date.now(); const paperId = activePaper;
    setTurns(old => [...old, { id, question: q.trim() }]);
    try {
      const result = await request<Answer>("/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: q.trim(), paper_id: paperId, top_k: 10 }) });
      setTurns(old => old.map(t => t.id === id ? { ...t, result } : t));
    } catch (e) { setTurns(old => old.map(t => t.id === id ? { ...t, error: e instanceof Error ? e.message : "Unable to generate answer" } : t)); }
    finally { setAsking(false); }
  }
  async function generateSummary() {
    if (!activePaper || summarizing) return;
    setSummarizing(true); setError(""); setSummary(null);
    try {
      const data = await request<Summary>(`/papers/${encodeURIComponent(activePaper)}/summary`);
      setSummary({ ...data, summary: readableText(data.summary) });
    }
    catch (e) { setError(e instanceof Error ? e.message : "Summary failed"); }
    finally { setSummarizing(false); }
  }
  async function generateComparison() {
    if (!compareA || !compareB || compareA === compareB || comparing) return;
    setComparing(true); setError(""); setComparison(null);
    try {
      const result = await request<Comparison>("/papers/compare", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ paper_id_1: compareA, paper_id_2: compareB }) });
      setComparison({ ...result, comparison: readableText(result.comparison) }); setComparedIds(`${compareA}|${compareB}`);
    } catch (e) { setError(e instanceof Error ? e.message : "Comparison failed"); }
    finally { setComparing(false); }
  }

  const current = papers.find(p => p.paper_id === activePaper);
  const chunkCount = papers.reduce((n, p) => n + p.chunks, 0);
  const filtered = papers.filter(p => p.title.toLowerCase().includes(search.toLowerCase()));
  const navLabel = nav.find(n => n.id === view)?.label || "Overview";

  return <div className="app-shell">
    <input ref={fileRef} hidden type="file" accept=".pdf,application/pdf" multiple onChange={e => void upload(e.target.files)} />
    <AnimatePresence>{mobileMenu && <motion.div className="mobile-backdrop" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={() => setMobileMenu(false)} />}</AnimatePresence>
    <aside className={`sidebar ${mobileMenu ? "sidebar-open" : ""}`}>
      <div className="brand"><div className="brand-mark"><Command size={23} strokeWidth={2.2}/></div><div><div className="brand-word">axiom<span>.</span></div><div className="brand-sub">RESEARCH INTELLIGENCE</div></div><button className="mobile-close" onClick={() => setMobileMenu(false)}><X size={18}/></button></div>
      <div className="workspace-switch"><div className="workspace-icon">A</div><div className="workspace-name"><strong>Personal workspace</strong><small>Free workspace</small></div><ChevronDown size={15} className="muted"/></div>
      <div className="sidebar-nav">{["WORKSPACE", "INTELLIGENCE", "PREFERENCES"].map(group => <div key={group} className="nav-group"><div className="nav-caption">{group}</div>{nav.filter(n => n.group === group).map(n => { const Icon = n.icon; return <button key={n.id} className={`nav-link ${view === n.id ? "selected" : ""}`} onClick={() => navigate(n.id)}><Icon size={18} strokeWidth={1.8}/><span>{n.label}</span>{view === n.id && <span className="active-dot"/>}</button>; })}</div>)}</div>
      <div className="sidebar-bottom"><div className="sidebar-tip"><div className="tip-spark"><Sparkles size={17}/></div><strong>Make space for discovery.</strong><p>Turn research into understanding, one insight at a time.</p><button onClick={() => fileRef.current?.click()}><Plus size={15}/> Add a paper <ArrowRight size={14}/></button></div><div className="connection"><span className={`status-dot ${online ? "" : "offline"}`}/>{online ? "All systems connected" : "API disconnected"}<span className="connection-tail">v1.0</span></div></div>
    </aside>

    <div className="main-column">
      <header className="topbar"><div className="breadcrumb"><button className="menu-button" onClick={() => setMobileMenu(true)} aria-label="Open navigation"><Menu size={20}/></button><span className="crumb-muted">Workspace</span><ChevronRight size={14}/><strong>{navLabel}</strong></div><div className="top-actions"><span className="top-pill"><span className={`status-dot ${online ? "" : "offline"}`}/>{online ? "API live" : "API offline"}</span><button className="icon-button" aria-label="Help" title="Your research data stays in your local backend" onClick={() => navigate("settings")}><CircleHelp size={18}/></button><div className="avatar">A</div></div></header>
      <main className="content">
        {error && <div className="alert error"><CircleAlert size={18}/><span>{error}</span><button onClick={() => { setError(""); void refresh(); }}><X size={16}/></button></div>}
        {toast && <div className="alert success"><Check size={18}/><span>{toast}</span><button onClick={() => setToast("")}><X size={16}/></button></div>}
        <AnimatePresence mode="wait"><motion.div key={view} initial={{ opacity: 0, y: 9 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -5 }} transition={{ duration: .22 }}>
          {view === "overview" && <>
            <div className="eyebrow"><span className="eyebrow-line"/> YOUR RESEARCH, REIMAGINED</div><div className="page-title-row"><div><h1>Good to see you <span className="wave">✳</span></h1><p className="subtitle">Your ideas deserve a clearer perspective. Let’s get to work.</p></div><button className="primary-button" onClick={() => fileRef.current?.click()} disabled={uploading}>{uploading ? <LoaderCircle className="spin" size={17}/> : <Plus size={17}/>} Add research paper</button></div>
            <section className="hero"><div className="hero-copy"><span className="hero-label"><Sparkles size={14}/> INTRODUCING YOUR RESEARCH COPILOT</span><h2>Great research starts<br/>with <em>better questions.</em></h2><p>Read less mechanically. Think more critically. Let Axiom surface the evidence that matters.</p><button className="hero-button" onClick={() => navigate("chat")}>Open AI workspace <ArrowRight size={17}/></button></div><div className="hero-art" aria-hidden="true"><div className="orb orb-one"/><div className="orb orb-two"/><div className="orb-ring ring-one"/><div className="orb-ring ring-two"/><div className="orb-center"><Command size={49} strokeWidth={1.25}/></div><div className="float-card float-one"><Sparkles size={14}/> Evidence found</div><div className="float-card float-two"><FileText size={14}/> Research indexed</div></div></section>
            <div className="section-head"><div><h2>At a glance</h2><p>A snapshot of your research workspace</p></div></div><div className="stats-grid"><Stat label="Research papers" value={loading ? "—" : String(papers.length).padStart(2,"0")} icon={BookOpen} tint="violet" note="Documents in your library"/><Stat label="Knowledge chunks" value={loading ? "—" : chunkCount.toLocaleString()} icon={FileText} tint="blue" note="Searchable evidence passages"/><Stat label="Research engine" value={online ? "Connected" : "Offline"} icon={BrainCircuit} tint="mint" note="FastAPI + Gemini RAG"/></div>
            <div className="lower-grid"><section className="panel recent-panel"><div className="panel-head"><div><h3>Recent papers</h3><p>Pick up where you left off</p></div><button className="text-action" onClick={() => navigate("library")}>View library <ArrowRight size={15}/></button></div>{papers.length ? papers.slice(0,4).map(p => <button className="recent-row" key={p.paper_id} onClick={() => { setActivePaper(p.paper_id); navigate("chat"); }}><div className="file-glyph"><FileText size={18}/></div><div className="recent-info"><strong>{p.title}</strong><small>{p.chunks} indexed passages</small></div><ChevronRight size={17} className="muted"/></button>) : <Empty icon={FolderOpen} title="Your research starts here" description="Upload a PDF to begin building your knowledge library." action={() => fileRef.current?.click()} actionLabel="Upload a paper"/>}</section><section className="panel quick-panel"><div className="panel-head"><div><h3>Quick actions</h3><p>Move from reading to insight</p></div></div>{[{ icon: MessageCircle, title: "Ask your papers", desc: "Answers grounded in evidence", to: "chat" as View }, { icon: FileSearch, title: "Generate a summary", desc: "Key findings in seconds", to: "summaries" as View }, { icon: ArrowLeftRight, title: "Compare research", desc: "Find connections and differences", to: "compare" as View }].map(a => { const Icon = a.icon; return <button className="quick-row" key={a.to} onClick={() => navigate(a.to)}><span className="quick-icon"><Icon size={19}/></span><span><strong>{a.title}</strong><small>{a.desc}</small></span><ArrowRight size={17} className="muted"/></button>; })}</section></div>
          </>}

          {view === "library" && <><PageHeading eyebrow="YOUR KNOWLEDGE BASE" title="Paper library" description="A home for every idea worth exploring." action={<button className="primary-button" onClick={() => fileRef.current?.click()} disabled={uploading}>{uploading ? <LoaderCircle size={16} className="spin"/> : <Plus size={16}/>} Upload papers</button>}/><div className="library-toolbar"><div className="search-box"><Search size={18}/><input placeholder="Search papers by title..." value={search} onChange={e => setSearch(e.target.value)}/>{search && <button onClick={() => setSearch("")} aria-label="Clear search"><X size={15}/></button>}</div><span className="count-label">{filtered.length} {filtered.length === 1 ? "paper" : "papers"}</span></div>{filtered.length ? <div className="paper-grid">{filtered.map(p => <article className="paper-card" key={p.paper_id}><div className="paper-top"><div className="paper-icon"><FileText size={22}/></div><button className="delete-button" onClick={() => void remove(p)} title="Delete paper" aria-label={`Delete ${p.title}`}><Trash2 size={17}/></button></div><div className="paper-type">RESEARCH DOCUMENT</div><h3>{p.title}</h3><p>{p.chunks} searchable evidence passages</p><div className="paper-footer"><span><span className="status-dot"/> Indexed</span><button onClick={() => { setActivePaper(p.paper_id); setTurns([]); navigate("chat"); }}>Explore paper <ArrowRight size={15}/></button></div></article>)}</div> : <Empty icon={UploadCloud} title={search ? "No matching papers" : "Your library is waiting"} description={search ? "Try another title or clear your search." : "Upload research PDFs to build your personal knowledge base."} action={() => search ? setSearch("") : fileRef.current?.click()} actionLabel={search ? "Clear search" : "Upload your first paper"}/>}</>}

          {view === "chat" && <><PageHeading eyebrow="EVIDENCE-GROUNDED INTELLIGENCE" title="AI research chat" description="Ask better questions. Get answers backed by your papers."/><div className="chat-layout"><section className="chat-panel"><div className="chat-top"><div className="chat-top-icon"><Sparkles size={19}/></div><div><strong>Research assistant</strong><small>Powered by Gemini + hybrid retrieval</small></div><button className="subtle-button" onClick={() => setTurns([])}>New conversation</button></div><div className="chat-messages">{!turns.length && <div className="chat-welcome"><div className="welcome-icon"><Command size={31}/></div><h2>What would you like to discover?</h2><p>Ask a question about your selected paper. Axiom will find relevant evidence and cite its sources.</p><div className="suggestions">{["What is the main contribution of this paper?", "Explain the proposed methodology.", "What limitations do the authors discuss?"].map(q => <button key={q} disabled={!activePaper} onClick={() => void ask(q)}>{q} <ArrowRight size={14}/></button>)}</div></div>}{turns.map(t => <div key={t.id} className="chat-turn"><div className="user-message">{t.question}</div><div className="assistant-message"><div className="assistant-avatar"><Sparkles size={16}/></div><div className="assistant-content">{t.result ? <><Markdown text={t.result.answer}/>{t.result.sources.length > 0 && <div className="source-list"><span className="source-label"><ShieldCheck size={15}/> Retrieved evidence · {t.result.sources.length} sources</span>{t.result.sources.map((s,i) => <div className="source-entry" key={`${t.id}-${i}`}><button onClick={() => setExpandedSource(expandedSource === `${t.id}-${i}` ? null : `${t.id}-${i}`)}><FileText size={14}/> Source {i+1} · Page {s.page} <ChevronDown size={14}/></button>{expandedSource === `${t.id}-${i}` && <p>{s.text}</p>}</div>)}</div>}</> : t.error ? <p className="message-error">{t.error}</p> : <div className="thinking"><LoaderCircle className="spin" size={17}/> Analyzing the paper and retrieving evidence...</div>}</div></div></div>)}<div ref={bottomRef}/></div><form className="composer" onSubmit={e => { e.preventDefault(); void ask(); }}><textarea value={question} onChange={e => setQuestion(e.target.value)} onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void ask(); } }} placeholder={activePaper ? "Ask anything about this research paper..." : "Upload a paper to get started..."} rows={2} disabled={!activePaper || asking}/><div className="composer-bottom"><span>Enter to send · Shift+Enter for a new line</span><button type="submit" disabled={!activePaper || !question.trim() || asking} aria-label="Send question">{asking ? <LoaderCircle className="spin" size={18}/> : <Send size={18}/>}</button></div></form></section><aside className="context-panel"><div className="context-head"><BookOpen size={17}/> Research context</div><label className="field-label" htmlFor="chat-paper">ACTIVE PAPER</label><select id="chat-paper" className="field-select" value={activePaper} onChange={e => { setActivePaper(e.target.value); setTurns([]); }}>{papers.map(p => <option key={p.paper_id} value={p.paper_id}>{p.title}</option>)}{!papers.length && <option value="">No papers available</option>}</select><div className="context-divider"/><div className="context-detail"><div className="file-glyph"><FileText size={20}/></div><strong>{current?.title || "No paper selected"}</strong><p>{current ? `${current.chunks} indexed evidence passages` : "Upload a paper from your library to begin."}</p></div><div className="context-note"><ShieldCheck size={17}/><span>Answers are grounded in retrieved passages. Verify important claims against the original paper.</span></div></aside></div></>}

          {view === "summaries" && <><PageHeading eyebrow="FROM COMPLEXITY TO CLARITY" title="Paper summaries" description="Understand the core ideas without losing the important details."/><div className="tool-layout"><div className="panel tool-controls"><div className="tool-icon"><FileSearch size={23}/></div><h3>Summarize a research paper</h3><p>Get a structured breakdown of objectives, methods, results, contributions, and limitations.</p><label className="field-label" htmlFor="summary-paper">SELECT PAPER</label><select id="summary-paper" className="field-select" value={activePaper} onChange={e => setActivePaper(e.target.value)}>{papers.map(p => <option key={p.paper_id} value={p.paper_id}>{p.title}</option>)}{!papers.length && <option value="">No papers available</option>}</select><button className="primary-button full-width" disabled={!activePaper || summarizing} onClick={() => void generateSummary()}>{summarizing ? <LoaderCircle className="spin" size={17}/> : <Sparkles size={17}/>} {summarizing ? "Analyzing paper..." : "Generate summary"}</button><div className="tool-hint"><ShieldCheck size={16}/> Generated from your indexed PDF content.</div></div><div className="panel result-panel">{summary && summary.paper_id === activePaper ? <><div className="result-head"><div><span className="result-kicker">AI-GENERATED SUMMARY</span><h3>{summary.title}</h3></div><button className="outline-button" onClick={() => saveMarkdown("axiom-summary.md", summary.summary)}><ArrowDownToLine size={16}/> Export</button></div><Markdown text={summary.summary}/></> : <div className="result-empty"><div className="result-empty-icon"><FileSearch size={31}/></div><h3>Insight starts here</h3><p>Select a paper and generate a structured academic summary.</p></div>}</div></div></>}

          {view === "compare" && <><PageHeading eyebrow="CONNECT THE DOTS" title="Compare papers" description="Discover where research agrees, diverges, and advances."/><div className="panel compare-selector"><div className="compare-fields"><div><label className="field-label" htmlFor="paper-a">PAPER A</label><select className="field-select" id="paper-a" value={compareA} onChange={e => setCompareA(e.target.value)}>{papers.map(p => <option key={p.paper_id} value={p.paper_id}>{p.title}</option>)}</select></div><div className="compare-symbol"><ArrowLeftRight size={20}/></div><div><label className="field-label" htmlFor="paper-b">PAPER B</label><select className="field-select" id="paper-b" value={compareB} onChange={e => setCompareB(e.target.value)}>{papers.map(p => <option key={p.paper_id} value={p.paper_id}>{p.title}</option>)}</select></div></div><div className="compare-action"><span>{papers.length < 2 ? "Upload at least two papers to compare." : compareA === compareB ? "Select two different papers." : "Comparison uses the evidence indexed from each paper."}</span><button className="primary-button" disabled={papers.length < 2 || !compareA || !compareB || compareA === compareB || comparing} onClick={() => void generateComparison()}>{comparing ? <LoaderCircle className="spin" size={17}/> : <GitCompareArrows size={17}/>} {comparing ? "Comparing..." : "Compare research"}</button></div></div><div className="panel comparison-result">{comparison && comparedIds === `${compareA}|${compareB}` ? <><div className="result-head"><div><span className="result-kicker">COMPARATIVE ANALYSIS</span><h3>{papers.find(p => p.paper_id === compareA)?.title || comparison.paper_a} vs. {papers.find(p => p.paper_id === compareB)?.title || comparison.paper_b}</h3></div><button className="outline-button" onClick={() => saveMarkdown("axiom-comparison.md", comparison.comparison)}><ArrowDownToLine size={16}/> Export</button></div><Markdown text={comparison.comparison}/></> : <div className="result-empty"><div className="result-empty-icon"><GitCompareArrows size={31}/></div><h3>Two papers. A clearer picture.</h3><p>Select two research papers to explore their methods, contributions, and differences.</p></div>}</div></>}

          {view === "settings" && <><PageHeading eyebrow="WORKSPACE PREFERENCES" title="Settings" description="Your local Axiom environment and connection details."/><div className="panel settings-panel"><div className="settings-row"><div className="settings-icon"><ShieldCheck size={20}/></div><div><strong>Backend connection</strong><p>Your existing FastAPI REST service</p></div><span className={`settings-status ${online ? "ok" : "bad"}`}>{online ? "Connected" : "Disconnected"}</span></div><div className="settings-row"><div className="settings-icon"><Command size={20}/></div><div><strong>API endpoint</strong><p className="url-text">{API}</p></div></div><div className="settings-row"><div className="settings-icon"><BookOpen size={20}/></div><div><strong>Indexed research papers</strong><p>{papers.length} papers · {chunkCount} chunks</p></div><button className="outline-button" onClick={() => void refresh()}>Refresh</button></div><div className="settings-row"><div className="settings-icon"><BrainCircuit size={20}/></div><div><strong>AI infrastructure</strong><p>Gemini · ChromaDB · BM25 · cross-encoder reranking</p></div></div></div></>}
        </motion.div></AnimatePresence>
      </main>
      <footer className="footer"><span>© Axiom Research Intelligence</span><span>Designed for curious minds <span className="footer-star">✳</span></span></footer>
    </div>
  </div>;
}

function PageHeading({ eyebrow, title, description, action }: { eyebrow: string; title: string; description: string; action?: React.ReactNode }) {
  return <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line"/>{eyebrow}</div><h1>{title}</h1><p className="subtitle">{description}</p></div>{action}</div>;
}
function Stat({ label, value, icon: Icon, tint, note }: { label: string; value: string; icon: typeof BookOpen; tint: string; note: string }) {
  return <div className="stat-card"><div className="stat-top"><span>{label}</span><span className={`stat-icon ${tint}`}><Icon size={19}/></span></div><strong>{value}</strong><p>{note}</p></div>;
}
function Empty({ icon: Icon, title, description, action, actionLabel }: { icon: typeof BookOpen; title: string; description: string; action: () => void; actionLabel: string }) {
  return <div className="empty-state"><div className="empty-icon"><Icon size={27}/></div><h3>{title}</h3><p>{description}</p><button className="outline-button" onClick={action}>{actionLabel} <ArrowRight size={15}/></button></div>;
}
