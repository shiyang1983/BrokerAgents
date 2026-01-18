"""FinBERT sentiment analysis for financial text."""

from typing import Optional

import structlog

logger = structlog.get_logger()

# Lazy loading for the model
_tokenizer = None
_model = None
_device = None


def _load_model():
    """Lazy load the FinBERT model."""
    global _tokenizer, _model, _device

    if _model is not None:
        return

    try:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        logger.info("Loading FinBERT model...")

        _tokenizer = AutoTokenizer.from_pretrained("ProsusAI/finbert")
        _model = AutoModelForSequenceClassification.from_pretrained("ProsusAI/finbert")

        # Use GPU if available
        _device = "cuda" if torch.cuda.is_available() else "cpu"
        _model = _model.to(_device)
        _model.eval()

        logger.info("FinBERT model loaded", device=_device)

    except Exception as e:
        logger.error("Failed to load FinBERT model", error=str(e))
        raise


def analyze_sentiment(text: str) -> dict:
    """
    Analyze sentiment of financial text using FinBERT.

    Args:
        text: Financial text to analyze

    Returns:
        Dictionary with sentiment scores:
        - positive: float (0-1)
        - negative: float (0-1)
        - neutral: float (0-1)
        - label: str (positive, negative, or neutral)
        - confidence: float (0-1)
    """
    try:
        import torch

        _load_model()

        if _tokenizer is None or _model is None:
            return _default_sentiment()

        # Tokenize
        inputs = _tokenizer(
            text,
            return_tensors="pt",
            truncation=True,
            max_length=512,
            padding=True,
        )
        inputs = {k: v.to(_device) for k, v in inputs.items()}

        # Get predictions
        with torch.no_grad():
            outputs = _model(**inputs)
            probs = torch.nn.functional.softmax(outputs.logits, dim=-1)

        # FinBERT labels: positive, negative, neutral
        probs = probs[0].cpu().numpy()

        # Map indices to labels (FinBERT specific order)
        labels = ["positive", "negative", "neutral"]
        scores = {label: float(prob) for label, prob in zip(labels, probs)}

        # Determine dominant sentiment
        max_label = max(scores, key=scores.get)
        confidence = scores[max_label]

        return {
            "positive": round(scores["positive"], 4),
            "negative": round(scores["negative"], 4),
            "neutral": round(scores["neutral"], 4),
            "label": max_label,
            "confidence": round(confidence, 4),
        }

    except Exception as e:
        logger.error("Sentiment analysis error", error=str(e))
        return _default_sentiment()


def analyze_batch(texts: list[str]) -> list[dict]:
    """
    Analyze sentiment of multiple texts.

    Args:
        texts: List of financial texts

    Returns:
        List of sentiment dictionaries
    """
    try:
        import torch

        _load_model()

        if _tokenizer is None or _model is None:
            return [_default_sentiment() for _ in texts]

        # Tokenize batch
        inputs = _tokenizer(
            texts,
            return_tensors="pt",
            truncation=True,
            max_length=512,
            padding=True,
        )
        inputs = {k: v.to(_device) for k, v in inputs.items()}

        # Get predictions
        with torch.no_grad():
            outputs = _model(**inputs)
            probs = torch.nn.functional.softmax(outputs.logits, dim=-1)

        probs = probs.cpu().numpy()

        # Process results
        labels = ["positive", "negative", "neutral"]
        results = []

        for prob in probs:
            scores = {label: float(p) for label, p in zip(labels, prob)}
            max_label = max(scores, key=scores.get)

            results.append({
                "positive": round(scores["positive"], 4),
                "negative": round(scores["negative"], 4),
                "neutral": round(scores["neutral"], 4),
                "label": max_label,
                "confidence": round(scores[max_label], 4),
            })

        return results

    except Exception as e:
        logger.error("Batch sentiment analysis error", error=str(e))
        return [_default_sentiment() for _ in texts]


def _default_sentiment() -> dict:
    """Return default neutral sentiment."""
    return {
        "positive": 0.33,
        "negative": 0.33,
        "neutral": 0.34,
        "label": "neutral",
        "confidence": 0.34,
    }


def aggregate_sentiments(sentiments: list[dict]) -> dict:
    """
    Aggregate multiple sentiment analyses.

    Args:
        sentiments: List of sentiment dictionaries

    Returns:
        Aggregated sentiment with averages and trend
    """
    if not sentiments:
        return {
            "average_positive": 0.33,
            "average_negative": 0.33,
            "average_neutral": 0.34,
            "dominant_sentiment": "neutral",
            "sentiment_score": 0,
            "sample_count": 0,
        }

    avg_positive = sum(s["positive"] for s in sentiments) / len(sentiments)
    avg_negative = sum(s["negative"] for s in sentiments) / len(sentiments)
    avg_neutral = sum(s["neutral"] for s in sentiments) / len(sentiments)

    # Calculate sentiment score (-1 to 1)
    # Positive pushes towards 1, negative towards -1
    sentiment_score = avg_positive - avg_negative

    # Determine dominant sentiment
    if avg_positive > avg_negative and avg_positive > avg_neutral:
        dominant = "positive"
    elif avg_negative > avg_positive and avg_negative > avg_neutral:
        dominant = "negative"
    else:
        dominant = "neutral"

    # Calculate confidence distribution
    positive_count = sum(1 for s in sentiments if s["label"] == "positive")
    negative_count = sum(1 for s in sentiments if s["label"] == "negative")
    neutral_count = sum(1 for s in sentiments if s["label"] == "neutral")

    return {
        "average_positive": round(avg_positive, 4),
        "average_negative": round(avg_negative, 4),
        "average_neutral": round(avg_neutral, 4),
        "dominant_sentiment": dominant,
        "sentiment_score": round(sentiment_score, 4),
        "sample_count": len(sentiments),
        "distribution": {
            "positive": positive_count,
            "negative": negative_count,
            "neutral": neutral_count,
        },
    }


class SentimentAnalyzer:
    """Wrapper class for sentiment analysis operations."""

    def __init__(self, preload: bool = False):
        """
        Initialize sentiment analyzer.

        Args:
            preload: If True, load the model immediately
        """
        self.logger = logger.bind(component="sentiment_analyzer")

        if preload:
            try:
                _load_model()
            except Exception as e:
                self.logger.warning("Failed to preload model", error=str(e))

    def analyze(self, text: str) -> dict:
        """Analyze sentiment of a single text."""
        return analyze_sentiment(text)

    def analyze_batch(self, texts: list[str]) -> list[dict]:
        """Analyze sentiment of multiple texts."""
        return analyze_batch(texts)

    def aggregate(self, sentiments: list[dict]) -> dict:
        """Aggregate multiple sentiment results."""
        return aggregate_sentiments(sentiments)

    def analyze_and_aggregate(self, texts: list[str]) -> dict:
        """Analyze and aggregate sentiments in one call."""
        sentiments = self.analyze_batch(texts)
        return self.aggregate(sentiments)
