"""Services de recherche de recettes."""

from core.search.search_service import (
    recherche_filtres,
    recherche_vectorielle,
    generer_embedding,
    get_embedding_model
)

__all__ = [
    'recherche_filtres',
    'recherche_vectorielle',
    'generer_embedding',
    'get_embedding_model',
]
