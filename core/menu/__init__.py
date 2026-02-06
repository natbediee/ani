"""Services de génération et stockage de menus."""

from core.menu.menu_service import generer_menu_intelligent_llm
from core.menu.menu_storage_service import (
    recuperer_menu,
    lister_menus,
    remplacer_recette_dans_menu,
    lister_recettes_menu,
    sauvegarder_menu,
    remplacer_recette_par_titre
)

__all__ = [
    'generer_menu_intelligent_llm',
    'recuperer_menu',
    'lister_menus',
    'remplacer_recette_dans_menu',
    'lister_recettes_menu',
    'sauvegarder_menu',
    'remplacer_recette_par_titre',
]
