import RecommendationCard from './RecommendationCard';
import styles from './ResultsGrid.module.css';

export default function ResultsGrid({ recommendations }) {
  if (!recommendations || recommendations.length === 0) return null;

  return (
    <div className={styles.resultsGrid}>
      {recommendations.map((rec, index) => (
        <RecommendationCard key={rec.restaurant?.id || index} recommendation={rec} index={index} />
      ))}
    </div>
  );
}
