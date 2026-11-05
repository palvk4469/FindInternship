"""Which matches are good enough to show.

An AI score and a keyword score aren't on the same scale: keyword scoring only sees words, so
even a strong listing rarely tops 60. Keyword-only matches use a lower cut-off, scaled from the
student's own threshold, instead of being buried under the AI cut-off.
"""

from sqlalchemy import ColumnElement, and_, or_

from app.models import Match

KEYWORD_SCALE = 0.7  # the default threshold of 65 becomes 46


def keyword_cutoff(threshold: int) -> int:
    return round(threshold * KEYWORD_SCALE)


def visible_clause(threshold: int) -> ColumnElement[bool]:
    return or_(
        and_(Match.method == "keyword", Match.score >= keyword_cutoff(threshold)),
        and_(Match.method != "keyword", Match.score >= threshold),
    )
