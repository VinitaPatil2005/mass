// File icons from Material Icon Theme (MIT) — https://github.com/PKief/vscode-material-icon-theme
// Assets live in /public/file-icons so they are served as-is and stay cacheable.

const ICON_BASE = "/file-icons";

const byExtension: Record<string, string> = {
  ts: "typescript.svg",
  mts: "typescript.svg",
  cts: "typescript.svg",
  tsx: "react_ts.svg",
  js: "javascript.svg",
  mjs: "javascript.svg",
  cjs: "javascript.svg",
  jsx: "react.svg",
  py: "python.svg",
  pyi: "python.svg",
  json: "json.svg",
  jsonc: "json.svg",
  sql: "database.svg",
  db: "database.svg",
  sqlite: "database.svg",
  sqlite3: "database.svg",
  md: "markdown.svg",
  mdx: "markdown.svg",
  css: "css.svg",
  scss: "sass.svg",
  sass: "sass.svg",
  html: "html.svg",
  htm: "html.svg",
  yml: "yaml.svg",
  yaml: "yaml.svg",
  toml: "toml.svg",
  sh: "console.svg",
  bash: "console.svg",
  zsh: "console.svg",
  lock: "lock.svg",
  svg: "image.svg",
  png: "image.svg",
  jpg: "image.svg",
  jpeg: "image.svg",
  gif: "image.svg",
  webp: "image.svg",
  ico: "image.svg",
  xml: "xml.svg",
  graphql: "graphql.svg",
  gql: "graphql.svg",
  prisma: "prisma.svg",
  ini: "settings.svg",
  cfg: "settings.svg",
  conf: "settings.svg",
  txt: "document.svg",
  log: "document.svg",
};

const byFilename: Record<string, string> = {
  "package.json": "nodejs.svg",
  "package-lock.json": "npm.svg",
  "yarn.lock": "lock.svg",
  "pnpm-lock.yaml": "lock.svg",
  "dockerfile": "docker.svg",
  "makefile": "makefile.svg",
  "license": "license.svg",
  "license.md": "license.svg",
  "license.txt": "license.svg",
  "copying": "license.svg",
  "readme": "readme.svg",
  "readme.md": "readme.svg",
  "readme.txt": "readme.svg",
  ".gitignore": "git.svg",
  ".gitattributes": "git.svg",
  ".gitmodules": "git.svg",
  ".editorconfig": "editorconfig.svg",
  ".eslintrc": "eslint.svg",
  ".eslintrc.js": "eslint.svg",
  ".eslintrc.cjs": "eslint.svg",
  ".eslintrc.json": "eslint.svg",
  ".prettierrc": "prettier.svg",
  ".prettierrc.json": "prettier.svg",
  "supabase.toml": "supabase.svg",
};

function extensionOf(name: string): string {
  const dot = name.lastIndexOf(".");
  if (dot <= 0) return "";
  return name.slice(dot + 1).toLowerCase();
}

/** Returns the public URL for the icon that matches a file name or path. */
export function fileIconSrc(path: string): string {
  const name = path.split("/").filter(Boolean).pop()?.toLowerCase() ?? "";
  const extension = extensionOf(name);

  const exact = byFilename[name];
  if (exact) return `${ICON_BASE}/${exact}`;

  if (name.startsWith(".env")) return `${ICON_BASE}/settings.svg`;
  if (name.startsWith("docker-compose")) return `${ICON_BASE}/docker.svg`;
  if (name.startsWith("tsconfig") && extension === "json") return `${ICON_BASE}/tsconfig.svg`;
  if (name.startsWith("vite.config.")) return `${ICON_BASE}/vite.svg`;
  if (name.startsWith("tailwind.config.")) return `${ICON_BASE}/tailwindcss.svg`;
  if (name.startsWith(".eslintrc") || name.startsWith("eslint.config.")) return `${ICON_BASE}/eslint.svg`;
  if (name.startsWith(".prettierrc") || name.startsWith("prettier.config.")) {
    return `${ICON_BASE}/prettier.svg`;
  }
  if (name.endsWith(".config.js") || name.endsWith(".config.ts") || name.endsWith(".config.mjs")) {
    return `${ICON_BASE}/settings.svg`;
  }
  if (name.startsWith("readme")) return `${ICON_BASE}/readme.svg`;
  if (name.startsWith("license") || name.startsWith("licence")) return `${ICON_BASE}/license.svg`;
  if (name.startsWith("requirements") && extension === "txt") return `${ICON_BASE}/python.svg`;

  const isTest = name.includes(".test.") || name.includes(".spec.");
  if (isTest) {
    if (["ts", "tsx", "mts", "cts"].includes(extension)) return `${ICON_BASE}/test-ts.svg`;
    if (["js", "jsx", "mjs", "cjs"].includes(extension)) return `${ICON_BASE}/test-js.svg`;
  }

  const mapped = byExtension[extension];
  return `${ICON_BASE}/${mapped ?? "document.svg"}`;
}

/** Generic folder icons from vscode-icons (MIT), with open/closed states. */
export function folderIconSrc(open: boolean): string {
  return `${ICON_BASE}/${open ? "default_folder_opened.svg" : "default_folder.svg"}`;
}
