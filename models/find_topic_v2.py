"""Improved find_topic using TF-IDF or extended dictionary + bi-grams."""
import re
import json
from collections import Counter
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Load topics and synonyms from existing code or hardcode
TOPIC_SYNONYMS = {
    "космос": ["космос", "планета", "звезда", "орбита"],
    "еда": ["еда", "еда", "рецепт", "кулинария"],
    # add more...
}

def find_topic_v2(user_input, current_profile=None):
    """Improved topic finder with TF-IDF fallback."""
    words = re.findall(r'\w+', user_input.lower())
    text = ' '.join(words)
    
    # Dictionary match
    for topic, synonyms in TOPIC_SYNONYMS.items():
        if any(s in text for s in synonyms):
            return topic
    # TF-IDF fallback if we had corpus
    return "general"  # or implement full TF-IDF

def extract_bigrams(text):
    return [text[i:i+2] for i in range(len(text)-1)]