import ReactMarkdown from "react-markdown";
import { motion } from "framer-motion";
import { Check, AlertCircle, ExternalLink, Terminal } from "lucide-react";

export interface ExecutionResultsData {
  is_resolved?: boolean;
  pr_url?: string | null;
  test_results?: string;
  iteration_count?: number;
  tests_passed?: boolean;
  patch?: string;
  plan?: string;
}

export interface ExecutionResultsProps {
  data: ExecutionResultsData;
}

export default function ExecutionResults({ data }: ExecutionResultsProps) {
  const { is_resolved = false, pr_url, test_results = "", iteration_count = 0, patch, plan } = data;

  const showPrButton = pr_url && typeof pr_url === "string" && pr_url.startsWith("http");

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div
        className={`flex items-center gap-3 p-4 rounded-lg border ${
          is_resolved
            ? "bg-emerald-950/20 border-emerald-800/40 text-emerald-400"
            : "bg-amber-950/20 border-amber-800/40 text-amber-400"
        }`}
      >
        {is_resolved ? (
          <Check className="h-5 w-5 shrink-0 stroke-[2.5]" />
        ) : (
          <AlertCircle className="h-5 w-5 shrink-0" />
        )}
        <div className="flex-1 flex justify-between items-center">
          <div>
            <h4 className="font-bold text-sm">
              {is_resolved ? "Swarm Resolution Complete" : "Swarm Halted - Tests Failed"}
            </h4>
            <p className="text-xs text-zinc-500 mt-0.5">
              Completed in {iteration_count} iterations
            </p>
          </div>
        </div>
      </div>

      {/* PR Button */}
      {showPrButton && (
        <motion.div
          whileHover={{ y: -2, scale: 1.01 }}
          whileTap={{ scale: 0.99 }}
          className="flex"
        >
          <a
            href={pr_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-2 bg-zinc-100 hover:bg-zinc-200 text-zinc-950 text-xs font-bold px-5 py-2.5 rounded transition-colors shadow-sm"
          >
            Review Pull Request
            <ExternalLink className="h-3.5 w-3.5 stroke-[2.5]" />
          </a>
        </motion.div>
      )}

      {/* Test Logs Terminal */}
      <div className="space-y-2">
        <div className="flex items-center gap-2 text-xs font-semibold text-zinc-400 uppercase tracking-wider">
          <Terminal className="h-3.5 w-3.5" />
          <span>Execution Log</span>
        </div>
        <div className="bg-zinc-950 border border-zinc-800/80 rounded p-4 font-mono text-[11px] text-zinc-300 h-64 overflow-y-auto space-y-1 scrollbar-thin">
          {test_results ? (
            <pre className="whitespace-pre-wrap select-text leading-relaxed text-zinc-400">{test_results}</pre>
          ) : (
            <span className="text-zinc-600 italic">No execution logs output.</span>
          )}
        </div>
      </div>

      {/* Patch / Plan Grid */}
      {(patch || plan) && (
        <div className="space-y-4 pt-2">
          {plan && (
            <div className="space-y-2">
              <span className="text-xs font-semibold text-zinc-400 uppercase tracking-wider">Resolution Plan</span>
              <div className="bg-zinc-900/50 border border-zinc-800/80 rounded p-4 text-xs text-zinc-300 prose prose-invert max-w-none">
                <ReactMarkdown>{plan}</ReactMarkdown>
              </div>
            </div>
          )}
          {patch && (
            <div className="space-y-2">
              <span className="text-xs font-semibold text-zinc-400 uppercase tracking-wider">Patch Diff</span>
              <div className="bg-zinc-950 border border-zinc-800/80 rounded p-4 font-mono text-[11px] text-zinc-300 overflow-x-auto">
                <ReactMarkdown>{`\`\`\`diff\n${patch}\n\`\`\``}</ReactMarkdown>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
