import Link from "next/link";

export function Wordmark() {
  return (
    <Link href="/" className="wordmark">
      <span className="burst" aria-hidden="true">
        <i style={{ height: 4 }} />
        <i style={{ height: 4 }} />
        <i style={{ height: 10 }} />
        <i style={{ height: 14 }} />
        <i style={{ height: 7 }} />
        <i style={{ height: 4 }} />
      </span>
      subvocal
    </Link>
  );
}

export function SiteHeader() {
  return (
    <header className="site-header">
      <div className="row">
        <Wordmark />
        <nav className="site-nav" aria-label="Site">
          <Link href="/product">Product</Link>
          <Link href="/docs">Docs</Link>
          <Link href="/console" className="console-link">
            console →
          </Link>
          <Link href="/pilot" className="cta">
            request pilot
          </Link>
        </nav>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="wrap">
        <span className="truth">0 bytes of audio, ever.</span>
        <nav className="links" aria-label="Footer">
          <Link href="/product">product</Link>
          <Link href="/docs">docs</Link>
          <Link href="/pilot">pilot</Link>
          <Link href="/privacy">privacy</Link>
          <Link href="/terms">terms</Link>
          <Link href="/console">console</Link>
        </nav>
      </div>
    </footer>
  );
}
