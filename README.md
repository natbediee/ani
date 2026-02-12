# 🌿 ANI - Assistant Nutritionnel Intelligent

Application Flask de planification de menus hebdomadaires personnalisés avec support Hashimoto, batch cooking et recherche sémantique avancée.

## ✨ Fonctionnalités

- **Génération de menus intelligents** : Batch cooking, gestion portions, format Markdown
- **Recherche sémantique** : 1053 recettes, filtres IG/Hashimoto, embeddings
- **Profils utilisateur** : Open Bar, Hashimoto (Strict/Modéré/Souple)
- **Guardrails automatiques** : Validation cohérence, corrections portions
- **Traçabilité LangSmith** : Logs détaillés, suivi LLM (Gemini 2.0 Flash)

---

## 🚀 Installation locale (développement)

### Prérequis
- Python 3.12+
- Docker & Docker Compose

### Installation

```bash
# 1. Cloner le repository
git clone https://github.com/YOUR_USERNAME/ani.git
cd ani

# 2. Créer l'environnement virtuel
python3 -m venv .venv
source .venv/bin/activate

# 3. Installer les dépendances
pip install -r requirements.txt

# 4. Configurer les variables d'environnement
cp .env.example .env
nano .env  # Éditer avec vos clés
```

Contenu du `.env` :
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

### Lancer l'application

**Option A : MongoDB en Docker, app en local**
```bash
# Démarrer MongoDB
docker-compose -f docker-compose.dev.yml up -d

# Lancer l'app
python app.py
```

**Option B : Tout en Docker**
```bash
# Démarrer app + MongoDB
docker-compose up -d --build

# Voir les logs
docker-compose logs -f
```

Interface disponible sur : **http://localhost:5000**

---

## 🌐 Déploiement sur EC2 (Production)

### 1. Créer l'instance EC2

**Via Console AWS** :
- AMI : Ubuntu Server 24.04 LTS
- Type : t3.small
- Security Group : Ports 22 (SSH), 80 (HTTP), 443 (HTTPS)
- Storage : 20 GB

**Via AWS CLI** :
```bash
aws ec2 run-instances \
    --image-id ami-0c55b159cbfafe1f0 \
    --instance-type t3.small \
    --key-name your-key-pair \
    --security-group-ids sg-xxx \
    --block-device-mappings 'DeviceName=/dev/sda1,Ebs={VolumeSize=20}'
```

### 2. Se connecter à l'instance

```bash
ssh -i ~/.ssh/your-key.pem ubuntu@YOUR_EC2_IP
```

### 3. Installer Docker et dépendances

```bash
# Mettre à jour
sudo apt update && sudo apt upgrade -y

# Installer Docker
sudo apt install docker.io docker-compose git -y
sudo systemctl start docker
sudo systemctl enable docker
sudo usermod -aG docker ubuntu

# Recharger les groupes (ou se déconnecter/reconnecter)
newgrp docker
```

### 4. Déployer l'application

```bash
# Cloner le projet
cd /home/ubuntu
git clone https://github.com/YOUR_USERNAME/ani.git
cd ani

# Configurer .env
cp .env.example .env
nano .env  # Remplir avec vos vraies clés

# Démarrer l'application
docker-compose up -d --build

# Vérifier
docker-compose ps
curl http://localhost:5000/health
```

### 5. Configurer Nginx (optionnel)

```bash
# Installer Nginx
sudo apt install nginx -y

# Créer la configuration
sudo nano /etc/nginx/sites-available/ani
```

Ajouter :
```nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://localhost:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

Activer :
```bash
sudo ln -s /etc/nginx/sites-available/ani /etc/nginx/sites-enabled/
sudo rm /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl restart nginx
```

### 6. Tester

```bash
curl http://YOUR_EC2_IP/health
```

Accéder à l'interface : `http://YOUR_EC2_IP`

### 7. Mettre à jour l'application

```bash
cd /home/ubuntu/ani
git pull
docker-compose up -d --build
```

### 8. HTTPS avec Let's Encrypt (optionnel)

```bash
sudo apt install certbot python3-certbot-nginx -y
sudo certbot --nginx -d votre-domaine.com
```

### Coût mensuel estimé
- EC2 t3.small : ~15€
- EBS 20GB : ~2€  
- Transfert : ~9€
- **Total : ~26€/mois**

---

## � Commandes Docker utiles

```bash
# Voir les logs
docker-compose logs -f app
docker-compose logs -f mongo

# Redémarrer un service
docker-compose restart app

# Arrêter tout
docker-compose down

# Arrêter et supprimer les données
docker-compose down -v

# Accès MongoDB
docker exec -it mongo_ani mongosh -u admin -p your_password
```

---

## 📁 Structure du projet

```
ani/
├── app.py                     # Application Flask principale
├── config.py                  # Configuration
├── database.py                # MongoDB
├── services/                  # Logique métier
│   ├── agent_service.py      # Orchestration agent
│   ├── menu_service.py       # Génération menus
│   ├── search_service.py     # Recherche recettes
│   ├── llm_service.py        # Appels LLM
│   └── guardrails.py         # Validations
├── templates/                 # HTML
├── static/                    # CSS/JS
└── storage/mongodb/          # Données MongoDB
```

---

## 💬 Exemples

```
"Menu semaine en batch léger pour 2 personnes"
→ Génération menu optimisé

"Recettes de poulet avec IG bas"
→ Recherche sémantique + filtres

"Remplace le curry par du poisson"
→ Modification intelligente
```

---

## 🔧 Configuration

Fichier `config.py` :
```python
MENU_RECIPES_PER_TYPE = 10    # Max recettes par type
GEMINI_MODEL = 'gemini-2.0-flash-exp'
GEMINI_TEMPERATURE = 0.7
```

---

## 📊 API Endpoints

| Endpoint | Méthode | Description |
|----------|---------|-------------|
| `/` | GET | Interface web |
| `/api/ask` | POST | Question (JSON) |
| `/api/ask/stream` | POST | Streaming SSE |
| `/api/stats` | GET | Statistiques |

**Exemple** :
```bash
curl -X POST http://localhost:5000/api/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Menu semaine", "llm": "gemini"}'
```

---

## 🔍 Debugging

Logs dans la console :
```
🤖 Appel LLM: gemini
📊 75 recettes disponibles
✅ Menu généré: 12292 caractères
⚠️ [GUARDRAIL] Trop de recettes: 16
✅ Total corrigé: 12 recettes
```

Vérifier MongoDB :
```bash
docker exec -it mongo_ani mongosh -u admin -p your_password
> use recettes_db
> db.recettes.countDocuments()
```

---

## 📄 Licence

Projet interne - Tous droits réservés