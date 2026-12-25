"""Measure search and passage retrieval on the sample challenges, free of charge: python -m evals.retrieval"""

import json
from pathlib import Path

from sqlalchemy import select

from app.ai.assistant import UNRELATED
from app.ai.index import embed_question
from app.core.db import SessionLocal
from app.models import Challenge, DocumentChunk
from app.routes.challenges import FAR, list_challenges

cases = json.loads((Path(__file__).parent / "questions.json").read_text("utf-8"))

with SessionLocal() as db:
    challenges = {c.title: c for c in db.scalars(select(Challenge).where(Challenge.published_at.is_not(None)))}

    def find(start: str) -> Challenge:
        return next(c for title, c in challenges.items() if title.startswith(start))

    print(f"SEARCH (passages closer than {FAR} count)")
    first = 0
    for case in cases["search"]:
        vector = embed_question(case["query"])
        near = db.execute(select(Challenge.title, DocumentChunk.embedding.cosine_distance(vector).label("d"))
                          .join(Challenge, Challenge.id == DocumentChunk.challenge_id).order_by("d").limit(1)).one()
        titles = [c.title for c in list_challenges(db, None, q=case["query"], page=1, size=20).items]
        good = titles[:1] == [find(case["title"]).title] if case["title"] else titles == []
        first += good
        print(f"  {'ok  ' if good else 'MISS'} {near.d:.3f} {case['query']} -> {len(titles)}: {titles[:2]}")
    print(f"  {first} of {len(cases['search'])} right")

    print(f"PASSAGES (closer than {UNRELATED} are sent to Gemini)")
    hits = top = asked = 0
    for case in cases["assistant"]:
        distance = DocumentChunk.embedding.cosine_distance(embed_question(case["question"]))
        rows = db.execute(select(DocumentChunk.source_label, distance.label("d"))
                          .where(DocumentChunk.challenge_id == find(case["challenge"]).id).order_by("d")).all()
        if case["section"]:
            asked += 1
            top += rows[0].source_label == case["section"]
            wanted = next(r.d for r in rows if r.source_label == case["section"])
            hits += wanted < UNRELATED
        print(f"  {case.get('kind', 'answerable'):10} nearest {rows[0].d:.3f} {rows[0].source_label:16}"
              f" wanted {case['section'] or '-'}{f' {wanted:.3f}' if case['section'] else ''}: {case['question']}")
    print(f"  right passage sent: {hits} of {asked}, ranked first: {top} of {asked}")
