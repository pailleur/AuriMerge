# Presidio precision note (20 findings checked per type, untuned run)

1. **DATE_TIME: 2/20 real (10% precision).** In `message` all 18 sampled hits were order numbers (702536) or pieces of phone numbers; in `agent_notes` both hits were real birth dates ("Customer born 1961-08-29"). → DATE_TIME removed for `message`, kept for `agent_notes`: 539 false hits gone.
2. **PERSON: 17/20 real (85%).** Misses were invented town names (Saint Cécilenec, Roydan, Alexandrie); LOCATION often tags first names (Charlotte, Fabienne). Both are personal data either way, so we redact both — the label is wrong, the protection is right.
3. **Recall gaps fixed:** no address recognizer (30 home addresses missed), invalid-plan phone numbers (+32 6xx) rejected by libphonenumber, first names after "Thanks," missed by the small model → 3 custom pattern recognizers. Residual regex check on the redacted file: 0 emails, IBANs, cards, phones, ISO dates, names after "Thanks" or street addresses left.
