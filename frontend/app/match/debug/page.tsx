import Link from "next/link";

import { getBackendBaseUrl } from "../api";
import { MatchDebugSyncCard } from "../debug-sync-card";
import { MatchShell } from "../ui";

export default function MatchDebugPage() {
  return (
    <MatchShell activeTab="Input" footer="simple" mutedStatus>
      <main className="match-hero-page">
        <div className="match-hero-glow match-hero-glow-right" />
        <div className="match-hero-glow match-hero-glow-left" />
        <section className="match-input-section match-debug-section">
          <div className="match-heading is-compact">
            <h1>调试工具</h1>
            <p>这里可以直接从前端触发职位重抓，方便验证 Anthropic / Cohere 等招聘源是否拿到了新版详情字段。</p>
          </div>

          <section className="match-card match-debug-meta-card">
            <div className="match-debug-meta-row">
              <div>
                <span className="match-input-eyebrow">Backend</span>
                <strong>{getBackendBaseUrl()}</strong>
              </div>
              <Link href="/match/recommendations" className="match-button match-button-muted">
                返回推荐页
              </Link>
            </div>
            <p className="match-field-note">
              当前调试按钮会触发所有已配置招聘源的同步，而不是只重抓单个职位。
            </p>
          </section>

          <MatchDebugSyncCard />
        </section>
      </main>
    </MatchShell>
  );
}
