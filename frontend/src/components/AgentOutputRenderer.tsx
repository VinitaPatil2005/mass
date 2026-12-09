import { useState } from "react";

interface CodeFile {
  filename: string;
  description?: string;
  code: string;
}

interface AgentOutputRendererProps {
  agent?: string;
  data?: Record<string, any>;
}

function CopyButton({ text, label = "Copy" }: { text: string; label?: string }) {
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  return (
    <button
      type="button"
      onClick={handleCopy}
      className="text-xs px-2.5 py-1 rounded-md border border-slate-700 bg-slate-800 hover:bg-slate-700 text-slate-200 transition"
    >
      {copied ? "✓ Copied" : label}
    </button>
  );
}

function CodeFilesViewer({ files }: { files: CodeFile[] }) {
  const [activeIndex, setActiveIndex] = useState(0);
  if (!files || files.length === 0) return null;

  const current = files[activeIndex] || files[0];

  function handleDownload(file: CodeFile) {
    const blob = new Blob([file.code], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = file.filename.split("/").pop() || "code.txt";
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="rounded-xl border border-slate-200 overflow-hidden bg-slate-950">
      <div className="flex items-center justify-between bg-slate-900 px-3 py-2 border-b border-slate-800 gap-2 overflow-x-auto">
        <div className="flex items-center gap-1.5">
          {files.map((file, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => setActiveIndex(idx)}
              className={`px-3 py-1.5 rounded-lg text-xs font-mono transition whitespace-nowrap ${
                idx === activeIndex
                  ? "bg-indigo-600 text-white font-medium"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800"
              }`}
            >
              {file.filename}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <CopyButton text={current.code} />
          <button
            type="button"
            onClick={() => handleDownload(current)}
            className="text-xs px-2.5 py-1 rounded-md bg-indigo-600 hover:bg-indigo-500 text-white transition"
          >
            Download
          </button>
        </div>
      </div>

      {current.description && (
        <div className="px-4 py-2 text-xs text-slate-400 bg-slate-900/60 border-b border-slate-800">
          {current.description}
        </div>
      )}

      <pre className="p-4 text-xs font-mono text-slate-100 overflow-x-auto max-h-96 leading-relaxed">
        <code>{current.code}</code>
      </pre>
    </div>
  );
}

function PriorityBadge({ priority }: { priority?: string }) {
  const p = (priority || "MEDIUM").toUpperCase();
  const styles =
    p === "HIGH" || p === "CRITICAL"
      ? "bg-rose-50 text-rose-700 border-rose-200"
      : p === "LOW"
      ? "bg-slate-100 text-slate-600 border-slate-200"
      : "bg-amber-50 text-amber-700 border-amber-200";

  return (
    <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full border ${styles}`}>
      {p}
    </span>
  );
}

export default function AgentOutputRenderer({ agent, data }: AgentOutputRendererProps) {
  const [showRaw, setShowRaw] = useState(false);

  if (!data) return null;

  if (showRaw) {
    return (
      <div className="space-y-2">
        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => setShowRaw(false)}
            className="text-xs text-indigo-600 hover:text-indigo-800 font-medium"
          >
            ← Back to Formatted View
          </button>
        </div>
        <pre className="text-xs bg-slate-950 text-slate-100 p-4 rounded-xl overflow-x-auto max-h-96">
          {JSON.stringify(data, null, 2)}
        </pre>
      </div>
    );
  }

  // 1. REQUIREMENT ANALYST
  if (agent === "requirement_analyst" && data.requirements) {
    const req = data.requirements;
    const stack = req.tech_stack || {};

    return (
      <div className="space-y-5">
        <div className="bg-gradient-to-r from-indigo-50 to-slate-50 border border-indigo-100 rounded-xl p-4">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
            <h3 className="text-base font-bold text-slate-900">
              {req.project_name || "Project Specification"}
            </h3>
            <span className="text-xs font-medium px-2.5 py-0.5 rounded-full bg-indigo-100 text-indigo-700">
              {req.has_ui ? "Full-Stack Web App" : "Backend / API Service"}
            </span>
          </div>
          <p className="text-sm text-slate-600 leading-relaxed">{req.summary}</p>

          {Array.isArray(req.user_roles) && req.user_roles.length > 0 && (
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-slate-500">User Roles:</span>
              {req.user_roles.map((role: string, i: number) => (
                <span
                  key={i}
                  className="text-xs bg-white border border-slate-200 text-slate-700 px-2.5 py-0.5 rounded-md font-medium"
                >
                  {role}
                </span>
              ))}
            </div>
          )}
        </div>

        {/* Features Grid */}
        {Array.isArray(req.features) && req.features.length > 0 && (
          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2.5">
              Core Features ({req.features.length})
            </h4>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {req.features.map((feat: any, idx: number) => (
                <div
                  key={idx}
                  className="border border-slate-200 rounded-xl p-3.5 bg-white hover:border-indigo-200 transition"
                >
                  <div className="flex items-start justify-between gap-2 mb-1">
                    <span className="text-sm font-semibold text-slate-800">
                      <span className="text-xs font-mono text-indigo-600 mr-1.5">
                        {feat.id || `FEAT-${idx + 1}`}
                      </span>
                      {feat.name}
                    </span>
                    <PriorityBadge priority={feat.priority} />
                  </div>
                  <p className="text-xs text-slate-600 leading-relaxed">{feat.description}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Tech Stack Pills */}
        {typeof stack === "object" && Object.keys(stack).length > 0 && (
          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2.5">
              Recommended Tech Stack
            </h4>
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-2.5">
              {Object.entries(stack).map(([layer, items]) =>
                Array.isArray(items) && items.length > 0 ? (
                  <div key={layer} className="bg-slate-50 border border-slate-200/80 rounded-lg p-3">
                    <div className="text-[11px] font-bold uppercase text-slate-400 mb-1.5">
                      {layer}
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {items.map((tech: string, i: number) => (
                        <span
                          key={i}
                          className="text-xs bg-white border border-slate-200 text-slate-800 px-2 py-0.5 rounded font-medium"
                        >
                          {tech}
                        </span>
                      ))}
                    </div>
                  </div>
                ) : null
              )}
            </div>
          </div>
        )}

        {/* NFRs & Constraints */}
        {(req.non_functional_requirements?.length > 0 || req.constraints?.length > 0) && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
            {req.non_functional_requirements?.length > 0 && (
              <div className="bg-emerald-50/50 border border-emerald-100 rounded-xl p-3.5">
                <div className="text-xs font-bold text-emerald-900 mb-1.5">
                  Non-Functional Requirements
                </div>
                <ul className="list-disc list-inside text-xs text-emerald-800 space-y-1">
                  {req.non_functional_requirements.map((item: string, i: number) => (
                    <li key={i}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
            {req.constraints?.length > 0 && (
              <div className="bg-amber-50/50 border border-amber-100 rounded-xl p-3.5">
                <div className="text-xs font-bold text-amber-900 mb-1.5">Constraints</div>
                <ul className="list-disc list-inside text-xs text-amber-800 space-y-1">
                  {req.constraints.map((item: string, i: number) => (
                    <li key={i}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => setShowRaw(true)}
            className="text-xs text-slate-400 hover:text-slate-600"
          >
            View Raw JSON
          </button>
        </div>
      </div>
    );
  }

  // 2. UI/UX DESIGNER
  if (agent === "uiux_designer" && data.ui_ux_spec) {
    const spec = data.ui_ux_spec;
    return (
      <div className="space-y-4">
        {spec.design_system && (
          <div className="flex flex-wrap items-center gap-3 bg-slate-50 border border-slate-200 rounded-xl p-3.5">
            <span className="text-xs font-semibold text-slate-600">Design System:</span>
            {Object.entries(spec.design_system).map(([k, v]) => (
              <span
                key={k}
                className="text-xs bg-white border border-slate-200 px-2.5 py-1 rounded-md text-slate-700"
              >
                <strong className="capitalize">{k.replace("_", " ")}:</strong> {String(v)}
              </span>
            ))}
          </div>
        )}

        {Array.isArray(spec.screens) && spec.screens.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {spec.screens.map((screen: any, i: number) => (
              <div key={i} className="border border-slate-200 rounded-xl p-3.5 bg-white">
                <div className="flex items-center justify-between mb-1">
                  <span className="font-semibold text-sm text-slate-800">{screen.name}</span>
                  {screen.route && (
                    <code className="text-xs bg-slate-100 text-indigo-600 px-2 py-0.5 rounded">
                      {screen.route}
                    </code>
                  )}
                </div>
                <p className="text-xs text-slate-600">{screen.purpose || screen.description}</p>
              </div>
            ))}
          </div>
        )}

        {Array.isArray(spec.frontend_files) && spec.frontend_files.length > 0 && (
          <div className="space-y-2">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Generated Frontend Components
            </h4>
            <CodeFilesViewer files={spec.frontend_files} />
          </div>
        )}

        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => setShowRaw(true)}
            className="text-xs text-slate-400 hover:text-slate-600"
          >
            View Raw JSON
          </button>
        </div>
      </div>
    );
  }

  // 3. DATABASE DESIGNER
  if (agent === "database_designer" && data.database_schema) {
    const schema = data.database_schema;
    return (
      <div className="space-y-4">
        {Array.isArray(schema.tables) && schema.tables.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {schema.tables.map((table: any, idx: number) => (
              <div key={idx} className="border border-slate-200 rounded-xl overflow-hidden bg-white">
                <div className="bg-slate-800 text-white px-3.5 py-2 text-xs font-mono font-semibold flex justify-between">
                  <span>{table.name}</span>
                  <span className="text-slate-400">{table.columns?.length || 0} cols</span>
                </div>
                <div className="divide-y divide-slate-100 text-xs">
                  {(table.columns || []).map((col: any, cIdx: number) => (
                    <div key={cIdx} className="px-3.5 py-2 flex items-center justify-between">
                      <span className="font-mono font-medium text-slate-800">{col.name}</span>
                      <span className="font-mono text-slate-500">{col.type}</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}

        {schema.sql_ddl && (
          <CodeFilesViewer
            files={[{ filename: "schema.sql", description: "Generated Database DDL", code: schema.sql_ddl }]}
          />
        )}

        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => setShowRaw(true)}
            className="text-xs text-slate-400 hover:text-slate-600"
          >
            View Raw JSON
          </button>
        </div>
      </div>
    );
  }

  // 4. BACKEND DEVELOPER & TESTER
  if ((agent === "backend_developer" || agent === "tester") && (data.backend_code || data.test_suite)) {
    const payload = data.backend_code || data.test_suite;
    const files = payload?.files || payload?.test_files || [];
    const execResult = data.execution_result;
    const bugReport = data.bug_report;
    return (
      <div className="space-y-4">
        {bugReport && (
          <div className="rounded-xl border border-rose-200 bg-rose-50/50 p-4 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-rose-800">
                Failure report → sent back to backend developer
              </span>
              <span className="text-[11px] font-mono bg-rose-100 text-rose-700 border border-rose-200 px-2 py-0.5 rounded-full">
                {bugReport.failing_tests?.length || 0} failing test(s)
              </span>
            </div>
            {Array.isArray(bugReport.failing_tests) && bugReport.failing_tests.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {bugReport.failing_tests.map((test: string, i: number) => (
                  <span key={i} className="text-[11px] font-mono bg-white border border-rose-200 text-rose-700 px-2 py-0.5 rounded">
                    {test}
                  </span>
                ))}
              </div>
            )}
            {Array.isArray(bugReport.files_involved) && bugReport.files_involved.length > 0 && (
              <div className="text-xs text-slate-600">
                <strong>Files involved:</strong>{" "}
                {bugReport.files_involved.map((f: string, i: number) => (
                  <span key={i} className="font-mono mr-2">
                    {f}
                  </span>
                ))}
              </div>
            )}
            {bugReport.fix_description && (
              <p className="text-xs text-slate-700 bg-white border border-rose-100 rounded p-2">
                <strong>Fix description:</strong> {bugReport.fix_description}
              </p>
            )}
          </div>
        )}
        {execResult && (
          <div className="rounded-xl border border-slate-800 bg-slate-950 text-slate-100 p-4 space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-mono text-slate-400">{execResult.command || "pytest -v"}</span>
              <span
                className={`px-2 py-0.5 rounded font-medium ${
                  execResult.exit_code === 0
                    ? "bg-emerald-500/20 text-emerald-300"
                    : "bg-rose-500/20 text-rose-300"
                }`}
              >
                Exit Code: {execResult.exit_code}
              </span>
            </div>
            {execResult.stdout && (
              <pre className="text-xs font-mono whitespace-pre-wrap text-emerald-200 max-h-72 overflow-y-auto">
                {execResult.stdout}
              </pre>
            )}
            {execResult.stderr && (
              <pre className="text-xs font-mono whitespace-pre-wrap text-rose-300 max-h-48 overflow-y-auto">
                {execResult.stderr}
              </pre>
            )}
          </div>
        )}
        {Array.isArray(files) && files.length > 0 ? (
          <CodeFilesViewer files={files} />
        ) : (
          <pre className="text-xs bg-slate-950 text-slate-100 p-4 rounded-xl overflow-x-auto max-h-96">
            {JSON.stringify(payload, null, 2)}
          </pre>
        )}
        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => setShowRaw(true)}
            className="text-xs text-slate-400 hover:text-slate-600"
          >
            View Raw JSON
          </button>
        </div>
      </div>
    );
  }

  // 5. SECURITY AUDITOR
  if (agent === "security_auditor" && data.security_report) {
    const report = data.security_report;
    return (
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 bg-slate-50 border border-slate-200 rounded-xl p-4">
          <div>
            <div className="text-xs text-slate-500 uppercase font-semibold">Overall Risk Level</div>
            <div className="mt-1">
              <PriorityBadge priority={report.overall_risk_level} />
            </div>
          </div>
          <div className="text-right">
            <div className="text-xs text-slate-500 uppercase font-semibold">Security Score</div>
            <div className="text-xl font-bold text-slate-900">{report.security_score ?? 0} / 100</div>
          </div>
        </div>

        {Array.isArray(report.vulnerabilities) && report.vulnerabilities.length > 0 && (
          <div className="space-y-2.5">
            {report.vulnerabilities.map((v: any, i: number) => (
              <div key={i} className="border border-rose-200 bg-rose-50/40 rounded-xl p-3.5 space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-900">
                    {v.id}: {v.category}
                  </span>
                  <PriorityBadge priority={v.severity} />
                </div>
                <p className="text-xs text-slate-700">{v.issue}</p>
                <p className="text-xs text-emerald-800 bg-emerald-50 border border-emerald-200 rounded p-2">
                  <strong>Fix:</strong> {v.remediation}
                </p>
              </div>
            ))}
          </div>
        )}

        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => setShowRaw(true)}
            className="text-xs text-slate-400 hover:text-slate-600"
          >
            View Raw JSON
          </button>
        </div>
      </div>
    );
  }

  // 6. DOCUMENTATION OR GENERIC FALLBACK
  if (agent === "documentation" && data.documentation) {
    const doc = data.documentation;
    const readmeText = typeof doc === "string" ? doc : doc.readme_markdown || JSON.stringify(doc, null, 2);
    return (
      <div className="space-y-3">
        <CodeFilesViewer
          files={[{ filename: "README.md", description: "Project Documentation", code: readmeText }]}
        />
        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => setShowRaw(true)}
            className="text-xs text-slate-400 hover:text-slate-600"
          >
            View Raw JSON
          </button>
        </div>
      </div>
    );
  }

  return (
    <pre className="text-xs bg-slate-950 text-slate-100 p-4 rounded-xl overflow-x-auto max-h-96">
      {JSON.stringify(data, null, 2)}
    </pre>
  );
}