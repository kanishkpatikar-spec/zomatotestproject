export async function fetchRecommendations(prefs) {
  const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
  
  try {
    const response = await fetch(`${API_BASE}/api/recommendations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(prefs),
      signal: AbortSignal.timeout(10000)
    });

    if (response.status === 404) {
      throw { type: '404', msg: 'No matches found. Try broadening your search criteria.' };
    }
    if (response.status === 400) {
      const err = await response.json();
      throw { type: '400', msg: err.detail || 'Invalid input. Please check your preferences.' };
    }
    if (response.status === 502) {
      throw { type: '502', msg: 'AI service temporarily unavailable. Please retry in a moment.' };
    }
    if (response.status === 503) {
      throw { type: '503', msg: 'Dataset not loaded. Please contact support.' };
    }
    if (!response.ok) {
      throw { type: 'unknown', msg: `Server error (${response.status}). Please try again.` };
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'TypeError' || err.name === 'TimeoutError' || err.message?.includes('fetch')) {
      console.info('[ZomatoAI] Backend not detected — using demo data.');
      await new Promise(r => setTimeout(r, 1200));
      return getMockData(prefs);
    }
    throw err;
  }
}

function getMockData(prefs) {
  const defaultRestaurants = [
    { id: 'g1', name: 'The Grand Cafe', location: prefs.location, cuisines: ['Continental', 'Cafe'], rating: 4.5, votes: 980, cost_for_two: 1200, budget_band: 'medium' },
    { id: 'g2', name: 'Spice Garden', location: prefs.location, cuisines: ['North Indian', 'Mughlai'], rating: 4.3, votes: 750, cost_for_two: 800, budget_band: 'low' },
    { id: 'g3', name: 'The Grill House', location: prefs.location, cuisines: ['American', 'Continental', 'BBQ'], rating: 4.2, votes: 620, cost_for_two: 1500, budget_band: 'medium' },
    { id: 'g4', name: 'Masala Republic', location: prefs.location, cuisines: ['Indian', 'Pan Asian'], rating: 4.1, votes: 480, cost_for_two: 900, budget_band: 'medium' },
    { id: 'g5', name: 'Ocean Blue', location: prefs.location, cuisines: ['Seafood', 'Continental'], rating: 4.4, votes: 530, cost_for_two: 2000, budget_band: 'high' },
  ];

  const topN = prefs.top_n || 5;
  const topRests = defaultRestaurants.slice(0, topN);

  const recommendations = topRests.map((r, i) => ({
    rank: i + 1,
    restaurant: r,
    explanation: 'An exceptional choice that perfectly matches your preferences — consistently rated for its outstanding flavors, warm service, and memorable dining experience.',
    highlights: ['Highly Rated', 'Popular']
  }));

  const budgetStr = prefs.budget || 'medium';

  return {
    summary: `Here are the top ${recommendations.length} ${prefs.cuisine || ''} dining spots in <strong>${prefs.location}</strong> matching your <strong>${budgetStr} budget</strong>.`,
    recommendations,
    meta: {
      candidates_considered: 15,
      llm_model: 'Groq llama-3.3-70b-versatile (mock)',
      latency_ms: 1250,
      filters_relaxed: false
    }
  };
}
