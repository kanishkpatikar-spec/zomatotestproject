# Project Context: AI-Powered Restaurant Recommendation System

## Overview

Build an AI-powered restaurant recommendation service inspired by **Zomato**. The system intelligently suggests restaurants based on user preferences by combining **structured restaurant data** with a **Large Language Model (LLM)** to produce personalized, human-like recommendations.

---

## Objective

Design and implement an application that:

- Takes user preferences (location, budget, cuisine, ratings, and more)
- Uses a real-world dataset of restaurants
- Leverages an LLM to generate personalized, human-like recommendations
- Displays clear and useful results to the user

---

## System Workflow

### 1. Data Ingestion

- Load and preprocess the Zomato dataset from Hugging Face:
  - **Dataset URL:** https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation
- Extract relevant fields, including:
  - Restaurant name
  - Location
  - Cuisine
  - Cost
  - Rating
  - Other applicable metadata from the dataset

### 2. User Input

Collect the following user preferences:

| Preference | Examples / Notes |
|---|---|
| **Location** | Delhi, Bangalore, etc. |
| **Budget** | Low, medium, high |
| **Cuisine** | Italian, Chinese, etc. |
| **Minimum rating** | Numeric threshold |
| **Additional preferences** | Family-friendly, quick service, etc. |

### 3. Integration Layer

- Filter and prepare relevant restaurant data based on user input
- Pass structured results into an LLM prompt
- Design a prompt that helps the LLM reason over and rank options

### 4. Recommendation Engine

Use the LLM to:

- **Rank** restaurants by fit for the user's preferences
- **Explain** why each recommendation is a good match
- **Optionally summarize** the overall set of choices

### 5. Output Display

Present top recommendations in a user-friendly format. Each recommendation should include:

- Restaurant name
- Cuisine
- Rating
- Estimated cost
- AI-generated explanation

---

## Data Source

| Field | Value |
|---|---|
| **Provider** | Hugging Face |
| **Dataset** | `ManikaSaini/zomato-restaurant-recommendation` |
| **Link** | https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation |

---

## Key Technical Components

1. **Dataset pipeline** — Load, clean, and index restaurant records from Hugging Face
2. **Preference capture** — UI or input layer for user constraints (location, budget, cuisine, rating, extras)
3. **Filtering layer** — Narrow the dataset to candidates matching hard constraints
4. **LLM integration** — Prompt engineering + API call to rank and explain results
5. **Presentation layer** — Render ranked recommendations with structured fields and natural-language explanations

---

## Expected User Experience

1. User specifies what they want (where, how much to spend, what cuisine, minimum quality, etc.)
2. System filters the dataset to viable candidates
3. LLM reviews candidates and returns a ranked, explained shortlist
4. User sees a clear list of top picks with ratings, cost, and personalized reasoning

---

## Success Criteria

- Recommendations are grounded in real dataset records (not hallucinated restaurants)
- User preferences meaningfully influence filtering and ranking
- LLM output is readable, explanatory, and actionable
- Results are displayed in a clear, user-friendly format

---

## Source

This context is derived from `docs/problemstatement.txt`.
