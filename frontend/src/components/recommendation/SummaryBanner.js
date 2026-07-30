import styles from './SummaryBanner.module.css';

export default function SummaryBanner({ summary, location, budget, cuisine, topN }) {
  const defaultSummary = `Here are the top ${topN} ${cuisine ? cuisine + ' ' : ''}dining spots${location ? ' in ' + location : ''} matching your ${budget} budget — each offers an excellent blend of flavors, ambiance, and value.`;
  
  return (
    <div className={styles.summaryBanner}>
      <div className={styles.summaryBannerInner}>
        <div className={styles.summaryIcon}>
          <span className="material-symbols-outlined">auto_awesome</span>
        </div>
        <p 
          className={styles.summaryText}
          dangerouslySetInnerHTML={{ __html: summary || defaultSummary }}
        />
      </div>
    </div>
  );
}
