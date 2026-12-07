# RailPulse – Data sources, licensing and publication policy

## 1. Overview

RailPulse is an independent research and development project investigating historical railway performance, probabilistic delay prediction and the spatio-temporal evolution of railway disruption.

The project distinguishes between:

- Independently developed software and analytical methodology.
- Independently generated synthetic demonstration data.
- Licensed railway movement observations.
- Analytical outputs derived from licensed railway data.
- Machine learning models trained using licensed railway observations.

These categories may be subject to different access, licensing and publication requirements.

The availability of RailPulse source code does not imply permission to access or redistribute the underlying railway datasets.

## 2. Railway data sources

### Historical Service Performance (HSP)

The Historical Service Performance API provides historical railway service and movement observations.

RailPulse uses these observations to investigate:

- Scheduled and recorded arrival and departure times.
- Historical journey performance.
- Observation completeness and data quality.
- Delay accumulation along railway corridors.
- Supervised learning dataset construction.
- Historical network feature engineering.

The data is supplied by Rail Delivery Group through the Rail Data Marketplace.

Access requires appropriate registration, licensing and credentials.

### Darwin Real Time Train Information

The Darwin feed provides real-time railway service information.

RailPulse uses this information to maintain operational service state, generate experimental destination lateness predictions and record subsequently observed journey outcomes.

The data is supplied by Rail Delivery Group through the Rail Data Marketplace.

Access requires appropriate registration, licensing and credentials.

### National Public Transport Access Nodes (NaPTAN)

RailPulse uses a small, versioned passenger station reference
mapping to translate Darwin TIPLOC identifiers into the CRS
identifiers used by the historical machine learning models.

The mapping has been independently verified against the Department
for Transport's National Public Transport Access Nodes (NaPTAN)
dataset, which is published under the Open Government Licence v3.0.

This reference information is distinct from the operational
observations obtained through the Rail Data Marketplace.

Sources:

- [NaPTAN dataset catalogue](https://www.data.gov.uk/dataset/ff93ffc1-6656-47d8-9155-85ea0b8f2251/naptan)
- [NaPTAN terms and conditions](https://beta-naptan.dft.gov.uk/terms-conditions)
- [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/)

#### Reference dataset provenance

| Attribute | Value |
|---|---|
| Publisher | Department for Transport |
| Dataset | NaPTAN |
| Subset | National railway locations, ATCO area 910 |
| Retrieval date | 2026-12-03 |
| Source filename | NaPTAN910.xml |
| Schema version | 2.1 |
| Source revision | 13 |
| Reported source modification time | 2025-05-25T13:00:00 |
| Source TIPLOC identifiers extracted | 2,673 |
| RailPulse reference version | 2026-12 |
| Configured mappings | 33 |
| Exact matches | 33 |
| Ambiguous or unmatched mappings | 0 |

SHA-256 checksum of the downloaded XML:

`6752e2d959174e90eae5cd7880b633e9558b620bf642d99fc05abfb25fa0eab5`

The retrieval date records when the source file was obtained,
rather than when the underlying dataset was last modified.

#### Extraction and verification methodology

TIPLOC and CRS identifiers are extracted from the
`TiplocRef` and `CrsRef` elements within NaPTAN
`AnnotatedRailRef` records.

For each TIPLOC, the verification process constructs the set
of associated CRS identifiers. A RailPulse mapping is accepted
only where this set contains exactly the configured CRS value.

Missing, conflicting and ambiguous mappings cause verification
to fail.

The reference table is maintained in
`src/railpulse/data/location_reference.py`.

It is deliberately limited to passenger station identifiers
required by the application. Operational junctions and passing
points must not automatically inherit the CRS identifier of a
nearby passenger station.

The December 2026 verification corrected the Welwyn North
mapping to `WLWYNN` → `WLW`, replacing an inappropriate
association with the operational location `WLMRGRN`.

The mapping version was updated and regression tests were added
to protect against recurrence of this error.

#### Reproducing the reference verification

The original downloaded XML is retained locally under
`data/reference/naptan/` and is not included in the source
repository.

The reference verification utility is:

`scripts/verify_location_reference.py`

It operates offline using a supplied NaPTAN XML file and reports
the source checksum, dataset metadata and mapping verification
results.

From the repository root, the railway reference dataset can be
retrieved using:

    mkdir -p data/reference/naptan

    NAPTAN_FILE="data/reference/naptan/rail_$(date +%F).xml"

    curl --fail --location --show-error \
        'https://naptan.api.dft.gov.uk/v1/access-nodes?atcoAreaCodes=910&dataFormat=xml' \
        -o "$NAPTAN_FILE"

The mappings can then be verified using:

    PYTHONPATH=src python \
        scripts/verify_location_reference.py \
        "$NAPTAN_FILE"

A successful verification returns exit status 0. Mapping
discrepancies return exit status 1, while input or parsing
errors return exit status 2.

A newly downloaded dataset may differ from the original source.
Exact reproduction of the December 2026 verification requires
the original XML file with the recorded checksum.

The selected reference mappings are versioned with the source
code to support reproducible model inputs. They are not
automatically updated from the external dataset.

### Synthetic demonstration data

RailPulse also includes independently constructed synthetic railway observations for automated testing and demonstration.

Synthetic datasets are designed to exercise analytical and operational scenarios, including:

- Normal and delayed journeys.
- Missing movement observations.
- Timestamp anomalies.
- Overnight services.
- Shared corridor membership.
- Incomplete journey outcomes.
- Variations in observation coverage.

Synthetic data is not presented as a record of actual railway operations.

Synthetic datasets intended for unrestricted publication must not reproduce individual licensed railway observations or incorporate restricted empirical results.

## 3. Applicable railway data agreements

Access to HSP and Darwin data is governed by the relevant agreements accepted through the Rail Data Marketplace, together with applicable platform terms.

The agreements reviewed for the RailPulse deployment were accepted in September 2026.

Both agreements provide access without a licence fee, subject to their respective terms and conditions.

The agreements permit raw data redistribution subject to the permissions and limitations specified in the agreements.

The agreements also include restrictions concerning permitted recipients and territorial use.

The project does not assume that permission to redistribute data removes these additional restrictions.

### Historical Service Performance

The reviewed HSP agreement specifies:

- Permitted recipients: users authorised by the data consumer.
- Territorial availability: global, excluding specified prohibited countries.
- Retention: previously received data may be retained at the end of the agreement term.

The specified prohibited countries are:

| Country | ISO 3166-1 alpha-2 code |
|---|---|
| Afghanistan | AF |
| Belarus | BY |
| Cuba | CU |
| Iran | IR |
| Myanmar | MM |
| Russian Federation | RU |
| Sudan | SD |
| Syrian Arab Republic | SY |
| Venezuela | VE |
| Democratic People's Republic of Korea | KP |

### Darwin Real Time Train Information

The reviewed Darwin agreement specifies:

- Permitted recipients: all registered users.
- Territorial availability: United Kingdom.
- Retention: previously received data may be retained at the end of the agreement term.

The interpretation of permitted recipients for independently operated applications requires clarification before unrestricted access to actual railway information is enabled.

### Interpretation and precedence

The project has sought clarification concerning redistribution, territorial restrictions, derived analytical outputs and machine learning applications.

Where uncertainty remains, RailPulse adopts a conservative publication policy based on the restrictions in the signed agreements.

General guidance concerning data availability is not treated as automatically superseding the applicable signed agreements.

The agreements and applicable platform terms remain authoritative.

This document describes the project's intended implementation policy and is not a substitute for those agreements.

## 4. Publication policy

RailPulse separates globally accessible software and synthetic demonstrations from services using licensed railway observations.

| Content category | Publication policy |
|---|---|
| Independently developed source code | Suitable for global publication following repository review |
| General scientific methodology | Suitable for global publication |
| Research roadmap | Suitable for global publication |
| Independently generated synthetic data | Suitable for global publication |
| Synthetic demonstration application | Suitable for global publication |
| Actual HSP observations and derived analytics | Subject to applicable territorial and recipient restrictions |
| Actual Darwin observations and derived predictions | Subject to UK territorial and applicable recipient restrictions |
| Combined HSP and Darwin outputs | Subject to the applicable restrictions of both sources |
| Trained models derived from licensed observations | Withheld from unrestricted distribution pending clarification |
| Executed research notebooks and empirical findings | Withheld from unrestricted distribution pending clarification |

The treatment of derived analytical outputs and trained model artefacts represents a precautionary project policy.

It does not imply that the agreements necessarily prohibit publication of every derived statistic, analytical finding or trained model.

## 5. Geographical and recipient access controls

The planned deployment separates synthetic demonstration services from services using actual railway observations.

### Synthetic demonstration

The synthetic demonstration is intended to remain globally accessible.

It must operate independently of licensed railway datasets, live railway feeds and model artefacts trained using licensed observations.

The application should clearly identify synthetic information so that it cannot reasonably be mistaken for actual railway performance or live travel information.

### Historical analytics

Access to historical analytics derived from HSP observations will be subject to the applicable HSP territorial and recipient restrictions.

Geographical access controls will exclude the prohibited countries specified in the reviewed agreement.

Historical analytics using actual railway observations will not be enabled for public access until the relevant recipient permissions have been established.

### Live predictions

Access to Darwin-derived live information and predictions will be restricted geographically to the United Kingdom.

Any applicable recipient restrictions must also be satisfied.

### Combined outputs

Where an output incorporates information from both HSP and Darwin, the restrictions applicable to both sources will be considered.

Under the currently reviewed agreements, the intended geographical restriction for combined outputs is the United Kingdom.

### Enforcement principles

Access restrictions should be enforced at the service and infrastructure levels rather than solely through frontend presentation.

The planned implementation will consider:

- Geographical access policies at the public network boundary.
- Server-side access checks.
- Recipient authorisation where required.
- Protection against direct access to backend services.
- Separation of synthetic and licensed datasets.
- Restrictions on cached responses and static data-derived assets.
- Appropriate behaviour when geographical information is unavailable.
- Automated tests of access control policies.

Geographical restrictions based on IP address location are imperfect and do not establish a user's physical location or authorisation with certainty.

Geographical access controls are therefore one component of the publication policy rather than a complete guarantee of contractual compliance.

These controls are planned deployment requirements and should not be interpreted as a statement that they are already operational.

## 6. Source code and repository management

The public source repository is intended to contain independently developed software, analytical definitions, documentation and synthetic test fixtures.

The following material is maintained separately:

- Raw railway API responses.
- Historical datasets derived from licensed observations.
- Operational railway message logs.
- Analytical and operational databases containing licensed information.
- Trained model artefacts derived from licensed observations.
- Executed research notebooks containing empirical results.
- Data-derived figures and screenshots not approved for unrestricted publication.
- Data access credentials.
- Signed data agreements containing private information.

Local data and trained model directories are excluded from Git tracking.

Public notebook versions contain executable source and methodological documentation without saved execution outputs.

Repository publication also requires review of historical Git objects, branches, tags and other repository assets.

Removing a file from the current working tree does not remove it from previous Git commits.

## 7. Attribution

Where RailPulse displays actual railway information, appropriate credit will be provided to the data publisher.

The intended attribution is:

> Railway data supplied by Rail Delivery Group (National Rail) through the Rail Data Marketplace.

RailPulse is an independent research and development project.

The use of railway information does not imply endorsement, approval or affiliation by Rail Delivery Group, National Rail or the Rail Data Marketplace.

Additional attribution requirements will be incorporated where required by the applicable agreements or publisher instructions.

### Openly licensed railway reference information

The passenger station reference mappings incorporate information
from the Department for Transport's NaPTAN dataset.

Contains public sector information licensed under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

This attribution applies specifically to the NaPTAN reference
information. It does not replace the attribution requirements
associated with Darwin or Historical Service Performance data,
nor does it extend the Open Government Licence to those
operational datasets.

## 8. Data quality and responsible interpretation

Railway movement observations may be incomplete, delayed, inconsistent or otherwise inaccurate.

RailPulse incorporates data quality checks and explicit observation-status classifications to support responsible interpretation.

In particular:

- Missing observations are not automatically classified as cancellations.
- Missing delays are not automatically treated as zero delay.
- Implausible timestamps are identified separately from validated delay observations.
- Historical statistics are interpreted in the context of observation coverage.
- Predictive performance is interpreted in the context of evaluation population selection.
- Experimental predictions are not presented as guaranteed future outcomes.

The project will use reasonable efforts to identify and avoid misleading presentation of railway information.

Identified deficiencies in licensed source data should be reported to the data publisher in accordance with the applicable agreement.

Source data deficiencies should be distinguished from errors introduced by RailPulse processing or interpretation.

## 9. Experimental prediction disclaimer

RailPulse provides experimental statistical analyses and machine learning predictions.

Railway information is supplied on an as-is basis and may be incomplete, inaccurate or delayed.

Historical statistics and predictive outputs are generated independently by RailPulse.

The application is not an official railway travel information service.

Users should not rely on RailPulse predictions for operational, safety-critical or travel decisions.

Official railway information should be consulted when making travel arrangements.

Any additional accuracy notices, limitations or exclusions of liability required by the data publisher will be incorporated before the relevant information is distributed.

## 10. Data security and credential management

RailPulse aims to maintain appropriate technical and organisational safeguards for licensed railway information.

Data access credentials are supplied through environment variables or appropriate deployment secret management mechanisms.

Credentials must not be embedded in:

- Source code.
- Jupyter notebooks.
- Public configuration files.
- Documentation.
- Application logs.
- Synthetic test fixtures.

Licensed datasets and operational databases should be protected against unauthorised access, accidental publication, alteration and loss.

Backups containing licensed observations or private research outputs remain subject to the relevant access restrictions.

## 11. Software licensing

The licensing of independently developed RailPulse software is separate from the licensing of railway information.

The independently developed RailPulse software is licensed under the Apache License, Version 2.0.

The full licence terms are provided in [LICENSE](../LICENSE), with copyright and attribution information in [NOTICE](../NOTICE).

The Apache License applies only to material for which the project has the necessary rights to grant that licence.

It does not grant access to the Rail Data Marketplace, HSP API or Darwin feed.

It does not override third-party software licences or railway data agreements.

Users wishing to operate RailPulse using actual railway observations must obtain their own appropriate data access permissions and comply with the applicable terms.

The NaPTAN-derived passenger station reference information
retains its Open Government Licence v3.0 attribution and
licensing status independently of the RailPulse software licence.

The inclusion of openly licensed reference information does not
alter the licensing or publication restrictions applicable to
operational railway data, trained model artefacts or derived
empirical results.

### Third-party software dependencies

RailPulse uses third-party Python and JavaScript packages
that retain their respective licences and copyright notices.

A preliminary dependency licensing review undertaken in
December 2026 examined the installed metadata of principal
Python application and analytical dependencies, together
with installed frontend package manifests.

The principal application and analytical dependencies
declare predominantly permissive software licences,
including MIT, BSD and Apache 2.0.

The frontend review identified permissively licensed
runtime dependency candidates. Development dependencies
also include components licensed under MPL 2.0.

The review did not identify an apparent conflict with
licensing independently developed RailPulse software
under Apache 2.0.

This review is based on package metadata and does not
constitute an exhaustive assessment of transitive
dependencies, bundled native libraries or redistribution
obligations.

Third-party packages are installed separately and are not
included directly in the RailPulse source repository.

Before distributing compiled frontend assets, packaged
software environments or deployment images, the applicable
third-party licences, copyright notices and redistribution
requirements should be reviewed and preserved.

Dependency licensing should be reassessed when significant
dependencies or deployment arrangements change.

## 12. Policy maintenance

The publication and deployment policy should be reviewed when:

- Railway data agreements are amended or renewed.
- Additional data sources are introduced.
- Publisher clarification is received.
- New analytical or machine learning outputs are proposed for publication.
- Application access arrangements change.
- Data is made available through additional interfaces or services.

The signed agreements and relevant publisher correspondence are retained privately.

Where uncertainty remains concerning permitted use or redistribution, clarification should be sought before enabling the affected publication or service.

The objective is to support reproducible scientific research and responsible software publication while respecting the rights and requirements associated with the underlying railway information.
