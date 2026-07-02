from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable, List, Optional, Tuple

from telegram_news_bot.dedupe import fingerprint_candidate
from telegram_news_bot.editorial import draft_post
from telegram_news_bot.models import Candidate, DraftPost, EditorialConfig, Score, SourceConfig
from telegram_news_bot.scheduler import choose_daily_posts, review_items
from telegram_news_bot.scoring import score_candidate
from telegram_news_bot.sources import collect_source
from telegram_news_bot.storage import Storage
from telegram_news_bot.telegram import TelegramPublisher


class BotRunner:
    def __init__(
        self,
        candidates: Iterable[Candidate],
        editorial: EditorialConfig,
        storage: Optional[Storage] = None,
        publisher: Optional[TelegramPublisher] = None,
    ):
        self.candidates = list(candidates)
        self.editorial = editorial
        self.storage = storage
        self.publisher = publisher

    @classmethod
    def from_candidates(cls, candidates: Iterable[Candidate]) -> "BotRunner":
        editorial = EditorialConfig(
            keywords=[
                "lorn",
                "ital tek",
                "warp",
                "idm",
                "glitch",
                "bass",
                "dark electronic",
                "synth",
            ],
            trusted_sources=["manual"],
            trusted_labels=["Warp"],
            alessandro_povkh_names=["Alessandro Povkh"],
        )
        return cls(candidates=candidates, editorial=editorial)

    @classmethod
    def from_source_config(
        cls,
        source_config: SourceConfig,
        storage: Optional[Storage] = None,
        publisher: Optional[TelegramPublisher] = None,
    ) -> "BotRunner":
        candidates: List[Candidate] = []
        for source in (
            source_config.music_sources
            + source_config.synth_sources
            + source_config.alessandro_sources
            + source_config.show_sources
        ):
            try:
                candidates.extend(collect_source(source))
            except Exception as exc:
                if storage:
                    storage.record_failure(
                        "source {} failed: {}".format(source.id, exc),
                        url=source.url,
                    )
        return cls(
            candidates=candidates,
            editorial=source_config.editorial,
            storage=storage,
            publisher=publisher,
        )

    def scored_candidates(self) -> List[Tuple[Candidate, Score]]:
        results: List[Tuple[Candidate, Score]] = []
        for candidate in self.candidates:
            fingerprint = fingerprint_candidate(candidate)
            if self.storage and (
                self.storage.has_seen(fingerprint)
                or self.storage.has_published(fingerprint)
                or self.storage.has_rejected(fingerprint)
            ):
                continue
            score = score_candidate(candidate, self.editorial)
            results.append((candidate, score))
        return results

    def dry_run(self, include_reviews: bool = True) -> List[DraftPost]:
        drafts: List[DraftPost] = []
        for candidate, score in self.scored_candidates():
            if score.priority == "publish" or (include_reviews and score.priority == "review"):
                drafts.append(draft_post(candidate, score))
        return drafts

    def publish_auto_queue(self, maximum: int = 10) -> List[DraftPost]:
        if not self.publisher:
            raise ValueError("publisher is required to publish")
        published: List[DraftPost] = []
        for item in choose_daily_posts(self.scored_candidates(), maximum=maximum):
            draft = draft_post(item.candidate, item.score)
            self.publisher.publish(draft)
            if self.storage:
                self.storage.mark_seen(fingerprint_candidate(item.candidate), item.candidate.primary_url)
                self.storage.record_published(
                    fingerprint_candidate(item.candidate),
                    item.candidate.primary_url,
                    datetime.now(timezone.utc),
                )
            published.append(draft)
        return published

    def run_cycle(self, maximum: int = 10) -> Tuple[List[DraftPost], int]:
        if not self.publisher:
            raise ValueError("publisher is required to run a publishing cycle")
        scored = self.scored_candidates()
        published: List[DraftPost] = []
        chosen = choose_daily_posts(scored, maximum=maximum)
        chosen_fingerprints = {
            fingerprint_candidate(item.candidate)
            for item in chosen
        }
        for item in chosen:
            draft = draft_post(item.candidate, item.score)
            self.publisher.publish(draft)
            if self.storage:
                self.storage.mark_seen(fingerprint_candidate(item.candidate), item.candidate.primary_url)
                self.storage.record_published(
                    fingerprint_candidate(item.candidate),
                    item.candidate.primary_url,
                    datetime.now(timezone.utc),
                )
            published.append(draft)

        reviews = 0
        for item in review_items(scored):
            fingerprint = fingerprint_candidate(item.candidate)
            draft = draft_post(item.candidate, item.score)
            if self.storage:
                self.storage.mark_seen(fingerprint, item.candidate.primary_url)
                self.storage.save_draft(fingerprint, draft)
            try:
                self.publisher.send_admin_preview(fingerprint, draft, item.score.total)
            except Exception as exc:
                if self.storage:
                    self.storage.record_failure(
                        "preview {} failed: {}".format(fingerprint, exc),
                        fingerprint=fingerprint,
                        url=item.candidate.primary_url,
                    )
            else:
                reviews += 1
        if self.storage:
            for candidate, score in scored:
                fingerprint = fingerprint_candidate(candidate)
                if score.priority == "skip" and fingerprint not in chosen_fingerprints:
                    self.storage.mark_seen(fingerprint, candidate.primary_url)
        return published, reviews

    def send_review_previews(self) -> int:
        if not self.publisher:
            raise ValueError("publisher is required to send previews")
        count = 0
        for item in review_items(self.scored_candidates()):
            fingerprint = fingerprint_candidate(item.candidate)
            draft = draft_post(item.candidate, item.score)
            if self.storage:
                self.storage.mark_seen(fingerprint, item.candidate.primary_url)
                self.storage.save_draft(fingerprint, draft)
            try:
                self.publisher.send_admin_preview(
                    fingerprint,
                    draft,
                    item.score.total,
                )
            except Exception as exc:
                if self.storage:
                    self.storage.record_failure(
                        "preview {} failed: {}".format(fingerprint, exc),
                        fingerprint=fingerprint,
                        url=item.candidate.primary_url,
                    )
            else:
                count += 1
        return count

    def approve(self, fingerprint: str) -> DraftPost:
        if not self.storage:
            raise ValueError("storage is required to approve drafts")
        if not self.publisher:
            raise ValueError("publisher is required to approve drafts")
        draft = self.storage.get_draft(fingerprint)
        if draft is None:
            raise KeyError("draft not found: {}".format(fingerprint))
        self.publisher.publish(draft)
        self.storage.record_published(fingerprint, draft.source_url, datetime.now(timezone.utc))
        self.storage.delete_draft(fingerprint)
        return draft

    def reject(self, fingerprint: str) -> None:
        if not self.storage:
            raise ValueError("storage is required to reject drafts")
        draft = self.storage.get_draft(fingerprint)
        url = draft.source_url if draft else ""
        self.storage.record_rejected(fingerprint, url)
        self.storage.delete_draft(fingerprint)
