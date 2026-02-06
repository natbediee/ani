// ============================================================================
// Variables globales
// ============================================================================
const messagesContainer = document.getElementById('messagesContainer');
const questionInput = document.getElementById('questionInput');
const chatForm = document.getElementById('chatForm');
const sendButton = document.getElementById('sendButton');

// Session ID pour maintenir la conversation
let currentSessionId = null;

// Réinitialiser la session au chargement de la page (nouveau contexte)
window.addEventListener('load', () => {
    currentSessionId = null;
    console.log('🔄 Nouvelle session (page rechargée)');
});

// Profil utilisateur
let currentProfile = 'hashimoto_modere';

// ============================================================================
// Initialisation
// ============================================================================
document.addEventListener('DOMContentLoaded', () => {
    loadStats();
    questionInput.focus();
    initializeProfile();
});

// ============================================================================
// Gestion du profil utilisateur
// ============================================================================
function initializeProfile() {
    // Récupérer le profil sauvegardé ou utiliser le défaut
    const savedProfile = localStorage.getItem('userProfile');
    if (savedProfile) {
        currentProfile = savedProfile;
        document.getElementById('profileSelect').value = currentProfile;
        updateProfileInfo(currentProfile);
    }
}

function changeProfile() {
    const profileSelect = document.getElementById('profileSelect');
    currentProfile = profileSelect.value;
    
    // Sauvegarder le choix
    localStorage.setItem('userProfile', currentProfile);
    
    // Mettre à jour l'affichage
    updateProfileInfo(currentProfile);
    
    // Réinitialiser la session pour appliquer le nouveau profil
    currentSessionId = null;
    
    console.log('Profil changé:', currentProfile);
}

function updateProfileInfo(profile) {
    const profileInfo = document.getElementById('profileInfo');
    
    switch(profile) {
        case 'hashimoto_strict':
            profileInfo.textContent = '🔒 IG bas uniquement';
            profileInfo.style.backgroundColor = 'var(--danger-color)';
            break;
        case 'hashimoto_modere':
            profileInfo.textContent = '⚖️ IG bas + moyen';
            profileInfo.style.backgroundColor = 'var(--warning-color)';
            break;
        case 'hashimoto_souple':
            profileInfo.textContent = '✅ Tous IG acceptés';
            profileInfo.style.backgroundColor = 'var(--success-color)';
            break;
        case 'open_bar':
            profileInfo.textContent = '🎉 Aucune restriction';
            profileInfo.style.backgroundColor = 'var(--primary-color)';
            break;
    }
}

// ============================================================================
// Chargement des statistiques
// ============================================================================
async function loadStats() {
    try {
        const response = await fetch('/api/stats');
        const data = await response.json();
        
        document.getElementById('statTotal').textContent = data.total;
        document.getElementById('statIgBas').textContent = data.ig.bas;
        document.getElementById('statHashimoto').textContent = data.hashimoto.excellent;
        document.getElementById('statBatch').textContent = data.batch_friendly;
    } catch (error) {
        console.error('Erreur lors du chargement des stats:', error);
    }
}

// ============================================================================
// Gestion du formulaire
// ============================================================================
chatForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const question = questionInput.value.trim();
    if (!question) return;
    
    // Utiliser Gemini par défaut
    const llmChoice = 'gemini';
    
    // Afficher la question de l'utilisateur
    addMessage(question, 'user');
    
    // Vider le champ de saisie
    questionInput.value = '';
    
    // Désactiver le bouton d'envoi
    sendButton.disabled = true;
    
    // Afficher le message de chargement
    const loadingId = addLoadingMessage();
    
    try {
        // Préparer les données avec session_id et profil
        const requestData = { 
            question, 
            llm: llmChoice,
            profile: currentProfile
        };
        if (currentSessionId) {
            requestData.session_id = currentSessionId;
        }
        
        // Vérifier si c'est un menu (streaming)
        const checkResponse = await fetch('/api/ask', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(requestData),
        });
        
        const checkData = await checkResponse.json();
        console.log('Réponse API:', checkData);
        
        // Supprimer le message de chargement
        removeLoadingMessage(loadingId);
        
        // Sauvegarder le session_id pour les prochaines requêtes
        if (checkData.session_id) {
            currentSessionId = checkData.session_id;
            console.log('Session ID:', currentSessionId);
        }
        
        if (checkData.error) {
            console.error('Erreur API:', checkData.error);
            addMessage(`❌ Erreur: ${checkData.error}`, 'agent');
            return;
        }
        
        if (checkData.streaming) {
            // Mode streaming pour les menus
            console.log('Mode streaming détecté');
            // Afficher d'abord le message de confirmation s'il existe
            if (checkData.reponse) {
                addMessage(checkData.reponse, 'agent');
                // Petit délai pour que l'utilisateur voie le message
                await new Promise(resolve => setTimeout(resolve, 500));
            }
            await handleStreamingResponse(question, checkData.contexte_collecte);
        } else if (checkData.reponse) {
            // Mode normal pour les autres questions (y compris conversation en cours)
            console.log('Mode normal - en_conversation:', checkData.en_conversation);
            addMessage(checkData.reponse, 'agent');
        } else {
            console.error('Réponse inattendue:', checkData);
            addMessage('❌ Réponse inattendue du serveur', 'agent');
        }
        
    } catch (error) {
        console.error('Erreur complète:', error);
        removeLoadingMessage(loadingId);
        addMessage(`❌ Une erreur est survenue: ${error.message}`, 'agent');
    } finally {
        sendButton.disabled = false;
        questionInput.focus();
    }
});

// ============================================================================
// Gestion du streaming pour les menus
// ============================================================================
async function handleStreamingResponse(question, contexteCollecte) {
    console.log('Début handleStreamingResponse, contexte:', contexteCollecte);
    const llmChoice = 'gemini';
    console.log('LLM choisi: gemini');
    
    const agentMessageDiv = document.createElement('div');
    agentMessageDiv.className = 'message agent-message';
    
    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    
    const avatarImg = document.createElement('img');
    avatarImg.src = '/static/images/picto_ani.png';
    avatarImg.alt = 'ANI';
    avatarImg.className = 'avatar-image';
    avatar.appendChild(avatarImg);
    
    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.innerHTML = `<div class="loading-message"><span>Construction du menu</span><div class="loading-dots"><span></span><span></span><span></span></div></div>`;
    
    agentMessageDiv.appendChild(avatar);
    agentMessageDiv.appendChild(contentDiv);
    messagesContainer.appendChild(agentMessageDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
    
    console.log('Appel fetch /api/ask/stream');
    
    try {
        // Préparer les données avec session_id, contexte ET profil
        const requestData = { 
            question, 
            llm: llmChoice,
            contexte_collecte: contexteCollecte || '',
            profile: currentProfile  // Ajouter le profil utilisateur
        };
        if (currentSessionId) {
            requestData.session_id = currentSessionId;
        }
        
        // Utiliser POST avec fetch pour SSE
        const response = await fetch('/api/ask/stream', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(requestData),
        });
        
        // CONSERVER la session pour les questions de suivi sur le menu
        // currentSessionId reste inchangé
        
        console.log('Réponse reçue:', response.status);
        
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        
        while (true) {
            const { done, value } = await reader.read();
            if (done) {
                console.log('Stream terminé');
                break;
            }
            
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n\n');
            buffer = lines.pop();
            
            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    const data = JSON.parse(line.substring(6));
                    console.log('Event SSE:', data.type);
                    
                    if (data.type === 'start') {
                        contentDiv.innerHTML = data.content.replace(/\n/g, '<br>');
                    } else if (data.type === 'context') {
                        contentDiv.innerHTML += data.content.replace(/\n/g, '<br>');
                        messagesContainer.scrollTop = messagesContainer.scrollHeight;
                    } else if (data.type === 'menu') {
                        // Remplacer le message de chargement par le menu
                        // Conversion markdown basique
                        let menuHtml = data.content
                            .replace(/^### (.*$)/gm, '<h3>$1</h3>')
                            .replace(/^## (.*$)/gm, '<h2>$1</h2>')
                            .replace(/^# (.*$)/gm, '<h1>$1</h1>')
                            .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
                            .replace(/\*([^*]+)\*/g, '<em>$1</em>')
                            .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank">$1</a>')
                            .replace(/^- (.*$)/gm, '<li>$1</li>')
                            .replace(/\n/g, '<br>');
                        contentDiv.innerHTML = menuHtml;
                        messagesContainer.scrollTop = messagesContainer.scrollHeight;
                    } else if (data.type === 'jour') {
                        const jourHtml = data.content.replace(/\n/g, '<br>');
                        contentDiv.innerHTML += jourHtml;
                        messagesContainer.scrollTop = messagesContainer.scrollHeight;
                    } else if (data.type === 'end') {
                        // Convertir tout en HTML propre
                        const markdown = contentDiv.textContent || contentDiv.innerText;
                        // Simple conversion pour affichage
                        contentDiv.innerHTML = contentDiv.innerHTML
                            .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
                            .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2">$1</a>');
                    } else if (data.type === 'error') {
                        contentDiv.innerHTML = `❌ Erreur: ${data.error}`;
                    }
                }
            }
        }
    } catch (error) {
        console.error('Erreur dans handleStreamingResponse:', error);
        contentDiv.innerHTML = `❌ Erreur: ${error.message}`;
    }
}

// ============================================================================
// Fonctions d'affichage des messages
// ============================================================================
function addMessage(content, type) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${type}-message`;
    
    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    
    if (type === 'user') {
        const avatarImg = document.createElement('img');
        avatarImg.src = '/static/images/logo_humain.png';
        avatarImg.alt = 'User';
        avatarImg.className = 'avatar-image';
        avatar.appendChild(avatarImg);
    } else {
        const avatarImg = document.createElement('img');
        avatarImg.src = '/static/images/picto_ani.png';
        avatarImg.alt = 'ANI';
        avatarImg.className = 'avatar-image';
        avatar.appendChild(avatarImg);
    }
    
    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.innerHTML = content;
    
    messageDiv.appendChild(avatar);
    messageDiv.appendChild(contentDiv);
    
    messagesContainer.appendChild(messageDiv);
    
    // Scroll vers le bas
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

function addLoadingMessage() {
    const loadingId = 'loading-' + Date.now();
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message agent-message';
    messageDiv.id = loadingId;
    
    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    
    const avatarImg = document.createElement('img');
    avatarImg.src = '/static/images/picto_ani.png';
    avatarImg.alt = 'ANI';
    avatarImg.className = 'avatar-image';
    avatar.appendChild(avatarImg);
    
    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content loading-message';
    contentDiv.innerHTML = `
        <span>Réflexion en cours</span>
        <div class="loading-dots">
            <span></span>
            <span></span>
            <span></span>
        </div>
    `;
    
    messageDiv.appendChild(avatar);
    messageDiv.appendChild(contentDiv);
    
    messagesContainer.appendChild(messageDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
    
    return loadingId;
}

function removeLoadingMessage(loadingId) {
    const loadingElement = document.getElementById(loadingId);
    if (loadingElement) {
        loadingElement.remove();
    }
}

// ============================================================================
// Fonction pour poser une question prédéfinie
// ============================================================================
function askQuestion(question) {
    questionInput.value = question;
    chatForm.dispatchEvent(new Event('submit'));
}

// ============================================================================
// Gestion du clavier
// ============================================================================
questionInput.addEventListener('keydown', (e) => {
    // Shift+Enter pour nouvelle ligne, Enter seul pour envoyer
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        chatForm.dispatchEvent(new Event('submit'));
    }
});
