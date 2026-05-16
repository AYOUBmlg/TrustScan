"""
================================================================
  Website Trust Evaluation Agent
  Modèle : Classificateur Naïf de Bayes (Naive Bayes Classifier)

  Concepts statistiques (niveau L3) :
  ① Théorème de Bayes  : P(H|E) ∝ P(H) × P(E|H)
  ② Rapport de vraisemblance (LR) : P(E|H) / P(E|¬H)
  ③ Log-odds (logit) + mise à jour additive
  ④ Transformation sigmoid  → probabilité a posteriori
  ⑤ Intervalle de confiance à 95 % (approximation normale)
================================================================
"""

import re, math, socket, ssl, urllib.parse
from html.parser import HTMLParser
from dataclasses import dataclass, field
from typing import Optional

try:
    import requests as _req; _HAS_REQ = True
except ImportError:
    import urllib.request;    _HAS_REQ = False


# ── ① Probabilité a priori ─────────────────────────────────────
# ~70 % des sites indexés sont légitimes (estimation conservatrice)
P_PRIOR = 0.70
LOG_ODDS_PRIOR = math.log(P_PRIOR / (1 - P_PRIOR))   # logit(0.70) ≈ 0.847


# ── ② Table de vraisemblances ──────────────────────────────────
# Chaque entrée : clé → (P(signal | fiable),  P(signal | non-fiable))
# LR = P(E|H) / P(E|¬H)  ;  log(LR) > 0 ↑ confiance, < 0 ↓ confiance
LIKELIHOODS: dict[str, tuple[float, float, str]] = {
    # ── Signaux URL
    "https":             (0.92, 0.45, "HTTPS présent"),
    "no_hyphens":        (0.82, 0.48, "Aucun tiret dans le domaine"),
    "short_domain":      (0.71, 0.42, "Domaine court (≤ 12 car.)"),
    "no_digits":         (0.78, 0.52, "Aucun chiffre dans le domaine"),
    "no_brand_fake":     (0.97, 0.63, "Pas d'imitation de marque"),
    "brand_fake":        (0.02, 0.38, "Imitation de marque détectée"),
    "trusted_tld":       (0.76, 0.44, "TLD reconnu (.com .org .gov …)"),
    "risky_tld":         (0.04, 0.32, "TLD à risque (.tk .xyz .ml …)"),
    "normal_url_len":    (0.80, 0.50, "Longueur d'URL normale (< 75 car.)"),
    "no_special_chars":  (0.88, 0.55, "Aucun caractère spécial dans l'URL"),
    "shallow_subdomain": (0.79, 0.47, "Sous-domaine peu profond"),
    # ── Signaux techniques
    "host_reachable":    (0.99, 0.55, "Hôte joignable (DNS résolu)"),
    "ssl_valid":         (0.94, 0.35, "Certificat SSL valide"),
    # ── Signaux contenu
    "has_privacy":       (0.83, 0.28, "Page confidentialité présente"),
    "has_contact":       (0.79, 0.35, "Page contact présente"),
    "has_about":         (0.77, 0.33, "Page à-propos présente"),
    "low_spam":          (0.91, 0.38, "Peu de mots urgence/spam"),
    "good_grammar":      (0.86, 0.52, "Bonne qualité rédactionnelle"),
    "has_title":         (0.93, 0.62, "Balise <title> présente"),
    "has_meta":          (0.87, 0.48, "Meta description présente"),
    "normal_ext_links":  (0.78, 0.45, "Nombre normal de liens externes"),
    "has_content":       (0.89, 0.50, "Contenu textuel suffisant"),
}


# ── Structures de données ──────────────────────────────────────

@dataclass
class BayesSignal:
    key:        str
    observed:   bool    # True = signal positif observé
    note:       str = ""

    @property
    def label(self) -> str:
        return LIKELIHOODS[self.key][2]

    @property
    def p_trust(self) -> float:
        return LIKELIHOODS[self.key][0]

    @property
    def p_fraud(self) -> float:
        return LIKELIHOODS[self.key][1]

    @property
    def likelihood_ratio(self) -> float:
        """LR = P(E|fiable) / P(E|non-fiable)  (Laplace smoothing)"""
        pt = self.p_trust if self.observed else (1 - self.p_trust)
        pf = self.p_fraud if self.observed else (1 - self.p_fraud)
        return max(pt, 1e-9) / max(pf, 1e-9)

    @property
    def log_lr(self) -> float:
        """Contribution additive au log-odds a posteriori."""
        return math.log(self.likelihood_ratio)

    @property
    def impact_pct(self) -> float:
        """Impact sur le score (pour affichage)  ∈ [-100, 100]."""
        return round(self.log_lr * 20, 1)


@dataclass
class EvaluationReport:
    url:              str
    signals:          list[BayesSignal] = field(default_factory=list)
    fetch_error:      Optional[str]     = None
    dns_ok:           bool              = False
    site_exists:      bool              = True
    not_found_reason: str               = ""
    raw_html:         str               = ""

    # ── ③ Log-odds a posteriori  (corrigé pour Naive Bayes) ────
    #
    #  Problème du Naive Bayes : les signaux ne sont pas réellement
    #  indépendants → additionner N log-LR gonfle artificiellement
    #  le score (sur-confiance).
    #
    #  Correction standard : diviser la somme par √N
    #  (équivalent à prendre une moyenne géométrique des LR,
    #   ce qui atténue les effets de corrélation entre signaux)
    #
    #  Référence : Domingos & Pazzani (1997) — "On the Optimality
    #  of the Simple Bayesian Classifier"
    @property
    def log_odds_posterior(self) -> float:
        n          = max(len(self.signals), 1)
        sum_log_lr = sum(s.log_lr for s in self.signals)
        # Correction √n : atténue la sur-confiance due aux corrélations
        dampened   = sum_log_lr / math.sqrt(n)
        return LOG_ODDS_PRIOR + dampened

    # ── ④ Probabilité a posteriori via sigmoid ─────────────────
    @property
    def probability(self) -> float:
        return 1 / (1 + math.exp(-self.log_odds_posterior))

    # ── ⑤ Intervalle de confiance 95 % ────────────────────────
    # Approximation normale : SE = √(p(1-p)/n)
    # IC = [p − z·SE , p + z·SE]  avec z = 1.96
    @property
    def confidence_interval(self) -> tuple[float, float]:
        p  = self.probability
        n  = max(len(self.signals), 1)
        se = math.sqrt(p * (1 - p) / n)
        z  = 1.96
        return (round(max(0.0, p - z * se), 3),
                round(min(1.0, p + z * se), 3))

    @property
    def risk_level(self) -> str:
        p = self.probability * 100
        if p >= 80: return "Très fiable  ✅"
        if p >= 60: return "Assez fiable 🟡"
        if p >= 40: return "Suspect      🟠"
        return              "Très risqué  🔴"

    @property
    def level_key(self) -> str:
        p = self.probability * 100
        if p >= 80: return "reliable"
        if p >= 60: return "fair"
        if p >= 40: return "suspicious"
        return              "danger"

    @property
    def confidence_label(self) -> str:
        n = len(self.signals)
        if not self.dns_ok:   return "Faible – hôte inaccessible"
        if self.fetch_error:  return "Moyenne – page non récupérée"
        if n >= 12: return "Élevée"
        if n >= 7:  return "Moyenne"
        return              "Faible"


# ── HTML Parser ────────────────────────────────────────────────

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""; self.meta_desc = ""
        self.has_privacy = self.has_contact = self.has_about = False
        self.links: list[str] = []; self.text_blocks: list[str] = []
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "title": self._in_title = True
        if tag == "meta" and d.get("name","").lower() == "description":
            self.meta_desc = d.get("content","")
        if tag == "a":
            href = d.get("href","").lower(); self.links.append(href)
            if "privacy"  in href: self.has_privacy = True
            if "contact"  in href: self.has_contact = True
            if "about"    in href: self.has_about   = True

    def handle_endtag(self, tag):
        if tag == "title": self._in_title = False

    def handle_data(self, data):
        if self._in_title: self.title += data
        s = data.strip()
        if len(s) > 20: self.text_blocks.append(s)


# ── HTTP Fetch ─────────────────────────────────────────────────

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; TrustBot/1.0)"}

def fetch_page(url: str, timeout: int = 10) -> tuple[str, Optional[str]]:
    if _HAS_REQ:
        try:
            r = _req.get(url, timeout=timeout, headers=HEADERS,
                         verify=True, allow_redirects=True)
            return r.text[:200_000], None
        except Exception as e:
            return "", str(e)
    try:
        import urllib.request, ssl as _ssl
        ctx = _ssl.create_default_context()
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            return r.read(200_000).decode(r.headers.get_content_charset() or "utf-8", errors="replace"), None
    except Exception as e:
        return "", str(e)


# ── Constantes ─────────────────────────────────────────────────

KNOWN_BRANDS = ["paypal","amazon","google","facebook","microsoft","apple",
                "netflix","instagram","twitter","ebay","chase","citibank",
                "linkedin","youtube","tiktok","snapchat","spotify","whatsapp"]
TRUSTED_TLDS = {".com",".org",".edu",".gov",".net",".io",".co",".fr",".de",".uk"}
RISKY_TLDS   = {".xyz",".tk",".ml",".ga",".cf",".gq",".top",".click",
                ".link",".online",".site",".info",".buzz",".win",".loan"}
SPAM_RE = re.compile(
    r"\b(click here|limited time|act now|guaranteed|100% free|winner|"
    r"you have been selected|congratulations|verify your account|urgent|"
    r"suspended|confirm immediately|free gift|earn money)\b", re.I)


# ── Module 1 : Signaux URL ─────────────────────────────────────

def _add(report, key: str, observed: bool, note: str = ""):
    report.signals.append(BayesSignal(key=key, observed=observed, note=note))

def analyze_url(report: EvaluationReport):
    p = urllib.parse.urlparse(report.url)
    host  = p.hostname or ""
    parts = host.replace("www.", "").split(".")
    base  = parts[0] if parts else ""
    tld   = "." + host.split(".")[-1] if host else ""

    _add(report, "https",            p.scheme == "https",
         "Connexion chiffrée" if p.scheme=="https" else "HTTP non sécurisé")
    _add(report, "no_hyphens",       base.count("-") == 0,
         f"{base.count('-')} tiret(s) dans le domaine")
    _add(report, "short_domain",     len(base) <= 12,
         f"Longueur = {len(base)} caractères")
    _add(report, "no_digits",        not any(c.isdigit() for c in base),
         "Chiffres détectés" if any(c.isdigit() for c in base) else "Aucun chiffre")

    imitated = [b for b in KNOWN_BRANDS if b in host and b not in base+tld]
    if imitated:
        _add(report, "brand_fake",   True,  f"Imite : {imitated}")
    else:
        _add(report, "no_brand_fake",True,  "Aucune imitation de marque connue")

    if tld in TRUSTED_TLDS:
        _add(report, "trusted_tld", True,  f"TLD reconnu '{tld}'")
    elif tld in RISKY_TLDS:
        _add(report, "risky_tld",   True,  f"TLD risqué '{tld}'")
    else:
        _add(report, "trusted_tld", False, f"TLD inconnu '{tld}'")

    _add(report, "normal_url_len",   len(report.url) < 75,
         f"{len(report.url)} caractères dans l'URL")
    _add(report, "no_special_chars", len(re.findall(r"[%@!]", p.path+p.query)) == 0,
         f"{len(re.findall(r'[%@!]', p.path+p.query))} caractère(s) suspect(s)")
    depth = len(host.split(".")) - 2
    _add(report, "shallow_subdomain", depth <= 1, f"Profondeur sous-domaine = {depth}")


# ── Module 2 : Signaux techniques ─────────────────────────────

def analyze_technical(report: EvaluationReport):
    host = urllib.parse.urlparse(report.url).hostname or ""
    dns_ok = False
    for port in (80, 443):
        try:
            with socket.create_connection((host, port), timeout=6):
                dns_ok = True; break
        except socket.gaierror:
            break
        except OSError:
            dns_ok = True; break

    report.dns_ok = dns_ok
    _add(report, "host_reachable", dns_ok,
         f"'{host}' joignable" if dns_ok else f"'{host}' inaccessible (DNS)")

    # Correction HTTPS si hôte inaccessible
    if not dns_ok:
        for s in report.signals:
            if s.key == "https" and s.observed:
                s.observed = False
                s.note = "HTTPS non vérifiable – hôte inaccessible"

    if dns_ok and urllib.parse.urlparse(report.url).scheme == "https":
        try:
            import certifi
            ctx = ssl.create_default_context(cafile=certifi.where())
            with ctx.wrap_socket(socket.create_connection((host,443),timeout=6),
                                 server_hostname=host) as ss:
                cert = ss.getpeercert()
                _add(report, "ssl_valid", True,
                     f"Certificat valide, expire : {cert.get('notAfter','?')}")
        except ssl.SSLCertVerificationError:
            _add(report, "ssl_valid", False, "Certificat SSL invalide !")
        except Exception as e:
            _add(report, "ssl_valid", False, f"SSL inconclusive : {e}")
    elif not dns_ok:
        _add(report, "ssl_valid", False, "SSL non vérifiable – hôte inaccessible")


# ── Module 3 : Signaux contenu ────────────────────────────────

def _grammar_ok(text: str) -> bool:
    words = text.split()
    if not words: return True
    caps = sum(1 for w in words if w.isupper() and len(w) > 2)
    return (caps / len(words)) < 0.15

def analyze_content(report: EvaluationReport, parser: PageParser):
    host = urllib.parse.urlparse(report.url).hostname or ""
    text = " ".join(parser.text_blocks)
    spam = len(SPAM_RE.findall(text))
    ext  = [l for l in parser.links if l.startswith("http") and host not in l]

    _add(report, "has_privacy",      parser.has_privacy,  "Page privacy trouvée" if parser.has_privacy else "Absente")
    _add(report, "has_contact",      parser.has_contact,  "Page contact trouvée" if parser.has_contact else "Absente")
    _add(report, "has_about",        parser.has_about,    "Page à-propos trouvée" if parser.has_about else "Absente")
    _add(report, "low_spam",         spam == 0,           f"{spam} mot(s) spam détecté(s)")
    _add(report, "good_grammar",     _grammar_ok(text[:3000]), "Qualité rédactionnelle OK" if _grammar_ok(text[:3000]) else "Trop de majuscules/fautes")
    _add(report, "has_title",        bool(parser.title.strip()), f"Titre : '{parser.title.strip()[:50]}'")
    _add(report, "has_meta",         bool(parser.meta_desc.strip()), "Méta-description présente" if parser.meta_desc else "Absente")
    _add(report, "normal_ext_links", len(ext) < 30, f"{len(ext)} lien(s) externe(s)")
    _add(report, "has_content",      len(text.split()) >= 80, f"~{len(text.split())} mots extraits")


# ── Pré-vérification existence du site ────────────────────────

def _site_exists(hostname: str) -> tuple[bool, str]:
    if not hostname:
        return False, "URL invalide – aucun nom d'hôte trouvé."
    for port in (80, 443):
        try:
            with socket.create_connection((hostname, port), timeout=6):
                return True, ""
        except socket.gaierror:
            return False, (f"Le domaine '{hostname}' n'existe pas "
                           f"(DNS introuvable – non enregistré ou mal orthographié).")
        except OSError:
            pass
    return True, ""


# ── Pipeline principal ────────────────────────────────────────

def evaluate(url: str) -> EvaluationReport:
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    hostname = urllib.parse.urlparse(url).hostname or ""
    exists, reason = _site_exists(hostname)
    report = EvaluationReport(url=url)

    if not exists:
        report.site_exists      = False
        report.not_found_reason = reason
        return report

    analyze_url(report)
    analyze_technical(report)

    html, err = fetch_page(url)
    report.raw_html = html; report.fetch_error = err
    if html:
        parser = PageParser()
        parser.feed(html)
        analyze_content(report, parser)

    return report


def top_concerns(report: EvaluationReport, n: int = 3) -> list[BayesSignal]:
    """Signaux les plus négatifs (log-LR le plus bas)."""
    return sorted(report.signals, key=lambda s: s.log_lr)[:n]


def build_statistical_summary(report: EvaluationReport) -> dict:
    """
    Synthèse statistique adaptée au cours "Probabilités et Espérance".

    X est une variable aléatoire discrète : elle compte le nombre de signaux
    favorables observés pendant l'analyse. Chaque signal est interprété comme
    une épreuve de Bernoulli : succès = le signal apporte une évidence positive
    pour la fiabilité, échec = il apporte une évidence négative ou absente.

    Si l'on répète cette épreuve sur n signaux avec une probabilité observée
    p_hat = k / n, alors X peut être modélisée par une loi binomiale B(n, p_hat).
    Pour cette loi, l'espérance vaut E(X) = n * p_hat, la variance vaut
    V(X) = n * p_hat * (1 - p_hat), et l'écart-type vaut sqrt(V(X)).

    Le tableau de contingence utilise les probabilités conditionnelles du
    modèle Bayes : P(signal | fiable) et P(signal | non fiable). La formule de
    Bayes combine ensuite la probabilité a priori P(fiable) avec ces
    vraisemblances pour obtenir P(fiable | signaux).
    """
    n = len(report.signals)
    positive_signals = sum(1 for signal in report.signals if signal.log_lr > 0)
    negative_signals = max(n - positive_signals, 0)
    p_hat = positive_signals / n if n else 0.0

    esperance = n * p_hat
    variance = n * p_hat * (1 - p_hat)
    ecart_type = math.sqrt(variance)

    # Intervalle de confiance normal à 95 % pour la proportion observée p_hat.
    if n:
        margin = 1.96 * math.sqrt((p_hat * (1 - p_hat)) / n)
        ci_low = max(0.0, p_hat - margin)
        ci_high = min(1.0, p_hat + margin)
    else:
        ci_low = ci_high = 0.0

    contingency_table = []
    for signal in report.signals:
        p_signal_trust, p_signal_fraud, label = LIKELIHOODS[signal.key]
        contingency_table.append({
            "signal": label,
            "observed": signal.observed,
            "rows": {
                "Signal observé": {
                    "Site fiable": round(p_signal_trust, 3),
                    "Site non fiable": round(p_signal_fraud, 3),
                },
                "Signal non observé": {
                    "Site fiable": round(1 - p_signal_trust, 3),
                    "Site non fiable": round(1 - p_signal_fraud, 3),
                },
            },
        })

    interpretation = (
        f"X suit approximativement une loi binomiale B({n}, {p_hat:.3f}). "
        f"La valeur observée k = {positive_signals} indique que "
        f"{p_hat:.1%} des signaux apportent une évidence favorable. "
        f"Le modèle Bayes transforme ces signaux conditionnels en une "
        f"probabilité a posteriori de {report.probability:.1%}."
    )

    return {
        "total_signals": n,
        "positive_signals": positive_signals,
        "negative_signals": negative_signals,
        "p_hat": round(p_hat, 4),
        "esperance": round(esperance, 4),
        "variance": round(variance, 4),
        "ecart_type": round(ecart_type, 4),
        "bayes_prior": round(P_PRIOR, 4),
        "bayes_posterior": round(report.probability, 4),
        "confidence_interval": {
            "low": round(ci_low, 4),
            "high": round(ci_high, 4),
            "level": "95%",
        },
        "interpretation": interpretation,
        "contingency_table": contingency_table,
    }


# ── Affichage terminal ────────────────────────────────────────

def print_report(report: EvaluationReport):
    if not report.site_exists:
        print(f"\n🚫 SITE INTROUVABLE\n   {report.not_found_reason}\n")
        return

    p   = report.probability * 100
    ci  = report.confidence_interval
    bar = "█" * int(p/5) + "░" * (20 - int(p/5))

    print(f"\n{'='*62}")
    print(f"  🔍 RAPPORT D'ÉVALUATION – NAIVE BAYES")
    print(f"{'='*62}")
    print(f"  URL analysée       : {report.url}")
    print(f"  Log-odds a priori  : {LOG_ODDS_PRIOR:+.3f}  (P_prior = {P_PRIOR:.0%})")
    print(f"  Log-odds posteriori: {report.log_odds_posterior:+.3f}")
    print(f"  Probabilité P(fiable|signaux) = {p:.1f}%  [{bar}]")
    print(f"  IC 95%             : [{ci[0]*100:.1f}% ; {ci[1]*100:.1f}%]")
    print(f"  Niveau de risque   : {report.risk_level}")
    print(f"\n  Signaux (log-vraisemblance) :")
    print(f"  {'Signal':<36} {'log(LR)':>8}  {'LR':>6}  Observé")
    print(f"  {'─'*58}")
    for s in sorted(report.signals, key=lambda x: x.log_lr):
        icon = "✔" if s.observed else "✘"
        print(f"  {s.label:<36} {s.log_lr:>+7.3f}   {s.likelihood_ratio:>5.2f}  {icon}  {s.note}")
    print(f"\n  Top 3 signaux négatifs :")
    for i, s in enumerate(top_concerns(report), 1):
        print(f"  {i}. [{s.log_lr:+.3f}] {s.label} : {s.note}")
    print(f"\n  Confiance : {report.confidence_label}")
    print(f"{'='*62}\n")


if __name__ == "__main__":
    import sys
    urls = sys.argv[1:] if len(sys.argv) > 1 else []
    if not urls:
        print("\n  TrustScan Naive Bayes – tapez une URL (ou 'quit')\n")
        while True:
            try:    u = input("  URL > ").strip()
            except: break
            if u.lower() in ("quit","q",""): break
            print_report(evaluate(u))
    else:
        for u in urls: print_report(evaluate(u))
