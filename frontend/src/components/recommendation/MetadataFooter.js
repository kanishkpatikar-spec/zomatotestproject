import styles from './MetadataFooter.module.css';

export default function MetadataFooter({ meta }) {
  if (!meta) return null;

  return (
    <div className={styles.metadataFooter}>
      <p>
        <span>{meta.candidates_considered ?? '—'} candidates considered</span>
        <span className={styles.sep}>•</span>
        <span>{meta.llm_model ?? 'Groq llama-3.3-70b'}</span>
        <span className={styles.sep}>•</span>
        <span>{meta.latency_ms ? `${meta.latency_ms}ms latency` : '—'}</span>
        <span className={styles.sep}>•</span>
        <span>Filters: {meta.filters_relaxed ? 'relaxed' : 'not relaxed'}</span>
      </p>
    </div>
  );
}
