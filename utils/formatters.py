#!/usr/bin/env python3
"""Utilitaires de formatage."""

from typing import Dict


def formater_recette_avec_lien(r: Dict) -> str:
    """Formate une recette avec son lien hypertexte et ses infos clés."""
    titre = r.get('titre', 'Sans titre')
    temps = r.get('temps_total', '?')
    ig = r.get('ig', '?')
    score_h = r.get('score_hashimoto', '?')
    batch = "🔄" if r.get('batch_friendly') else ""
    
    url = r.get('url') or r.get('source_url') or ""
    
    if url:
        return f"[**{titre}**]({url}) ({temps}min | IG: {ig} | H: {score_h}/10) {batch}"
    else:
        return f"**{titre}** ({temps}min | IG: {ig} | H: {score_h}/10) {batch}"
