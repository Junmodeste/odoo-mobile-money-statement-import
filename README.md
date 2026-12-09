# Odoo Mobile Money Statement Import (Wave)

[![Odoo 19](https://img.shields.io/badge/Odoo-19.0-714B67)](https://www.odoo.com)
[![tests](https://github.com/Junmodeste/odoo-mobile-money-statement-import/actions/workflows/tests.yml/badge.svg)](https://github.com/Junmodeste/odoo-mobile-money-statement-import/actions/workflows/tests.yml)
[![License: AGPL-3](https://img.shields.io/badge/License-AGPL--3-blue.svg)](LICENSE)

🇫🇷 [Français](#français) · 🇬🇧 [English](#english)

## Français

Le module `account_statement_import_wave` fournit un modèle d'import prêt à l'emploi pour charger un export CSV de compte Wave (mobile money) comme relevé bancaire dans Odoo.
Il s'appuie sur le module OCA `account_statement_import_sheet_file` : les lignes importées se rapprochent ensuite comme n'importe quel relevé bancaire.

### Fonctionnement

- Un modèle d'import **Wave (CSV)** est créé dans *Comptabilité > Configuration > Statement Sheet Mappings* (libellé du module OCA, selon votre traduction).
- Le montant importé est le **montant net** (après frais Wave) : c'est ce qui bouge réellement sur le compte, donc le solde du relevé correspond au solde Wave.
- Les frais sont repris dans les notes de la ligne. L'identifiant de transaction Wave rend chaque ligne unique : réimporter le même fichier ne crée pas de doublon.
- Variante **Wave (CSV, separate fees)** : chaque ligne avec frais devient deux lignes, le **montant brut** (net + frais) et une ligne **« Frais : … »** négative, à rapprocher avec un compte de charges (frais bancaires). Le total et le solde du relevé restent identiques. Pour un autre modèle d'import, renseignez le champ **Colonne des frais**.

### Import automatique par l'API Wave (module `account_statement_import_online_wave`)

Sans fichier : le module `account_statement_import_online_wave` récupère les transactions par la [Balance & Reconciliation API](https://docs.wave.com/balance-api) de Wave (`GET /v1/transactions`) et crée les relevés à intervalle régulier. Il s'appuie sur le module OCA `account_statement_import_online`.

- Dans le journal Wave (devise XOF), choisissez la source **Online** puis le service **Wave**, et collez la clé API du portefeuille marchand (créée dans le portail développeur Wave Business, réservée aux administrateurs et comptables).
- Montant de chaque ligne = variation du solde Wave (net de frais, comme dans la doc Wave) ; les frais sont repris dans les notes. Une annulation (`is_reversal`) devient une ligne « Annulation : … » distincte. Les transactions dans une autre devise que celle du journal sont ignorées.
- Réimporter une période ne crée pas de doublon (identifiant de transaction Wave). Les numéros de téléphone des contreparties ne sont jamais enregistrés.
- Limites : Wave ne publie ni bac à sable ni clé de test ; le module est testé avec des réponses simulées conformes à la documentation, à valider sur un vrai compte. Les clés avec signature des requêtes activée ne sont pas encore prises en charge.

### Colonnes attendues (à vérifier)

Wave ne publie pas de format officiel d'export. Les noms de colonnes ci-dessous sont une hypothèse, à comparer avec un export réel :

| Colonne | Exemple | Usage |
|---|---|---|
| `Date` | `2026-11-02 09:15:00` | date de la ligne (format `%Y-%m-%d %H:%M:%S`) |
| `Identifiant` | `T_DEMO_0001` | identifiant unique de transaction |
| `Description` | `Paiement reçu` | libellé |
| `Contrepartie` | `Client Fictif A` | nom du partenaire |
| `Frais` | `500` | repris dans les notes |
| `Montant net` | `49500` | montant de la ligne (négatif pour une sortie) |

Si votre export diffère, modifiez le modèle **Wave (CSV)** dans Odoo : vos changements sont conservés lors des mises à jour du module. Un fichier d'exemple fictif se trouve dans [`tests/fixtures/wave_sample.csv`](account_statement_import_wave/tests/fixtures/wave_sample.csv).

### Prérequis

- Odoo 19 (Community ou Enterprise), module `account`
- Modules OCA [`account_statement_import_sheet_file`](https://github.com/OCA/bank-statement-import/tree/19.0) (dépôt `OCA/bank-statement-import`) et `account_statement_base` (dépôt [`OCA/account-reconcile`](https://github.com/OCA/account-reconcile/tree/19.0)), branche `19.0`

### Installation

1. Ajoutez à votre chemin d'addons les dépôts OCA ci-dessus et le dossier `account_statement_import_wave`.
2. Redémarrez Odoo et mettez à jour la liste des applications.
3. Installez **Wave Mobile Money Statement Import**, puis importez votre CSV depuis le journal Wave (type banque, devise XOF) en choisissant le modèle **Wave (CSV)**.

### Version supportée

Odoo 19, branche [`19.0`](https://github.com/Junmodeste/odoo-mobile-money-statement-import/tree/19.0). Tests automatisés (GitHub Actions) sur Odoo 19 Community (image `odoo:19`) + PostgreSQL 16, avec les dépendances OCA, à chaque push. Autres branches : [`18.0`](https://github.com/Junmodeste/odoo-mobile-money-statement-import/tree/18.0) (Odoo 18), [`17.0`](https://github.com/Junmodeste/odoo-mobile-money-statement-import/tree/17.0) (Odoo 17).

### Licence

[AGPL-3](LICENSE), comme le module OCA dont il dépend.

### Auteur

Koffi Modeste Junior — [@Junmodeste](https://github.com/Junmodeste)

## English

The `account_statement_import_wave` module provides a ready-made import mapping to load a CSV export of a Wave (mobile money) account as a bank statement in Odoo.
It builds on the OCA module `account_statement_import_sheet_file`: imported lines are then reconciled like any bank statement.

### Behavior

- A **Wave (CSV)** import mapping is created in *Accounting > Configuration > Statement Sheet Mappings*.
- The imported amount is the **net amount** (after Wave fees): it is what actually moves on the wallet, so the statement balance matches the Wave balance.
- Fees are kept in the line notes. The Wave transaction id makes each line unique: importing the same file again creates no duplicate.
- **Wave (CSV, separate fees)** variant: each line with fees becomes two lines, the **gross amount** (net + fees) and a negative **"Fees: …"** line, to reconcile with an expense account (bank charges). The statement total and balance stay the same. For another import mapping, fill in the **Fee Column** field.

### Automatic import through the Wave API (`account_statement_import_online_wave` module)

No file needed: the `account_statement_import_online_wave` module pulls transactions from the Wave [Balance & Reconciliation API](https://docs.wave.com/balance-api) (`GET /v1/transactions`) and creates statements on a schedule. It builds on the OCA module `account_statement_import_online`.

- On the Wave journal (XOF currency), choose the **Online** source and the **Wave** service, then paste the merchant wallet API key.
- Each line amount is the change in the Wave balance (net of fees, as documented by Wave); fees are kept in the notes. A reversal (`is_reversal`) becomes a separate "Reversal: …" line. Transactions in another currency than the journal's are skipped.
- Pulling a period again creates no duplicate (Wave transaction id). Counterparty phone numbers are never stored.
- Limits: Wave publishes no sandbox or test key; the module is tested with simulated responses that follow the documentation, to be validated on a real account. Keys with request signing enabled are not supported yet.

### Expected columns (to be checked)

Wave does not publish an official export format. The column names are an assumption, to compare with a real export: `Date` (`%Y-%m-%d %H:%M:%S`), `Identifiant` (transaction id), `Description`, `Contrepartie` (partner name), `Frais` (fees, kept in notes), `Montant net` (line amount, negative for outgoing money).

If your export differs, edit the **Wave (CSV)** mapping in Odoo: your changes are kept when the module is updated. A fictitious sample file is in [`tests/fixtures/wave_sample.csv`](account_statement_import_wave/tests/fixtures/wave_sample.csv).

### Requirements

- Odoo 19 (Community or Enterprise), `account` module
- OCA modules `account_statement_import_sheet_file` (`OCA/bank-statement-import`) and `account_statement_base` (`OCA/account-reconcile`), branch `19.0`

### Installation

1. Add the OCA repositories above and the `account_statement_import_wave` folder to your addons path.
2. Restart Odoo and update the apps list.
3. Install **Wave Mobile Money Statement Import**, then import your CSV from the Wave journal (bank type, XOF currency) with the **Wave (CSV)** mapping.

### Supported version

Odoo 19, branch [`19.0`](https://github.com/Junmodeste/odoo-mobile-money-statement-import/tree/19.0). Automated tests (GitHub Actions) on Odoo 19 Community (`odoo:19` image) + PostgreSQL 16, with the OCA dependencies, on every push. Other branches: [`18.0`](https://github.com/Junmodeste/odoo-mobile-money-statement-import/tree/18.0) (Odoo 18), [`17.0`](https://github.com/Junmodeste/odoo-mobile-money-statement-import/tree/17.0) (Odoo 17).

### License

[AGPL-3](LICENSE), like the OCA module it depends on.

### Author

Koffi Modeste Junior — [@Junmodeste](https://github.com/Junmodeste)
