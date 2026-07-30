import styles from './Header.module.css';

export default function Header() {
  return (
    <header className={styles.header} role="banner">
      <div className={styles.headerBrand}>
        <a href="#" className={styles.logo} aria-label="ZomatoAI Home">Zomato<span>AI</span></a>
        <span className={styles.navTag}>AI-Powered Restaurant Recommendations</span>
      </div>
      <div className={styles.headerActions}>
        <button className={styles.iconBtn} aria-label="Toggle theme" title="Toggle theme">
          <span className="material-symbols-outlined" style={{ fontSize: '20px' }}>dark_mode</span>
        </button>
        <div className={styles.avatar} aria-label="User profile" title="User Profile">U</div>
      </div>
    </header>
  );
}
