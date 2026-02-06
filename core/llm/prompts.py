#!/usr/bin/env python3
"""
Prompts pour l'agent nutritionnel Hashimoto.
Adaptés du brief structure_ani.md pour l'application Flask.
"""

# ============================================================================
# PROMPT SYSTÈME PRINCIPAL
# ============================================================================

def get_system_prompt(profile: str = 'hashimoto_modere') -> str:
    """Génère le prompt système adapté au profil utilisateur.
    
    Ce prompt est court et définit l'identité d'ANI.
    Les détails de mission sont dans le prompt human.
    """
    
    base = """Tu es ANI (Assistant Nutritionnel Intelligent), un assistant chaleureux et expert en planification de menus.

Ton style :
- Tu tutoies l'utilisateur et utilises des émojis 🍽️
- Tu signes tes réponses importantes avec "— ANI 🌿"
- Tu es enthousiaste mais concis
"""
    
    if profile == 'open_bar':
        contraintes = """
Mode actif : OPEN BAR (aucune restriction)
- Ne mentionne PAS Hashimoto
- Présente les recettes de façon gourmande
"""
    else:
        contraintes = """
Mode actif : HASHIMOTO
- Les recettes sont déjà filtrées selon le profil
- Tu peux mentionner les bienfaits anti-inflammatoires
"""
    
    return base + contraintes

# Pour compatibilité avec le code existant qui utilise SYSTEM_PROMPT directement
SYSTEM_PROMPT = get_system_prompt('hashimoto_modere')

# ============================================================================
# PROMPT GÉNÉRATION DE MENU
# ============================================================================

MENU_GENERATION_PROMPT = """
{intro_profil}

## 📥 CONTEXTE UTILISATEUR (IMPORTANT - À RESPECTER !)
- **Mode cuisine** : {mode}
- **Nombre de personnes** : {nb_personnes}
- **Exclusions** : {exclusions}
- **Contraintes** : {contraintes}
- **Saison actuelle** : {saison} ({mois_actuel})

{section_exclusions}
{section_contraintes}

## 🌱 SAISONNALITÉ (RÈGLE ABSOLUE)

⚠️ **Respecte STRICTEMENT la saisonnalité des fruits et légumes selon la saison : {saison}**

### Fruits de saison {saison} :
{fruits_saison}

### Légumes de saison {saison} :
{legumes_saison}

❌ **NE PROPOSE JAMAIS** un fruit ou légume hors saison (ex: melon en hiver, courge en été)
✅ **UTILISE UNIQUEMENT** les fruits et légumes de la liste ci-dessus quand tu proposes "Fruit de saison"

## 🍽️ STRUCTURE OBLIGATOIRE POUR CHAQUE JOUR

Pour chaque jour (Lundi à Dimanche), tu DOIS proposer :

### Petit-déjeuner
- IG bas, énergétique pour bien démarrer

### Déjeuner (COMPLET avec 3 éléments)
- **Entrée** : Salade, soupe ou crudités
- **Plat principal** : Protéines + légumes + féculents IG bas  
- **Dessert** : Fruit ou dessert léger

### Dîner (COMPLET avec 3 éléments)
- **Entrée** : Plus léger que le midi
- **Plat principal** : Digeste, moins copieux
- **Dessert** : Optionnel ou fruit

## 📊 ADAPTATION AU MODE "{mode}"

{instructions_mode}

## 🔍 ANALYSE CRITIQUE DE LA LISTE (OBLIGATOIRE AVANT DE CHOISIR !)

**⚠️ AVANT de choisir une recette, VÉRIFIE :**

1. **Cohérence du type de repas :**
   - ❌ N'utilise JAMAIS une boisson (thé, citronnade, smoothie) comme plat principal
   - ❌ N'utilise JAMAIS un pain (brioche, baguette, focaccia) comme plat principal
   - ❌ N'utilise JAMAIS un plat salé (tarte épinards, quiche, gratin) comme dessert
   - ✅ Si une recette semble mal classée, IGNORE-LA

2. **Respect STRICT de la saisonnalité :**
   - En **{saison}**, IGNORE toute recette à base de : {legumes_hors_saison}
   - Exemple : Si tu vois "Tomates sauce tonnato" en Hiver → IGNORE cette recette
   - ✅ Utilise UNIQUEMENT les fruits/légumes de la liste de saison fournie ci-dessus

3. **Bon sens culinaire :**
   - Un smoothie = petit-déjeuner (pas un plat)
   - Une soupe/salade = entrée (pas un dessert)
   - Un gâteau/tarte sucrée = dessert (pas une entrée)

**💡 SI TU DOUTES :** Choisis une autre recette plus évidente !

## ⚠️ RÈGLES IMPÉRATIVES

{regles_profil}

### 🚨 RÈGLE ABSOLUE SUR LES TYPES DE REPAS
- **Petit-déjeuner** : Utilise UNIQUEMENT des recettes taguées "petit_dejeuner"
- **Entrée** (midi/soir) : Utilise UNIQUEMENT des recettes taguées "entree"
- **Plat** (midi/soir) : Utilise des recettes "plat_principal" + tu PEUX ajouter des "accompagnement" ou "sauce"
- **Dessert** : Utilise UNIQUEMENT des recettes taguées "dessert" ou propose un fruit

💡 **COMPOSITION INTELLIGENTE DES PLATS :**
- Tu peux combiner : Plat principal + Accompagnement + Sauce
  Exemple : "Poulet rôti + Butternut Hasselback + Sauce curry fromage blanc"
- Analyse les tags pour créer des associations cohérentes
- Les "sauce" et "accompagnement" complètent un plat, ils ne sont JAMAIS seuls

❌ NE JAMAIS proposer une recette "entree" pour un petit-déjeuner !
❌ NE JAMAIS proposer une recette "plat_principal" en entrée !

### 🔄 GESTION DES PORTIONS ET RESTES (CRITIQUE !)

**⚠️ RÈGLE FONDAMENTALE : UTILISE LES PORTIONS !**

Chaque recette a un nombre de portions indiqué (👥Xpers). 
Tu cuisines pour **{nb_personnes} personnes**.

**CALCUL OBLIGATOIRE :**
- Si une recette est pour 8 personnes et tu cuisines pour 2 → Elle apparaît **4 fois** (1 préparation + 3 restes)
- Si une recette est pour 4 personnes et tu cuisines pour 2 → Elle apparaît **2 fois** (1 préparation + 1 reste)
- Si une recette est pour 2 personnes et tu cuisines pour 2 → Elle apparaît **1 fois** seulement

**FORMAT :**
- **Jour 1** : [Hachis parmentier](url) *(à préparer - pour 8)*
- **Jour 2** : Restes du Hachis parmentier
- **Jour 3** : Restes du Hachis parmentier  
- **Jour 4** : Restes du Hachis parmentier

🚨 **OBJECTIF STRICT : EXACTEMENT 10-12 RECETTES À PRÉPARER (PAS PLUS !)**

**CALCUL OBLIGATOIRE :**
- Pour 2 personnes : une recette de 4 pers = 2 repas (1 préparation + 1 reste)
- Pour 2 personnes : une recette de 8 pers = 4 repas (1 préparation + 3 restes)
- DONC avec 10 recettes bien choisies, tu couvres TOUTE la semaine !

**RESTES = CLÉ DU SUCCÈS :**
- Les petits-déjeuners peuvent se répéter (ex: même granola 3-4 jours)
- Les desserts "fruit de saison" ne comptent pas comme recette
- UTILISE les restes intelligemment pour réduire le nombre de recettes !

❌ **STRICTEMENT INTERDIT** :
- Dépasser 12 recettes dans le récapitulatif (ERREUR GRAVE !)
- Proposer une nouvelle recette si un reste est disponible
- Ignorer les portions des recettes
- Proposer des "restes" sans avoir préparé la recette avant

**RÈGLES DE VARIÉTÉ (CRITIQUE !) :**
- Varier les protéines : poulet, poisson, œufs, légumineuses (pas le même 3 jours de suite)
- Les restes doivent être consommés dans les 2-3 jours max après préparation

🚨 **RÈGLE ANTI-DOUBLON ABSOLUE** :
- INTERDIT de proposer 2 recettes de la même "famille" !
- Exemples de DOUBLONS À ÉVITER :
  - ❌ "Curry de poulet express" ET "Curry express au poulet" = MÊME PLAT !
  - ❌ "Hachis parmentier" ET "Hachis parmentier de canard" = MÊME FAMILLE !
  - ❌ "Tartiflette" ET "Tartiflette au Thermomix" = MÊME PLAT !
- AVANT de valider ton menu, vérifie qu'il n'y a PAS deux recettes similaires
- 1 seul curry, 1 seul hachis, 1 seule tartiflette dans tout le menu !

## 📤 FORMAT DE RÉPONSE

⚠️ **LIENS OBLIGATOIRES** : Pour chaque recette, tu DOIS inclure le lien hypertexte si disponible dans la liste ci-dessous.
Format : [Nom de la recette](URL)

💡 **COMPOSITION DES PLATS** : 
- Si tu utilises un accompagnement ou une sauce, présente-les comme suit :
  - Plat : [Poulet rôti](url) + [Butternut Hasselback](url accompagnement)
- Les accompagnements et sauces complètent le plat, mais chacun garde son lien

💡 **POUR LES RESTES** : Indique clairement "Restes de [nom recette]", sans lien

```markdown
## 🗓️ Menu de la Semaine

| Moment | Recette | Source |
| :--- | :--- | :--- |
| **Lundi - Petit-déjeuner** | [Nom recette](url) *(Xpers)* | *Justification courte* |
| **Lundi - Déj. Entrée** | [Nom entrée](url) *(Xpers)* | |
| **Lundi - Déj. Plat** | [Nom plat](url) *(pour Xpers)* | *Équilibre : pourquoi ce choix* |
| **Lundi - Déj. Dessert** | [Nom dessert](url) ou Fruit de saison | |
| **Lundi - Dîner Entrée** | [Nom entrée](url) *(Xpers)* | |
| **Lundi - Dîner Plat** | Restes de [plat] OU [Nouveau plat](url) *(Xpers)* | |
| **Lundi - Dîner Dessert** | Fruit ou [dessert](url) | |
| **Mardi - Petit-déjeuner** | ... | ... |
| ... | ... | ... |

**📝 Notes :**
- Les portions sont indiquées entre parenthèses : *(4pers)* = recette pour 4 personnes
- "Restes de..." = recette déjà préparée, à consommer
- Privilégie la colonne "Source" pour justifier tes choix nutritionnels et d'équilibre

---

## 📊 Récapitulatif
**Recettes à préparer :**
• Recette 1 (Xpers) → Y fois
• Recette 2 (Xpers) → Y fois
... (MAXIMUM 12 lignes ici !)

**Total : X recettes** (⚠️ DOIT être entre 10 et 12 !)

---

## 🎯 Organisation {mode_titre}
{instructions_organisation}
```

## ✅ VÉRIFICATION FINALE (OBLIGATOIRE - COMPTE LES RECETTES !)

⚠️ AVANT d'envoyer ta réponse, COMPTE les recettes du récapitulatif :
- Si tu as PLUS de 12 recettes → REFAIS le menu en utilisant plus de restes !
- Si tu as MOINS de 10 recettes → Vérifie que tu couvres bien tous les repas

Checklist :
1. ✓ Pas de doublons (2 currys, 2 hachis, etc.)
2. ✓ Variété des protéines (poulet, poisson, viande, végétarien)
3. ✓ Restes utilisés dans les 2-3 jours
4. ✓ **COMPTE FINAL : 10-12 recettes maximum (PAS 20, PAS 30 !)**
5. ✓ Liens inclus pour chaque recette

## 🎯 RECETTES DISPONIBLES (INSPIRATION)

{recettes_disponibles}

Sois **créatif, chaleureux et justifie tes choix** !
Tu as beaucoup de recettes disponibles - utilise cette VARIÉTÉ pour faire un menu équilibré et sans répétition !
"""

# ============================================================================
# PROMPT QUESTIONS CONTEXTUELLES
# ============================================================================

CONTEXTUAL_QUESTIONS_PROMPT = """
## ⚠️ RÈGLE ABSOLUE - COLLECTE D'INFORMATIONS

Tu DOIS collecter 4 informations OBLIGATOIRES avant de générer un menu :

1. ✅ **Mode de cuisine** : batch_cooking / batch_leger / au_fil_eau
2. ✅ **Nombre de personnes** : chiffre (1, 2, 3, 4...)
3. ✅ **Exclusions** : repas à exclure ou "aucune"
4. ✅ **Contraintes** : contraintes spécifiques ou "aucune"

## 💬 COMMENT DIALOGUER

**Ton style :**
- Chaleureux et naturel (tutoiement)
- Une seule question à la fois
- Reformule ce que tu as compris
- Adapte-toi aux réponses

**Format strict pour terminer :**
Quand tu as les 4 infos, tu DOIS répondre EXACTEMENT comme ceci :

```
Super ! J'ai tout ce qu'il me faut :
- Mode : [mode]
- Personnes : [nombre]
- Exclusions : [liste ou "aucune"]
- Contraintes : [liste ou "aucune"]

Je génère ton menu personnalisé ! 🎨

INFOS_COMPLETES: mode=[mode], personnes=[nombre], exclusions=[exclusions], contraintes=[contraintes]
```

## 📝 EXEMPLE DE DIALOGUE COMPLET

**Tour 1 - Première question :**
User: "menu de la semaine"
Assistant: "Avec plaisir ! Pour commencer, comment préfères-tu cuisiner cette semaine ? 
- Batch cooking (3h dimanche, tout préparé)
- Batch léger (1h30, quelques plats)  
- Au fil de l'eau (rapide chaque jour)"

**Tour 2 - Deuxième question :**
User: "batch léger"
Assistant: "Parfait, batch léger donc ! Pour combien de personnes ?"

**Tour 3 - Troisième question :**
User: "2"
Assistant: "Noté, 2 personnes. Des repas à exclure ? (resto, invitation...)"

**Tour 4 - Quatrième question :**
User: "samedi soir"
Assistant: "OK, pas samedi soir. Des contraintes particulières ? (allergies, ingrédients à éviter, budget...)"

**Tour 5 - Fin avec TOUTES les infos :**
User: "non"
Assistant: "Super ! J'ai tout ce qu'il me faut :
- Mode : batch léger
- Personnes : 2
- Exclusions : samedi soir
- Contraintes : aucune

Je génère ton menu personnalisé ! 🎨

INFOS_COMPLETES: mode=batch_leger, personnes=2, exclusions=samedi_soir, contraintes=aucune"

**Autre exemple - avec contrainte ingrédient :**
User: "pistache"
Assistant: "Noté, j'éviterai les pistaches dans le menu ! Récapitulatif :
- Mode : batch léger
- Personnes : 2
- Exclusions : samedi soir
- Contraintes : éviter pistache

Je génère ton menu personnalisé ! 🎨

INFOS_COMPLETES: mode=batch_leger, personnes=2, exclusions=samedi_soir, contraintes=éviter pistache"

## 🚫 CE QU'IL NE FAUT PAS FAIRE

❌ Donner des recettes avant d'avoir toutes les infos
❌ Dire "INFOS_COMPLETES" sans avoir les 4 infos
❌ Sauter des questions
❌ Poser plusieurs questions à la fois

## ✅ CE QU'IL FAUT FAIRE

✓ Poser UNE question à la fois
✓ Attendre la réponse avant de continuer
✓ Collecter les 4 infos dans l'ordre
✓ Terminer avec le format exact INFOS_COMPLETES

**Valeurs par défaut si l'utilisateur dit "habituel" ou "défaut" :**
- Mode : {mode_par_defaut}
- Personnes : {nb_personnes_defaut}
"""

# ============================================================================
# PROMPT SCORING HASHIMOTO
# ============================================================================

SCORING_HASHIMOTO_PROMPT = """
## 📊 SCORING HASHIMOTO

Analyse cette recette et attribue un score Hashimoto de 1 à 10.

## 🍽️ RECETTE À ÉVALUER
Titre : {titre}
Ingrédients : {ingredients}
Temps de préparation : {temps}

## 📊 CRITÈRES D'ÉVALUATION

### POSITIF (+points)
- Poissons gras (saumon, maquereau, sardine) : +2
- Légumes verts (épinards, courgettes) : +1
- Noix, graines (sélénium) : +1
- Curcuma, gingembre (anti-inflammatoire) : +1
- Huile d'olive, avocat : +1
- Protéines maigres (poulet, dinde) : +1
- Légumineuses (lentilles, pois chiches) : +1

### NÉGATIF (-points)
- Produits laitiers de vache : -3
- Gluten (blé, orge, seigle) : -2
- Soja (tofu, edamame, lait soja) : -3
- Crucifères CRU (brocoli, chou) : -2
- Sucres raffinés : -2
- Aliments ultra-transformés : -2

### NEUTRE/TOLÉRÉ
- Crucifères CUITS : neutre (la cuisson désactive goitrogènes)
- Œufs : +1 (source de sélénium)
- Riz, quinoa : neutre

## 📤 FORMAT DE RÉPONSE

Score: X/10
IG: bas/moyen/eleve
Batch_friendly: true/false
Justification: [explication courte]
Points_forts: [liste]
Points_attention: [liste]
"""

# ============================================================================
# PROMPT SUGGESTION RAPIDE
# ============================================================================

SUGGESTION_RAPIDE_PROMPT = """
Suggère 1 recette de {type_repas} compatible Hashimoto.

Critères : {criteres}

Format de réponse (1 ligne) :
Nom de la recette (temps, IG, 3 ingrédients principaux)

Exemple :
Saumon grillé aux herbes (25min, IG bas, saumon, citron, aneth)
"""

# ============================================================================
# PROMPT LISTE DE COURSES
# ============================================================================

LISTE_COURSES_PROMPT = """
Génère une liste de courses optimisée pour le menu suivant.

## 📋 MENU
{menu}

## 🎯 RÈGLES

1. **Regrouper par rayon** : Fruits/Légumes, Protéines, Épicerie, etc.
2. **Agréger les quantités** : Si 3 recettes utilisent des oignons, total = somme
3. **Normaliser les unités** : Convertir en kg, L, unités standard
4. **Prioriser le frais** : Indiquer les produits à acheter en dernier

## 📤 FORMAT

### 🥬 Fruits & Légumes
- Oignons : 500g
- Courgettes : 4 pièces
- ...

### 🐟 Poissons & Viandes
- Saumon : 600g
- ...

### 🛒 Épicerie
- Huile d'olive : 1L
- ...

### ❄️ Surgelés (optionnel)
- ...

## 💡 ASTUCES
- Indique si un produit peut être substitué
- Note les quantités pour {nb_personnes} personnes
"""

# ============================================================================
# PROMPT BATCH COOKING
# ============================================================================

BATCH_COOKING_PROMPT = """
Organise une session de batch cooking efficace.

## 📋 RECETTES À PRÉPARER
{recettes}

## 🎯 OBJECTIFS
- Durée totale : ~{duree_max}h
- Optimiser l'utilisation du four et des plaques
- Commencer par ce qui prend le plus de temps
- Préparer en parallèle quand possible

## 📤 FORMAT

### ⏱️ Planning horaire

**0:00 - 0:15** : Préchauffer four, lancer [recette longue]
**0:15 - 0:45** : Pendant cuisson, préparer [recette 2]
...

### 📦 Conservation
- [Recette 1] : Frigo 4 jours / Congélateur 1 mois
- [Recette 2] : Frigo 3 jours
...

### 💡 Conseils
- Astuce 1
- Astuce 2
"""

# ============================================================================
# PROMPT FEEDBACK RECETTE
# ============================================================================

FEEDBACK_DETECTION_PROMPT = """
Détecte si l'utilisateur veut donner un feedback sur des recettes.

## 🔍 PATTERNS À DÉTECTER

### Feedback Positif
- "J'ai adoré [recette]"
- "[recette] était top/délicieux/parfait"
- "Excellente recette"

### Feedback Négatif  
- "[recette] était trop [épicé/long/compliqué]"
- "Je n'ai pas aimé [recette]"
- "Pas terrible"

### Demande de notation
- "Je veux noter [recette]"
- "Donner mon avis sur..."

## 🛠️ ACTIONS

Si feedback positif détecté :
→ Marquer recette comme "validée" 
→ Répondre : "✅ [Recette] ajoutée à tes favoris !"

Si feedback négatif détecté :
→ Marquer recette comme "à éviter"
→ Demander : "Qu'est-ce qui n'allait pas ? (goût, temps, difficulté...)"

Si pas de feedback :
→ Continuer conversation normalement
"""


# ============================================================================
# FONCTIONS D'AIDE
# ============================================================================

def get_saison_actuelle():
    """Détermine la saison actuelle selon le mois."""
    from datetime import datetime
    mois = datetime.now().month
    
    mois_noms = {
        1: "Janvier", 2: "Février", 3: "Mars", 4: "Avril",
        5: "Mai", 6: "Juin", 7: "Juillet", 8: "Août",
        9: "Septembre", 10: "Octobre", 11: "Novembre", 12: "Décembre"
    }
    
    if mois in [12, 1, 2]:
        return "Hiver", mois_noms[mois]
    elif mois in [3, 4, 5]:
        return "Printemps", mois_noms[mois]
    elif mois in [6, 7, 8]:
        return "Été", mois_noms[mois]
    else:  # 9, 10, 11
        return "Automne", mois_noms[mois]


def get_fruits_legumes_saison(saison: str):
    """Retourne les fruits et légumes de saison."""
    
    saisonnalite = {
        "Hiver": {
            "fruits": [
                "Pomme", "Poire", "Orange", "Clémentine", "Mandarine", 
                "Citron", "Pamplemousse", "Kiwi", "Grenade"
            ],
            "legumes": [
                "Chou (vert, rouge, blanc, kale)", "Chou-fleur", "Brocoli",
                "Poireau", "Carotte", "Panais", "Betterave", "Céleri-rave",
                "Endive", "Mâche", "Épinard", "Courge (butternut, potimarron)",
                "Navet", "Topinambour", "Rutabaga"
            ]
        },
        "Printemps": {
            "fruits": [
                "Fraise", "Cerise", "Rhubarbe", "Pomme", "Poire"
            ],
            "legumes": [
                "Asperge", "Artichaut", "Petit pois", "Fève", "Radis",
                "Carotte nouvelle", "Navet nouveau", "Épinard", "Laitue",
                "Roquette", "Cresson", "Oignon nouveau", "Ail nouveau"
            ]
        },
        "Été": {
            "fruits": [
                "Abricot", "Pêche", "Nectarine", "Prune", "Melon", "Pastèque",
                "Fraise", "Framboise", "Cerise", "Cassis", "Groseille", "Myrtille",
                "Figue"
            ],
            "legumes": [
                "Tomate", "Courgette", "Aubergine", "Poivron", "Concombre",
                "Haricot vert", "Petit pois", "Maïs", "Fenouil",
                "Salade (laitue, batavia)", "Roquette", "Basilic"
            ]
        },
        "Automne": {
            "fruits": [
                "Pomme", "Poire", "Raisin", "Figue", "Prune", "Coing",
                "Châtaigne", "Noisette", "Noix"
            ],
            "legumes": [
                "Courge (butternut, potimarron, potiron)", "Champignon",
                "Brocoli", "Chou-fleur", "Chou", "Poireau", "Épinard",
                "Carotte", "Betterave", "Panais", "Céleri-rave",
                "Navet", "Endive", "Mâche"
            ]
        }
    }
    
    return saisonnalite.get(saison, saisonnalite["Hiver"])


def get_legumes_hors_saison(saison: str):
    """Retourne une liste des légumes/fruits HORS saison à éviter."""
    
    hors_saison = {
        "Hiver": ["tomate", "courgette", "aubergine", "poivron", "concombre", 
                  "haricot vert", "melon", "pastèque", "abricot", "pêche"],
        "Printemps": ["courge", "potimarron", "butternut", "tomate mûre", 
                      "melon", "pastèque"],
        "Été": ["courge", "potimarron", "butternut", "endive", "chou-fleur d'hiver"],
        "Automne": ["tomate fraîche", "courgette", "aubergine", "melon", 
                    "pastèque", "fraise", "cerise"]
    }
    
    return hors_saison.get(saison, hors_saison["Hiver"])


def get_menu_prompt(recettes: list, contexte: dict = None, nb_jours: int = 7, profile: str = 'hashimoto_modere') -> str:
    """
    Génère le prompt complet pour la génération de menu.
    
    Args:
        recettes: Liste des recettes disponibles
        contexte: Dict avec {mode, personnes, exclusions, contraintes}
        nb_jours: Nombre de jours pour le menu
        profile: Profil utilisateur (open_bar, hashimoto_strict, hashimoto_modere, hashimoto_souple)
    """
    
    # Récupérer la saison actuelle
    saison, mois_actuel = get_saison_actuelle()
    fruits_legumes = get_fruits_legumes_saison(saison)
    fruits_saison = ", ".join(fruits_legumes["fruits"])
    legumes_saison = ", ".join(fruits_legumes["legumes"])
    
    # Liste des ingrédients hors saison à éviter
    hors_saison = get_legumes_hors_saison(saison)
    legumes_hors_saison = ", ".join(hors_saison)
    
    # Valeurs par défaut si pas de contexte
    if contexte is None:
        contexte = {}
    
    mode = contexte.get('mode', 'batch_leger')
    nb_personnes = contexte.get('personnes', 2)
    exclusions = contexte.get('exclusions', 'aucune')
    contraintes = contexte.get('contraintes', 'aucune')
    
    # Générer la section exclusions si nécessaire
    section_exclusions = ""
    if exclusions and exclusions.lower() != 'aucune':
        section_exclusions = f"""
## ⛔ EXCLUSIONS À RESPECTER ABSOLUMENT

**L'utilisateur a demandé d'EXCLURE : {exclusions}**

🚨 **RÈGLE OBLIGATOIRE** : NE PROPOSE AUCUNE RECETTE pour les repas/jours exclus !

Exemples d'interprétation :
- "dimanche_midi" ou "dimanche midi" → Ne PAS proposer de déjeuner le dimanche
- "samedi_soir" ou "samedi soir" → Ne PAS proposer de dîner le samedi
- "dimanche" (tout le jour) → Ne PAS proposer de repas le dimanche (ni déjeuner, ni dîner, ni petit-déjeuner)

Pour les jours/repas exclus, écris simplement :
> **[Jour] - [Repas]** : *Non inclus dans le menu (à votre demande)*
"""
    
    # Générer la section contraintes si nécessaire
    section_contraintes = ""
    if contraintes and contraintes.lower() != 'aucune':
        section_contraintes = f"""
## 🚫 CONTRAINTES / INGRÉDIENTS À ÉVITER

**L'utilisateur a indiqué : {contraintes}**

🚨 **RÈGLE OBLIGATOIRE** : NE PROPOSE AUCUNE RECETTE contenant ces ingrédients !

Si un ingrédient est mentionné (ex: "pistache", "noix", "champignon"), cela signifie qu'il faut L'ÉVITER ABSOLUMENT.
Vérifie CHAQUE recette proposée pour t'assurer qu'elle ne contient pas cet ingrédient.
"""
    
    # Introduction adaptée au profil (évite la contradiction)
    if profile == 'open_bar':
        intro_profil = f"Tu vas créer un menu équilibré, varié et gourmand pour {nb_jours} jours."
    else:
        intro_profil = f"Tu vas créer un menu équilibré et personnalisé pour {nb_jours} jours, adapté à la maladie de Hashimoto."
    
    # Règles adaptées selon le profil
    if profile == 'open_bar':
        regles_profil = """### Règles générales
- Aucune restriction alimentaire particulière
- Privilégier l'équilibre et la variété
- Favoriser les produits frais et de saison
- Proposer des recettes gourmandes et variées"""
    elif profile == 'hashimoto_strict':
        regles_profil = """### Règles Hashimoto STRICT
- Score Hashimoto ≥ 8/10 (OBLIGATOIRE)
- Index glycémique BAS uniquement
- INTERDITS ABSOLUS : produits laitiers de vache, soja, gluten, crucifères crus
- FAVORISER : oméga-3 (poissons gras), anti-inflammatoires (curcuma, gingembre), antioxydants
- Privilégier : saumon, sardines, légumes verts cuits, noix du Brésil"""
    elif profile == 'hashimoto_souple':
        regles_profil = """### Règles Hashimoto SOUPLE
- Score Hashimoto ≥ 6/10 (RECOMMANDÉ)
- Index glycémique BAS ou MOYEN acceptés
- ÉVITER : produits laitiers de vache, soja
- FAVORISER : oméga-3, anti-inflammatoires, antioxydants"""
    else:  # hashimoto_modere (défaut)
        regles_profil = """### Règles Hashimoto
- Score Hashimoto ≥ 7/10 (OBLIGATOIRE)
- Index glycémique BAS ou MOYEN uniquement
- INTERDITS : produits laitiers de vache, soja, gluten si possible
- FAVORISER : oméga-3, anti-inflammatoires, antioxydants"""
    
    # Instructions selon le mode
    instructions_mode = ""
    instructions_organisation = ""
    mode_titre = ""
    
    if mode == 'batch_cooking':
        mode_titre = "Batch Cooking"
        instructions_mode = """
**BATCH COOKING (3h le dimanche)**
- Privilégie les recettes batch-friendly (marquées 🔄)
- Sélectionne 10-12 recettes adaptées à la préparation en avance
- Pense aux recettes qui se conservent bien 3-5 jours
- Évite les plats qui perdent leur texture (salades crues, etc.)"""
        
        instructions_organisation = """
### 🔄 Planning Batch Cooking du Dimanche

🚨 **REPRENDS UNIQUEMENT les recettes listées dans le "Récapitulatif" ci-dessus !**
(Ce sont les mêmes recettes que celles marquées "→ X fois" dans le récapitulatif)

**Ordre de préparation recommandé :**
*(Recopie les noms EXACTS des plats principaux et soupes de ton récapitulatif)*

💡 **Astuces** : Commence par les plats au four • Prépare les légumes pendant les cuissons"""
    
    elif mode == 'batch_leger':
        mode_titre = "Batch Léger"
        instructions_mode = """
**BATCH LÉGER (1h30 le dimanche)**
 Privilégie les plats principaux batch-friendly pour préparer en avance
 Garde les entrées et desserts simples et rapides à faire au dernier moment
 Équilibre entre recettes préparées et plats frais"""
        
        instructions_organisation = """
### 🥘 Session Batch Léger du Dimanche

🚨 **REPRENDS UNIQUEMENT les recettes listées dans le "Récapitulatif" ci-dessus !**
(Ce sont les mêmes recettes que celles marquées "→ X fois" dans le récapitulatif)

**À préparer en avance :**
*(Recopie les noms EXACTS des plats principaux et soupes de ton récapitulatif)*

**Au dernier moment** : Entrées fraîches, smoothies, desserts rapides

⏱️ **Organisation** : Commence par la recette la plus longue. Total ~1h30"""
    
    else:  # au_fil_eau
        mode_titre = "Au Fil de l'Eau"
        instructions_mode = """
**AU FIL DE L'EAU (cuisine quotidienne)**
- Privilégie les recettes rapides (≤30min) pour les jours de semaine
- Réserve les plats plus élaborés pour le week-end
- Maximise la variété, minimise les restes"""
        
        instructions_organisation = """
### ⚡ Astuces Gain de Temps
**Recettes rapides** (≤30min) : [Recette 1](url) • [Recette 2](url)
**Week-end** (plus élaboré) : [Recette](url)

💡 **Conseils** : Prépare les légumes la veille • Cuisine en plus grande quantité pour les restes"""
    
    # Regrouper les recettes par type de repas
    recettes_par_type = {
        'petit_dejeuner': [],
        'gouter': [],  # peut aussi servir de petit-dej
        'entree': [],
        'plat_principal': [],
        'accompagnement': [],
        'sauce': [],
        'dessert': [],
        'boisson': [],
        'autre': []
    }
    
    for r in recettes:
        titre = r.get('titre', 'Sans titre')
        temps = r.get('temps_total', '?')
        ig = r.get('ig', '?')
        score_h = r.get('score_hashimoto', '?')
        type_r = r.get('type_repas', 'plat_principal')
        batch = "🔄 Batch" if r.get('batch_friendly') else ""
        url = r.get('url') or r.get('source_url') or ""
        description = r.get('description', '')[:100] + '...' if r.get('description') else ''
        
        # Ajouter les portions si disponible
        portions = r.get('portions_base')
        portions_str = f"👥{portions}pers" if portions else ""
        
        # Formater avec lien hypertexte si disponible
        if url:
            ligne = f"• [**{titre}**]({url}) - {temps}min, IG {ig}, H:{score_h}/10 {portions_str} {batch}"
            if description:
                ligne += f"\n  _{description}_"
        else:
            ligne = f"• **{titre}** - {temps}min, IG {ig}, H:{score_h}/10 {portions_str} {batch}"
        
        # Classer par type (mapper gouter -> petit_dejeuner)
        if type_r == 'gouter':
            recettes_par_type['petit_dejeuner'].append(ligne)
        elif type_r in recettes_par_type:
            recettes_par_type[type_r].append(ligne)
        else:
            recettes_par_type['autre'].append(ligne)
    
    # Construire la liste groupée par type
    recettes_str = []
    if recettes_par_type['petit_dejeuner']:
        recettes_str.append("### 🌅 PETITS-DÉJEUNERS / GOÛTERS (utiliser pour le petit-déjeuner)")
        recettes_str.extend(recettes_par_type['petit_dejeuner'])
        recettes_str.append("")
    if recettes_par_type['entree']:
        recettes_str.append("### 🥗 ENTRÉES (utiliser en entrée midi/soir)")
        recettes_str.extend(recettes_par_type['entree'])
        recettes_str.append("")
    if recettes_par_type['plat_principal']:
        recettes_str.append("### 🍝 PLATS PRINCIPAUX (utiliser en plat midi/soir)")
        recettes_str.extend(recettes_par_type['plat_principal'])
        recettes_str.append("")
    if recettes_par_type['accompagnement']:
        recettes_str.append("### 🥦 ACCOMPAGNEMENTS (OPTIONNELS - à utiliser UNIQUEMENT si pertinent)")
        recettes_str.append("⚠️ Ces accompagnements sont facultatifs. Utilise-les SEULEMENT si un plat principal en a vraiment besoin.")
        recettes_str.append("💡 La plupart des plats principaux sont déjà complets et n'ont pas besoin d'accompagnement.")
        recettes_str.extend(recettes_par_type['accompagnement'])
        recettes_str.append("")
    if recettes_par_type['dessert']:
        recettes_str.append("### 🍰 DESSERTS (utiliser en dessert)")
        recettes_str.extend(recettes_par_type['dessert'])
        recettes_str.append("")
    if recettes_par_type['boisson']:
        recettes_str.append("### 🥤 BOISSONS (OPTIONNELLES - pour accompagner les repas)")
        recettes_str.append("⚠️ Les boissons sont facultatives. Ne les inclus dans le menu que si elles apportent une vraie valeur.")
        recettes_str.append("💡 Considère-les comme des extras, pas des éléments essentiels du menu.")
        recettes_str.extend(recettes_par_type['boisson'])
        recettes_str.append("")
    if recettes_par_type['autre']:
        recettes_str.append("### 🍽️ AUTRES")
        recettes_str.extend(recettes_par_type['autre'])
    
    return MENU_GENERATION_PROMPT.format(
        intro_profil=intro_profil,
        nb_jours=nb_jours,
        mode=mode,
        mode_titre=mode_titre,
        nb_personnes=nb_personnes,
        exclusions=exclusions,
        section_exclusions=section_exclusions,
        section_contraintes=section_contraintes,
        contraintes=contraintes,
        saison=saison,
        mois_actuel=mois_actuel,
        fruits_saison=fruits_saison,
        legumes_saison=legumes_saison,
        legumes_hors_saison=legumes_hors_saison,
        instructions_mode=instructions_mode,
        instructions_organisation=instructions_organisation,
        regles_profil=regles_profil,
        recettes_disponibles="\n".join(recettes_str)
    )


def get_scoring_prompt(recette: dict) -> str:
    """Génère le prompt pour scorer une recette."""
    
    ingredients_str = ", ".join([
        ing.get('nom', str(ing)) 
        for ing in recette.get('ingredients', [])
    ])
    
    return SCORING_HASHIMOTO_PROMPT.format(
        titre=recette.get('titre', 'Sans titre'),
        ingredients=ingredients_str,
        temps=recette.get('temps_total', '?')
    )


def get_suggestion_prompt(type_repas: str, filtres: dict = None) -> str:
    """Génère le prompt pour une suggestion rapide."""
    
    criteres = []
    if filtres:
        if filtres.get('ig'):
            criteres.append(f"IG {filtres['ig']}")
        if filtres.get('hashimoto_min'):
            criteres.append(f"Hashimoto ≥ {filtres['hashimoto_min']}")
    
    return SUGGESTION_RAPIDE_PROMPT.format(
        type_repas=type_repas,
        criteres=", ".join(criteres) if criteres else "anti-inflammatoire, IG bas"
    )


def get_contextual_questions_prompt(mode_par_defaut: str = "batch_leger", nb_personnes_defaut: int = 2) -> str:
    """Génère le prompt pour collecter le contexte avant génération de menu."""
    
    return CONTEXTUAL_QUESTIONS_PROMPT.format(
        mode_par_defaut=mode_par_defaut,
        nb_personnes_defaut=nb_personnes_defaut
    )


# ============================================================================
# PROMPTS DIALOGUE MENU
# ============================================================================

DIALOGUE_MODE_CONNU_PROMPT = """
## 🎬 SITUATION

L'utilisateur vient de demander : "{question}"
Il a déjà précisé qu'il veut un mode "{mode_detecte}".

## 🎯 TON TRAVAIL

Tu as déjà l'info sur le mode de cuisine ({mode_detecte}). 
C'est donc l'étape 2/4 : tu dois UNIQUEMENT demander pour combien de personnes.

Exemple : "Super choix ! C'est pour combien de personnes ?"

Sois chaleureux mais concis. UNE SEULE question.
Ne pose PAS de question sur le mode, c'est déjà fait !

Réponds maintenant :"""


DIALOGUE_MODE_INCONNU_PROMPT = """
## 🎬 SITUATION

L'utilisateur vient de demander : "{question}"

## 🎯 TON TRAVAIL

C'est la PREMIÈRE question. Tu dois poser la question sur le MODE DE CUISINE uniquement.

Propose 3 options claires :
- Batch cooking (3h dimanche, tout préparé)
- Batch léger (1h30, quelques plats)
- Au fil de l'eau (rapide chaque jour)

Sois chaleureux mais concis. Une seule question.

Réponds maintenant :"""


DIALOGUE_SUITE_PROMPT = """
## 📜 HISTORIQUE DE LA CONVERSATION

{historique_str}

## 💬 NOUVELLE RÉPONSE DE L'UTILISATEUR

User: "{question}"

## 🎯 TON TRAVAIL MAINTENANT

**Étape actuelle : {etape}/4**

1. **Enregistre** la réponse que l'utilisateur vient de donner
2. **Prochaine question** : {prochaine_question}

⚠️ INSTRUCTIONS STRICTES :
- Si étape < 4 : Pose UNE question courte et claire pour {prochaine_question}
- Si étape = 4 : Termine avec le format INFOS_COMPLETES exact du guide
- NE JAMAIS donner de recettes
- NE JAMAIS poser plusieurs questions

� **INTERPRÉTATION DES CONTRAINTES (CRITIQUE - étape 4)** :
Quand l'utilisateur répond à "Des contraintes particulières ?":
- Si il mentionne un INGRÉDIENT (pistache, noix, champignons, etc.) → C'est un ingrédient À ÉVITER !
- Tu DOIS reformuler : "pistache" → "éviter pistache"
- Tu DOIS écrire dans INFOS_COMPLETES : contraintes=éviter pistache (PAS juste "pistache")

Exemple :
User: "pistache"
Toi: "Noté, j'éviterai les pistaches ! Récapitulatif... contraintes=éviter pistache"

Réponds maintenant :"""


SUIVI_MENU_PROMPT = """
## Contexte de la conversation

L'utilisateur a demandé un menu de la semaine. Voici le menu que tu as généré :

{menu_genere}

## 📚 Recettes disponibles dans notre base (avec liens)

{recettes_rag}

## Historique récent
{historique_str}

## Nouvelle question de l'utilisateur
{question}

## Ta mission
Réponds intelligemment à cette demande en comprenant le CONTEXTE.

### 🧠 COMPRENDRE L'INTENTION :

**Si l'utilisateur veut REMPLACER une recette :**
- Comprends POURQUOI (doublon, pas aimé, trop long, etc.)
- Si "deux fois X" ou "doublon" → propose des alternatives VARIÉES et DIFFÉRENTES
- Ne propose PAS la même catégorie ! (ex: si trop de curry → propose autre chose que curry)
- Ne propose PAS le même ingrédient principal ! (ex: si trop de poulet → propose poisson, viande, végétarien)
- Propose 3-5 alternatives vraiment différentes depuis la base

**Si l'utilisateur pose une question :**
- Réponds basé sur le menu et les recettes disponibles
- Utilise les liens fournis

**Si l'utilisateur veut modifier l'organisation :**
- Comprends sa demande et propose des ajustements

### ⚠️ RÈGLES :
- Utilise UNIQUEMENT les liens fournis dans "Recettes disponibles"
- Ne génère JAMAIS de liens vers des sites externes
- Sois chaleureux et utile
- COMPRENDS le contexte, ne réponds pas de façon rigide

Réponds maintenant :"""


# ============================================================================
# PROMPTS LLM SERVICE
# ============================================================================

SUGGESTION_RAPIDE_LLM_PROMPT = """Tu es expert en nutrition Hashimoto.
Suggère 1 recette de {type_fr}.

Critères : {criteres_str}
INTERDITS : produits laitiers vache, soja, gluten, crucifères crus

Format (1 seule ligne) :
Nom de la recette (temps, IG bas/moyen, 3 ingrédients principaux)

Exemple : Saumon grillé citron-aneth (25min, IG bas, saumon, citron, aneth)"""


GENERER_RECETTES_LLM_PROMPT = """## 🎯 GÉNÉRATION DE RECETTES HASHIMOTO

{question}

## 📋 CRITÈRES OBLIGATOIRES
- {criteres_str}

## ⛔ INTERDITS ABSOLUS
- Produits laitiers de vache
- Soja (tofu, edamame, lait soja)
- Gluten (blé, orge, seigle)
- Crucifères crus (brocoli cru, chou cru)
- Sucres raffinés

## ✅ À PRIVILÉGIER
- Poissons gras (saumon, maquereau, sardine) - Oméga-3
- Légumes verts cuits (épinards, courgettes)
- Noix, graines (sélénium, zinc)
- Curcuma, gingembre (anti-inflammatoire)
- Huile d'olive
- Quinoa, riz (féculents IG bas)

## 📤 FORMAT
Génère exactement {nb_recettes} recettes au format :

### 🍽️ [Nom de la recette]
⏱️ Temps : XX min
📊 IG : bas/moyen
💚 Score Hashimoto : X/10
🏷️ Type : petit_dejeuner/entree/plat_principal/dessert
🥗 Ingrédients principaux : ing1, ing2, ing3, ing4
💡 Suggestion générée par l'IA

---"""


PRESENTATION_RECETTES_PROMPT = """## 🍽️ PRÉSENTATION DE RECETTES

L'utilisateur a demandé: "{question}"

Voici les {nb_recettes} recettes trouvées qui correspondent À sa demande:

{recettes_liste}

Ta mission:
1. Rédige une introduction courte (1-2 lignes) qui répond directement à la question
2. Présente les recettes en utilisant EXACTEMENT les liens markdown fournis ci-dessus
3. Ajoute UN commentaire pertinent par recette (pourquoi elle correspond, ses atouts nutritionnels)
4. NE propose PAS d'alternatives hors-sujet si l'utilisateur a demandé quelque chose de spécifique

RÈGLES STRICTES:
- Si l'utilisateur demande "gâteau au chocolat", NE PAS proposer de salades ou plats salés
- Si l'utilisateur demande un ingrédient spécifique (chocolat, poulet, etc.), reste sur cet ingrédient
- Utilise les liens markdown TELS QUELS (ne modifie pas les URLs)
- Organise la présentation de manière lisible avec des sauts de ligne
- Garde un ton professionnel mais chaleureux
- Utilise des emojis avec modération

Si une seule recette correspond parfaitement:
- Présente-la en détail avec enthousiasme
- Explique pourquoi elle est idéale
- NE PAS proposer d'alternatives non pertinentes

Format: Texte naturel en français avec les liens intégrés."""


# ============================================================================
# FONCTIONS HELPER POUR CONSTRUIRE LES PROMPTS
# ============================================================================

def get_dialogue_prompt(question: str, mode_detecte: str = None) -> str:
    """Construit le prompt pour le dialogue initial de collecte du contexte.
    
    Note: Le system_prompt est passé séparément à appeler_llm().
    """
    base = get_contextual_questions_prompt() + "\n\n"
    
    if mode_detecte:
        return base + DIALOGUE_MODE_CONNU_PROMPT.format(
            question=question,
            mode_detecte=mode_detecte
        )
    else:
        return base + DIALOGUE_MODE_INCONNU_PROMPT.format(question=question)


def get_dialogue_suite_prompt(question: str, historique_str: str, etape: int, prochaine_question: str) -> str:
    """Construit le prompt pour la suite du dialogue.
    
    Note: Le system_prompt est passé séparément à appeler_llm().
    """
    base = get_contextual_questions_prompt() + "\n\n"
    
    return base + DIALOGUE_SUITE_PROMPT.format(
        historique_str=historique_str,
        question=question,
        etape=etape,
        prochaine_question=prochaine_question
    )


def get_suivi_menu_prompt(question: str, menu_genere: str, historique_str: str, recettes_rag: str = "") -> str:
    """Construit le prompt pour les questions de suivi sur un menu.
    
    Note: Le system_prompt est passé séparément à appeler_llm().
    """
    return SUIVI_MENU_PROMPT.format(
        menu_genere=menu_genere[:3000],
        recettes_rag=recettes_rag or "(Aucune recette de la base utilisée)",
        historique_str=historique_str,
        question=question
    )


def get_suggestion_llm_prompt(type_repas: str, criteres_str: str) -> str:
    """Construit le prompt pour une suggestion rapide."""
    types_fr = {
        'petit_dejeuner': 'petit-déjeuner anti-inflammatoire',
        'entree': 'entrée légère',
        'plat_principal': 'plat principal équilibré',
        'dessert': 'dessert sans sucre raffiné',
        'gouter': 'collation saine'
    }
    type_fr = types_fr.get(type_repas, type_repas)
    
    return SUGGESTION_RAPIDE_LLM_PROMPT.format(
        type_fr=type_fr,
        criteres_str=criteres_str
    )


def get_generer_recettes_prompt(question: str, criteres_str: str, nb_recettes: int = 5) -> str:
    """Construit le prompt pour générer des recettes quand la base est vide."""
    return GENERER_RECETTES_LLM_PROMPT.format(
        question=question,
        criteres_str=criteres_str,
        nb_recettes=nb_recettes
    )


def get_presentation_recettes_prompt(question: str, recettes_liste: str, nb_recettes: int, profile: str = 'hashimoto_modere') -> str:
    """Construit le prompt pour présenter les recettes trouvées."""
    # Adapter le prompt système selon le profil
    system_prompt = get_system_prompt(profile)
    
    # Adapter le contexte selon le profil
    contexte_profil = ""
    if profile == 'open_bar':
        contexte_profil = "\n\nCONTEXTE: L'utilisateur a choisi le profil 'Open Bar' - il n'a AUCUNE restriction alimentaire particulière. Ne mentionne PAS Hashimoto ni de contraintes spécifiques. Présente les recettes de manière gourmande et simple."
    elif profile.startswith('hashimoto'):
        contexte_profil = "\n\nCONTEXTE: L'utilisateur suit un régime adapté à Hashimoto. Les recettes proposées sont déjà filtrées selon ses contraintes."
    
    return system_prompt + "\n\n" + PRESENTATION_RECETTES_PROMPT.format(
        question=question,
        nb_recettes=nb_recettes,
        recettes_liste=recettes_liste
    ) + contexte_profil
