"""CTP 4 - Exercise 1B (completed): find and redact PII hidden in support ticket free text.
Run from 04_CTP4/submission:  python presidio_scan.py
Outputs: work_do_not_commit/pii_findings.csv (NEVER commit: it lists the PII found), support_tickets_redacted.csv
"""
import re

import pandas as pd
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_analyzer.predefined_recognizers import PhoneRecognizer
from presidio_anonymizer import AnonymizerEngine

KIT = "../../shopfast-kit/data/"

# 1. Small English model (fits 8 GB laptops)
nlp = NlpEngineProvider(nlp_configuration={"nlp_engine_name": "spacy",
                                           "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}]}).create_engine()
analyzer = AnalyzerEngine(nlp_engine=nlp, supported_languages=["en"])

# TODO 2 - the default phone recognizer does not know French, Belgian or Spanish numbers.
analyzer.registry.add_recognizer(PhoneRecognizer(supported_regions=["FR", "BE", "ES"]))

# Extra (found while checking precision): 30 tickets contain a home address
# ("78, rue de Bernard, 81932 Durand") and Presidio has no address recognizer.
address = PatternRecognizer(
    supported_entity="STREET_ADDRESS",
    patterns=[Pattern("fr_street_address",
                      r"\b\d{1,4},? (?:rue|avenue|boulevard|bd|chemin|place|impasse|allée|quai|route) [^,.\n]+"
                      r"(?:, ?\d{4,5} [A-ZÀ-Ý][\w\-' ]+)?", 0.7)])
analyzer.registry.add_recognizer(address)

# Extra: libphonenumber rejects numbers outside real numbering plans (our test data has
# +32 6xx "mobiles"), so 14 phones survived. Catch the FORMAT too, valid or not.
phone_format = PatternRecognizer(
    supported_entity="PHONE_NUMBER",
    patterns=[Pattern("intl_phone", r"(?:\+|\b00)\d{2}[ .]?\d(?:[ .]?\d){7,10}\b", 0.6),
              Pattern("fr_national_phone", r"\b0\d(?:[ .]?\d{2}){4}\b", 0.6)])
analyzer.registry.add_recognizer(phone_format)

# Extra: the small spaCy model misses first names after a sign-off. Use the context of
# where names always appear in these tickets (lookbehind keeps the words "Thanks, ").
signature = PatternRecognizer(
    supported_entity="PERSON",
    patterns=[Pattern("sign_off", r"(?:(?<=Thanks, )|(?<=Thanks )|(?<=Regards, )|(?<=Cheers, ))"
                                  r"[A-ZÀ-Ý][a-zà-ÿ\-]+", 0.6),
              Pattern("account_holder", r"(?<=Name on the account: )[A-ZÀ-Ý][\w\-]+(?: [A-ZÀ-Ý][\w\-]+)*", 0.7)])
analyzer.registry.add_recognizer(signature)

# TODO 4 - tune the entities PER COLUMN.
# message: customers write order numbers (702536) that DATE_TIME flags as dates -> 0/18 real. Drop DATE_TIME here.
# agent_notes: DATE_TIME hits are birth dates typed by support agents ("Customer born 1949-05-28") -> keep it.
ENTITIES = {
    "message": ["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "IBAN_CODE", "CREDIT_CARD", "LOCATION", "STREET_ADDRESS"],
    "agent_notes": ["DATE_TIME", "PERSON", "PHONE_NUMBER", "EMAIL_ADDRESS"],
}

df = pd.read_csv(KIT + "support_tickets.csv", dtype=str).fillna("")
anonymizer = AnonymizerEngine()
hits, redacted = [], df.copy()
for i, row in df.iterrows():
    for col, entities in ENTITIES.items():
        results = analyzer.analyze(text=row[col], language="en", entities=entities, score_threshold=0.4)
        for r in results:
            hits.append({"ticket_id": row["ticket_id"], "column": col, "entity": r.entity_type,
                         "text": row[col][r.start:r.end], "score": round(r.score, 2)})
        # TODO 5 - redact: each finding becomes <ENTITY_TYPE>
        redacted.at[i, col] = anonymizer.anonymize(text=row[col], analyzer_results=results).text

hits = pd.DataFrame(hits)
hits.to_csv("../work_do_not_commit/pii_findings.csv", index=False)
redacted.to_csv("support_tickets_redacted.csv", index=False)
print(hits.groupby(["column", "entity"]).size().to_string())

# Proof: search the REDACTED file with simple regexes. Anything left is a miss to report.
LEFTOVERS = {
    "email": r"[\w.+-]+@[\w-]+\.[\w.]+",
    "iban": r"\b[A-Z]{2}\d{2}(?: ?\d{4}){4,}",
    "card": r"\b\d{4} \d{4} \d{4} \d{4}\b",
    "phone": r"(?:\+|00)\d[\d ]{8,}\d|\b0\d(?:[ .]?\d{2}){4}\b",
    "iso_date": r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b",
    "name_after_thanks": r"Thanks,? [A-ZÀ-Ý][a-zà-ÿ]",
    "street_address": r"\d+, (?:rue|avenue|boulevard|chemin|place|impasse|allée)",
}
text = redacted["message"] + " " + redacted["agent_notes"]
print("\nLeft after redaction:", {k: int(text.str.contains(p, regex=True).sum()) for k, p in LEFTOVERS.items()})
