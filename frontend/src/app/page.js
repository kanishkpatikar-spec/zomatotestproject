'use client';
import { useState } from 'react';
import Header from '../components/layout/Header';
import Footer from '../components/layout/Footer';
import PreferenceForm from '../components/recommendation/PreferenceForm';
import SummaryBanner from '../components/recommendation/SummaryBanner';
import ResultsGrid from '../components/recommendation/ResultsGrid';
import MetadataFooter from '../components/recommendation/MetadataFooter';
import { fetchRecommendations } from '../lib/api';
import styles from './page.module.css';

export default function Home() {
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [currentPrefs, setCurrentPrefs] = useState(null);

  const handleSearch = async (prefs) => {
    setLoading(true);
    setError(null);
    setCurrentPrefs(prefs);
    
    try {
      const response = await fetchRecommendations(prefs);
      
      if (!response.recommendations || response.recommendations.length === 0) {
        setError({
          title: 'No Matches Found',
          message: 'No restaurants match your criteria. Try broadening your search.'
        });
        setData(null);
      } else {
        setData(response);
      }
    } catch (err) {
      setError({
        title: err.title || 'Error',
        message: err.msg || 'Could not reach the server. Please check your connection.'
      });
      setData(null);
    } finally {
      setLoading(false);
      if (window.innerWidth <= 820) {
        setTimeout(() => {
          document.getElementById('results-section')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }, 100);
      }
    }
  };

  return (
    <>
      <Header />
      <main className="main-content" role="main">
        <PreferenceForm onSubmit={handleSearch} loading={loading} />
        
        <section id="results-section" className={styles.resultsArea} aria-live="polite">
          {!data && !loading && !error && (
            <div className={styles.emptyState}>
              <div className={styles.emptyStateIcon}>
                <span className="material-symbols-outlined" style={{ fontVariationSettings: "'FILL' 1" }}>ramen_dining</span>
              </div>
              <h3>Discover Your Perfect Dining Spot</h3>
              <p>Select your location, set your budget and cuisine preferences, then let our AI find the best restaurants just for you.</p>
            </div>
          )}

          {loading && (
            <div className={styles.skeletonGrid}>
              <div className={styles.skeletonHeader}></div>
              <div className={styles.skeletonCard}></div>
              <div className={styles.skeletonCard}></div>
              <div className={styles.skeletonCard}></div>
            </div>
          )}

          {error && !loading && (
            <div className={styles.errorState}>
              <span className="material-symbols-outlined">error</span>
              <h3>{error.title}</h3>
              <p>{error.message}</p>
              <button 
                className={styles.btnRetry} 
                onClick={() => handleSearch(currentPrefs)}
              >
                Try Again
              </button>
            </div>
          )}

          {data && !loading && (
            <div>
              {data.meta?.filters_relaxed && (
                <div className={styles.relaxationBanner}>
                  <span className="material-symbols-outlined">info</span>
                  <span>Search filters were broadened to find more results.</span>
                </div>
              )}
              
              <SummaryBanner 
                summary={data.summary}
                location={currentPrefs?.location}
                budget={currentPrefs?.budget}
                cuisine={currentPrefs?.cuisine}
                topN={currentPrefs?.top_n}
              />
              
              <ResultsGrid recommendations={data.recommendations} />
              <MetadataFooter meta={data.meta} />
            </div>
          )}
        </section>
      </main>
      <Footer />
    </>
  );
}
