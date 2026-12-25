import { KeyVault } from "@/components/settings/KeyVault";

export default function SettingsPage() {
  return (
    <div className="flex flex-col gap-7">
      <header>
        <h1 className="page-title">API Keys</h1>
        <p className="page-sub">Saved encrypted on the server. Paste once — the browser never holds your key after saving.</p>
      </header>
      <div className="card" aria-label="student key guide" style={{ maxWidth: 720 }}>
        <div className="card-label">Student setup — low cost, runs on your computer</div>
        <ol style={{ margin: "10px 0 0", paddingLeft: 22, listStyle: "decimal", color: "var(--muted)", fontSize: 13.5, lineHeight: 1.55 }}>
          <li>Create a free key: Gemini at aistudio.google.com/apikey, Groq at console.groq.com/keys, or OpenRouter at openrouter.ai/keys.</li>
          <li>Prefer a Flash / Flash-Lite or Groq open model. Free tiers have daily request caps, so keep Student mode on.</li>
          <li>Leave search on DuckDuckGo. Wikipedia and OpenAlex paper search need no key.</li>
          <li>Save the key here, then start a question on New Research. Keys stay on this machine.</li>
        </ol>
      </div>
      <KeyVault />
    </div>
  );
}
