"""
Tests for scoring agent
"""
import pytest
from datetime import datetime
from schemas import Paper, ScoreRequest
from services.scoring_agent import calculate_weighted_score
from settings import get_settings

settings = get_settings()


def test_calculate_weighted_score():
    """Test weighted score calculation"""
    scores = {
        "novelty": {"score": 5, "reason": "Test"},
        "technical_depth": {"score": 4, "reason": "Test"},
        "empirical_rigor": {"score": 3, "reason": "Test"},
        "clarity": {"score": 4, "reason": "Test"},
        "relevance": {"score": 5, "reason": "Test"}
    }

    weights = settings.default_weights

    total = calculate_weighted_score(scores, weights)

    # Calculate expected: 5*0.25 + 4*0.25 + 3*0.20 + 4*0.15 + 5*0.15
    # = 1.25 + 1.0 + 0.6 + 0.6 + 0.75 = 4.2
    assert total == 4.2


def test_weights_validation():
    """Test that weights must sum to 1.0"""
    # Valid weights
    valid_weights = {
        "novelty": 0.25,
        "technical_depth": 0.25,
        "empirical_rigor": 0.20,
        "clarity": 0.15,
        "relevance": 0.15
    }

    request = ScoreRequest(
        arxiv_id="2401.12345",
        weights=valid_weights
    )

    assert request.weights == valid_weights

    # Invalid weights (sum > 1)
    invalid_weights = {
        "novelty": 0.5,
        "technical_depth": 0.5,
        "empirical_rigor": 0.5,
        "clarity": 0.5,
        "relevance": 0.5
    }

    with pytest.raises(ValueError, match="Weights must sum to 1.0"):
        ScoreRequest(
            arxiv_id="2401.12345",
            weights=invalid_weights
        )


def test_score_request_validation():
    """Test ScoreRequest validation"""
    # Valid request with default weights
    request = ScoreRequest(arxiv_id="2401.12345")
    assert request.weights is None

    # Valid request with custom weights
    custom_weights = {
        "novelty": 0.3,
        "technical_depth": 0.3,
        "empirical_rigor": 0.2,
        "clarity": 0.1,
        "relevance": 0.1
    }

    request = ScoreRequest(
        arxiv_id="2401.12345",
        weights=custom_weights
    )
    assert request.weights == custom_weights


@pytest.fixture
def mock_paper():
    """Create a mock paper for testing"""
    return Paper(
        arxiv_id="2401.12345",
        title="Test Paper on Machine Learning",
        authors=["Author One", "Author Two"],
        summary="This is a test paper abstract about machine learning advances.",
        primary_category="cs.LG",
        categories=["cs.LG", "cs.AI"],
        pdf_url="https://arxiv.org/pdf/2401.12345.pdf",
        link="https://arxiv.org/abs/2401.12345",
        published=datetime.utcnow(),
        updated=datetime.utcnow()
    )


def test_paper_structure(mock_paper):
    """Test paper structure is correct"""
    assert mock_paper.arxiv_id == "2401.12345"
    assert isinstance(mock_paper.authors, list)
    assert len(mock_paper.authors) == 2
    assert isinstance(mock_paper.categories, list)
    assert mock_paper.primary_category in mock_paper.categories
