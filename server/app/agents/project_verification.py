"""Project-level verification agents for overall book validation."""

from typing import Dict, List, Any, Optional
from app.agents.outline_verification import VerificationResult
from app.utils.text import count_words


# ============================================================================
# PROJECT-LEVEL VALIDATION AGENTS
# ============================================================================

class BookLengthValidatorAgent:
    """Validates total book word count across all chapters."""

    @staticmethod
    def verify(
        chapters: List[Dict[str, Any]],
        min_total_words: int = 40000,
        target_total_words: Optional[int] = None
    ) -> VerificationResult:
        """Verify total book word count meets minimum threshold.

        Args:
            chapters: List of chapter objects from project
            min_total_words: Minimum total words for the book (default: 40,000)
            target_total_words: Optional target word count (if specified)

        Returns:
            VerificationResult with book length assessment
        """
        issues = []
        score = 1.0

        # Calculate total word count across all chapters
        total_words = 0
        completed_chapters = 0
        empty_chapters = 0

        for chapter in chapters:
            content = chapter.get("content", "")
            if content and content.strip():
                word_count = count_words(content)
                total_words += word_count
                completed_chapters += 1
            else:
                empty_chapters += 1

        total_chapters = len(chapters)

        # Validate against minimum threshold using simplified scoring
        # Match chapter validation philosophy: ratio-based scoring
        ratio = total_words / min_total_words if min_total_words > 0 else 0

        if ratio >= 1.0:
            # At or above minimum - perfect!
            score = 1.0
        elif ratio >= 0.9:
            # 90-99% of minimum - good, almost there
            shortage = min_total_words - total_words
            issues.append(f"Book is {shortage:,} words short of minimum {min_total_words:,} words ({ratio*100:.1f}% complete)")
            score = 0.9
        elif ratio >= 0.8:
            # 80-89% of minimum - acceptable, but needs more
            shortage = min_total_words - total_words
            issues.append(f"Book is {shortage:,} words short of minimum {min_total_words:,} words ({ratio*100:.1f}% complete)")
            score = 0.8
        else:
            # <80% of minimum - needs significant work
            shortage = min_total_words - total_words
            issues.append(f"Book is {shortage:,} words short of minimum {min_total_words:,} words ({ratio*100:.1f}% complete)")
            # Proportional scoring below 0.8
            score = max(0.0, ratio * 0.8)

        # Check against target if specified (optional validation)
        if target_total_words and target_total_words > 0 and total_words > 0:
            target_ratio = total_words / target_total_words
            variance_percent = ((total_words - target_total_words) / target_total_words) * 100

            if target_ratio < 0.9:
                issues.append(f"Book is {abs(variance_percent):.1f}% below optional target ({total_words:,} vs {target_total_words:,} words)")
                score = min(score, 0.85)
            elif target_ratio > 1.15:
                issues.append(f"Book is {variance_percent:.1f}% above optional target ({total_words:,} vs {target_total_words:,} words)")
                # Being over target is not as bad as being under
                score = min(score, 0.95)

        # Warn about empty chapters (informational, not factored into score)
        if empty_chapters > 0:
            issues.append(f"{empty_chapters}/{total_chapters} chapters have no content")

        score = max(0.0, min(1.0, score))

        suggestions = []
        if ratio < 1.0:  # Below minimum
            shortage = min_total_words - total_words
            if empty_chapters > 0:
                # Calculate words needed per empty chapter
                words_per_empty = int(shortage / empty_chapters) + 100  # Add buffer
                suggestions.append(f"Fill {empty_chapters} empty chapters with ~{words_per_empty:,} words each to reach {min_total_words:,} minimum")
            else:
                # No empty chapters - need to expand existing or add new ones
                avg_chapter_length = total_words // total_chapters if total_chapters > 0 else 2500
                if avg_chapter_length > 0:
                    chapters_needed = (shortage // avg_chapter_length) + 1
                    suggestions.append(f"Add {chapters_needed} new chapters (~{avg_chapter_length:,} words each)")
                words_per_existing = int(shortage / total_chapters) if total_chapters > 0 else 0
                if words_per_existing > 0:
                    suggestions.append(f"OR expand each existing chapter by ~{words_per_existing:,} words")

        if empty_chapters > 0 and ratio >= 1.0:
            # Book already meets minimum, just suggest completing empty chapters
            suggestions.append(f"Book meets minimum word count. Complete {empty_chapters} remaining chapters to finish.")

        return VerificationResult(
            agent_name="Book Length Validator",
            passed=score >= 0.8,  # CRITICAL: Book must meet minimum length
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "total_words": total_words,
                "min_total_words": min_total_words,
                "target_total_words": target_total_words,
                "total_chapters": total_chapters,
                "completed_chapters": completed_chapters,
                "empty_chapters": empty_chapters,
                "avg_words_per_chapter": total_words // completed_chapters if completed_chapters > 0 else 0,
                "percent_of_minimum": round((total_words / min_total_words) * 100, 1) if min_total_words > 0 else 0
            },
            is_critical=True  # CRITICAL: Book must meet minimum word count
        )


class ChapterCompletionAgent:
    """Validates all chapters have content and meet individual requirements."""

    @staticmethod
    def verify(
        chapters: List[Dict[str, Any]],
        min_chapter_words: int = 500
    ) -> VerificationResult:
        """Verify all chapters are complete with sufficient content.

        Args:
            chapters: List of chapter objects from project
            min_chapter_words: Minimum words per chapter

        Returns:
            VerificationResult with chapter completion assessment
        """
        issues = []
        score = 1.0

        empty_chapters = []
        short_chapters = []

        for chapter in chapters:
            chapter_title = chapter.get("title", f"Chapter {chapter.get('order', '?')}")
            content = chapter.get("content", "")

            if not content or not content.strip():
                empty_chapters.append(chapter_title)
            else:
                word_count = count_words(content)
                if word_count < min_chapter_words:
                    short_chapters.append((chapter_title, word_count))

        total_chapters = len(chapters)

        # Score based on completion
        if empty_chapters:
            empty_ratio = len(empty_chapters) / total_chapters
            issues.append(f"{len(empty_chapters)}/{total_chapters} chapters are empty: {', '.join(empty_chapters[:5])}")
            score -= empty_ratio * 0.6

        if short_chapters:
            short_ratio = len(short_chapters) / total_chapters
            issues.append(f"{len(short_chapters)} chapters below minimum {min_chapter_words} words")
            score -= short_ratio * 0.3

        score = max(0.0, min(1.0, score))

        suggestions = []
        if empty_chapters:
            suggestions.append(f"Generate content for {len(empty_chapters)} empty chapters")
        if short_chapters:
            for title, words in short_chapters[:3]:
                needed = min_chapter_words - words
                suggestions.append(f"Expand '{title}' by ~{needed} words")

        return VerificationResult(
            agent_name="Chapter Completion",
            passed=score >= 0.8,  # All chapters should have content
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "total_chapters": total_chapters,
                "empty_chapters": len(empty_chapters),
                "short_chapters": len(short_chapters),
                "completion_ratio": (total_chapters - len(empty_chapters)) / total_chapters if total_chapters > 0 else 0
            },
            is_critical=False
        )


class ChapterSequenceValidatorAgent:
    """Validates chapter ordering and sequence is complete."""

    @staticmethod
    def verify(chapters: List[Dict[str, Any]]) -> VerificationResult:
        """Verify chapter sequence is complete and ordered correctly.

        Args:
            chapters: List of chapter objects from project

        Returns:
            VerificationResult with sequence validation assessment
        """
        issues = []
        score = 1.0

        if not chapters:
            return VerificationResult(
                agent_name="Chapter Sequence Validator",
                passed=True,
                score=1.0,
                issues=["No chapters to validate"],
                suggestions=["Create chapters for the project"],
                details={},
                is_critical=False
            )

        # Check for gaps in chapter order
        chapter_orders = [ch.get("order", 0) for ch in chapters]
        chapter_orders_sorted = sorted(chapter_orders)

        expected_orders = list(range(len(chapters)))

        if chapter_orders_sorted != expected_orders:
            issues.append(f"Chapter order has gaps or duplicates: {chapter_orders_sorted}")
            score -= 0.3

        # Check for duplicate chapter titles
        chapter_titles = [ch.get("title", "") for ch in chapters]
        unique_titles = set(chapter_titles)

        if len(unique_titles) < len(chapter_titles):
            duplicates = len(chapter_titles) - len(unique_titles)
            issues.append(f"Found {duplicates} duplicate chapter titles")
            score -= 0.2

        score = max(0.0, min(1.0, score))

        suggestions = []
        if chapter_orders_sorted != expected_orders:
            suggestions.append("Reorder chapters to sequential numbering (0, 1, 2, ...)")
        if len(unique_titles) < len(chapter_titles):
            suggestions.append("Ensure all chapters have unique titles")

        return VerificationResult(
            agent_name="Chapter Sequence Validator",
            passed=score >= 0.8,
            score=score,
            issues=issues,
            suggestions=suggestions,
            details={
                "total_chapters": len(chapters),
                "unique_titles": len(unique_titles),
                "has_gaps": chapter_orders_sorted != expected_orders
            },
            is_critical=False
        )


# ============================================================================
# PROJECT VERIFICATION ORCHESTRATOR
# ============================================================================

class ProjectVerificationOrchestrator:
    """Orchestrates project-level verification agents."""

    def verify_project(
        self,
        project_data: Dict[str, Any],
        min_total_words: int = 40000,
        target_total_words: Optional[int] = None,
        min_chapter_words: int = 500
    ) -> Dict[str, Any]:
        """Run all project-level verification agents.

        Args:
            project_data: Project object with chapters
            min_total_words: Minimum total words for book (default: 40,000)
            target_total_words: Optional target total word count
            min_chapter_words: Minimum words per chapter

        Returns:
            Dictionary with all verification results
        """
        results = []

        chapters = project_data.get("chapters", [])

        # Run project-level validators
        results.append(BookLengthValidatorAgent.verify(
            chapters,
            min_total_words=min_total_words,
            target_total_words=target_total_words
        ))

        results.append(ChapterCompletionAgent.verify(
            chapters,
            min_chapter_words=min_chapter_words
        ))

        results.append(ChapterSequenceValidatorAgent.verify(chapters))

        # Calculate overall score
        from app.agents.chapter_verification import ChapterScoringAgent

        # Use custom weights for project-level validation
        project_weights = {
            "Book Length Validator": 0.60,  # 60% - Most critical
            "Chapter Completion": 0.30,      # 30% - Important
            "Chapter Sequence Validator": 0.10  # 10% - Nice to have
        }

        overall_result = ChapterScoringAgent.calculate_overall_score(results, project_weights)

        # Calculate aggregate statistics
        total_words = sum(
            len(ch.get("content", "").split())
            for ch in chapters
            if ch.get("content")
        )

        completed_chapters = sum(
            1 for ch in chapters
            if ch.get("content") and ch.get("content").strip()
        )

        return {
            "overall": overall_result.to_dict(),
            "individual_results": [r.to_dict() for r in results],
            "summary": {
                "total_agents": len(results),
                "passed_agents": sum(1 for r in results if r.passed),
                "failed_agents": sum(1 for r in results if not r.passed),
                "average_score": sum(r.score for r in results) / len(results) if results else 0.0,
                "total_words": total_words,
                "total_chapters": len(chapters),
                "completed_chapters": completed_chapters,
                "min_total_words": min_total_words,
                "percent_complete": round((total_words / min_total_words) * 100, 1) if min_total_words > 0 else 0
            }
        }
