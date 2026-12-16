-- CTP 4 - Exercise 4: erase customer 10423 (request DSAR-2026-014, GDPR art. 17), WITH PROOF.
-- Run as shopfast_admin (after 00_setup_analytics.sql and rbac.sql):
--   docker exec -i shopfast-db psql -U shopfast_admin -d shopfast < erase_10423.sql
--
-- * ONE transaction: either every step happens, or none (no half-erased customer).
-- * The person is identified by her ACCOUNT IDS only: 10423 and 11233 (second account found by the
--   Steward with the golden-record crosswalk: both map to master M10423). No name, email or phone in this file.
-- * Every action writes one line to governance.erasure_log: table, action, row count, legal reason.
--   No personal data in the log: request id only.
-- * Decisions (DPO): DELETE what has no legal reason to stay; KEEP accounting records 10 years
--   (French Code de commerce art. L123-22 -> GDPR art. 17.3.b legal obligation) but cut them from her identity.

\set ON_ERROR_STOP on
BEGIN;

CREATE SCHEMA IF NOT EXISTS governance;
REVOKE ALL ON SCHEMA governance FROM PUBLIC;
CREATE TABLE IF NOT EXISTS governance.erasure_log (
    log_id        bigserial PRIMARY KEY,
    request_id    text        NOT NULL,
    executed_at   timestamptz NOT NULL DEFAULT now(),
    executed_by   text        NOT NULL DEFAULT current_user,
    object        text        NOT NULL,   -- schema.table
    action        text        NOT NULL,   -- DELETE / ANONYMISE / KEEP / SUPPRESS
    rows_affected integer     NOT NULL,
    legal_reason  text        NOT NULL
);
-- Suppression list: keyed hash of the email, so a future import can never re-add her to a campaign
-- (objection, art. 21). The hash is useless without governance.pseudo_key (created by rbac.sql).
CREATE TABLE IF NOT EXISTS governance.pseudo_key (key text NOT NULL);
INSERT INTO governance.pseudo_key (key)
SELECT encode(sha256(convert_to(random()::text || clock_timestamp()::text, 'UTF8')), 'hex')
WHERE NOT EXISTS (SELECT FROM governance.pseudo_key);
CREATE TABLE IF NOT EXISTS governance.marketing_suppression (
    email_hash text PRIMARY KEY,
    added_at   timestamptz NOT NULL DEFAULT now(),
    request_id text NOT NULL
);

-- The accounts to erase (from the runbook, section 1)
CREATE TEMP TABLE erasure_targets (customer_id text PRIMARY KEY) ON COMMIT DROP;
INSERT INTO erasure_targets VALUES ('10423'), ('11233');

-- 0. Before anything is removed: suppression list (objection to marketing, art. 21)
WITH s AS (
    INSERT INTO governance.marketing_suppression (email_hash, request_id)
    SELECT DISTINCT encode(sha256(convert_to(lower(trim(c.email)) || ':' || k.key, 'UTF8')), 'hex'), 'DSAR-2026-014'
    FROM raw.customers c CROSS JOIN governance.pseudo_key k
    WHERE c.customer_id IN (SELECT customer_id FROM erasure_targets) AND c.email IS NOT NULL
    ON CONFLICT DO NOTHING RETURNING 1)
INSERT INTO governance.erasure_log (request_id, object, action, rows_affected, legal_reason)
SELECT 'DSAR-2026-014', 'governance.marketing_suppression', 'SUPPRESS', count(*),
       'Art. 21 objection: keyed hash only, so she is never re-imported into a campaign' FROM s;

-- 1. Marketing export: no reason to keep -> DELETE
WITH d AS (DELETE FROM raw.marketing_campaign_export
           WHERE customer_id IN (SELECT customer_id FROM erasure_targets) RETURNING 1)
INSERT INTO governance.erasure_log (request_id, object, action, rows_affected, legal_reason)
SELECT 'DSAR-2026-014', 'raw.marketing_campaign_export', 'DELETE', count(*),
       'Art. 17 + 21: consent-based processing, no legal reason to keep' FROM d;

-- 2. Support tickets (free text: address, birth date, phone, email) -> DELETE
WITH d AS (DELETE FROM raw.support_tickets
           WHERE customer_id IN (SELECT customer_id FROM erasure_targets) RETURNING 1)
INSERT INTO governance.erasure_log (request_id, object, action, rows_affected, legal_reason)
SELECT 'DSAR-2026-014', 'raw.support_tickets', 'DELETE', count(*),
       'Art. 17: service tickets closed, no legal obligation to keep' FROM d;

-- 3. Payments: amounts are accounting records -> KEEP; partial card number not needed -> ANONYMISE
WITH u AS (UPDATE raw.payments SET card_last4 = NULL
           WHERE order_id IN (SELECT order_id FROM raw.orders
                              WHERE customer_id IN (SELECT customer_id FROM erasure_targets))
           RETURNING 1)
INSERT INTO governance.erasure_log (request_id, object, action, rows_affected, legal_reason)
SELECT 'DSAR-2026-014', 'raw.payments', 'ANONYMISE', count(*),
       'Amounts kept 10 years (accounting, art. 17.3.b); card_last4 removed (not required)' FROM u;

-- 4. Orders + order lines: KEEP (accounting, 10 years). Logged so the auditor sees the decision.
INSERT INTO governance.erasure_log (request_id, object, action, rows_affected, legal_reason)
SELECT 'DSAR-2026-014', 'raw.orders + raw.order_items + analytics.orders', 'KEEP',
       (SELECT count(*) FROM raw.orders WHERE customer_id IN (SELECT customer_id FROM erasure_targets)),
       'Code de commerce L123-22: 10 years; linked only to an anonymised account id, delete after 10 years';

-- 5. Customer accounts: the id stays as an empty "tombstone" so kept orders still add up;
--    every identifying field is erased, marketing consent withdrawn.
WITH u AS (UPDATE raw.customers
           SET first_name = NULL, last_name = NULL, email = NULL, phone = NULL, birth_date = NULL,
               address = NULL, city = NULL, postal_code = NULL, signup_date = NULL,
               loyalty_tier = NULL, marketing_consent = 'false'
           WHERE customer_id IN (SELECT customer_id FROM erasure_targets) RETURNING 1)
INSERT INTO governance.erasure_log (request_id, object, action, rows_affected, legal_reason)
SELECT 'DSAR-2026-014', 'raw.customers', 'ANONYMISE', count(*),
       'Art. 17: identity erased; account id kept only as key of the 10-year accounting records' FROM u;

-- 6. Clean analytics layer (a copy of raw: erase it too, or the next refresh is not the only risk)
WITH u AS (UPDATE analytics.customers
           SET first_name = NULL, last_name = NULL, email = NULL, phone = NULL, birth_year = NULL,
               city = NULL, postal_code = NULL, loyalty_tier = NULL, has_marketing_consent = false
           WHERE customer_id::text IN (SELECT customer_id FROM erasure_targets) RETURNING 1)
INSERT INTO governance.erasure_log (request_id, object, action, rows_affected, legal_reason)
SELECT 'DSAR-2026-014', 'analytics.customers', 'ANONYMISE', count(*),
       'Art. 17: derived copy of raw.customers; the views (masked, marketing, ds) read from it' FROM u;

COMMIT;

-- What happened (no personal data in this output)
SELECT object, action, rows_affected, executed_by, executed_at
FROM governance.erasure_log WHERE request_id = 'DSAR-2026-014' ORDER BY log_id;
