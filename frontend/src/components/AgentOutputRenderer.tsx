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
      className="text-xs px-2.5 py-1 rounded-md border border-elevated bg-elevated hover:bg-elevated text-secondary hover:text-ink transition"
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
    <div className="rounded-xl border border-line overflow-hidden bg-deeper">
      <div className="flex items-center justify-between bg-surface px-3 py-2 border-b border-line gap-2 overflow-x-auto">
        <div className="flex items-center gap-1.5">
          {files.map((file, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => setActiveIndex(idx)}
              className={`px-3 py-1.5 rounded-lg text-xs font-mono transition whitespace-nowrap ${
                idx === activeIndex
                  ? "bg-accent text-white font-medium"
                  : "text-muted hover:text-ink hover:bg-elevated"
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
            className="text-xs px-2.5 py-1 rounded-md bg-accent hover:bg-accenthover text-white transition"
          >
            Download
          </button>
        </div>
      </div>

      {current.description && (
        <div className="px-4 py-2 text-xs text-muted bg-surface/60 border-b border-line">
          {current.description}
        </div>
      )}

      <pre className="p-4 text-xs font-mono text-ink overflow-x-auto max-h-96 leading-relaxed">
        <code>{current.code}</code>
      </pre>
    </div>
  );
}

function PriorityBadge({ priority }: { priority?: string }) {
  const p = (priority || "MEDIUM").toUpperCase();
  const styles =
    p === "HIGH" || p === "CRITICAL"
      ? "bg-danger/10 text-danger border-danger/30"
      : p === "LOW"
      ? "bg-surface text-muted border-line"
      : "bg-warning/10 text-warning border-warning/30";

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
            className="text-xs text-accent hover:text-accenthover font-medium"
          >
            ← Back to Formatted View
          </button>
        </div>
        <pre className="text-xs bg-deeper text-ink p-4 rounded-xl overflow-x-auto max-h-96">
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
        <div className="bg-surface border border-line rounded-xl p-4">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
            <h3 className="text-base font-bold text-ink">
              {req.project_name || "Project Specification"}
            </h3>
            <span className="text-xs font-medium px-2.5 py-0.5 rounded-full bg-accent/10 text-accent border border-accent/30">
              {req.has_ui ? "Full-Stack Web App" : "Backend / API Service"}
            </span>
          </div>
          <p className="text-sm text-secondary leading-relaxed">{req.summary}</p>

          {Array.isArray(req.user_roles) && req.user_roles.length > 0 && (
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-muted">User Roles:</span>
              {req.user_roles.map((role: string, i: number) => (
                <span
                  key={i}
                  className="text-xs bg-base border border-line text-secondary px-2.5 py-0.5 rounded-md font-medium"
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
            <h4 className="text-xs font-bold uppercase tracking-wider text-muted mb-2.5">
              Core Features ({req.features.length})
            </h4>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {req.features.map((feat: any, idx: number) => (
                <div
                  key={idx}
                  className="border border-line rounded-xl p-3.5 bg-surface hover:border-accent/40 transition"
                >
                  <div className="flex items-start justify-between gap-2 mb-1">
                    <span className="text-sm font-semibold text-ink">
                      <span className="text-xs font-mono text-accent mr-1.5">
                        {feat.id || `FEAT-${idx + 1}`}
                      </span>
                      {feat.name}
                    </span>
                    <PriorityBadge priority={feat.priority} />
                  </div>
                  <p className="text-xs text-secondary leading-relaxed">{feat.description}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Tech Stack Pills */}
        {typeof stack === "object" && Object.keys(stack).length > 0 && (
          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-muted mb-2.5">
              Recommended Tech Stack
            </h4>
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-2.5">
              {Object.entries(stack).map(([layer, items]) =>
                Array.isArray(items) && items.length > 0 ? (
                  <div key={layer} className="bg-surface border border-line rounded-lg p-3">
                    <div className="text-[11px] font-bold uppercase text-muted mb-1.5">
                      {layer}
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {items.map((tech: string, i: number) => (
                        <span
                          key={i}
                          className="text-xs bg-base border border-line text-secondary px-2 py-0.5 rounded font-medium"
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
              <div className="bg-success/5 border border-success/20 rounded-xl p-3.5">
                <div className="text-xs font-bold text-success mb-1.5">
                  Non-Functional Requirements
                </div>
                <ul className="list-disc list-inside text-xs text-secondary space-y-1">
                  {req.non_functional_requirements.map((item: string, i: number) => (
                    <li key={i}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
            {req.constraints?.length > 0 && (
              <div className="bg-warning/5 border border-warning/20 rounded-xl p-3.5">
                <div className="text-xs font-bold text-warning mb-1.5">Constraints</div>
                <ul className="list-disc list-inside text-xs text-secondary space-y-1">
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
            className="text-xs text-muted hover:text-secondary"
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
          <div className="flex flex-wrap items-center gap-3 bg-surface border border-line rounded-xl p-3.5">
            <span className="text-xs font-semibold text-secondary">Design System:</span>
            {Object.entries(spec.design_system).map(([k, v]) => (
              <span
                key={k}
                className="text-xs bg-base border border-line px-2.5 py-1 rounded-md text-secondary"
              >
                <strong className="capitalize">{k.replace("_", " ")}:</strong> {String(v)}
              </span>
            ))}
          </div>
        )}

        {Array.isArray(spec.screens) && spec.screens.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {spec.screens.map((screen: any, i: number) => (
              <div key={i} className="border border-line rounded-xl p-3.5 bg-surface">
                <div className="flex items-center justify-between mb-1">
                  <span className="font-semibold text-sm text-ink">{screen.name}</span>
                  {screen.route && (
                    <code className="text-xs bg-base text-accent px-2 py-0.5 rounded border border-line">
                      {screen.route}
                    </code>
                  )}
                </div>
                <p className="text-xs text-secondary">{screen.purpose || screen.description}</p>
              </div>
            ))}
          </div>
        )}

        {Array.isArray(spec.frontend_files) && spec.frontend_files.length > 0 && (
          <div className="space-y-2">
            <h4 className="text-xs font-bold uppercase tracking-wider text-muted">
              Generated Frontend Components
            </h4>
            <CodeFilesViewer files={spec.frontend_files} />
          </div>
        )}

        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => setShowRaw(true)}
            className="text-xs text-muted hover:text-secondary"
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
              <div key={idx} className="border border-line rounded-xl overflow-hidden bg-surface">
                <div className="bg-elevated text-ink px-3.5 py-2 text-xs font-mono font-semibold flex justify-between">
                  <span>{table.name}</span>
                  <span className="text-muted">{table.columns?.length || 0} cols</span>
                </div>
                <div className="divide-y divide-line text-xs">
                  {(table.columns || []).map((col: any, cIdx: number) => (
                    <div key={cIdx} className="px-3.5 py-2 flex items-center justify-between">
                      <span className="font-mono font-medium text-ink">{col.name}</span>
                      <span className="font-mono text-muted">{col.type}</span>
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
            className="text-xs text-muted hover:text-secondary"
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
          <div className="rounded-xl border border-danger/30 bg-danger/10 p-4 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-danger">
                Failure report → sent back to backend developer
              </span>
              <span className="text-[11px] font-mono bg-danger/10 text-danger border border-danger/30 px-2 py-0.5 rounded-full">
                {bugReport.failing_tests?.length || 0} failing test(s)
              </span>
            </div>
            {Array.isArray(bugReport.failing_tests) && bugReport.failing_tests.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {bugReport.failing_tests.map((test: string, i: number) => (
                  <span key={i} className="text-[11px] font-mono bg-base border border-danger/30 text-danger px-2 py-0.5 rounded">
                    {test}
                  </span>
                ))}
              </div>
            )}
            {Array.isArray(bugReport.files_involved) && bugReport.files_involved.length > 0 && (
              <div className="text-xs text-secondary">
                <strong>Files involved:</strong>{" "}
                {bugReport.files_involved.map((f: string, i: number) => (
                  <span key={i} className="font-mono mr-2">
                    {f}
                  </span>
                ))}
              </div>
            )}
            {bugReport.fix_description && (
              <p className="text-xs text-secondary bg-base border border-danger/20 rounded p-2">
                <strong>Fix description:</strong> {bugReport.fix_description}
              </p>
            )}
          </div>
        )}
        {execResult && (
          <div className="rounded-xl border border-line bg-deeper text-ink p-4 space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-mono text-muted">{execResult.command || "pytest -v"}</span>
              <span
                className={`px-2 py-0.5 rounded font-medium ${
                  execResult.exit_code === 0
                    ? "bg-success/20 text-success"
                    : "bg-danger/20 text-danger"
                }`}
              >
                Exit Code: {execResult.exit_code}
              </span>
            </div>
            {execResult.stdout && (
              <pre className="text-xs font-mono whitespace-pre-wrap text-success max-h-72 overflow-y-auto">
                {execResult.stdout}
              </pre>
            )}
            {execResult.stderr && (
              <pre className="text-xs font-mono whitespace-pre-wrap text-danger max-h-48 overflow-y-auto">
                {execResult.stderr}
              </pre>
            )}
          </div>
        )}
        {Array.isArray(files) && files.length > 0 ? (
          <CodeFilesViewer files={files} />
        ) : (
          <pre className="text-xs bg-deeper text-ink p-4 rounded-xl overflow-x-auto max-h-96">
            {JSON.stringify(payload, null, 2)}
          </pre>
        )}
        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => setShowRaw(true)}
            className="text-xs text-muted hover:text-secondary"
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
        <div className="flex flex-wrap items-center justify-between gap-3 bg-surface border border-line rounded-xl p-4">
          <div>
            <div className="text-xs text-muted uppercase font-semibold">Overall Risk Level</div>
            <div className="mt-1">
              <PriorityBadge priority={report.overall_risk_level} />
            </div>
          </div>
          <div className="text-right">
            <div className="text-xs text-muted uppercase font-semibold">Security Score</div>
            <div className="text-xl font-bold text-ink">{report.security_score ?? 0} / 100</div>
          </div>
        </div>

        {Array.isArray(report.vulnerabilities) && report.vulnerabilities.length > 0 && (
          <div className="space-y-2.5">
            {report.vulnerabilities.map((v: any, i: number) => (
              <div key={i} className="border border-danger/30 bg-danger/5 rounded-xl p-3.5 space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-ink">
                    {v.id}: {v.category}
                  </span>
                  <PriorityBadge priority={v.severity} />
                </div>
                <p className="text-xs text-secondary">{v.issue}</p>
                <p className="text-xs text-success bg-base border border-success/20 rounded p-2">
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
            className="text-xs text-muted hover:text-secondary"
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
            className="text-xs text-muted hover:text-secondary"
          >
            View Raw JSON
          </button>
        </div>
      </div>
    );
  }

  return (
    <pre className="text-xs bg-deeper text-ink p-4 rounded-xl overflow-x-auto max-h-96">
      {JSON.stringify(data, null, 2)}
    </pre>
  );
}
