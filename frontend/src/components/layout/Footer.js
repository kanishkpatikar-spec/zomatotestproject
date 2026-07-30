import styles from './Footer.module.css';

export default function Footer() {
  return (
    <footer className={styles.siteFooter} role="contentinfo">
      <div className={styles.footerBrand}>ZomatoAI v1.0 &bull; Powered by Groq LLM</div>
      <nav className={styles.footerNav} aria-label="Footer navigation">
        <a href="#" id="footer-status">System Status</a>
        <a href="#" id="footer-api">API Docs</a>
        <a href="#" id="footer-privacy">Privacy</a>
      </nav>
    </footer>
  );
}
