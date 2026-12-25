"""Turn challenges into searchable passages. Run `python -m app.ai.index` to index everything that is out of date."""

from functools import lru_cache
from hashlib import sha256

from fastembed import TextEmbedding
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Challenge, DocumentChunk

MODEL = "BAAI/bge-small-en-v1.5"  # 384 dimensions, fixed in migration 0002
SECTIONS = {"problem_statement": "Problem", "context": "Context", "constraints": "Constraints",
            "expected_outcome": "Expected outcome"}
splitter = RecursiveCharacterTextSplitter(chunk_size=700, chunk_overlap=120, separators=["\n\n", "\n", ". ", " ", ""],
                                          keep_separator="end")


@lru_cache(1)
def model() -> TextEmbedding:
    # Without a number it starts one thread per core of the host, which a small container can't feed.
    return TextEmbedding(MODEL, threads=2)


def embed(texts: list[str]) -> list[list[float]]:
    return [v.tolist() for v in model().embed(texts)]


@lru_cache(2000)
def embed_question(text: str) -> list[float]:
    vector: list[float] = next(iter(model().query_embed(text))).tolist()
    return vector


def index(db: Session, challenge: Challenge) -> bool:
    """Bring the passages of one challenge up to date. The caller commits. Returns whether anything changed."""
    passages = [(label, part) for field, label in SECTIONS.items()
                for part in splitter.split_text(getattr(challenge, field))]
    # The title travels with each passage so that a short one keeps its subject.
    texts = [f"{challenge.title}. {label}: {part}" for label, part in passages]
    hashes = [sha256(f"{MODEL}\n{text}".encode()).hexdigest() for text in texts]
    mine = DocumentChunk.challenge_id == challenge.id
    if list(db.scalars(select(DocumentChunk.content_hash).where(mine).order_by(DocumentChunk.chunk_index))) == hashes:
        return False
    db.execute(delete(DocumentChunk).where(mine))
    db.add_all(DocumentChunk(challenge_id=challenge.id, chunk_index=i, source_label=label, content=part,
                             embedding=vector, content_hash=digest)
               for i, ((label, part), vector, digest) in enumerate(zip(passages, embed(texts), hashes, strict=True)))
    return True


if __name__ == "__main__":
    from app.core.db import SessionLocal

    with SessionLocal() as db:
        ids = db.scalars(select(Challenge.id).where(Challenge.published_at.is_not(None))).all()
        changed = 0
        for challenge_id in ids:
            changed += index(db, db.get_one(Challenge, challenge_id, with_for_update={"of": Challenge}))
            db.commit()
        print(f"{changed} of {len(ids)} challenges needed indexing.")
