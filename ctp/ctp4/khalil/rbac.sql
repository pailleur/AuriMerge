-- CTP 4 - Exercise 2 (completed). Run as shopfast_admin after 00_setup_analytics.sql:
--   docker exec -i shopfast-db psql -U shopfast_admin -d shopfast < rbac.sql
-- Then: python test_access.py  -> ALL TESTS PASS
-- Principle: grant to ROLES (jobs), never to people; each job sees only the columns and rows it needs.
-- Views run with their owner's rights (shopfast_admin), so a role can read a view without reading the table.

-- 1. Group roles = jobs, not people
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'analyst')      THEN CREATE ROLE analyst NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'marketing')    THEN CREATE ROLE marketing NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'data_science') THEN CREATE ROLE data_science NOLOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'support_fr')   THEN CREATE ROLE support_fr NOLOGIN; END IF;
END $$;
GRANT analyst TO ana; GRANT marketing TO mkt; GRANT data_science TO ds; GRANT support_fr TO sup_fr;

-- 2. Nobody but the admin reads raw (landing zone, dirty and full of PII); the 4 jobs may enter analytics
REVOKE ALL ON SCHEMA raw FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA raw FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA analytics FROM PUBLIC;
GRANT USAGE ON SCHEMA analytics TO analyst, marketing, data_science, support_fr;

-- Secrets live in a schema no job role can read (not in a view's code: every user can read pg_views).
CREATE SCHEMA IF NOT EXISTS governance;
REVOKE ALL ON SCHEMA governance FROM PUBLIC;
CREATE TABLE IF NOT EXISTS governance.pseudo_key (key text NOT NULL);
INSERT INTO governance.pseudo_key (key)
SELECT encode(sha256(convert_to(random()::text || clock_timestamp()::text, 'UTF8')), 'hex')
WHERE NOT EXISTS (SELECT FROM governance.pseudo_key);          -- generated once, never in Git

-- 3. Analysts: masked customers + orders (data minimisation)
CREATE OR REPLACE VIEW analytics.v_customers_masked AS
SELECT customer_id,
       left(first_name, 1) || '.'                               AS first_initial,     -- Camille -> C.
       regexp_replace(email, '^(.)[^@]*(@.*)$', '\1***\2')      AS email_masked,      -- c***@orange.fr
       country_code,
       loyalty_tier,
       (birth_year / 10) * 10                                   AS birth_decade       -- 1987 -> 1980
FROM analytics.customers;
GRANT SELECT ON analytics.v_customers_masked, analytics.orders TO analyst;

-- 4. Marketing: ONLY consented customers (lawful basis art. 6.1.a), only what an email campaign needs
CREATE OR REPLACE VIEW analytics.v_marketing_audience AS
SELECT customer_id, first_name, email, loyalty_tier, country_code
FROM analytics.customers
WHERE has_marketing_consent;
GRANT SELECT ON analytics.v_marketing_audience TO marketing;

-- 5. Data science: no direct identifier, a keyed hash instead of customer_id, order features for churn.
--    Pseudonymised = still personal data (the admin holds the key and can re-link).
CREATE OR REPLACE VIEW analytics.v_ds_churn_features AS
SELECT encode(sha256(convert_to(c.customer_id::text || ':' || k.key, 'UTF8')), 'hex') AS customer_pseudo_id,
       c.country_code,
       c.loyalty_tier,
       (c.birth_year / 10) * 10                                        AS birth_decade,
       count(o.order_id)                                               AS n_orders,
       count(o.order_id) FILTER (WHERE o.status IN ('cancelled', 'returned')) AS n_cancelled_or_returned,
       coalesce(sum(o.total_amount_eur), 0)                            AS total_spent_eur,
       max(o.order_date)                                               AS last_order_date,
       current_date - max(o.order_date)                                AS days_since_last_order
FROM analytics.customers c
CROSS JOIN governance.pseudo_key k
LEFT JOIN analytics.orders o ON o.customer_id = c.customer_id
GROUP BY c.customer_id, k.key, c.country_code, c.loyalty_tier, c.birth_year;
GRANT SELECT ON analytics.v_ds_churn_features TO data_science;

-- 6. Support France: 5 columns (column-level grant) of FRENCH customers only (row-level security).
--    The table owner (shopfast_admin) bypasses RLS, so the views above still see every row.
REVOKE ALL ON analytics.customers FROM support_fr;
GRANT SELECT (customer_id, first_name, last_name, phone, country_code) ON analytics.customers TO support_fr;
ALTER TABLE analytics.customers ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS support_fr_french_customers ON analytics.customers;
CREATE POLICY support_fr_french_customers ON analytics.customers
  FOR SELECT TO support_fr
  USING (country_code = 'FR');
