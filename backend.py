"""
Curio — FastAPI Backend
Stateless REST API: Gemini for structured course generation, DuckDuckGo for links.

Pipeline per course request (2 stages, fast):
  Stage A: ONE Gemini call → course skeleton with search_query per resource
  Stage B: ALL DDG searches fire simultaneously via ThreadPoolExecutor → links

Total time target: Gemini (~10-20s) + DDG parallel (~3-5s) = ~15-25s
"""

import asyncio
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional

from ddgs import DDGS
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

# ──────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────
load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY is not set.")

client = genai.Client(api_key=GEMINI_API_KEY)
MODEL = "gemini-2.5-flash"

log = logging.getLogger("coursebuilder")
logging.basicConfig(level=logging.INFO)

# One shared DDGS instance — avoids creating a new HTTP client per search.
_ddgs_instance = DDGS()

# ThreadPoolExecutor — all DDG searches run simultaneously.
_SEARCH_EXECUTOR = ThreadPoolExecutor(max_workers=15)

# ──────────────────────────────────────────────
# Gemini call wrapper (Rate limited + retry on 429)
# ──────────────────────────────────────────────

_gemini_call_lock = asyncio.Lock()
_gemini_last_call_time = 0.0
# Limit to ~10 RPM to be safely under the 15 RPM free tier limit
_MIN_SECONDS_BETWEEN_CALLS = 6.0

async def _gemini_call(**kwargs):
    """Call Gemini with global rate limiting and retry on 429."""
    global _gemini_last_call_time
    
    async with _gemini_call_lock:
        elapsed = time.monotonic() - _gemini_last_call_time
        if elapsed < _MIN_SECONDS_BETWEEN_CALLS:
            wait_time = _MIN_SECONDS_BETWEEN_CALLS - elapsed
            log.info("Throttling Gemini call by %.1fs to respect RPM limit", wait_time)
            await asyncio.sleep(wait_time)
        
        _gemini_last_call_time = time.monotonic()

    max_retries = 3
    # Start with a much longer backoff to allow the rate limit bucket to reset
    backoff = 10.0

    for attempt in range(max_retries + 1):
        try:
            return await client.aio.models.generate_content(**kwargs)
        except Exception as exc:
            is_rate_limit = "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc)
            if is_rate_limit and attempt < max_retries:
                log.warning("Gemini 429 (attempt %d/%d), backoff %.0fs", attempt + 1, max_retries, backoff)
                await asyncio.sleep(backoff)
                backoff *= 2
                continue
            raise


# ──────────────────────────────────────────────
# DuckDuckGo Search
# ──────────────────────────────────────────────

def _ddg_search(search_query: str, max_results: int = 5) -> List[dict]:
    """Run ONE DuckDuckGo search. Blocking — runs inside ThreadPoolExecutor.
    Uses the shared DDGS instance to avoid per-call HTTP client overhead."""
    try:
        raw = _ddgs_instance.text(search_query, max_results=max_results)
        results = []
        seen = set()
        for r in (raw or []):
            url = r.get("href", "")
            if url and url not in seen:
                seen.add(url)
                results.append({
                    "url": url,
                    "title": r.get("title", ""),
                    "snippet": (r.get("body", "") or "")[:200],
                })
        return results
    except Exception as e:
        log.warning("DDG search failed for %r: %s", search_query, e)
        return []


# ──────────────────────────────────────────────
# Pydantic Schemas
# ──────────────────────────────────────────────

class PrerequisiteRequest(BaseModel):
    topic: str
    level: str
    time_budget: str
    preference: str


class CourseRequest(BaseModel):
    topic: str
    level: str
    time_budget: str
    preference: str
    missing_prerequisites: List[str]


class ChatRequest(BaseModel):
    question: str
    subtopic_title: str
    preference: str


class PrerequisiteList(BaseModel):
    prerequisites: List[str]


class Practice(BaseModel):
    description: str
    difficulty: str = Field(description="One of: easy, medium, hard")


class ResourceQuery(BaseModel):
    type: str = Field(description="One of: video, book, paper, course, article")
    title: str = Field(description="Specific name of the resource")
    author: str = Field(description="Creator or author")
    detail: str = Field(description="Specific chapter, section, or timestamp")
    rationale: str = Field(description="Why this resource matches the user's preference")
    search_query: str = Field(
        description="A short DuckDuckGo search query (5-8 words max) to find this resource"
    )


class SubtopicDraft(BaseModel):
    title: str
    description: str = Field(description="2-3 sentence summary")
    estimated_minutes: int
    key_concepts: List[str]
    practice: Practice
    resource_queries: List[ResourceQuery] = Field(
        description="Exactly 2 resource queries to find real links"
    )


class CourseRoadmapDraft(BaseModel):
    course_title: str
    course_description: str
    subtopics: List[SubtopicDraft]


class ResourceLink(BaseModel):
    url: str
    title: str
    snippet: str = ""


class Resource(BaseModel):
    type: str
    title: str
    author: str
    detail: str
    rationale: str
    links: List[ResourceLink] = Field(default_factory=list)


class Subtopic(BaseModel):
    title: str
    description: str
    estimated_minutes: int
    key_concepts: List[str]
    practice: Practice
    resources: List[Resource]


class CourseRoadmap(BaseModel):
    course_title: str
    course_description: str
    subtopics: List[Subtopic]


class ChatResponse(BaseModel):
    answer: str


# ──────────────────────────────────────────────
# FastAPI App
# ──────────────────────────────────────────────

app = FastAPI(
    title="Curio API",
    version="2.0.0",
    description="Generates personalized learning roadmaps powered by Gemini + DuckDuckGo.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ──────────────────────────────────────────────
# Resource resolution (multithreaded DDG, no liveness checks)
# ──────────────────────────────────────────────

async def _resolve_all_resources(draft: CourseRoadmapDraft) -> CourseRoadmap:
    """Fire ALL DDG searches simultaneously, return results directly."""
    flat_queries: List[ResourceQuery] = []
    positions = []  # (subtopic_idx, resource_idx)
    for si, sub in enumerate(draft.subtopics):
        for ri, rq in enumerate(sub.resource_queries):
            flat_queries.append(rq)
            positions.append((si, ri))

    if not flat_queries:
        return _draft_to_empty_roadmap(draft)

    # Fire all searches at once — ThreadPoolExecutor handles concurrency.
    t0 = time.monotonic()
    loop = asyncio.get_event_loop()
    all_results = await asyncio.gather(*[
        loop.run_in_executor(_SEARCH_EXECUTOR, _ddg_search, q.search_query, 5)
        for q in flat_queries
    ])
    log.info(
        "[timing] DDG search: %.1fs for %d queries (%d links)",
        time.monotonic() - t0, len(flat_queries),
        sum(len(r) for r in all_results),
    )

    # Build response
    by_sub: List[List[Resource]] = [[] for _ in draft.subtopics]
    for (si, _), query, results in zip(positions, flat_queries, all_results):
        links = [ResourceLink(url=r["url"], title=r["title"], snippet=r.get("snippet", "")) for r in results]
        by_sub[si].append(Resource(
            type=query.type, title=query.title, author=query.author,
            detail=query.detail, rationale=query.rationale, links=links,
        ))

    return CourseRoadmap(
        course_title=draft.course_title,
        course_description=draft.course_description,
        subtopics=[
            Subtopic(
                title=sub.title, description=sub.description,
                estimated_minutes=sub.estimated_minutes, key_concepts=sub.key_concepts,
                practice=sub.practice, resources=by_sub[i],
            )
            for i, sub in enumerate(draft.subtopics)
        ],
    )


def _draft_to_empty_roadmap(draft: CourseRoadmapDraft) -> CourseRoadmap:
    return CourseRoadmap(
        course_title=draft.course_title,
        course_description=draft.course_description,
        subtopics=[
            Subtopic(
                title=s.title, description=s.description,
                estimated_minutes=s.estimated_minutes, key_concepts=s.key_concepts,
                practice=s.practice, resources=[],
            )
            for s in draft.subtopics
        ],
    )


# ──────────────────────────────────────────────
# Endpoints
# ──────────────────────────────────────────────

@app.post("/api/prerequisites", response_model=PrerequisiteList)
async def get_prerequisites(req: PrerequisiteRequest):
    prompt = f"""You are a curriculum designer.

A learner wants to study **{req.topic}** at the **{req.level}** level.
They have **{req.time_budget}** available and prefer **{req.preference}** content.

Return 4-6 prerequisite skills they should already know. Be concise and specific
(e.g. "Linear Algebra — matrix operations", not "Math"). Order from fundamental to advanced."""

    try:
        response = await _gemini_call(
            model=MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=PrerequisiteList,
            ),
        )
        return response.parsed
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gemini API error: {e}")


@app.post("/api/generate-course", response_model=CourseRoadmap)
async def generate_course(req: CourseRequest):
    missing = ", ".join(req.missing_prerequisites) if req.missing_prerequisites else "None"

    prompt = f"""You are a curriculum designer. Build a focused learning roadmap.

## Learner Profile
- **Topic:** {req.topic}
- **Level:** {req.level}
- **Time Budget:** {req.time_budget}
- **Preference:** {req.preference}
- **Missing Prerequisites:** {missing}

## Rules
1. Generate exactly 5 subtopics (or 6 if there are missing prerequisites to cover first).
2. Each subtopic gets exactly 2 resource_queries.
3. Each search_query must be SHORT (5-8 words max) and specific enough to find the resource on DuckDuckGo.
   Good: "3Blue1Brown essence linear algebra"
   Bad: "linear algebra video tutorial for beginners youtube" (too long)
4. If prerequisites are missing, subtopics[0] covers those gaps.
5. Include a practice exercise per subtopic."""

    request_start = time.monotonic()
    try:
        t0 = time.monotonic()
        draft_response = await _gemini_call(
            model=MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=CourseRoadmapDraft,
            ),
        )
        log.info("[timing] Gemini skeleton: %.1fs", time.monotonic() - t0)
        draft: CourseRoadmapDraft = draft_response.parsed

        roadmap = await _resolve_all_resources(draft)
        log.info("[timing] TOTAL /api/generate-course: %.1fs", time.monotonic() - request_start)
        return roadmap
    except Exception as e:
        log.error("[timing] FAILED after %.1fs: %s", time.monotonic() - request_start, e)
        raise HTTPException(status_code=500, detail=f"Gemini API error: {e}")


@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    prompt = f"""You are a helpful tutor. The learner is studying
**"{req.subtopic_title}"** and prefers **{req.preference}** explanations.

Answer clearly and concisely (under 300 words). Use examples where helpful.

**Question:** {req.question}"""

    try:
        response = await _gemini_call(
            model=MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ChatResponse,
            ),
        )
        return response.parsed
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gemini API error: {e}")


# ──────────────────────────────────────────────
# Run with: uvicorn backend:app --reload --port 8000
# ──────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend:app", host="0.0.0.0", port=8000, reload=True)