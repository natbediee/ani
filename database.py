#!/usr/bin/env python3
"""Connexion à la base de données MongoDB."""

from pymongo import MongoClient
from config import MONGO_URI, DB_NAME, COLLECTION_NAME

# Connexion MongoDB
client = MongoClient(MONGO_URI)
db = client[DB_NAME]
collection = db[COLLECTION_NAME]


def get_collection():
    """Retourne la collection de recettes."""
    return collection


def get_db():
    """Retourne la base de données."""
    return db
