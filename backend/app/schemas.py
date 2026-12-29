from typing import Literal

from pydantic import BaseModel

Kind = Literal["music", "video"]


class JobCreated(BaseModel):
    job_id: str


class Match(BaseModel):
    media_id: int
    title: str
    author: str
    source_url: str | None
    duration_s: float
    position_s: float
    confidence: float
    audio_confidence: float
    video_confidence: float
    framing: str | None


class IdentifyResult(BaseModel):
    matched: bool
    music: Match | None
    video: Match | None
    timings: dict[str, float]


class IngestResult(BaseModel):
    media_id: int


class JobStatus(BaseModel):
    id: str
    type: Literal["identify", "ingest"]
    status: Literal["queued", "running", "done", "failed"]
    result: IdentifyResult | IngestResult | None
    error: str | None


class Media(BaseModel):
    id: int
    kind: Kind
    title: str
    author: str
    source_url: str | None
    duration_s: float


class Stats(BaseModel):
    musics: int
    videos: int
    total_seconds: int
    audio_fingerprints: int
    video_fingerprints: int
