'use client';
import { useState, useEffect } from 'react';
import styles from './PreferenceForm.module.css';

export default function PreferenceForm({ onSubmit, loading }) {
  const [budget, setBudget] = useState('medium');
  const [minRating, setMinRating] = useState(4);
  const [location, setLocation] = useState('');
  const [cuisine, setCuisine] = useState('');
  const [preferences, setPreferences] = useState('');
  const [topN, setTopN] = useState(5);
  const [locations, setLocations] = useState([]);
  const [cuisines, setCuisines] = useState([]);
  const [hoverRating, setHoverRating] = useState(0);

  useEffect(() => {
    // Try to load locations and cuisines from API
    const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
    async function loadData() {
      try {
        const [locRes, cuiRes] = await Promise.all([
          fetch(`${API_BASE}/api/locations`),
          fetch(`${API_BASE}/api/cuisines`)
        ]);
        if (locRes.ok) {
          const data = await locRes.json();
          if (data.locations) setLocations(data.locations);
          else if (Array.isArray(data)) setLocations(data);
        }
        if (cuiRes.ok) {
          const data = await cuiRes.json();
          if (data.cuisines) setCuisines(data.cuisines);
          else if (Array.isArray(data)) setCuisines(data);
        }
      } catch (err) {
        // Fallback to static lists
      }
    }
    loadData();
  }, []);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!location) {
      document.getElementById('location-select').focus();
      return;
    }
    onSubmit({
      location,
      budget,
      cuisine: cuisine || null,
      min_rating: minRating,
      additional_preferences: preferences.trim().slice(0, 500) || null,
      top_n: topN
    });
  };

  const staticLocations = ['Bangalore', 'Delhi', 'Mumbai', 'Chennai', 'Hyderabad', 'Kolkata', 'Pune', 'Ahmedabad', 'Jaipur', 'Surat'];
  const staticCuisines = ['North Indian', 'South Indian', 'Chinese', 'Italian', 'Continental', 'Mughlai', 'Biryani', 'Pizza', 'Burger', 'Fast Food', 'Cafe', 'Desserts', 'Beverages', 'Seafood', 'Thai', 'Mexican'];

  const displayLocations = locations.length > 0 ? locations : staticLocations;
  const displayCuisines = cuisines.length > 0 ? cuisines : staticCuisines;
  const ratingLabels = ['', '1.0+', '2.0+', '3.0+', '4.0+', '5.0'];

  return (
    <aside className={styles.sidebar} aria-label="Preference filters">
      <div className={`glass-panel ${styles.filterPanel}`}>
        <div className={styles.filterHeader}>
          <h2>Find Your Perfect Meal</h2>
          <p>Curate your taste</p>
        </div>

        <form className={styles.filterFields} onSubmit={handleSubmit} noValidate>
          {/* Location */}
          <div className={styles.fieldGroup}>
            <label className={styles.fieldLabel} htmlFor="location-select">
              <span className="material-symbols-outlined">location_on</span> Location
            </label>
            <div className={styles.selectWrapper}>
              <span className={`material-symbols-outlined ${styles.iconLeft}`}>location_city</span>
              <select
                className={styles.formSelect}
                id="location-select"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                required
              >
                <option value="" disabled>Select a location...</option>
                {displayLocations.map(loc => (
                  <option key={loc} value={loc} className={styles.optionItem}>{loc}</option>
                ))}
              </select>
              <span className={`material-symbols-outlined ${styles.iconRight}`}>expand_more</span>
            </div>
          </div>

          {/* Budget */}
          <div className={styles.fieldGroup}>
            <label className={styles.fieldLabel}>
              <span className="material-symbols-outlined">payments</span> Budget
            </label>
            <div className={styles.segmentedControl} role="group" aria-label="Budget selection">
              {['low', 'medium', 'high'].map(b => (
                <button
                  key={b}
                  type="button"
                  className={`${styles.segBtn} ${budget === b ? styles.active : ''}`}
                  onClick={() => setBudget(b)}
                >
                  {b.charAt(0).toUpperCase() + b.slice(1)}
                </button>
              ))}
            </div>
          </div>

          {/* Cuisine */}
          <div className={styles.fieldGroup}>
            <label className={styles.fieldLabel} htmlFor="cuisine-select">
              <span className="material-symbols-outlined">restaurant</span> Cuisine
            </label>
            <div className={styles.selectWrapper}>
              <select
                className={`${styles.formSelect} ${styles.noIconLeft}`}
                id="cuisine-select"
                value={cuisine}
                onChange={(e) => setCuisine(e.target.value)}
              >
                <option value="">Any cuisine</option>
                {displayCuisines.map(c => (
                  <option key={c} value={c} className={styles.optionItem}>{c}</option>
                ))}
              </select>
              <span className={`material-symbols-outlined ${styles.iconRight}`}>expand_more</span>
            </div>
          </div>

          {/* Rating */}
          <div className={styles.fieldGroup}>
            <label className={styles.fieldLabel}>
              <span className="material-symbols-outlined">star</span> Minimum Rating
            </label>
            <div
              className={styles.starRating}
            >
              {[1, 2, 3, 4, 5].map(star => {
                const isFilled = star <= minRating;
                return (
                  <span
                    key={star}
                    className={`material-symbols-outlined ${isFilled ? styles.filled : ''}`}
                    onClick={() => setMinRating(star)}
                    role="radio"
                    aria-label={`${star} star`}
                    tabIndex="0"
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') setMinRating(star);
                    }}
                  >
                    star
                  </span>
                );
              })}
              <span className={styles.ratingValue}>{ratingLabels[minRating]}</span>
            </div>
          </div>

          {/* Preferences */}
          <div className={styles.fieldGroup}>
            <label className={`${styles.fieldLabel} ${styles.fieldLabelRow}`}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <span className="material-symbols-outlined">history_edu</span> Preferences
              </div>
              <span className={styles.charCount} style={{ color: preferences.length > 450 ? 'var(--brand-red)' : '' }}>
                {preferences.length} / 500
              </span>
            </label>
            <textarea
              className={styles.formTextarea}
              value={preferences}
              onChange={(e) => setPreferences(e.target.value)}
              maxLength="500"
              placeholder="e.g. 'Looking for a quiet spot with outdoor seating...'"
              aria-label="Additional preferences"
            />
          </div>

          {/* Top N Slider */}
          <div className={styles.fieldGroup}>
            <div className={styles.sliderRow}>
              <span className={styles.sliderLabel}>Results (Top N)</span>
              <span className={styles.sliderValue}>{topN}</span>
            </div>
            <input
              type="range"
              className={styles.formRange}
              min="1"
              max="10"
              value={topN}
              onChange={(e) => setTopN(Number(e.target.value))}
              aria-label="Number of results"
            />
          </div>
          
          <button type="submit" className={styles.btnPrimary} disabled={loading} aria-label="Get AI Restaurant Recommendations">
            {loading ? (
              <div className={styles.spinnerIcon}></div>
            ) : (
              <span className={styles.btnIcon}>✨</span>
            )}
            <span>{loading ? 'Searching...' : 'Get Recommendations'}</span>
          </button>
        </form>
      </div>
    </aside>
  );
}
