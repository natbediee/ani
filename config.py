#!/usr/bin/env python3
"""Configuration de l'application."""

import os
from dotenv import load_dotenv

load_dotenv()

# MongoDB - Support local et AWS
MONGO_HOST = os.getenv('MONGO_HOST', 'localhost')
MONGO_PORT = int(os.getenv('MONGO_PORT', 27017))
MONGO_USERNAME = os.getenv('MONGO_INITDB_ROOT_USERNAME', 'rootuser')
MONGO_PASSWORD = os.getenv('MONGO_INITDB_ROOT_PASSWORD', 'rootpassword')

# Construction de l'URI MongoDB (compatible local et DocumentDB)
MONGO_URI = f"mongodb://{MONGO_USERNAME}:{MONGO_PASSWORD}@{MONGO_HOST}:{MONGO_PORT}"
DB_NAME = os.getenv('DATABASE_NAME', 'ani')
COLLECTION_NAME = 'recettes'

# Ollama
OLLAMA_URL = os.getenv('OLLAMA_URL', 'http://localhost:11434')
OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'llama3.2:1b')
OLLAMA_TIMEOUT = 60
OLLAMA_TEMPERATURE = 0.7
OLLAMA_NUM_CTX = 2048
OLLAMA_NUM_PREDICT = 512

# Gemini
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '')
GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-2.0-flash-exp')
GEMINI_TEMPERATURE = 0.7

# LLM par défaut
DEFAULT_LLM = os.getenv('DEFAULT_LLM', 'gemini')  # 'llama' ou 'gemini'

# Embeddings
EMBEDDING_MODEL = 'all-MiniLM-L6-v2'
EMBEDDING_LIMIT = 400  # Augmenté pour avoir plus de recettes en recherche sémantique

# Recherche
SEARCH_LIMIT_DEFAULT = 30  # Augmenté pour plus de variété
SEARCH_SEMANTIC_LIMIT = 40  # Augmenté pour compléter avec plus de recettes
MENU_RECIPES_PER_TYPE = 10  # Limité: 10 recettes par type (total ~40) pour éviter surcharge LLM

# Flask
FLASK_HOST = os.getenv('FLASK_HOST', '0.0.0.0')
FLASK_PORT = int(os.getenv('FLASK_PORT', 5000))
FLASK_DEBUG = os.getenv('FLASK_DEBUG', 'false').lower() == 'true'
FLASK_ENV = os.getenv('FLASK_ENV', 'development')
