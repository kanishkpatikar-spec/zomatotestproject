import styles from './RecommendationCard.module.css';

const getRankClass = (rank) => {
  if (rank === 1) return styles.gold;
  if (rank === 2) return styles.silver;
  if (rank === 3) return styles.bronze;
  return styles.other;
};

const getRankEmoji = (rank) => {
  if (rank === 1) return '🥇';
  if (rank === 2) return '🥈';
  if (rank === 3) return '🥉';
  return `#${rank}`;
};

const getRankLabel = (rank) => {
  if (rank <= 3) return `#${rank} Ranked`;
  return `#${rank} Ranked`;
};

export default function RecommendationCard({ recommendation, index }) {
  const { rank, restaurant, explanation, highlights } = recommendation;
  const rankClass = getRankClass(rank);

  return (
    <article
      className={`${styles.recCard} glass-card`}
      style={{ animationDelay: `${index * 0.07}s` }}
    >
      <div className={`${styles.cardRankBar} ${rankClass}`}></div>
      <div className={styles.cardBody}>
        <div className={styles.cardRankArea}>
          <div className={`${styles.rankMedal} ${rankClass}`}>
            {getRankEmoji(rank)}
          </div>
          <span className={`${styles.rankLabel} ${rankClass}`}>
            {getRankLabel(rank)}
          </span>
        </div>
        <div className={styles.cardContent}>
          <div className={styles.cardHeader}>
            <h3 className={styles.cardName}>{restaurant.name}</h3>
            <div className={styles.ratingPill}>
              <span className={styles.ratingNum}>
                {restaurant.rating !== undefined ? restaurant.rating.toFixed(1) : '—'}
              </span>
              <span className="material-symbols-outlined">star</span>
              {restaurant.votes && (
                <span className={styles.ratingCount}>
                  ({Number(restaurant.votes).toLocaleString('en-IN')})
                </span>
              )}
            </div>
          </div>
          <div className={styles.cardTags}>
            {restaurant.cuisines?.map(c => (
              <span key={c} className={styles.cuisineTag}>{c}</span>
            ))}
            {restaurant.cost_for_two && (
              <span className={styles.costTag}>
                <span className="material-symbols-outlined">payments</span> 
                ₹{restaurant.cost_for_two.toLocaleString('en-IN')} for two
              </span>
            )}
            {restaurant.budget_band && (
              <span className={`${styles.budgetBadge} ${styles[restaurant.budget_band] || ''}`}>
                {restaurant.budget_band.charAt(0).toUpperCase() + restaurant.budget_band.slice(1)}
              </span>
            )}
          </div>
          <p className={styles.cardExplanation}>"{explanation}"</p>
          {highlights && highlights.length > 0 && (
            <div className={styles.highlights}>
              {highlights.map((h, i) => (
                <span key={h} className={`${styles.highlightChip} ${i === 0 ? styles.featured : ''}`}>
                  {h}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>
    </article>
  );
}
