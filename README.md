# 🌌 Curio

Curio is a personalized, AI-powered learning roadmap generator. It uses **Google Gemini** to design curriculum skeletons, evaluate prerequisites, and generate search queries, then fetches real-world resources (videos, courses, papers, books) in parallel using **DuckDuckGo**'s search API. The entire system is packaged in a dark glassmorphic **Streamlit** frontend and a highly optimized, stateless **FastAPI** backend.

![Python](https://img.shields.io/badge/Python-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Frontend-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| **Prerequisite Analysis** | Evaluates missing prerequisites for a given topic and dynamically adds remedial prep material to the start of the course. |
| **Personalized Roadmap** | Generates exactly 5 structured subtopics mapped to your depth level, duration, and personal learning preferences. |
| **Simultaneous Link Discovery** | Fires all DuckDuckGo searches concurrently using `ThreadPoolExecutor` and a shared client, returning links in under 5 seconds. |
| **Expandable Resources** | Shows multiple candidate links (with titles, URLs, and snippets) in an expandable accordion so you can choose the best resource. |
| **Progress Tracking** | Interactively check off subtopics as you complete them, with a visual, premium glassmorphism progress bar. |
| **AI Chat Tutor** | Ask context-aware questions about any specific subtopic, customized to your learning preference (e.g., intuitive, technical). |
| **API Rate-Limit Protection** | Built-in global lock and exponential backoff to handle and respect Gemini's Free Tier RPM limitations. |

---

## 🏗 System Architecture

```
                       ┌────────────────────────────────┐
                       │   Streamlit Frontend (app.py)   │
                       └──────────────┬─────────────────┘
                                      │ (HTTP POST)
                                      ▼
                       ┌────────────────────────────────┐
                       │     FastAPI Backend (backend.py)│
                       └──────────────┬─────────────────┘
                                      │
            ┌─────────────────────────┴─────────────────────────┐
            ▼ (1x JSON Call)                                    ▼ (Concurrent threads)
┌───────────────────────┐                            ┌───────────────────────┐
│  Google Gemini API    │                            │    DuckDuckGo (ddgs)  │
│  (Course Skeleton)    │                            │  (Multiple resources) │
└───────────────────────┘                            └───────────────────────┘
```

1. **Stage A: Skeleton Generation** — A single call to Gemini (`gemini-2.5-flash`) generates the course roadmap structure with titles, concepts, practice exercises, and optimized search queries. No URLs are invented.
2. **Stage B: Parallel Link Discovery** — The backend extracts all search queries and runs them simultaneously across a thread pool. A shared `DDGS` instance is used to bypass connection setup overhead.
3. **Stage C: UI Assembly** — The frontend displays the roadmap dynamically with progress tracking, resource accordions, and an inline chat helper.

---

## 🚀 Quick Start

### 1. Clone & Set Up Environment

Navigate to the project directory and create a virtual environment:

```bash
# Create a virtual environment
python -m venv .venv

# Activate it (Windows)
.venv\Scripts\activate

# Activate it (Mac/Linux)
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Set Up API Key

Create a `.env` file in the root directory:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

> [!NOTE]
> Get a free API key at [Google AI Studio](https://aistudio.google.com/).

### 3. Run the Application

Start both the backend and frontend servers:

```bash
# Terminal 1: Start FastAPI Backend
uvicorn backend:app --reload --port 8000

# Terminal 2: Start Streamlit Frontend
streamlit run app.py
```

Now open **`http://localhost:8501`** in your browser.

---

## 🔌 API Reference

### `POST /api/prerequisites`
Evaluates the requested topic and budget to find prerequisites.
* **Payload**:
  ```json
  {
    "topic": "Quantum Computing",
    "level": "Simple",
    "time_budget": "1 month",
    "preference": "highly visual"
  }
  ```
* **Response**:
  ```json
  {
    "prerequisites": [
      "Linear Algebra — vector spaces & matrices",
      "Complex Numbers — basic operations"
    ]
  }
  ```

### `POST /api/generate-course`
Generates a complete roadmap with resource links.
* **Payload**:
  ```json
  {
    "topic": "Quantum Computing",
    "level": "Simple",
    "time_budget": "1 month",
    "preference": "highly visual",
    "missing_prerequisites": ["Complex Numbers — basic operations"]
  }
  ```
* **Response**:
  Returns a `CourseRoadmap` JSON structure with remedial subtopics first, followed by subtopics populated with DuckDuckGo source links.

### `POST /api/chat`
Provides context-aware tutoring answers for a subtopic.
* **Payload**:
  ```json
  {
    "question": "What is a qubit superposition?",
    "subtopic_title": "Qubits and Superposition",
    "preference": "highly visual"
  }
  ```

---

## ⚙️ Performance Tuning & Rate Limits

- **Search Optimization**: DuckDuckGo searches are limited to exactly **5 results** per query to keep payload delivery fast.
- **Concurrent Execution**: Thread execution is capped at **15 concurrent workers** to resolve resource queries in parallel without hitting search engines' request limits.

---

## 🚀 Future Improvements

- **Persistence Layer**: Store generated roadmaps and progress in a lightweight database (SQLite) instead of just Streamlit memory.
- **Markdown/PDF Export**: Add a download button to export the completed roadmap as a structured Markdown or PDF document.
- **Streaming Responses**: Enable token streaming for the initial Gemini call to show immediate progress on UI generation.
