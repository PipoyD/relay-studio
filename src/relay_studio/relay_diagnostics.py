"""Safe, actionable diagnostics for local Relay and upstream failures."""
import json
import re
import urllib.error

RULES = [
 ("KEY_HELPER", r"apikeyhelper|relay_bridge_helper|relay_bridge\.py|relay key bridge", "Le relais local de clé API a échoué. Vérifie le diagnostic système et le bridge embarqué; ne régénère pas la clé sans vérifier la cause."),
 ("CREDITS", r"insufficient credit|credit balance|out of credits|not enough credits|crédits insuffisants", "Solde API insuffisant. Vérifie la facturation Anthropic et le workspace."),
 ("API_KEY", r"authentication_error|invalid x-api-key|invalid api key|incorrect api key|api error: 401|http 401|clé api requise", "Clé API absente ou refusée. Vérifie la clé dans Paramètres > Essentiel."),
 ("WORKSPACE", r"workspace.*(?:invalid|not scoped|invalide)|not scoped to a workspace|wrkspc_", "Vérifie le Workspace ID et les droits de la clé pour ce workspace."),
 ("RATE_LIMIT", r"rate_limit_error|rate limit exceeded|api error: 429|http 429|too many requests", "Limite de débit Anthropic atteinte. Réduis le nombre de sessions simultanées et réessaie."),
 ("MODEL_ACCESS", r"model.*(?:not found|not available|not supported)|permission_error|api error: 403|http 403", "Accès refusé. Vérifie les droits de la clé, du workspace et du modèle."),
 ("DEPENDENCY", r"claude code introuvable|git bash|modulenotfounderror|importerror|no module named|winget", "Composant manquant ou défectueux. Ouvre le diagnostic système."),
 ("NETWORK", r"timed out|timeout|connection refused|connection reset|certificate_verify_failed|ssl:|getaddrinfo|failed to fetch|urlopen error", "Connexion ou délai dépassé. Vérifie le réseau, le proxy, le certificat ou le service local selon le détail."),
 ("FILESYSTEM", r"permissionerror|access is denied|access denied|winerror 5\b|permission denied|accès refusé|winerror 32\b|sharing violation", "Accès au fichier refusé ou fichier verrouillé. Vérifie les permissions et les processus qui l'utilisent."),
 ("DISK", r"no space left|disk full|not enough space|winerror 112\b", "Espace disque insuffisant. Libère de la place et réessaie."),
 ("SESSION", r"no conversation found|session introuvable|worktree indisponible", "La session ou son dossier n'est plus accessible. Vérifie son emplacement d'origine."),
 ("UPSTREAM", r"overloaded_error|api error: 529|api error: 5\d\d", "Service Anthropic indisponible ou surchargé. Réessaie après vérification de son état."),
]

ENGLISH = {
    "KEY_HELPER": "The local API key bridge failed. Check System setup and the bundled bridge before replacing the key.",
    "CREDITS": "Insufficient API credits. Check Anthropic billing and the workspace.",
    "API_KEY": "API key missing or rejected. Check your key in Settings.",
    "WORKSPACE": "Check the Workspace ID and key permissions for that workspace.",
    "RATE_LIMIT": "Anthropic rate limit reached. Reduce simultaneous sessions and retry.",
    "MODEL_ACCESS": "Access denied. Check key, workspace and model permissions.",
    "DEPENDENCY": "A dependency is missing or broken. Open System setup.",
    "NETWORK": "Connection failure or timeout. Check the network, proxy, certificate or local service as indicated below.",
    "FILESYSTEM": "File access denied or file locked. Check permissions and processes using it.",
    "DISK": "Insufficient disk space. Free some space and retry.",
    "SESSION": "The session or working directory is unavailable. Check its original location.",
    "UPSTREAM": "Anthropic is unavailable or overloaded. Check its status and retry.",
    "UNCLASSIFIED": "The cause could not be classified. See the technical detail below.",
}

def describe(message):
    detail = str(message or "").strip()
    for code, pattern, hint in RULES:
        if re.search(pattern, detail, re.I):
            return {"code": code, "hint": hint, "hint_en": ENGLISH[code], "detail": detail}
    return {"code": "UNCLASSIFIED", "hint": "Consulte le détail technique ci-dessous; la cause n'a pas été identifiée.", "hint_en": ENGLISH["UNCLASSIFIED"], "detail": detail}

def http_error(error):
    status = error.code
    try:
        data = json.loads(error.read(65536))
        obj = data.get("error", {})
        detail = str(obj.get("message", "")) if isinstance(obj, dict) else str(obj)
        kind = str(obj.get("type", "")) if isinstance(obj, dict) else ""
        request = str(data.get("request_id", "") or "")
    except (OSError, ValueError, AttributeError, TypeError):
        detail, kind, request = "", "", ""
    text = "API Anthropic : HTTP " + str(status)
    if kind: text += " [" + kind + "]"
    if detail: text += " — " + detail
    if request: text += "\nRequest ID: " + request
    hints = {400:"Vérifie les paramètres de la requête et le Workspace ID.",401:"Vérifie la validité de la clé API.",403:"Vérifie les permissions de la clé et du workspace.",404:"Vérifie le modèle ou la ressource demandée.",429:"Limite de débit atteinte; réduis les requêtes simultanées.",529:"Service Anthropic surchargé."}
    return text + ("\n" + hints[status] if status in hints else "")

def formatted(message):
    d = describe(message)
    return "[" + d["code"] + "] " + d["hint"] + "\n\n" + d["detail"]
