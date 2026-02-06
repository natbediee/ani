# 🌿 ANI - Assistant Nutritionnel Intelligent

**Application Flask de planification de menus hebdomadaires personnalisés** avec support Hashimoto, batch cooking et recherche sémantique avancée.

## ✨ Principales fonctionnalités

### 🎯 Génération de menus intelligents
- **Modes de cuisine adaptés** : Batch cooking complet (3h), Batch léger (1h30), Au fil de l'eau
- **Gestion automatique des portions et restes** : Optimisation du nombre de recettes à préparer (10-12 max)
- **Format tableau Markdown** : Menu clair et structuré par jour/repas
- **Filtrage intelligent** : Exclusions, contraintes alimentaires, saisonnalité stricte
- **Profils utilisateur** : Open Bar, Hashimoto Strict, Modéré, Souple

### 🔍 Recherche de recettes avancée
- **Recherche sémantique** : Embeddings avec `all-MiniLM-L6-v2`
- **Filtres multiples** : IG, score Hashimoto, temps, batch-friendly, ingrédients
- **1053 recettes** en base MongoDB
- **8 catégories** : petit_dejeuner, entree, plat_principal, dessert, accompagnement, sauce, boisson, gouter

### 🛡️ Guardrails & Validation
- **Analyse critique pré-génération** : Vérification cohérence type de recette, saisonnalité, bon sens culinaire
- **Filtres automatiques** : Exclusion des boissons en plat principal, plats salés en dessert
- **Correction automatique portions** : Comptage et ajustement du total de recettes
- **Détection doublons** : Évite les recettes de même famille

### 📊 Traçabilité & Monitoring
- **LangSmith** : Traçage complet des appels LLM (Gemini 2.0 Flash)
- **Métadonnées enrichies** : feature tracking, profil utilisateur, nb recettes
- **Logs détaillés** : Chaque étape du workflow

## 🚀 Démarrage rapide

### 1. Prérequis

```bash
# Python 3.12+
python3 --version

# MongoDB local ou Docker
docker-compose up -d mongodb
```

### 2. Installation

```bash
# Créer l'environnement virtuel
python3 -m venv .venv
source .venv/bin/activate

# Installer les dépendances
pip install -r requirements.txt
```

### 3. Configuration

Créer un fichier `.env` :

```bash
# MongoDB
MONGO_INITDB_ROOT_USERNAME=admin
MONGO_INITDB_ROOT_PASSWORD=your_password
MONGO_PORT=27017
DATABASE_NAME=recettes_db

# LLM
GEMINI_API_KEY=your_gemini_api_key
DEFAULT_LLM=gemini

# LangSmith (optionnel)
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=your_langsmith_key
LANGCHAIN_PROJECT=ani-production
```

### 4. Lancer l'application

```bash
python app.py
```

Interface accessible sur : **http://localhost:5000**

## 📁 Structure du projet

```
ani/
├── app.py                          # Application Flask principale
├── config.py                       # Configuration centralisée
├── database.py                     # Connexion MongoDB
│
├── services/
│   ├── agent_service.py           # Orchestration agent (workflow, guardrails)
│   ├── menu_service.py            # Génération de menus
│   ├── search_service.py          # Recherche & filtrage recettes
│   ├── llm_service.py             # Appels LLM (Gemini/Ollama)
│   ├── langchain_wrapper.py       # Traçage LangSmith
│   ├── prompts.py                 # Prompts système/human
│   ├── guardrails.py              # Validations & corrections
│   ├── menu_storage_service.py    # Sauvegarde menus
│   ├── analyser_categorisation.py # Analyse/correction base
│   └── corriger_categorisation_manuel.py
│
├── utils/
│   ├── formatters.py              # Formatage recettes
│   └── session_manager.py         # Gestion sessions utilisateur
│
├── templates/
│   └── index.html                 # Interface web
│
├── static/
│   ├── style.css                  # Styles responsive
│   ├── script.js                  # Client JavaScript
│   └── images/                    # Assets visuels
│
└── storage/
    └── mongodb/                   # Données MongoDB (si local)
```

## 🎯 Workflow de génération de menu

```
1. Détection intention ──────┐
                             │
2. Collecte contexte ────────┤
   - Mode cuisine            │
   - Nb personnes            ├──► Analyse LLM
   - Exclusions              │
   - Contraintes             │
                             │
3. Recherche recettes ───────┤
   - Filtrage profil         │
   - Saisonnalité            ├──► MongoDB + Embeddings
   - Ingrédients exclus      │
   - Limite par type (10)    │
                             │
4. Génération menu ──────────┤
   - Prompt system/human     │
   - Analyse critique        ├──► Gemini 2.0 Flash
   - Format tableau          │
   - Vérification finale     │
                             │
5. Guardrails ───────────────┤
   - Validation portions     │
   - Correction total        ├──► Post-processing
   - Détection doublons      │
                             │
6. Sauvegarde & retour ──────┘
```

## 💬 Exemples d'utilisation

### Menu de la semaine
```
"Je veux un menu pour la semaine en batch léger pour 2 personnes"
```
→ Collecte contexte interactif + génération menu optimisé

### Recherche spécifique
```
"Recettes de poulet avec IG bas et score Hashimoto > 7"
```
→ Recherche sémantique + filtres

### Modification menu
```
"Remplace le curry par une recette de poisson"
```
→ Suivi menu + remplacement intelligent

## 🔧 Configuration avancée

### Ajuster les limites de recettes

Dans `config.py` :

```python
MENU_RECIPES_PER_TYPE = 10  # Max recettes par type envoyées au LLM
SEARCH_LIMIT_DEFAULT = 30    # Limite recherche textuelle
SEARCH_SEMANTIC_LIMIT = 40   # Limite recherche sémantique
```

### Changer le modèle LLM

```python
DEFAULT_LLM = 'gemini'  # ou 'ollama'
GEMINI_MODEL = 'gemini-2.0-flash-exp'
GEMINI_TEMPERATURE = 0.7
```

### Personnaliser les profils Hashimoto

Dans `services/prompts.py` → `get_menu_prompt()` :

```python
if profile == 'hashimoto_strict':
    regles_profil = """Score Hashimoto ≥ 8/10..."""
```

## 🛠️ Outils de maintenance

### Analyser la base de données

```bash
# Rapport des erreurs de catégorisation
python -m services.analyser_categorisation 1

# Corriger automatiquement
python -m services.analyser_categorisation 2
```

### Corriger manuellement

```bash
python -m services.corriger_categorisation_manuel
```

Permet de valider chaque correction une par une.

## 📊 API Endpoints

| Endpoint | Méthode | Description |
|----------|---------|-------------|
| `/` | GET | Interface web |
| `/api/ask` | POST | Question simple (JSON) |
| `/api/ask/stream` | POST | Question avec streaming SSE |
| `/api/stats` | GET | Statistiques (nb recettes, types) |
| `/api/historique` | GET | Historique conversations |

### Exemple requête

```bash
curl -X POST http://localhost:5000/api/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Menu semaine", "llm": "gemini"}'
```

## 🎨 Personnalisation interface

### Couleurs et thème

Dans `static/style.css` :

```css
:root {
    --primary-color: #4a90e2;
    --secondary-color: #7b68ee;
    --success-color: #2ecc71;
    --warning-color: #f39c12;
    --danger-color: #e74c3c;
}
```

### Logo et assets

Remplacer les images dans `static/images/` :
- `logo_ani.png` : Logo principal
- `picto_ani.png` : Icône chat
- `logo_humain.png` : Avatar utilisateur

## 🧪 Tests & Validation

### Tester le workflow complet

```bash
python -m utils.test_chaine_complete
```

### Vérifier les erreurs

```python
from services.agent_service import AgentService
agent = AgentService()

# Test génération menu
resultat = agent.traiter_question(
    "Menu semaine batch léger 2 personnes",
    session_id="test",
    llm="gemini"
)
```

## 📝 Logs & Debugging

Les logs sont affichés dans la console :

```
🤖 Appel LLM: gemini
📊 75 recettes disponibles
🎉 Mode Open Bar : 75 recettes disponibles
📨 Génération menu [id=abc123] | Mode: batch_leger | Personnes: 2
✅ Menu généré: 12292 caractères
⚠️ [GUARDRAIL] Trop de recettes: 16 (objectif: 10-12)
✅ Total corrigé: 12 recettes
```

## 🔐 Sécurité

- ⚠️ **Ne pas exposer en production** sans authentification
- Variables sensibles dans `.env` (jamais commité)
- MongoDB avec authentification activée
- Rate limiting recommandé pour API publique

## 🤝 Contribution

Structure pour ajouter une nouvelle fonctionnalité :

1. **Service** : Créer dans `services/`
2. **Prompt** : Ajouter dans `services/prompts.py`
3. **Endpoint** : Exposer dans `app.py`
4. **Tests** : Valider le workflow

## 📄 Licence

Projet interne - Tous droits réservés

## 🆘 Support

En cas de problème :

1. Vérifier les logs console
2. Tester avec `utils/test_chaine_complete.py`
3. Analyser les traces LangSmith
4. Consulter la documentation des prompts dans `services/prompts.py`
