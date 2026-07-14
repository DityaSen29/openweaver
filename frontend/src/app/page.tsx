"use client";

import { useState, useEffect } from "react";
import { useCredentials } from "@/hooks/useCredentials";
import { triggerResolution } from "@/lib/api";
import ExecutionResults from "@/components/ExecutionResults";
import { motion } from "framer-motion";
import { 
  Lock,
  Unlock,
  Terminal,
  Play,
  CheckCircle2,
  Code,
  Layers,
  Search,
  Wrench,
  ShieldAlert,
  Cpu,
  GitPullRequest,
  RefreshCw,
  FlaskConical
} from "lucide-react";

type AgentState = 
  | 'Planning' 
  | 'Retrieving Chunks' 
  | 'Engineering Patch' 
  | 'Reviewing Integrity' 
  | 'Execution Sandbox Testing' 
  | 'Git PR Delivery';

const STEPS: { key: AgentState; label: string; description: string; icon: any }[] = [
  { 
    key: 'Planning', 
    label: 'Planning', 
    description: 'Analyzing target codebase structure and inputs.',
    icon: Layers 
  },
  { 
    key: 'Retrieving Chunks', 
    label: 'Retrieving Chunks', 
    description: 'Scanning AST nodes and indexing context.',
    icon: Search 
  },
  { 
    key: 'Engineering Patch', 
    label: 'Engineering Patch', 
    description: 'Locating changes and drafting patch lines.',
    icon: Wrench 
  },
  { 
    key: 'Reviewing Integrity', 
    label: 'Reviewing Integrity', 
    description: 'Inspecting syntax and logic bounds.',
    icon: ShieldAlert 
  },
  { 
    key: 'Execution Sandbox Testing', 
    label: 'Execution Sandbox Testing', 
    description: 'Executing unit test assertions in isolation.',
    icon: Cpu 
  },
  { 
    key: 'Git PR Delivery', 
    label: 'Git PR Delivery', 
    description: 'Pushing changes and opening Pull Request.',
    icon: GitPullRequest 
  },
];

const containerVariants = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: {
      staggerChildren: 0.05
    }
  }
};

const itemVariants = {
  hidden: { opacity: 0, y: 6 },
  show: { opacity: 1, y: 0, transition: { type: "spring" as const, stiffness: 120 } }
};

export default function Home() {
  const { geminiKey, githubToken, saveCredentials, clearCredentials } = useCredentials();

  // BYOK Vault Inputs
  const [inputGemini, setInputGemini] = useState("");
  const [inputGithub, setInputGithub] = useState("");

  // Sync state with local credentials storage
  useEffect(() => {
    setInputGemini(geminiKey);
    setInputGithub(githubToken);
  }, [geminiKey, githubToken]);

  // Workspace Inputs
  const [issueUrl, setIssueUrl] = useState("");
  const [issueTitle, setIssueTitle] = useState("");
  const [issueBody, setIssueBody] = useState("");

  // Execution Monitor State
  const [isRunning, setIsRunning] = useState(false);
  const [currentStateIdx, setCurrentStateIdx] = useState<number>(-1);
  const [completedStates, setCompletedStates] = useState<AgentState[]>([]);
  
  // Terminal Logs
  const [terminalLogs, setTerminalLogs] = useState<string[]>([]);
  const [executionResult, setExecutionResult] = useState<any | null>(null);

  // Progressive simulation logic during long requests
  useEffect(() => {
    let interval: NodeJS.Timeout;
    if (isRunning && currentStateIdx < STEPS.length - 1) {
      interval = setInterval(() => {
        setCurrentStateIdx((prev) => {
          const next = prev + 1;
          if (next > 0) {
            const lastCompletedStep = STEPS[next - 1].key;
            setCompletedStates((prevCompleted) => [...prevCompleted, lastCompletedStep]);
          }
          if (next >= STEPS.length - 1) {
            clearInterval(interval);
          }
          return next;
        });
      }, 4000);
    }
    return () => clearInterval(interval);
  }, [isRunning, currentStateIdx]);

  const addLog = (message: string) => {
    setTerminalLogs((prev) => [...prev, `[${new Date().toLocaleTimeString()}] ${message}`]);
  };

  const handleSaveCreds = (e: React.FormEvent) => {
    e.preventDefault();
    saveCredentials(inputGemini, inputGithub);
    addLog("Vault credentials saved to local storage.");
  };

  const handleClearCreds = () => {
    clearCredentials();
    setInputGemini("");
    setInputGithub("");
    addLog("Vault credentials cleared.");
  };

  const handleLaunchSwarm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!issueUrl || !issueTitle || !issueBody) return;

    setIsRunning(true);
    setCurrentStateIdx(0);
    setCompletedStates([]);
    setExecutionResult(null);
    setTerminalLogs([]);

    addLog("Initializing swarm orchestrator workspace...");
    addLog(`Target URL: ${issueUrl}`);

    try {
      const response = await triggerResolution(issueUrl, issueTitle, issueBody, githubToken, geminiKey);
      
      addLog("Swarm resolution returned payload successfully.");
      setExecutionResult(response);
      setCompletedStates(STEPS.map(s => s.key));
      setCurrentStateIdx(STEPS.length);
    } catch (err: any) {
      const errorMsg = err.message || "Pipeline error encountered";
      addLog(`[ERROR] Resolution aborted: ${errorMsg}`);
      setCurrentStateIdx(-1);
    } finally {
      setIsRunning(false);
    }
  };

  const handleLoadMockPayload = () => {
    const mockData = {
      is_resolved: true,
      pr_url: "https://github.com/openweaver-project/openweaver/pull/42",
      iteration_count: 3,
      test_results: "=== Sandbox Test Suite Execution ===\nRunning test_patch_bounds.py... [PASS]\nIntegrity verify complete. All tests pass.",
      plan: "1. Scan files mapping imports\n2. Inject safe connection parameter bounds\n3. Execute sandbox checks",
      patch: "--- main.py\n+++ main.py\n@@ -45,3 +45,3 @@\n-    connection.open()\n+    if not connection.is_open():\n+        connection.open()"
    };

    setExecutionResult(mockData);
    setCompletedStates(STEPS.map(s => s.key));
    setCurrentStateIdx(STEPS.length);
    addLog("Loaded mock successful execution state.");
  };

  const allKeysConfigured = !!geminiKey && !!githubToken;

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-200 font-sans flex selection:bg-zinc-800 selection:text-white">
      
      {/* Sidebar: Deep Charcoal Vault Panel */}
      <aside className="w-80 bg-zinc-900 border-r border-zinc-800/80 p-6 flex flex-col justify-between shrink-0">
        <div className="space-y-8">
          
          {/* Logo / Header */}
          <div className="flex items-center gap-2.5">
            <div className="h-7 w-7 rounded bg-zinc-100 flex items-center justify-center">
              <Cpu className="h-4 w-4 text-zinc-950 stroke-[2.5]" />
            </div>
            <div>
              <h1 className="text-sm font-bold tracking-tight text-zinc-100">OpenWeaver</h1>
              <p className="text-[9px] text-zinc-500 uppercase tracking-widest font-semibold">Workspace Console</p>
            </div>
          </div>

          {/* Credentials Vault Box */}
          <div className="space-y-4 bg-zinc-950 border border-zinc-800/80 rounded-lg p-4">
            <div className="flex items-center justify-between">
              <h2 className="text-[10px] font-bold text-zinc-400 uppercase tracking-wider flex items-center gap-1.5">
                {allKeysConfigured ? (
                  <Lock className="h-3.5 w-3.5 text-emerald-500" />
                ) : (
                  <Unlock className="h-3.5 w-3.5 text-zinc-500" />
                )}
                Client Vault
              </h2>
              <span className={`h-1.5 w-1.5 rounded-full ${allKeysConfigured ? 'bg-emerald-500' : 'bg-amber-500 animate-pulse'}`} />
            </div>

            <form onSubmit={handleSaveCreds} className="space-y-3.5">
              <div className="space-y-1">
                <span className="text-[10px] font-medium text-zinc-500 uppercase">Gemini API Key</span>
                <input
                  type="password"
                  placeholder="AIzaSy..."
                  disabled={isRunning}
                  value={inputGemini}
                  onChange={(e) => setInputGemini(e.target.value)}
                  className="w-full bg-zinc-900 border border-zinc-800 rounded px-2.5 py-1.5 text-xs text-zinc-200 placeholder-zinc-700 focus:outline-none focus:border-zinc-700 transition-all font-mono"
                />
              </div>

              <div className="space-y-1">
                <span className="text-[10px] font-medium text-zinc-500 uppercase">GitHub Token</span>
                <input
                  type="password"
                  placeholder="github_pat_..."
                  disabled={isRunning}
                  value={inputGithub}
                  onChange={(e) => setInputGithub(e.target.value)}
                  className="w-full bg-zinc-900 border border-zinc-800 rounded px-2.5 py-1.5 text-xs text-zinc-200 placeholder-zinc-700 focus:outline-none focus:border-zinc-700 transition-all font-mono"
                />
              </div>

              <div className="flex gap-2 pt-1">
                <button
                  type="submit"
                  disabled={isRunning}
                  className="flex-1 bg-zinc-100 hover:bg-zinc-200 disabled:opacity-40 text-zinc-950 text-xs font-bold py-2 rounded transition-colors active:scale-[0.98] cursor-pointer"
                >
                  Save
                </button>
                <button
                  type="button"
                  onClick={handleClearCreds}
                  disabled={isRunning}
                  className="px-3 bg-zinc-950 border border-zinc-800 hover:bg-zinc-900 disabled:opacity-40 text-zinc-400 text-xs font-bold py-2 rounded transition-colors active:scale-[0.98] cursor-pointer"
                >
                  Clear
                </button>
              </div>
            </form>
          </div>

          {/* Test Action Trigger */}
          <div className="space-y-2 pt-4 border-t border-zinc-800/80">
            <span className="text-[10px] font-bold text-zinc-500 uppercase tracking-wider">Local Sandbox Test</span>
            <button
              onClick={handleLoadMockPayload}
              disabled={isRunning}
              className="w-full bg-zinc-950 border border-zinc-850 hover:bg-zinc-900 text-zinc-400 hover:text-zinc-200 text-xs font-bold py-2 rounded transition-all flex items-center justify-center gap-1.5 cursor-pointer"
            >
              <FlaskConical className="h-3.5 w-3.5" />
              Load Mock Result
            </button>
          </div>

        </div>

        <div className="text-[9px] text-zinc-600 border-t border-zinc-800/60 pt-4 flex justify-between font-mono">
          <span>Client Encryption Locked</span>
          <span>v1.0.0</span>
        </div>
      </aside>

      {/* Execution Canvas Area */}
      <main className="flex-1 overflow-y-auto p-8 flex justify-center">
        <div className="max-w-5xl w-full space-y-6">
          
          {/* Header */}
          <div className="border-b border-zinc-800/60 pb-5">
            <h2 className="text-lg font-bold text-zinc-100 tracking-tight">Swarm Execution Console</h2>
            <p className="text-xs text-zinc-500 mt-1">Initialize automated patch resolution and track active pipelines.</p>
          </div>

          {/* Workspace Layout */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
            
            {/* Input Workspace Container */}
            <section className="bg-zinc-900/40 border border-zinc-800/80 rounded-lg p-5 space-y-4">
              <span className="text-[10px] font-bold text-zinc-400 uppercase tracking-wider flex items-center gap-2">
                <Code className="h-3.5 w-3.5" /> Target Issue Context
              </span>

              <form onSubmit={handleLaunchSwarm} className="space-y-3.5">
                <div className="space-y-1">
                  <span className="text-[10px] font-medium text-zinc-500 uppercase">GitHub Issue URL</span>
                  <input
                    type="url"
                    required
                    placeholder="https://github.com/org/repo/issues/10"
                    disabled={isRunning}
                    value={issueUrl}
                    onChange={(e) => setIssueUrl(e.target.value)}
                    className="w-full bg-zinc-950 border border-zinc-850 rounded px-3 py-2 text-xs text-zinc-200 focus:outline-none focus:border-zinc-700 transition-all font-mono"
                  />
                </div>

                <div className="space-y-1">
                  <span className="text-[10px] font-medium text-zinc-500 uppercase">Issue Title</span>
                  <input
                    type="text"
                    required
                    placeholder="e.g., Fix overflow bounds checks"
                    disabled={isRunning}
                    value={issueTitle}
                    onChange={(e) => setIssueTitle(e.target.value)}
                    className="w-full bg-zinc-950 border border-zinc-850 rounded px-3 py-2 text-xs text-zinc-200 focus:outline-none focus:border-zinc-700 transition-all"
                  />
                </div>

                <div className="space-y-1">
                  <span className="text-[10px] font-medium text-zinc-500 uppercase">Issue Description</span>
                  <textarea
                    required
                    rows={5}
                    placeholder="Provide full description markdown context..."
                    disabled={isRunning}
                    value={issueBody}
                    onChange={(e) => setIssueBody(e.target.value)}
                    className="w-full bg-zinc-950 border border-zinc-850 rounded px-3 py-2 text-xs text-zinc-200 focus:outline-none focus:border-zinc-700 transition-all resize-none"
                  />
                </div>

                <motion.button
                  whileHover={{ scale: 1.005 }}
                  whileTap={{ scale: 0.995 }}
                  type="submit"
                  disabled={isRunning || !issueUrl || !issueTitle || !issueBody}
                  className="w-full bg-zinc-100 hover:bg-zinc-200 disabled:bg-zinc-900 disabled:text-zinc-600 disabled:opacity-50 text-zinc-950 font-bold py-2.5 rounded text-xs transition-colors flex items-center justify-center gap-1.5 cursor-pointer"
                >
                  {isRunning ? (
                    <>
                      <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                      Resolving...
                    </>
                  ) : (
                    <>
                      <Play className="h-3.5 w-3.5 fill-current" />
                      Initialize Resolution
                    </>
                  )}
                </motion.button>
              </form>
            </section>

            {/* Live Swarm Monitor Container */}
            <section className="bg-zinc-900/40 border border-zinc-800/80 rounded-lg p-5 space-y-4">
              <span className="text-[10px] font-bold text-zinc-400 uppercase tracking-wider flex items-center gap-2">
                <Cpu className="h-3.5 w-3.5" /> Pipeline Monitor
              </span>

              <motion.div 
                variants={containerVariants}
                initial="hidden"
                animate="show"
                className="grid grid-cols-1 sm:grid-cols-2 gap-3"
              >
                {STEPS.map((step, index) => {
                  const isCompleted = completedStates.includes(step.key);
                  const isCurrent = isRunning && currentStateIdx === index;
                  const IconComponent = step.icon;

                  return (
                    <motion.div
                      key={step.key}
                      variants={itemVariants}
                      whileHover={{ scale: 1.01 }}
                      className={`border rounded p-3.5 transition-all flex flex-col justify-between h-28 relative overflow-hidden ${
                        isCompleted 
                          ? 'border-emerald-800/40 bg-emerald-950/5' 
                          : isCurrent
                          ? 'border-zinc-600 bg-zinc-900'
                          : 'border-zinc-850/80 bg-zinc-950/20 opacity-50'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className={`text-[10px] font-semibold tracking-wider uppercase ${isCompleted ? 'text-emerald-500' : isCurrent ? 'text-zinc-300' : 'text-zinc-600'}`}>
                          Phase 0{index + 1}
                        </span>
                        {isCompleted ? (
                          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                        ) : isCurrent ? (
                          <span className="h-1.5 w-1.5 rounded-full bg-zinc-300 animate-ping" />
                        ) : (
                          <span className="h-1.5 w-1.5 rounded-full bg-zinc-800" />
                        )}
                      </div>

                      <div>
                        <div className="flex items-center gap-1.5">
                          <IconComponent className={`h-3.5 w-3.5 ${isCompleted ? 'text-emerald-500' : isCurrent ? 'text-zinc-200' : 'text-zinc-650'}`} />
                          <h4 className="text-xs font-bold text-zinc-350">{step.label}</h4>
                        </div>
                        <p className="text-[10px] text-zinc-500 leading-normal pt-1">{step.description}</p>
                      </div>
                    </motion.div>
                  );
                })}
              </motion.div>
            </section>
          </div>

          {/* Results Display */}
          {executionResult ? (
            <section className="bg-zinc-900/40 border border-zinc-800/80 rounded-lg p-5">
              <ExecutionResults data={executionResult} />
            </section>
          ) : (
            <section className="bg-zinc-900/40 border border-zinc-800/80 rounded-lg p-5 space-y-3">
              <div className="flex justify-between items-center">
                <span className="text-[10px] font-bold text-zinc-400 uppercase tracking-wider flex items-center gap-2">
                  <Terminal className="h-3.5 w-3.5" /> Execution Log
                </span>
              </div>

              <div className="bg-zinc-950 border border-zinc-850 rounded p-4 font-mono text-[11px] text-zinc-400 h-64 overflow-y-auto space-y-1">
                {terminalLogs.length === 0 ? (
                  <span className="text-zinc-600 italic">Logs empty. Launch resolution process above to begin.</span>
                ) : (
                  terminalLogs.map((log, idx) => (
                    <div key={idx} className="whitespace-pre-wrap select-text">{log}</div>
                  ))
                )}
              </div>
            </section>
          )}

        </div>
      </main>
    </div>
  );
}
