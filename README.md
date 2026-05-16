# TrustScan — Probabilistic Website Trust Evaluation

<img width="1145" height="541" alt="image" src="https://github.com/user-attachments/assets/ea48a1de-21f6-457a-9eb7-08122427a3af" />


## 📌 Description

**TrustScan** est une application web développée avec **Python Flask** permettant d’évaluer la fiabilité d’un site web à partir d’une URL saisie par l’utilisateur.

L’application analyse plusieurs signaux observables comme le protocole HTTPS, le certificat SSL, la structure du nom de domaine, la présence de caractères suspects, la reconnaissance du TLD, la profondeur du sous-domaine et d’autres indicateurs liés à la sécurité web.

À partir de ces signaux, TrustScan calcule un **pourcentage de fiabilité** en utilisant une approche statistique et probabiliste. Le résultat final permet à l’utilisateur d’avoir une estimation claire du niveau de confiance d’un site web.

---

## 🎯 Objectif du projet

L’objectif principal de ce projet est de proposer un outil simple permettant d’aider l’utilisateur à estimer si un site web est fiable ou potentiellement risqué.

Le projet vise également à appliquer des méthodes statistiques et probabilistes dans un cas réel lié à la sécurité numérique.

---

## 🧠 Problématique

Avec l’augmentation des sites frauduleux, des fausses pages de connexion et des attaques de phishing, il devient difficile pour un utilisateur de savoir si un site web est fiable uniquement en observant son apparence.

La problématique traitée par ce projet est donc :

> **Comment peut-on utiliser les méthodes statistiques et probabilistes pour estimer le pourcentage de fiabilité d’un site web à partir de plusieurs signaux observables ?**

---

## ⚙️ Fonctionnalités principales

- Analyse d’une URL saisie par l’utilisateur.
- Détection de la présence du protocole HTTPS.
- Vérification du certificat SSL.
- Analyse du nom de domaine.
- Détection des caractères suspects dans l’URL.
- Analyse de la longueur de l’URL.
- Vérification du TLD utilisé.
- Détection d’une possible imitation de marque.
- Vérification de la résolution DNS.
- Calcul d’un score de fiabilité en pourcentage.
- Affichage d’un intervalle de confiance.
- Affichage d’un tableau de contingence simplifié.
- Affichage détaillé de l’impact de chaque signal.
- Interface web claire et moderne.

---

## 📊 Méthodes statistiques utilisées

TrustScan repose sur plusieurs notions statistiques et probabilistes :

### 1. Variable aléatoire discrète

Chaque signal analysé est représenté par une variable binaire :

```text
X = 1 si le signal est observé
X = 0 si le signal n’est pas observé

Exemple :

X = 1 si HTTPS est présent
X = 0 si HTTPS est absent
2. Loi de Bernoulli

Chaque signal est considéré comme une expérience binaire : succès ou échec.

Exemple :

Succès = certificat SSL valide
Échec = certificat SSL invalide ou absent
3. Loi binomiale

Le nombre de signaux positifs est modélisé comme :

X = nombre de signaux positifs parmi n signaux

avec :

p̂ = k / n

où :

k = nombre de signaux positifs
n = nombre total de signaux analysés
4. Espérance

L’espérance permet d’estimer le nombre moyen de signaux positifs attendus :

E(X) = n × p
5. Variance et écart-type

La variance mesure la dispersion des résultats :

V(X) = n × p × (1 - p)

L’écart-type est donné par :

σ = √V(X)
6. Probabilités conditionnelles

TrustScan utilise des probabilités de la forme :

P(signal observé | site fiable)
P(signal observé | site non fiable)

Exemple :

P(HTTPS présent | site fiable)
7. Raisonnement bayésien

Le score final correspond à une probabilité mise à jour après observation des signaux :

P(site fiable | signaux observés)

Cette probabilité est ensuite transformée en pourcentage de fiabilité.

🧮 Méthode de calcul du score

Le système commence avec une probabilité initiale de fiabilité.
Ensuite, chaque signal analysé augmente ou diminue cette probabilité selon son importance.

Pour chaque signal, TrustScan calcule un rapport de vraisemblance :

LR = P(signal | site fiable) / P(signal | site non fiable)

Si :

LR > 1

le signal augmente la confiance.

Si :

LR < 1

le signal diminue la confiance.

Le score final est ensuite affiché sous forme de pourcentage.

🖼️ Captures d’écran
Interface principale

Ajouter ici une capture de l’interface principale de TrustScan.

Résultat global de l’analyse

Ajouter ici une capture montrant le score de fiabilité obtenu après l’analyse d’une URL.

Analyse statistique détaillée

Ajouter ici une capture montrant l’intervalle de confiance et les valeurs statistiques.

Tableau de contingence

Ajouter ici une capture montrant le tableau de contingence simplifié.

Détail des signaux analysés

Ajouter ici une capture montrant le tableau Signal Breakdown.

🏗️ Architecture du projet
TrustScan/
│
├── app.py
├── trust_evaluator.py
│
├── templates/
│   └── index.html
│
├── static/
│   ├── style.css
│   └── main.js
│
├── screenshots/
│   ├── interface-principale.png
│   ├── resultat-global.png
│   ├── analyse-statistique.png
│   ├── tableau-contingence.png
│   └── signal-breakdown.png
│
├── requirements.txt
└── README.md
🛠️ Technologies utilisées
Python
Flask
HTML
CSS
JavaScript
Statistiques et probabilités
Analyse d’URL
Vérification SSL
Analyse DNS
🚀 Installation et exécution
1. Cloner le projet
git clone https://github.com/AYOUBmlg/TrustScan.git
2. Entrer dans le dossier du projet
cd TrustScan
3. Installer les dépendances
pip install -r requirements.txt
4. Lancer l’application
python app.py
5. Ouvrir le site dans le navigateur
http://127.0.0.1:5000
📁 Fichiers principaux
app.py

Ce fichier contient le serveur Flask.
Il reçoit l’URL envoyée par l’utilisateur, appelle le module d’analyse et retourne les résultats à l’interface.

trust_evaluator.py

Ce fichier contient la logique principale de l’application.
Il analyse les signaux du site web et calcule le score de fiabilité avec une approche probabiliste.

templates/index.html

Ce fichier contient la structure de l’interface web.

static/style.css

Ce fichier contient le design de l’application.

static/main.js

Ce fichier gère les interactions côté utilisateur et l’affichage dynamique des résultats.

📈 Exemple de résultat

Exemple d’analyse :

URL analysée : https://web.facebook.com/
Score obtenu : 85 %
Niveau : Très fiable
Intervalle de confiance : [73.9 % ; 100.0 %]

Interprétation :

Le site présente plusieurs indicateurs positifs de confiance comme HTTPS, certificat SSL valide, domaine reconnu et hôte joignable.
⚠️ Limites du projet

TrustScan fournit une estimation statistique, mais il ne garantit pas qu’un site est totalement sécurisé.

Certaines limites existent :

Un site frauduleux peut aussi utiliser HTTPS.
Les probabilités utilisées sont des estimations.
Certains sites officiels peuvent être mal interprétés par l’algorithme.
L’analyse dépend des informations accessibles sur le site.
Le projet ne remplace pas un antivirus ou un outil professionnel de cybersécurité.
🔮 Améliorations futures

Plusieurs améliorations peuvent être ajoutées :

Ajouter une base de données de sites fiables et frauduleux.
Ajouter une API de réputation de domaine.
Vérifier l’âge du nom de domaine.
Ajouter une analyse WHOIS.
Ajouter un historique des analyses.
Ajouter des graphiques statistiques.
Améliorer la détection des imitations de marques.
Ajouter un modèle d’apprentissage automatique entraîné sur des données réelles.
👨‍💻 Réalisé par
Ayoub Maalagh

📚 Domaine du projet
Statistiques
Probabilités
Sécurité web
Analyse d’URL
Fiabilité numérique
Aide à la décision
📌 Conclusion

TrustScan est une application web qui montre comment les méthodes statistiques et probabilistes peuvent être utilisées dans un problème réel lié à la sécurité numérique.

Le projet transforme plusieurs signaux observables en données exploitables, puis calcule un score de fiabilité clair et compréhensible pour l’utilisateur.

Le résultat obtenu permet d’aider l’utilisateur à prendre une décision plus prudente avant d’utiliser un site web ou de partager des informations personnelles.

📄 Licence

Ce projet est réalisé dans un cadre académique.
